"""
╔══════════════════════════════════════════════╗
║   D Protection Bot - Feature 9               ║
║   User Identity Tracker (Name/Username/DP)   ║
╚══════════════════════════════════════════════╝
"""

import logging
from aiogram import Router, Bot, F
from aiogram.types import Message

from database.db_manager import (
    load_chat_config, update_chat_config,
    save_user_snapshot, get_latest_user_snapshot
)
from utils.helpers import is_admin, is_bot_owner

logger = logging.getLogger(__name__)
router = Router()


async def get_user_dp_file_id(bot: Bot, user_id: int) -> str:
    """यूज़र की प्रोफाइल फोटो का file_id लें।"""
    try:
        photos = await bot.get_user_profile_photos(user_id, limit=1)
        if photos.total_count > 0:
            return photos.photos[0][-1].file_id
    except Exception:
        pass
    return ""


# (User tracking is handled by ProtectionMiddleware)



# ─── ADMIN COMMANDS ───────────────────────────────────────────────────────────

@router.message(F.text.startswith("/trackmode"))
async def set_track_mode(message: Message, bot: Bot):
    """
    /trackmode all         → तीनों ट्रैक करें
    /trackmode name        → केवल नाम
    /trackmode username    → केवल Username
    /trackmode dp          → केवल DP
    /trackmode name username → नाम और Username
    """
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply(
            "📝 **उपयोग:** `/trackmode <options>`\n\n"
            "**Options:**\n"
            "`all` → तीनों ट्रैक करें\n"
            "`name` → केवल नाम\n"
            "`username` → केवल Username\n"
            "`dp` → केवल DP\n"
            "`name username` → नाम + Username",
            parse_mode="Markdown"
        )
        return

    raw = parts[1].strip().lower()
    if raw == "all":
        track = ["name", "username", "dp"]
    else:
        valid = {"name", "username", "dp"}
        track = [t for t in raw.split() if t in valid]

    if not track:
        await message.reply("❌ कोई वैध option नहीं मिला।")
        return

    update_chat_config(message.chat.id, "user_tracker.track", track)
    await message.reply(f"✅ अब ट्रैक होगा: **{', '.join(track)}**", parse_mode="Markdown")


@router.message(F.text.regexp(r"^/usertrack\s+(on|off)$"))
async def toggle_usertrack(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    status = message.text.split()[-1].lower()
    enabled = (status == "on")
    update_chat_config(message.chat.id, "user_tracker.enabled", enabled)
    emoji = "✅" if enabled else "❌"
    await message.reply(f"{emoji} User Tracker **{'चालू' if enabled else 'बंद'}** कर दिया गया।",
                        parse_mode="Markdown")
