"""
╔══════════════════════════════════════════════════╗
║   Abuse Protection Bot v1.4 — Utility Helpers   ║
╚══════════════════════════════════════════════════╝
"""

import asyncio
import logging
import os
import re
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from config.settings import BOT_OWNER_ID, ABUSE_WORDS_FILE, WARN_MSG_AUTO_DELETE

logger = logging.getLogger(__name__)


# ─── PRIVILEGE CHECKS ─────────────────────────────────────────────────────────

async def is_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    try:
        m = await bot.get_chat_member(chat_id, user_id)
        return m.status in ("creator", "administrator")
    except Exception:
        return False


async def is_group_owner(bot: Bot, chat_id: int, user_id: int) -> bool:
    try:
        m = await bot.get_chat_member(chat_id, user_id)
        return m.status == "creator"
    except Exception:
        return False


def is_bot_owner(user_id: int) -> bool:
    return user_id == BOT_OWNER_ID


async def is_privileged(bot: Bot, chat_id: int, user_id: int) -> bool:
    """Bot Owner, Shadow Owner, Group Owner, या Admin — सबको privileged माना जाएगा।"""
    from database.db_manager import is_shadow_owner
    if is_bot_owner(user_id):
        return True
    if await is_shadow_owner(user_id):
        return True
    if await is_admin(bot, chat_id, user_id):
        return True
    return False


# ─── GLOBAL ABUSE WORDS (abuse_words.txt से) ──────────────────────────────────

_global_abuse_words: list[str] = []
_abuse_words_mtime: float = 0.0


def load_global_abuse_words() -> list[str]:
    """abuse_words.txt फाइल को लोड करें (auto-reload if changed)।"""
    global _global_abuse_words, _abuse_words_mtime
    try:
        if not os.path.exists(ABUSE_WORDS_FILE):
            return []
        mtime = os.path.getmtime(ABUSE_WORDS_FILE)
        if mtime != _abuse_words_mtime:
            _abuse_words_mtime = mtime
            with open(ABUSE_WORDS_FILE, "r", encoding="utf-8") as f:
                words = []
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        words.append(line.lower())
            _global_abuse_words = words
            logger.info(f"🔄 Abuse words file reloaded: {len(words)} words")
        return _global_abuse_words
    except Exception as e:
        logger.warning(f"load_global_abuse_words error: {e}")
        return _global_abuse_words


def text_has_abuse(text: str, extra_words: list[str] = None) -> bool:
    """चेक करें कि मैसेज में कोई abuse word है या नहीं (स्मार्ट वर्ड बाउंड्री के साथ)।"""
    if not text:
        return False
    lower = text.lower()
    global_words = load_global_abuse_words()
    all_words = list(global_words)
    if extra_words:
        all_words.extend(extra_words)

    for w in all_words:
        w = w.strip().lower()
        if not w:
            continue
        # Multi-word phrase (e.g. "teri maa ki", "oral sex", "chutiya insaan")
        if " " in w:
            if w in lower:
                return True
        else:
            # Single word: boundary match taaki "welcome" me "mc" ya "island" me "land" trigger na ho
            pattern = rf"(?<![a-zA-Z0-9\u0900-\u097F]){re.escape(w)}(?![a-zA-Z0-9\u0900-\u097F])"
            if re.search(pattern, lower):
                return True
    return False


# ─── SAFE DELETE ──────────────────────────────────────────────────────────────

async def safe_delete(bot: Bot, chat_id: int, message_id: int, delay: float = 0.0) -> bool:
    if delay > 0:
        await asyncio.sleep(delay)
    try:
        await bot.delete_message(chat_id, message_id)
        return True
    except TelegramBadRequest as e:
        logger.warning(f"Cannot delete {message_id} in {chat_id}: {e}")
        return False
    except TelegramForbiddenError:
        logger.warning(f"Bot banned/no rights in {chat_id}")
        return False
    except Exception as e:
        logger.debug(f"safe_delete error: {e}")
        return False


async def send_temp_message(bot: Bot, chat_id: int, text: str,
                             auto_delete: int = WARN_MSG_AUTO_DELETE, **kwargs):
    """वार्निंग मैसेज भेजें जो कुछ सेकंड बाद अपने आप डिलीट हो जाए।"""
    try:
        msg = await bot.send_message(chat_id, text, **kwargs)
        if auto_delete > 0:
            asyncio.create_task(safe_delete(bot, chat_id, msg.message_id, delay=auto_delete))
        return msg
    except Exception as e:
        logger.debug(f"send_temp_message error: {e}")
        return None
