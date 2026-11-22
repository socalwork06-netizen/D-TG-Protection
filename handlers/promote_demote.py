"""
╔══════════════════════════════════════════════╗
║   D Protection Bot - Feature 11              ║
║   Promote / Demote & Admin Management        ║
╚══════════════════════════════════════════════╝
"""

import logging
from aiogram import Router, Bot, F
from aiogram.types import Message, ChatAdministratorRights
from aiogram.exceptions import TelegramBadRequest

from utils.helpers import is_admin, is_owner, is_bot_owner, format_text, mute_user, unmute_user, parse_duration

logger = logging.getLogger(__name__)
router = Router()

# सभी एडमिन राइट्स (Full Admin)
FULL_ADMIN_RIGHTS = {
    "is_anonymous": False,
    "can_manage_chat": True,
    "can_delete_messages": True,
    "can_manage_video_chats": True,
    "can_restrict_members": True,
    "can_promote_members": False,   # दूसरे को एडमिन बनाने की पावर नहीं (सुरक्षा के लिए)
    "can_change_info": True,
    "can_invite_users": True,
    "can_pin_messages": True,
    "can_post_stories": False,
    "can_edit_stories": False,
    "can_delete_stories": False,
}

DEMOTE_RIGHTS = {
    "is_anonymous": False,
    "can_manage_chat": False,
    "can_delete_messages": False,
    "can_manage_video_chats": False,
    "can_restrict_members": False,
    "can_promote_members": False,
    "can_change_info": False,
    "can_invite_users": False,
    "can_pin_messages": False,
    "can_post_stories": False,
    "can_edit_stories": False,
    "can_delete_stories": False,
}


def get_target_user(message: Message):
    """कमांड या रिप्लाई से target user निकालें।"""
    # रिप्लाई से
    if message.reply_to_message:
        return message.reply_to_message.from_user

    # @username से
    parts = message.text.split()
    if len(parts) >= 2:
        username = parts[1].lstrip("@")
        return username  # string रिटर्न (ID नहीं मिला)
    return None


# ─── PROMOTE ─────────────────────────────────────────────────────────────────

@router.message(F.text.startswith("/promote"))
async def promote_user(message: Message, bot: Bot):
    """
    /promote @username [Custom Title]
    या किसी मैसेज पर रिप्लाई करके /promote [Custom Title]
    """
    user = message.from_user
    chat = message.chat

    # केवल ओनर या बॉट ओनर
    if not is_bot_owner(user.id) and not await is_owner(bot, chat.id, user.id):
        await message.reply("❌ केवल ग्रुप ओनर / बॉट ओनर Promote कर सकते हैं!")
        return

    # Target user
    target = None
    custom_title = ""
    parts = message.text.split()

    if message.reply_to_message:
        target = message.reply_to_message.from_user
        if len(parts) > 1:
            custom_title = " ".join(parts[1:])
    elif len(parts) >= 2:
        username = parts[1].lstrip("@")
        try:
            target_chat = await bot.get_chat(f"@{username}")
            target = target_chat
        except Exception:
            await message.reply(f"❌ `@{username}` नहीं मिला।", parse_mode="Markdown")
            return
        if len(parts) >= 3:
            custom_title = " ".join(parts[2:])

    if not target:
        await message.reply("📝 किसी मैसेज पर रिप्लाई करें या `/promote @username` लिखें।",
                            parse_mode="Markdown")
        return

    try:
        await bot.promote_chat_member(chat.id, target.id, **FULL_ADMIN_RIGHTS)
        if custom_title:
            await bot.set_chat_administrator_custom_title(chat.id, target.id, custom_title[:16])
        name = getattr(target, 'first_name', str(target.id))
        title_text = f" | 🏷️ Title: `{custom_title}`" if custom_title else ""
        await message.reply(
            f"⬆️ **{name}** को एडमिन बना दिया गया!{title_text}",
            parse_mode="Markdown"
        )
    except TelegramBadRequest as e:
        await message.reply(f"❌ Promote नहीं हुआ: `{e}`", parse_mode="Markdown")


# ─── DEMOTE ───────────────────────────────────────────────────────────────────

