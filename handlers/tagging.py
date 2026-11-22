"""
╔══════════════════════════════════════════════╗
║   D Protection Bot - Feature 6               ║
║   Smart Tagging System (@all & @alladmin)    ║
╚══════════════════════════════════════════════╝
"""

import asyncio
import logging
from aiogram import Router, Bot, F
from aiogram.types import Message

from database.db_manager import load_chat_config
from utils.helpers import is_admin, is_bot_owner, get_all_members

logger = logging.getLogger(__name__)
router = Router()

# टैगिंग रोकने के लिए फ्लैग
active_tagging: dict[int, bool] = {}


async def tag_users_in_batches(bot: Bot, chat_id: int, user_ids: list[int],
                                prefix_text: str, batch_size: int = 5):
    """
    Rate-limit से बचने के लिए 5-5 यूज़र्स के बैच में टैग करें।
    """
    active_tagging[chat_id] = True
    batches = [user_ids[i:i+batch_size] for i in range(0, len(user_ids), batch_size)]

    for batch in batches:
        # अगर /canceltag दिया गया हो तो रोकें
        if not active_tagging.get(chat_id, False):
            await bot.send_message(chat_id, "🛑 टैगिंग रोक दी गई!")
            return

        mentions = " ".join(
            f'<a href="tg://user?id={uid}">​</a>' for uid in batch
        )
        try:
            await bot.send_message(
                chat_id,
                f"{mentions} {prefix_text}",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.warning(f"Tag batch error: {e}")

        # Rate limit से बचने के लिए थोड़ा रुकें
        await asyncio.sleep(1.5)

    active_tagging[chat_id] = False


# ─── @all HANDLER ─────────────────────────────────────────────────────────────

@router.message(F.text.regexp(r"^(@all|/tagall)\s?(.*)$", flags=0))
async def tag_all_members(message: Message, bot: Bot):
    """
    @all <मैसेज> → सभी ग्रुप मेंबर्स को टैग करें।
    """
    user = message.from_user
    chat = message.chat

    if not await is_admin(bot, chat.id, user.id) and not is_bot_owner(user.id):
        await message.reply("❌ यह कमांड केवल एडमिन/ओनर के लिए है!")
        return

    config = load_chat_config(chat.id)
    if not config.get("tagging", {}).get("enabled", True):
        return

    # मैसेज टेक्स्ट निकालें
    text_parts = message.text.split(maxsplit=1)
    custom_text = text_parts[1] if len(text_parts) > 1 else "📢 ध्यान दें!"

    all_members = await get_all_members(bot, chat.id)
    if not all_members:
        await message.reply("⚠️ कोई मेंबर नहीं मिला।")
        return

    await message.reply(f"📢 **{len(all_members)} मेंबर्स** को टैग करना शुरू कर रहे हैं...\n"
                        f"रोकने के लिए `/canceltag` लिखें।", parse_mode="Markdown")

    asyncio.create_task(
        tag_users_in_batches(bot, chat.id, all_members, custom_text)
    )


# ─── @alladmin HANDLER ───────────────────────────────────────────────────────

@router.message(F.text.regexp(r"^(@alladmin|/tagadmin)\s?(.*)$", flags=0))
async def tag_all_admins(message: Message, bot: Bot):
    """
    @alladmin <मैसेज> → सभी ग्रुप एडमिन्स को टैग करें।
    """
    user = message.from_user
    chat = message.chat

    if not await is_admin(bot, chat.id, user.id) and not is_bot_owner(user.id):
        await message.reply("❌ यह कमांड केवल एडमिन/ओनर के लिए है!")
        return

    config = load_chat_config(chat.id)
    if not config.get("tagging", {}).get("enabled", True):
        return

    text_parts = message.text.split(maxsplit=1)
    custom_text = text_parts[1] if len(text_parts) > 1 else "📢 एडमिन्स ध्यान दें!"

    # सभी एडमिन्स की लिस्ट
    try:
        admins = await bot.get_chat_administrators(chat.id)
        admin_ids = [a.user.id for a in admins if not a.user.is_bot]
    except Exception:
        await message.reply("❌ एडमिन्स की लिस्ट नहीं मिली।")
        return

    if not admin_ids:
        await message.reply("⚠️ कोई एडमिन नहीं मिला।")
        return

    await message.reply(f"📢 **{len(admin_ids)} एडमिन्स** को टैग कर रहे हैं...", parse_mode="Markdown")

    asyncio.create_task(
        tag_users_in_batches(bot, chat.id, admin_ids, custom_text)
    )


# ─── CANCEL TAGGING ───────────────────────────────────────────────────────────

@router.message(F.text.in_({"/canceltag", "/stop"}))
async def cancel_tagging(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        return
    active_tagging[message.chat.id] = False
    await message.reply("🛑 टैगिंग रोकने का अनुरोध भेज दिया गया।")
