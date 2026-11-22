"""
╔══════════════════════════════════════════════╗
║   D Protection Bot - Feature 2               ║
║   Anti-Edit Protection                       ║
╚══════════════════════════════════════════════╝
"""

import logging
from aiogram import Router, Bot, F
from aiogram.types import Message

from database.db_manager import load_chat_config, update_chat_config
from utils.helpers import is_admin, is_bot_owner, format_text, safe_delete, send_temp_message
from config.settings import DELETE_DELAY

logger = logging.getLogger(__name__)
router = Router()


@router.edited_message(F.chat.type.in_({"group", "supergroup"}))
async def anti_edit_handler(message: Message, bot: Bot):
    """
    जैसे ही कोई नॉन-एडमिन मेंबर मैसेज एडिट करे:
    → 0.25 सेकंड में मैसेज डिलीट करें।
    → कस्टम वार्निंग मैसेज भेजें जो 15 सेकंड बाद ऑटो-डिलीट हो।
    """
    user = message.from_user
    chat = message.chat

    # बॉट ओनर / एडमिन को छोड़ दें
    if is_bot_owner(user.id):
        return
    if await is_admin(bot, chat.id, user.id):
        return

    config = load_chat_config(chat.id)
    anti_edit_cfg = config.get("anti_edit", {})

    if not anti_edit_cfg.get("enabled", True):
        return

    # मैसेज डिलीट करें
    await safe_delete(bot, chat.id, message.message_id, delay=DELETE_DELAY)

    # वार्निंग मैसेज भेजें
    warn_text = format_text(
        anti_edit_cfg.get("warn_text", "✏️ {mention}, मैसेज एडिट करना मना है!"),
        user=user,
        chat=chat
    )
    await send_temp_message(bot, chat.id, warn_text, parse_mode="HTML")


# ─── TOGGLE ANTI-EDIT ─────────────────────────────────────────────────────────

@router.message(F.text.regexp(r"^/antiedit\s+(on|off)$"))
async def toggle_antiedit(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ यह कमांड केवल एडमिन/ओनर के लिए है!")
        return

    status = message.text.split()[-1].lower()
    enabled = (status == "on")
    update_chat_config(message.chat.id, "anti_edit.enabled", enabled)
    emoji = "✅" if enabled else "❌"
    await message.reply(f"{emoji} Anti-Edit **{'चालू' if enabled else 'बंद'}** कर दिया गया।", parse_mode="Markdown")


# ─── SET EDIT WARN MESSAGE ────────────────────────────────────────────────────

@router.message(F.text.startswith("/seteditwarn"))
async def set_edit_warn(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ यह कमांड केवल एडमिन/ओनर के लिए है!")
        return

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/seteditwarn <मैसेज>`", parse_mode="Markdown")
        return

    update_chat_config(message.chat.id, "anti_edit.warn_text", parts[1].strip())
    await message.reply("✅ Anti-Edit वार्निंग मैसेज सेट कर दिया गया!")
