"""
╔══════════════════════════════════════════════╗
║   D Protection Bot - Feature 10              ║
║   Night / Day Mode (Group Lockdown)          ║
╚══════════════════════════════════════════════╝
"""

import asyncio
import logging
from datetime import datetime
import pytz
from aiogram import Router, Bot, F
from aiogram.types import Message, ChatPermissions

from database.db_manager import load_chat_config, update_chat_config
from utils.helpers import is_admin, is_owner, is_bot_owner, format_text, safe_delete, send_temp_message
from config.settings import DELETE_DELAY

logger = logging.getLogger(__name__)
router = Router()


async def lock_group(bot: Bot, chat_id: int):
    """ग्रुप को लॉक करें (सभी मेंबर्स के लिए मैसेज बंद)।"""
    try:
        await bot.set_chat_permissions(
            chat_id,
            permissions=ChatPermissions(can_send_messages=False)
        )
    except Exception as e:
        logger.warning(f"lock_group error: {e}")


async def unlock_group(bot: Bot, chat_id: int):
    """ग्रुप को अनलॉक करें।"""
    try:
        await bot.set_chat_permissions(
            chat_id,
            permissions=ChatPermissions(
                can_send_messages=True,
                can_send_media_messages=True,
                can_send_polls=True,
                can_send_other_messages=True,
                can_add_web_page_previews=True,
                can_change_info=False,
                can_invite_users=True,
                can_pin_messages=False
            )
        )
    except Exception as e:
        logger.warning(f"unlock_group error: {e}")


# ─── NIGHT MODE ON ────────────────────────────────────────────────────────────

@router.message(F.text.in_({"/nightmode", "/night on"}))
async def enable_night_mode(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return

    update_chat_config(message.chat.id, "night_mode.active", True)
    await lock_group(bot, message.chat.id)

    config = load_chat_config(message.chat.id)
    night_msg = config.get("night_mode", {}).get(
        "night_msg", "🌙 ग्रुप में अभी नाइट मोड सक्रिय है। सुबह एडमिन आने पर चैट खुलेगी।"
    )
    await message.reply(f"🌙 **नाइट मोड चालू!**\n\n{night_msg}", parse_mode="Markdown")


# ─── DAY MODE ON ──────────────────────────────────────────────────────────────

@router.message(F.text.in_({"/daymode", "/night off"}))
async def enable_day_mode(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return

    update_chat_config(message.chat.id, "night_mode.active", False)
    await unlock_group(bot, message.chat.id)
    await message.reply("☀️ **डे मोड चालू!** ग्रुप सभी के लिए खुल गया है।", parse_mode="Markdown")


# ─── AUTO-SCHEDULE ────────────────────────────────────────────────────────────

@router.message(F.text.startswith("/autonight"))
async def set_auto_night(message: Message, bot: Bot):
    """
    /autonight 23:00 07:00 IST
    रात 11 बजे से सुबह 7 बजे तक ऑटो नाइट मोड।
    """
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return

    parts = message.text.split()
    if len(parts) < 3:
        await message.reply(
            "📝 **उपयोग:** `/autonight <शुरू> <खत्म> [टाइमज़ोन]`\n"
            "उदाहरण: `/autonight 23:00 07:00 IST`",
            parse_mode="Markdown"
        )
        return

    start_time = parts[1]
    end_time   = parts[2]
    timezone   = parts[3] if len(parts) > 3 else "IST"

    update_chat_config(message.chat.id, "night_mode.auto_schedule", {
        "start": start_time, "end": end_time, "timezone": timezone
    })
    await message.reply(
        f"✅ ऑटो नाइट मोड शेड्यूल सेट!\n"
        f"🌙 **शुरू:** `{start_time}` | ☀️ **खत्म:** `{end_time}` | 🌐 **TZ:** `{timezone}`",
        parse_mode="Markdown"
    )


# (Night Mode Guard is handled by ProtectionMiddleware)


# ─── CUSTOM NIGHT MESSAGE ────────────────────────────────────────────────────

@router.message(F.text.startswith("/setnightmsg"))
async def set_night_msg(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/setnightmsg <मैसेज>`", parse_mode="Markdown")
        return
    update_chat_config(message.chat.id, "night_mode.night_msg", parts[1].strip())
    await message.reply("✅ नाइट मोड अलर्ट मैसेज सेट कर दिया गया!")
