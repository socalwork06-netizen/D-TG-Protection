"""
╔══════════════════════════════════════════════════════════════╗
║   Abuse Protection Bot v1.4 — Welcome & Join Request        ║
║                                                              ║
║   Features:                                                  ║
║   • जब बॉट खुद ग्रुप में ऐड हो → group में intro message    ║
║   • जब नया मेंबर ग्रुप में आए  → group में Welcome @mention  ║
║   • Join Request भेजने पर      → user के DM में message+3btn ║
║   • Direct join (request नहीं) → user के DM में भी message   ║
╚══════════════════════════════════════════════════════════════╝
"""

import time
import html
import logging
from aiogram import Router, Bot, F
from aiogram.types import (
    Message, ChatMemberUpdated, ChatJoinRequest,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.filters import ChatMemberUpdatedFilter, JOIN_TRANSITION

from database.db_manager import load_chat_config, create_default_config, update_chat_config
from config.settings import BOT_ADD_LINK, UPDATES_CHANNEL, SUPPORT_GROUP

logger = logging.getLogger(__name__)
router = Router()

# Deduplication cache: (chat_id, user_id) -> timestamp
_recent_welcomes: dict[tuple[int, int], float] = {}


def _is_recently_welcomed(chat_id: int, user_id: int) -> bool:
    now = time.time()
    # Clean up old entries
    to_delete = [k for k, t in _recent_welcomes.items() if now - t > 30]
    for k in to_delete:
        _recent_welcomes.pop(k, None)

    key = (chat_id, user_id)
    if key in _recent_welcomes and (now - _recent_welcomes[key]) < 10:
        return True
    _recent_welcomes[key] = now
    return False


# ─── DM Welcome Buttons ───────────────────────────────────────────────────────

def dm_welcome_keyboard() -> InlineKeyboardMarkup:
    """3 बटन्स: Add me to Group | Updates | Group"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="➕  Aᴅᴅ ᴍᴇ ᴛᴏ ʏᴏᴜʀ ɢʀᴏᴜᴘ  ↗️",
                url=BOT_ADD_LINK
            )
        ],
        [
            InlineKeyboardButton(text="📢  Updates  ↗️", url=UPDATES_CHANNEL),
            InlineKeyboardButton(text="👥  Group  ↗️",   url=SUPPORT_GROUP),
        ]
    ])


def build_dm_message(user_first_name: str, chat_title: str) -> str:
    """User के DM में जाने वाला Welcome Message।"""
    safe_name = html.escape(user_first_name or "Friend")
    safe_title = html.escape(chat_title or "our group")
    return (
        f"Welcome, <b>{safe_name}</b>.\n\n"
        f"Your request to join ➥ ♡ <b>{safe_title}</b> ♡◕‿◕ has been received.\n\n"
        f"While you wait, explore 🛡 <b>𝑫 𝑷𝒓𝒐𝒕𝒆𝒄𝒕𝒊𝒐𝒏</b>.\n\n"
        f"• 24/7 AI 18+ Adult Media Filter\n"
        f"• Zero Spam &amp; Fast Moderation\n"
        f"• Safe, Clean &amp; Stable Experience\n\n"
        f"Use /start to begin."
    )


# ─── GROUP INTRO MESSAGE (जब बॉट खुद ग्रुप में ऐड हो) ─────────────────────────

BOT_INTRO_TEXT = (
    "╭━━━━〔 🛡 <b>𝐀𝐁𝐔𝐒𝐄 𝐏𝐑𝐎𝐓𝐄𝐂𝐓𝐈𝐎𝐍</b> 〕━━━━╮\n"
    "  🏰 <b>𝑷𝒓𝒐𝒖𝒅𝒍𝒚 𝑱𝒐𝒊𝒏𝒆𝒅</b> ➥ {chat_title}\n"
    "╰━━━━━━━━━━━━━━━━━━━━━━━╯\n\n"
    "Hello Everyone! I am here to keep your chat safe, clean &amp; 100% secure.\n\n"
    "✨ <b>𝑲𝒆𝒚 𝑭𝒆𝒂𝒕𝒖𝒓𝒆𝒔 :</b>\n"
    "• 24/7 AI 18+ Adult Media Filter\n"
    "• Zero Spam &amp; Fast Moderation\n"
    "• Safe, Clean &amp; Stable Experience\n\n"
    "📌 Admins: Promote me with <b>\"Delete Messages\"</b> rights to start protection!\n"
    "💬 Tap /settings to customize the bot."
)


# ─── 1. BOT ADDED TO GROUP → INTRO MESSAGE ───────────────────────────────────

@router.my_chat_member(ChatMemberUpdatedFilter(member_status_changed=JOIN_TRANSITION))
async def bot_added_to_group(event: ChatMemberUpdated, bot: Bot):
    chat = event.chat
    if chat.type not in ("group", "supergroup"):
        return

    create_default_config(chat.id)
    update_chat_config(chat.id, "chat_title", chat.title or "")
    logger.info(f"✅ Bot added to: {chat.title} ({chat.id})")

    safe_title = html.escape(chat.title or "this group")
    text = BOT_INTRO_TEXT.replace("{chat_title}", safe_title)
    try:
        await bot.send_message(chat.id, text, parse_mode="HTML")
    except Exception as e:
        logger.warning(f"Bot intro message error in {chat.id}: {e}")


# ─── 2. HELPER: WELCOME USER IN GROUP & SEND DM ─────────────────────────────

async def _handle_new_member(bot: Bot, chat_id: int, chat_title: str, user):
    """ग्रुप में mention + user के DM में 5th welcome message + buttons"""
    if user.is_bot:
        return

    if _is_recently_welcomed(chat_id, user.id):
        return

    # 1. ग्रुप में Welcome mention: Welcome "Name/@username"
    name = user.first_name or "Friend"
    safe_name = html.escape(name)
    username_str = f"@{user.username}" if user.username else safe_name
    mention = f'<a href="tg://user?id={user.id}">{safe_name}</a>'
    group_text = f'Welcome {mention} ({username_str})'

    try:
        await bot.send_message(chat_id, group_text, parse_mode="HTML")
        logger.info(f"👋 Welcomed {user.id} ({user.first_name}) in group {chat_id}")
    except Exception as e:
        logger.warning(f"Group welcome failed in {chat_id}: {e}")

    # 2. User के DM में 5th Welcome message + 3 Buttons
    dm_text = build_dm_message(name, chat_title)
    try:
        await bot.send_message(
            user.id,
            dm_text,
            parse_mode="HTML",
            reply_markup=dm_welcome_keyboard()
        )
        logger.info(f"📩 Sent DM welcome to {user.id} ({user.first_name}) for {chat_title}")
    except Exception as e:
        # Note: If user never started bot or privacy restrictions, Telegram blocks DM
        logger.warning(f"⚠️ Could not send DM to {user.id} ({user.first_name}): {e}")


# ─── 3. NEW MEMBER VIA MESSAGE (F.new_chat_members) ─────────────────────────

@router.message(F.new_chat_members)
async def on_new_chat_members_message(message: Message, bot: Bot):
    chat = message.chat
    for user in message.new_chat_members:
        await _handle_new_member(bot, chat.id, chat.title or "our group", user)


# ─── 4. NEW MEMBER VIA CHAT MEMBER UPDATE ────────────────────────────────────

@router.chat_member(ChatMemberUpdatedFilter(member_status_changed=JOIN_TRANSITION))
async def member_joined_update(event: ChatMemberUpdated, bot: Bot):
    chat = event.chat
    new_user = event.new_chat_member.user
    await _handle_new_member(bot, chat.id, chat.title or "our group", new_user)


# ─── 5. JOIN REQUEST → DM MESSAGE ────────────────────────────────────────────

@router.chat_join_request()
async def join_request_handler(request: ChatJoinRequest, bot: Bot):
    """जब कोई Join Request भेजे (GC या Channel) — DM में Welcome + 3 Buttons"""
    chat = request.chat
    user = request.from_user

    if user.is_bot:
        return

    chat_title = chat.title or "our group"
    name = user.first_name or "Friend"
    dm_text = build_dm_message(name, chat_title)

    try:
        await bot.send_message(
            user.id,
            dm_text,
            parse_mode="HTML",
            reply_markup=dm_welcome_keyboard()
        )
        logger.info(f"📩 Join-request DM successfully sent to {user.id} ({user.first_name}) for {chat_title}")
    except Exception as e:
        logger.error(f"❌ Join request DM failed for {user.id} ({user.first_name}): {e}")


# ─── 6. /start in DM ─────────────────────────────────────────────────────────

@router.message(F.text == "/start", F.chat.type == "private")
async def start_command(message: Message, bot: Bot):
    text = (
        f"👋 Hello <b>{html.escape(message.from_user.first_name or 'Friend')}</b>!\n\n"
        f"I am <b>Abuse Protection Bot</b> v1.4 🛡\n\n"
        f"I protect Telegram groups from:\n"
        f"• 🔞 18+ Adult Stickers &amp; Media\n"
        f"• 🚫 Abuse Words &amp; Bad Language\n"
        f"• ⚡ Spam &amp; Fast Moderation\n\n"
        f"Type /help to see all available commands!\n\n"
        f"Add me to your group and promote me as Admin to get started!"
    )
    await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=dm_welcome_keyboard()
    )


# ─── 7. /help Command ────────────────────────────────────────────────────────

@router.message(F.text.startswith("/help"))
async def help_command(message: Message, bot: Bot):
    text = (
        "╭━━━━〔 🛡 <b>𝐀𝐁𝐔𝐒𝐄 𝐏𝐑𝐎𝐓𝐄𝐂𝐓𝐈𝐎𝐍 𝐯𝟏.𝟒</b> 〕━━━━╮\n"
        "           📜 <b>Bot Commands List</b>\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━━╯\n\n"
        "👑 <b>Admin &amp; Shadow Commands:</b>\n"
        "• <code>/abuse</code> — Reply to any bad message to delete it, save to backend and warn the user.\n"
        "• <code>/blockset</code> — Reply to an 18+ sticker to permanently block that sticker pack.\n"
        "• <code>/unblockset &lt;name&gt;</code> — Unblock a sticker pack.\n\n"
        "⚡ <b>Bot Owner Only:</b>\n"
        "• <code>/addshadow &lt;user_id&gt;</code> — Add Shadow Owner (or reply).\n"
        "• <code>/removeshadow &lt;user_id&gt;</code> — Remove Shadow Owner.\n"
        "• <code>/shadows</code> — List all active Shadow Owners.\n\n"
        "🛡 <b>Automatic 24/7 Protections:</b>\n"
        "• 🔞 <b>AI 18+ Media &amp; Sticker Filter</b>\n"
        "• 🚫 <b>Abuse Words Auto-Delete</b>\n"
        "• 👋 <b>New Member Group Welcome</b>\n"
        "• 📩 <b>Join Request DM Welcome</b>"
    )
    await message.reply(text, parse_mode="HTML")
