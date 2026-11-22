"""
╔══════════════════════════════════════════════════════════════╗
║   Abuse Protection Bot v1.4 — MAIN ENTRY POINT               ║
║                                                              ║
║   Features:                                                  ║
║   1. Abuse word auto-delete (abuse_words.txt + DB)           ║
║   2. /abuse command → manual flag + save + warn              ║
║   3. 18+ Sticker & Media AI auto-delete (ViT + NudeNet)      ║
║   4. Welcome @mention in group on new member join            ║
║   5. DM Welcome + 3 Buttons on join / join-request           ║
║   6. /addshadow /removeshadow /shadows (Shadow Owner mgmt)   ║
║   7. Bot startup / group-join → intro message                ║
╚══════════════════════════════════════════════════════════════╝
"""

import asyncio
import logging
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, BotCommandScopeDefault

from config.settings import BOT_TOKEN, BOT_OWNER_ID, BOT_NAME, BOT_VERSION, CHAT_DATA_DIR
from database.db_manager import init_db

# ─── Handlers ─────────────────────────────────────────────────────────────────
from handlers.welcome      import router as welcome_router
from handlers.abuse_filter import router as abuse_router

# ─── Middleware ────────────────────────────────────────────────────────────────
from middlewares.protection import ProtectionMiddleware

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger(__name__)


# ─── Startup broadcast ────────────────────────────────────────────────────────

async def broadcast_startup(bot: Bot):
    """बॉट restart होने पर सभी ग्रुप्स में online reminder भेजें।"""
    chats_dir = Path(CHAT_DATA_DIR)
    if not chats_dir.exists():
        return

    msg = (
        "🟢 <b>Abuse Protection Bot v1.4</b> is now <b>Online!</b> 🛡\n\n"
        "✅ <b>Active Protections:</b>\n"
        "• 🔞 AI 18+ Media &amp; Sticker Filter\n"
        "• 🚫 Abuse Word Auto-Delete\n"
        "• 👋 New Member Welcome\n\n"
        "<i>Admins: Use /settings or /help to configure.</i>"
    )
    count = 0
    for f in chats_dir.glob("*.json"):
        try:
            cid = int(f.stem)
            await bot.send_message(cid, msg, parse_mode="HTML")
            count += 1
            await asyncio.sleep(0.2)  # Rate limit
        except Exception:
            pass
    if count:
        logger.info(f"📢 Startup reminder sent to {count} group(s).")


# ─── Main ─────────────────────────────────────────────────────────────────────

async def main():
    if not BOT_TOKEN or BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        logger.error("❌ BOT_TOKEN not set! Check your .env file.")
        return

    # DB initialize करें
    await init_db()
    logger.info("✅ Database ready.")

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    dp = Dispatcher()

    # ─── Outer Middleware (हर group message पर) ────────────────────────────────
    dp.message.outer_middleware(ProtectionMiddleware())

    # ─── Routers ──────────────────────────────────────────────────────────────
    dp.include_router(welcome_router)   # Welcome, Join Request, /start
    dp.include_router(abuse_router)     # /abuse, /addshadow, /blockset etc.

    # ─── Bot Command Menu ──────────────────────────────────────────────────────
    commands = [
        BotCommand(command="start",         description="🚀 Start bot & get info"),
        BotCommand(command="help",          description="📜 List all commands & guides"),
        BotCommand(command="abuse",         description="⛔ Reply on message to delete & flag abuse"),
        BotCommand(command="blockset",      description="🚫 Block a sticker pack (reply to sticker)"),
        BotCommand(command="unblockset",    description="✅ Unblock a sticker pack"),
        BotCommand(command="addshadow",     description="👤 Add Shadow Owner (Bot Owner only)"),
        BotCommand(command="removeshadow",  description="🗑️ Remove Shadow Owner (Bot Owner only)"),
        BotCommand(command="shadows",       description="📋 List Shadow Owners (Bot Owner only)"),
    ]
    try:
        await bot.set_my_commands(commands, scope=BotCommandScopeDefault())
        logger.info("✅ Bot commands registered in Telegram menu.")
    except Exception as e:
        logger.warning(f"set_my_commands failed: {e}")

    # ─── Bot Info ─────────────────────────────────────────────────────────────
    info = await bot.get_me()
    logger.info(f"🚀 {BOT_NAME} v{BOT_VERSION} started: @{info.username}")
    logger.info(f"👑 Owner ID: {BOT_OWNER_ID}")

    # ─── Startup Broadcast (async task) ───────────────────────────────────────
    asyncio.create_task(broadcast_startup(bot))

    # ─── Start Polling ────────────────────────────────────────────────────────
    try:
        await dp.start_polling(
            bot,
            allowed_updates=[
                "message",
                "chat_member",
                "my_chat_member",
                "chat_join_request"
            ]
        )
    finally:
        await bot.session.close()
        logger.info("🔴 Bot stopped.")


if __name__ == "__main__":
    asyncio.run(main())
