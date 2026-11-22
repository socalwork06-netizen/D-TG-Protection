"""
╔══════════════════════════════════════════════╗
║   D Protection Bot - Owner God Panel         ║
║   Bot Owner Exclusive Commands               ║
╚══════════════════════════════════════════════╝
"""

import asyncio
import logging
from aiogram import Router, Bot, F
from aiogram.types import Message
from aiogram.filters import Command

from database.db_manager import (
    gban_user, ungban_user, is_gbanned,
    add_sudo, remove_sudo, get_all_sudo,
    get_stat, increment_stat
)
from utils.helpers import is_bot_owner

logger = logging.getLogger(__name__)
router = Router()


def owner_only(func):
    """केवल बॉट ओनर के लिए decorator।"""
    async def wrapper(message: Message, bot: Bot):
        if not is_bot_owner(message.from_user.id):
            await message.reply("❌ यह कमांड केवल **बॉट ओनर** के लिए है!", parse_mode="Markdown")
            return
        return await func(message, bot)
    wrapper.__name__ = func.__name__
    return wrapper


# ─── GLOBAL BAN ───────────────────────────────────────────────────────────────

@router.message(F.text.startswith("/gban"))
async def gban_command(message: Message, bot: Bot):
    if not is_bot_owner(message.from_user.id):
        return

    target = message.reply_to_message.from_user if message.reply_to_message else None
    parts = message.text.split(maxsplit=2)
    reason = ""

    if not target and len(parts) >= 2:
        try:
            tc = await bot.get_chat(parts[1].lstrip("@"))
            target = tc
            reason = parts[2] if len(parts) >= 3 else ""
        except Exception:
            await message.reply("❌ यूज़र नहीं मिला।")
            return

    if not target:
        await message.reply("📝 `/gban @username [कारण]` या रिप्लाई + `/gban`", parse_mode="Markdown")
        return

    await gban_user(target.id, reason)

    # सभी ग्रुप्स से बैन करें (जहाँ-जहाँ बॉट है)
    # यह functionality bot_data में save ग्रुप लिस्ट से करेंगे
    await message.reply(
        f"⛔ **Global Ban लागू!**\n\n"
        f"👤 यूज़र: `{target.id}`\n"
        f"📝 कारण: {reason or 'कोई कारण नहीं दिया'}",
        parse_mode="Markdown"
    )


@router.message(F.text.startswith("/ungban"))
async def ungban_command(message: Message, bot: Bot):
    if not is_bot_owner(message.from_user.id):
        return

    parts = message.text.split()
    if len(parts) < 2:
        await message.reply("📝 `/ungban @username`", parse_mode="Markdown")
        return

    try:
        tc = await bot.get_chat(parts[1].lstrip("@"))
        await ungban_user(tc.id)
        await message.reply(f"✅ `{parts[1]}` का Global Ban हटा दिया गया!", parse_mode="Markdown")
    except Exception as e:
        await message.reply(f"❌ Error: `{e}`", parse_mode="Markdown")


# ─── BROADCAST ────────────────────────────────────────────────────────────────

@router.message(F.text.startswith("/broadcast"))
async def broadcast_command(message: Message, bot: Bot):
    """
    /broadcast <मैसेज> → सभी ग्रुप्स में मैसेज भेजें।
    """
    if not is_bot_owner(message.from_user.id):
        return

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 `/broadcast <मैसेज>`", parse_mode="Markdown")
        return

    broadcast_text = parts[1].strip()

    # सभी ग्रुप्स की लिस्ट data/chats/ folder से
    import os
    from config.settings import CHAT_DATA_DIR
    import json

    chat_files = [f for f in os.listdir(CHAT_DATA_DIR) if f.endswith(".json")]
    total = len(chat_files)
    success = 0

    status_msg = await message.reply(f"📢 **Broadcast शुरू हो रहा है...**\nकुल ग्रुप्स: {total}",
                                      parse_mode="Markdown")

    for cf in chat_files:
        try:
            with open(os.path.join(CHAT_DATA_DIR, cf), "r", encoding="utf-8") as f:
                data = json.load(f)
            chat_id = data.get("chat_id")
            if chat_id:
                await bot.send_message(chat_id, broadcast_text, parse_mode="Markdown")
                success += 1
        except Exception:
            pass
        await asyncio.sleep(0.1)

    await bot.edit_message_text(
        f"✅ **Broadcast पूरा!**\n"
        f"भेजा गया: {success}/{total} ग्रुप्स में",
        chat_id=message.chat.id,
        message_id=status_msg.message_id,
        parse_mode="Markdown"
    )


