"""
╔══════════════════════════════════════════════╗
║   D Protection Bot - Feature 5               ║
║   Anti-Link Protection (2 Modes + Whitelist) ║
╚══════════════════════════════════════════════╝
"""

import logging
from aiogram import Router, Bot, F
from aiogram.types import Message

from database.db_manager import load_chat_config, update_chat_config
from utils.helpers import (
    is_admin, is_owner, is_bot_owner,
    format_text, safe_delete, send_temp_message, contains_link
)
from config.settings import DELETE_DELAY

logger = logging.getLogger(__name__)
router = Router()


# (Anti-Link message inspection is handled by ProtectionMiddleware)



# ─── WHITELIST COMMANDS ───────────────────────────────────────────────────────

@router.message(F.text.startswith("/allowlink"))
async def allow_link(message: Message, bot: Bot):
    """
    /allowlink @username → किसी यूज़र को लिंक भेजने की छूट दें।
    केवल ओनर या बॉट ओनर यह कर सकते हैं।
    """
    user = message.from_user
    chat = message.chat

    is_grp_owner = await is_owner(bot, chat.id, user.id)
    if not is_bot_owner(user.id) and not is_grp_owner:
        await message.reply("❌ यह कमांड केवल ग्रुप ओनर के लिए है!")
        return

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/allowlink @username`", parse_mode="Markdown")
        return

    target = parts[1].strip().lstrip("@").lower()
    config = load_chat_config(chat.id)
    whitelist = config.get("anti_link", {}).get("whitelist", [])

    if target not in whitelist:
        whitelist.append(target)
        update_chat_config(chat.id, "anti_link.whitelist", whitelist)
        await message.reply(f"✅ `@{target}` को लिंक भेजने की अनुमति दी गई!", parse_mode="Markdown")
    else:
        await message.reply(f"⚠️ `@{target}` पहले से Whitelist में है।", parse_mode="Markdown")


@router.message(F.text.startswith("/disallowlink"))
async def disallow_link(message: Message, bot: Bot):
    user = message.from_user
    chat = message.chat

    is_grp_owner = await is_owner(bot, chat.id, user.id)
    if not is_bot_owner(user.id) and not is_grp_owner:
        await message.reply("❌ यह कमांड केवल ग्रुप ओनर के लिए है!")
        return

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/disallowlink @username`", parse_mode="Markdown")
        return

    target = parts[1].strip().lstrip("@").lower()
    config = load_chat_config(chat.id)
    whitelist = config.get("anti_link", {}).get("whitelist", [])

    if target in whitelist:
        whitelist.remove(target)
        update_chat_config(chat.id, "anti_link.whitelist", whitelist)
        await message.reply(f"✅ `@{target}` की अनुमति वापस ले ली गई!", parse_mode="Markdown")
    else:
        await message.reply(f"⚠️ `@{target}` Whitelist में नहीं है।", parse_mode="Markdown")


@router.message(F.text == "/allowedlinks")
async def show_whitelist(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        return
    config = load_chat_config(message.chat.id)
    whitelist = config.get("anti_link", {}).get("whitelist", [])
    if whitelist:
        text = "\n".join(f"• `@{u}`" for u in whitelist)
        await message.reply(f"📋 **Link Whitelist:**\n\n{text}", parse_mode="Markdown")
    else:
        await message.reply("📋 Whitelist खाली है।")


@router.message(F.text.regexp(r"^/linkmode\s+(1|2)$"))
async def set_link_mode(message: Message, bot: Bot):
    """
    /linkmode 1 → Standard (केवल मेंबर्स के लिंक)
    /linkmode 2 → Strict   (एडमिन के लिंक भी)
    """
    if not await is_owner(bot, message.chat.id, message.from_user.id):
        if not is_bot_owner(message.from_user.id):
            await message.reply("❌ यह कमांड केवल ग्रुप ओनर के लिए है!")
            return

    mode = int(message.text.split()[-1])
    update_chat_config(message.chat.id, "anti_link.mode", mode)
    mode_names = {1: "🔵 Standard (केवल मेंबर्स के लिंक हटेंगे)",
                  2: "🔴 Strict (एडमिन के लिंक भी हटेंगे)"}
    await message.reply(f"✅ Anti-Link Mode सेट: {mode_names[mode]}")
