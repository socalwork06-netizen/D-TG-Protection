"""
╔══════════════════════════════════════════════╗
║   D Protection Bot - Feature 4               ║
║   Clean Service Messages + Custom Goodbye    ║
║   & VC Start/End Notifications               ║
╚══════════════════════════════════════════════╝
"""

import logging
from aiogram import Router, Bot, F
from aiogram.types import Message, ChatMemberUpdated
from aiogram.filters import ChatMemberUpdatedFilter, LEAVE_TRANSITION

from database.db_manager import load_chat_config, update_chat_config
from utils.helpers import is_admin, format_text, safe_delete
from config.settings import DELETE_DELAY

logger = logging.getLogger(__name__)
router = Router()


# ─── MEMBER LEFT → CUSTOM GOODBYE ────────────────────────────────────────────

@router.chat_member(ChatMemberUpdatedFilter(member_status_changed=LEAVE_TRANSITION))
async def member_left(event: ChatMemberUpdated, bot: Bot):
    """
    जब कोई मेंबर ग्रुप छोड़े:
    → TG का डिफॉल्ट सर्विस मैसेज पहले से ही सर्विस क्लीनर हटा देगा।
    → कस्टम गुडबाय मैसेज भेजें।
    """
    chat = event.chat
    left_member = event.old_chat_member.user

    if left_member.is_bot:
        return

    config = load_chat_config(chat.id)
    svc = config.get("service_cleaner", {})

    if not svc.get("goodbye_enabled", True):
        return

    text = format_text(
        svc.get("goodbye_text", "👋 अलविदा {name}! फिर मिलेंगे।"),
        user=left_member,
        chat=chat
    )
    try:
        await bot.send_message(chat.id, text, parse_mode="HTML")
    except Exception as e:
        logger.warning(f"Goodbye message error: {e}")


# ─── CLEAN TG SERVICE MESSAGES (Join/Leave/VC) ───────────────────────────────

@router.message(
    F.chat.type.in_({"group", "supergroup"}),
    F.content_type.in_({"new_chat_members", "left_chat_member",
                         "video_chat_started", "video_chat_ended",
                         "video_chat_scheduled", "video_chat_participants_invited"})
)
async def clean_service_messages(message: Message, bot: Bot):
    """
    टेलीग्राम के सभी सर्विस मैसेजेस (Join/Leave/VC) तुरंत डिलीट करें।
    """
    config = load_chat_config(message.chat.id)
    svc = config.get("service_cleaner", {})

    # Join/Leave क्लीन
    if message.content_type in ("new_chat_members", "left_chat_member"):
        if svc.get("clean_join_leave", True):
            await safe_delete(bot, message.chat.id, message.message_id, delay=DELETE_DELAY)

    # VC क्लीन
    if message.content_type in ("video_chat_started", "video_chat_ended",
                                  "video_chat_scheduled", "video_chat_participants_invited"):
        if svc.get("clean_vc", True):
            await safe_delete(bot, message.chat.id, message.message_id, delay=DELETE_DELAY)

            # VC Start Alert
            if message.content_type == "video_chat_started" and svc.get("vc_start_enabled", True):
                vc_text = svc.get("vc_start_text", "🎙️ Voice Chat शुरू हो गई है!")
                try:
                    await bot.send_message(message.chat.id, vc_text)
                except Exception as e:
                    logger.warning(f"VC start message error: {e}")

            # VC End Alert
            elif message.content_type == "video_chat_ended" and svc.get("vc_end_enabled", True):
                vc_text = svc.get("vc_end_text", "🏁 Voice Chat समाप्त हो गई।")
                try:
                    await bot.send_message(message.chat.id, vc_text)
                except Exception as e:
                    logger.warning(f"VC end message error: {e}")


# ─── ADMIN COMMANDS ───────────────────────────────────────────────────────────

@router.message(F.text.startswith("/setgoodbye"))
async def set_goodbye(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/setgoodbye <मैसेज>`\nटैग्स: `{name}`, `{mention}`, `{username}`",
                            parse_mode="Markdown")
        return
    update_chat_config(message.chat.id, "service_cleaner.goodbye_text", parts[1].strip())
    await message.reply("✅ Goodbye मैसेज सेट कर दिया गया!")


@router.message(F.text.startswith("/setvcstart"))
async def set_vc_start(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/setvcstart <मैसेज>`", parse_mode="Markdown")
        return
    update_chat_config(message.chat.id, "service_cleaner.vc_start_text", parts[1].strip())
    await message.reply("✅ VC Start मैसेज सेट कर दिया गया!")


@router.message(F.text.startswith("/setvcend"))
async def set_vc_end(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/setvcend <मैसेज>`", parse_mode="Markdown")
        return
    update_chat_config(message.chat.id, "service_cleaner.vc_end_text", parts[1].strip())
    await message.reply("✅ VC End मैसेज सेट कर दिया गया!")


@router.message(F.text.regexp(r"^/cleanservice\s+(on|off)$"))
async def toggle_cleanservice(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    status = message.text.split()[-1].lower()
    enabled = (status == "on")
    update_chat_config(message.chat.id, "service_cleaner.clean_join_leave", enabled)
    update_chat_config(message.chat.id, "service_cleaner.clean_vc", enabled)
    emoji = "✅" if enabled else "❌"
    await message.reply(f"{emoji} Service Message Cleaner **{'चालू' if enabled else 'बंद'}** कर दिया गया।",
                        parse_mode="Markdown")
