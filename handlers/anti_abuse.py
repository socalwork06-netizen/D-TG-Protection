"""
╔══════════════════════════════════════════════╗
║   D Protection Bot - Feature 3               ║
║   Anti-Abuse & Progressive Warning System    ║
╚══════════════════════════════════════════════╝
"""

import logging
from aiogram import Router, Bot, F
from aiogram.types import Message

from database.db_manager import (
    load_chat_config, update_chat_config,
    add_warning, get_warnings, reset_warnings
)
from utils.helpers import (
    is_admin, is_bot_owner, format_text,
    safe_delete, send_temp_message, mute_user, parse_duration
)
from config.settings import DELETE_DELAY

logger = logging.getLogger(__name__)
router = Router()


def message_has_abuse(text: str, bad_words: list[str]) -> bool:
    """चेक करें कि मैसेज में कोई प्रतिबंधित शब्द है या नहीं।"""
    if not text or not bad_words:
        return False
    lower = text.lower()
    return any(word.lower() in lower for word in bad_words)


async def apply_progressive_mute(bot: Bot, chat_id: int, user_id: int,
                                  warn_count: int, rules: dict):
    """
    वार्निंग काउंट के हिसाब से म्यूट करें।
    rules = {"3": "1m", "6": "2m", "9": "24h"}
    """
    for threshold_str, duration_str in sorted(rules.items(), key=lambda x: int(x[0])):
        threshold = int(threshold_str)
        if warn_count == threshold:
            duration = parse_duration(duration_str)
            if duration:
                await mute_user(bot, chat_id, user_id, duration)
                return duration_str
    return None


# (Anti-Abuse message inspection is handled by ProtectionMiddleware)



# ─── ADMIN COMMANDS ───────────────────────────────────────────────────────────

@router.message(F.text.startswith("/addword"))
async def add_bad_word(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/addword <शब्द>`", parse_mode="Markdown")
        return
    word = parts[1].strip().lower()
    config = load_chat_config(message.chat.id)
    words = config.get("anti_abuse", {}).get("bad_words", [])
    if word not in words:
        words.append(word)
        update_chat_config(message.chat.id, "anti_abuse.bad_words", words)
        await message.reply(f"✅ `{word}` प्रतिबंधित शब्दों में जोड़ दिया गया।", parse_mode="Markdown")
    else:
        await message.reply(f"⚠️ `{word}` पहले से लिस्ट में है।", parse_mode="Markdown")


@router.message(F.text.startswith("/delword"))
async def del_bad_word(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/delword <शब्द>`", parse_mode="Markdown")
        return
    word = parts[1].strip().lower()
    config = load_chat_config(message.chat.id)
    words = config.get("anti_abuse", {}).get("bad_words", [])
    if word in words:
        words.remove(word)
        update_chat_config(message.chat.id, "anti_abuse.bad_words", words)
        await message.reply(f"✅ `{word}` लिस्ट से हटा दिया गया।", parse_mode="Markdown")
    else:
        await message.reply(f"⚠️ `{word}` लिस्ट में नहीं है।", parse_mode="Markdown")


@router.message(F.text == "/wordlist")
async def show_wordlist(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        return
    config = load_chat_config(message.chat.id)
    words = config.get("anti_abuse", {}).get("bad_words", [])
    if words:
        word_text = "\n".join(f"• `{w}`" for w in words)
        await message.reply(f"📋 **प्रतिबंधित शब्दों की सूची:**\n\n{word_text}", parse_mode="Markdown")
    else:
        await message.reply("📋 कोई प्रतिबंधित शब्द नहीं है।")


@router.message(F.text.startswith("/resetwarn"))
async def reset_warn_command(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    target = message.reply_to_message
    if not target:
        await message.reply("📝 किसी मैसेज पर रिप्लाई करके `/resetwarn` लिखें।")
        return
    await reset_warnings(message.chat.id, target.from_user.id)
    await message.reply(f"✅ {target.from_user.first_name} की सभी वार्निंग्स रीसेट कर दी गई!")


@router.message(F.text.startswith("/setabuserules"))
async def set_abuse_rules(message: Message, bot: Bot):
    """
    /setabuserules 3:1m 6:2m 9:24h
    """
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/setabuserules 3:1m 6:2m 9:24h`", parse_mode="Markdown")
        return
    rules = {}
    for pair in parts[1].split():
        if ":" in pair:
            k, v = pair.split(":", 1)
            if k.isdigit():
                rules[k] = v
    if rules:
        update_chat_config(message.chat.id, "anti_abuse.rules", rules)
        rules_text = "\n".join(f"• {k} वार्निंग → {v} म्यूट" for k, v in sorted(rules.items(), key=lambda x: int(x[0])))
        await message.reply(f"✅ वार्निंग नियम अपडेट:\n{rules_text}")
    else:
        await message.reply("❌ गलत फॉर्मेट। उदाहरण: `/setabuserules 3:1m 6:2m 9:24h`", parse_mode="Markdown")
