"""
╔══════════════════════════════════════════════╗
║   D Protection Bot - Feature 8               ║
║   Anti-Flood / Anti-Spam Protection          ║
╚══════════════════════════════════════════════╝
"""

import asyncio
import logging
import time
from collections import defaultdict, deque
from aiogram import Router, Bot, F
from aiogram.types import Message

from database.db_manager import load_chat_config, update_chat_config, add_warning
from utils.helpers import (
    is_admin, is_bot_owner, format_text,
    safe_delete, send_temp_message, mute_user, parse_duration
)
from handlers.anti_abuse import apply_progressive_mute

logger = logging.getLogger(__name__)
router = Router()

# In-Memory Flood Tracker: {(chat_id, user_id): deque([timestamps...])}
flood_tracker: dict = defaultdict(lambda: deque())
# Track message IDs for bulk delete: {(chat_id, user_id): [msg_ids]}
flood_msg_ids: dict = defaultdict(list)


# (Anti-Flood inspection is handled by ProtectionMiddleware)



# ─── ADMIN COMMANDS ───────────────────────────────────────────────────────────

@router.message(F.text.startswith("/setflood"))
async def set_flood(message: Message, bot: Bot):
    """
    /setflood 20 60s → 60 सेकंड में 20 मैसेज की लिमिट सेट करें।
    """
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return

    parts = message.text.split()
    if len(parts) < 3:
        await message.reply("📝 **उपयोग:** `/setflood <मैसेज_संख्या> <समय>s`\n"
                            "उदाहरण: `/setflood 20 60s`", parse_mode="Markdown")
        return

    try:
        max_msgs = int(parts[1])
        window_str = parts[2].lower().rstrip("s")
        window = int(window_str)
        update_chat_config(message.chat.id, "anti_flood.max_messages", max_msgs)
        update_chat_config(message.chat.id, "anti_flood.window_seconds", window)
        await message.reply(f"✅ Anti-Flood: **{window} सेकंड** में **{max_msgs} मैसेज** की लिमिट सेट।",
                            parse_mode="Markdown")
    except ValueError:
        await message.reply("❌ गलत फॉर्मेट। उदाहरण: `/setflood 20 60s`", parse_mode="Markdown")


@router.message(F.text.regexp(r"^/antiflood\s+(on|off)$"))
async def toggle_antiflood(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    status = message.text.split()[-1].lower()
    enabled = (status == "on")
    update_chat_config(message.chat.id, "anti_flood.enabled", enabled)
    emoji = "✅" if enabled else "❌"
    await message.reply(f"{emoji} Anti-Flood **{'चालू' if enabled else 'बंद'}** कर दिया गया।",
                        parse_mode="Markdown")