# ─── SUDO MANAGEMENT ──────────────────────────────────────────────────────────

@router.message(F.text.startswith("/addsudo"))
async def add_sudo_command(message: Message, bot: Bot):
    if not is_bot_owner(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) < 2:
        await message.reply("📝 `/addsudo @username`", parse_mode="Markdown")
        return
    try:
        tc = await bot.get_chat(parts[1].lstrip("@"))
        await add_sudo(tc.id, message.from_user.id)
        await message.reply(f"✅ `{parts[1]}` को Sudo एडमिन बना दिया गया!", parse_mode="Markdown")
    except Exception as e:
        await message.reply(f"❌ Error: `{e}`", parse_mode="Markdown")


@router.message(F.text.startswith("/removesudo"))
async def remove_sudo_command(message: Message, bot: Bot):
    if not is_bot_owner(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) < 2:
        await message.reply("📝 `/removesudo @username`", parse_mode="Markdown")
        return
    try:
        tc = await bot.get_chat(parts[1].lstrip("@"))
        await remove_sudo(tc.id)
        await message.reply(f"✅ `{parts[1]}` का Sudo एक्सेस हटा दिया गया!", parse_mode="Markdown")
    except Exception as e:
        await message.reply(f"❌ Error: `{e}`", parse_mode="Markdown")


# ─── LIVE STATS ───────────────────────────────────────────────────────────────

@router.message(F.text == "/stats")
async def stats_command(message: Message, bot: Bot):
    if not is_bot_owner(message.from_user.id):
        return

    import os
    from config.settings import CHAT_DATA_DIR

    total_groups = len([f for f in os.listdir(CHAT_DATA_DIR) if f.endswith(".json")])
    sudo_list = await get_all_sudo()

    deleted_msgs  = await get_stat("deleted_messages")
    blocked_links = await get_stat("blocked_links")
    blocked_abuse = await get_stat("blocked_abuse")

    bot_me = await bot.get_me()

    stats_text = (
        f"📊 **D Protection Bot — Live Stats**\n\n"
        f"🤖 Bot: `@{bot_me.username}`\n"
        f"📦 कुल ग्रुप्स/चैनल्स: **{total_groups}**\n"
        f"👑 Sudo एडमिन्स: **{len(sudo_list)}**\n\n"
        f"🛡️ **आज की सुरक्षा गतिविधि:**\n"
        f"🗑️ डिलीट किए मैसेज: **{deleted_msgs}**\n"
        f"🔗 रोके गए लिंक्स: **{blocked_links}**\n"
        f"🚫 रोकी गई गालियाँ: **{blocked_abuse}**"
    )
    await message.reply(stats_text, parse_mode="Markdown")


# ─── OWNER PANEL ─────────────────────────────────────────────────────────────

@router.message(F.text == "/owner")
async def owner_panel(message: Message, bot: Bot):
    if not is_bot_owner(message.from_user.id):
        return
    await message.reply(
        "👑 **BOT OWNER GOD PANEL**\n\n"
        "📊 `/stats` — Live Bot Stats\n"
        "📢 `/broadcast <msg>` — सभी ग्रुप्स में मैसेज\n"
        "⛔ `/gban @user [कारण]` — Global Ban\n"
        "✅ `/ungban @user` — Global Unban\n"
        "👥 `/addsudo @user` — Sudo एडमिन बनाएं\n"
        "❌ `/removesudo @user` — Sudo हटाएं\n",
        parse_mode="Markdown"
    )
