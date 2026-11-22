"""
╔══════════════════════════════════════════════╗
║   D Protection Bot - Feature 7               ║
║   Anti-DM/PM & Bio-Link Protection           ║
╚══════════════════════════════════════════════╝
"""

import logging
from aiogram import Router, Bot, F
from aiogram.types import Message

from database.db_manager import load_chat_config, update_chat_config, add_warning
from utils.helpers import (
    is_admin, is_bot_owner, format_text,
    safe_delete, send_temp_message, mute_user,
    parse_duration, contains_dm_request
)
from config.settings import DELETE_DELAY
from handlers.anti_abuse import apply_progressive_mute

logger = logging.getLogger(__name__)
router = Router()


# ─── ANTI-DM/PM HANDLER ──────────────────────────────────────────────────────

# (Anti-DM & Bio inspection is handled by ProtectionMiddleware)



# ─── ADMIN COMMANDS ───────────────────────────────────────────────────────────

@router.message(F.text.regexp(r"^/dmmode\s+(1|2|3)$"))
async def set_dm_mode(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    mode = int(message.text.split()[-1])
    update_chat_config(message.chat.id, "anti_dm_bio.dm_mode", mode)
    names = {
        1: "🔇 केवल Delete",
        2: "⚠️ Delete + Custom Reply",
        3: "📈 Delete + Progressive Warn"
    }
    await message.reply(f"✅ DM Protection Mode: {names[mode]}")


@router.message(F.text.startswith("/setdmreply"))
async def set_dm_reply(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/setdmreply <मैसेज>`", parse_mode="Markdown")
        return
    update_chat_config(message.chat.id, "anti_dm_bio.dm_warn_text", parts[1].strip())
    await message.reply("✅ DM वार्निंग मैसेज सेट कर दिया गया!")


@router.message(F.text.regexp(r"^/biomode\s+(mute|warn)$"))
async def set_bio_mode(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    mode = message.text.split()[-1].lower()
    update_chat_config(message.chat.id, "anti_dm_bio.bio_mode", mode)
    names = {"mute": "🔇 Bio Link → Auto Mute", "warn": "⚠️ Bio Link → Delete + Warn"}
    await message.reply(f"✅ Bio Link Mode: {names[mode]}")


@router.message(F.text.startswith("/setbiowarn"))
async def set_bio_warn(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/setbiowarn <मैसेज>`", parse_mode="Markdown")
        return
    update_chat_config(message.chat.id, "anti_dm_bio.bio_warn_text", parts[1].strip())
    await message.reply("✅ Bio Link वार्निंग मैसेज सेट कर दिया गया!")