@router.message(F.text.startswith("/demote"))
async def demote_user(message: Message, bot: Bot):
    """
    /demote @username  या रिप्लाई करके /demote
    """
    user = message.from_user
    chat = message.chat

    if not is_bot_owner(user.id) and not await is_owner(bot, chat.id, user.id):
        await message.reply("❌ केवल ग्रुप ओनर / बॉट ओनर Demote कर सकते हैं!")
        return

    target = None
    parts = message.text.split()

    if message.reply_to_message:
        target = message.reply_to_message.from_user
    elif len(parts) >= 2:
        username = parts[1].lstrip("@")
        try:
            target_chat = await bot.get_chat(f"@{username}")
            target = target_chat
        except Exception:
            await message.reply(f"❌ `@{username}` नहीं मिला।", parse_mode="Markdown")
            return

    if not target:
        await message.reply("📝 किसी मैसेज पर रिप्लाई करें या `/demote @username` लिखें।",
                            parse_mode="Markdown")
        return

    try:
        await bot.promote_chat_member(chat.id, target.id, **DEMOTE_RIGHTS)
        name = getattr(target, 'first_name', str(target.id))
        await message.reply(f"⬇️ **{name}** को एडमिन पद से हटा दिया गया!", parse_mode="Markdown")
    except TelegramBadRequest as e:
        await message.reply(f"❌ Demote नहीं हुआ: `{e}`", parse_mode="Markdown")


# ─── MUTE / UNMUTE ───────────────────────────────────────────────────────────

@router.message(F.text.startswith("/mute"))
async def mute_command(message: Message, bot: Bot):
    """
    /mute @username [समय]  या रिप्लाई + /mute [समय]
    उदाहरण: /mute @user 10m  या /mute 1h
    """
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return

    target = None
    duration_str = None
    parts = message.text.split()

    if message.reply_to_message:
        target = message.reply_to_message.from_user
        if len(parts) >= 2:
            duration_str = parts[1]
    elif len(parts) >= 2:
        username = parts[1].lstrip("@")
        try:
            tc = await bot.get_chat(f"@{username}")
            target = tc
        except Exception:
            await message.reply(f"❌ `@{username}` नहीं मिला।", parse_mode="Markdown")
            return
        if len(parts) >= 3:
            duration_str = parts[2]

    if not target:
        await message.reply("📝 `/mute @username [समय]` या रिप्लाई + `/mute [समय]`", parse_mode="Markdown")
        return

    duration = parse_duration(duration_str) if duration_str else None
    await mute_user(bot, message.chat.id, target.id, duration)

    name = getattr(target, 'first_name', str(target.id))
    duration_text = f" **{duration_str}** के लिए" if duration_str else " अनिश्चित काल के लिए"
    await message.reply(f"🔇 **{name}**{duration_text} म्यूट कर दिया गया!", parse_mode="Markdown")


@router.message(F.text.startswith("/unmute"))
async def unmute_command(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return

    target = message.reply_to_message.from_user if message.reply_to_message else None
    if not target:
        await message.reply("📝 किसी मैसेज पर रिप्लाई करके `/unmute` लिखें।", parse_mode="Markdown")
        return

    await unmute_user(bot, message.chat.id, target.id)
    await message.reply(f"🔊 **{target.first_name}** को अनम्यूट कर दिया गया!", parse_mode="Markdown")


# ─── BAN / UNBAN ─────────────────────────────────────────────────────────────

@router.message(F.text.startswith("/ban"))
async def ban_command(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return

    target = message.reply_to_message.from_user if message.reply_to_message else None
    if not target:
        await message.reply("📝 किसी मैसेज पर रिप्लाई करके `/ban` लिखें।", parse_mode="Markdown")
        return

    try:
        await bot.ban_chat_member(message.chat.id, target.id)
        await message.reply(f"🚫 **{target.first_name}** को ग्रुप से बैन कर दिया गया!", parse_mode="Markdown")
    except Exception as e:
        await message.reply(f"❌ Ban नहीं हुआ: `{e}`", parse_mode="Markdown")


@router.message(F.text.startswith("/unban"))
async def unban_command(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return

    parts = message.text.split()
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/unban @username`", parse_mode="Markdown")
        return

    username = parts[1].lstrip("@")
    try:
        tc = await bot.get_chat(f"@{username}")
        await bot.unban_chat_member(message.chat.id, tc.id)
        await message.reply(f"✅ **{username}** को Unban कर दिया गया!", parse_mode="Markdown")
    except Exception as e:
        await message.reply(f"❌ Unban नहीं हुआ: `{e}`", parse_mode="Markdown")
