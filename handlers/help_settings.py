"""
╔══════════════════════════════════════════════╗
║   D Protection Bot - Help & Settings Panel   ║
║   /help and /settings with Inline Buttons    ║
╚══════════════════════════════════════════════╝
"""

import logging
from aiogram import Router, Bot, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

from database.db_manager import load_chat_config, update_chat_config
from utils.helpers import is_admin, is_bot_owner

logger = logging.getLogger(__name__)
router = Router()

HELP_TEXT = """
🛡️ **D Protection Bot — सभी कमांड्स**

━━━━━━━━━━━━━━━━━━━━
👋 **वेलकम & सर्विस**
━━━━━━━━━━━━━━━━━━━━
`/setwelcome <msg>` — वेलकम मैसेज सेट करें
`/welcome on|off` — वेलकम ऑन/ऑफ
`/setgoodbye <msg>` — गुडबाय मैसेज
`/setvcstart <msg>` — VC स्टार्ट मैसेज
`/setvcend <msg>` — VC एंड मैसेज
`/cleanservice on|off` — TG सर्विस मैसेज क्लीन

━━━━━━━━━━━━━━━━━━━━
✏️ **Anti-Edit**
━━━━━━━━━━━━━━━━━━━━
`/antiedit on|off` — Anti-Edit ऑन/ऑफ
`/seteditwarn <msg>` — Edit वार्निंग मैसेज

━━━━━━━━━━━━━━━━━━━━
🚫 **Anti-Abuse (गाली फिल्टर)**
━━━━━━━━━━━━━━━━━━━━
`/addword <शब्द>` — प्रतिबंधित शब्द जोड़ें
`/delword <शब्द>` — शब्द हटाएं
`/wordlist` — सभी प्रतिबंधित शब्द देखें
`/resetwarn @user` — वार्निंग रीसेट करें
`/setabuserules 3:1m 6:2m 9:24h` — नियम बदलें

━━━━━━━━━━━━━━━━━━━━
🔗 **Anti-Link**
━━━━━━━━━━━━━━━━━━━━
`/linkmode 1` — Standard (सदस्य)
`/linkmode 2` — Strict (एडमिन सहित)
`/allowlink @user` — Whitelist में जोड़ें
`/disallowlink @user` — Whitelist से हटाएं
`/allowedlinks` — Whitelist देखें

━━━━━━━━━━━━━━━━━━━━
📢 **Tagging**
━━━━━━━━━━━━━━━━━━━━
`@all <msg>` — सभी सदस्यों को टैग
`@alladmin <msg>` — सभी एडमिन्स को टैग
`/canceltag` — टैगिंग रोकें

━━━━━━━━━━━━━━━━━━━━
📩 **Anti-DM & Bio Link**
━━━━━━━━━━━━━━━━━━━━
`/dmmode 1|2|3` — DM मोड चुनें
`/setdmreply <msg>` — DM वार्निंग मैसेज
`/biomode mute|warn` — Bio Link एक्शन
`/setbiowarn <msg>` — Bio वार्निंग मैसेज

━━━━━━━━━━━━━━━━━━━━
⚡ **Anti-Flood**
━━━━━━━━━━━━━━━━━━━━
`/setflood 20 60s` — Flood लिमिट सेट
`/antiflood on|off` — Anti-Flood ऑन/ऑफ

━━━━━━━━━━━━━━━━━━━━
👤 **User Tracker**
━━━━━━━━━━━━━━━━━━━━
`/trackmode all|name|username|dp` — ट्रैकिंग मोड
`/usertrack on|off` — Tracker ऑन/ऑफ

━━━━━━━━━━━━━━━━━━━━
🌙 **Night / Day Mode**
━━━━━━━━━━━━━━━━━━━━
`/nightmode` या `/night on` — नाइट मोड चालू
`/daymode` या `/night off` — डे मोड चालू
`/autonight 23:00 07:00 IST` — ऑटो शेड्यूल
`/setnightmsg <msg>` — नाइट अलर्ट मैसेज

━━━━━━━━━━━━━━━━━━━━
⚙️ **Admin Management**
━━━━━━━━━━━━━━━━━━━━
`/promote @user [title]` — एडमिन बनाएं
`/demote @user` — एडमिन हटाएं
`/mute @user [समय]` — म्यूट करें
`/unmute @user` — अनम्यूट करें
`/ban @user` — बैन करें
`/unban @user` — अनबैन करें

━━━━━━━━━━━━━━━━━━━━
👑 **Owner Commands** _(Private DM में)_
━━━━━━━━━━━━━━━━━━━━
`/gban @user` — Global Ban
`/ungban @user` — Global Unban
`/broadcast <msg>` — सभी ग्रुप्स में मैसेज
`/addsudo @user` — Sudo एडमिन
`/removesudo @user` — Sudo हटाएं
`/stats` — Live Bot Stats
`/owner` — Owner Panel

💡 **Tip:** सेटिंग्स के लिए `/settings` कमांड भी इस्तेमाल करें।
"""


def build_settings_keyboard(config: dict) -> InlineKeyboardMarkup:
    """Settings का इनलाइन बटन कीबोर्ड बनाएं।"""
    def status(key, sub=None):
        """ON/OFF इमोजी।"""
        d = config.get(key, {})
        if sub:
            d = d.get(sub, {})
        val = d.get("enabled", d.get("active", False)) if isinstance(d, dict) else False
        return "✅" if val else "❌"

    buttons = [
        [
            InlineKeyboardButton(text=f"👋 Welcome {status('welcome')}",
                                 callback_data="toggle_welcome"),
            InlineKeyboardButton(text=f"✏️ Anti-Edit {status('anti_edit')}",
                                 callback_data="toggle_anti_edit"),
        ],
        [
            InlineKeyboardButton(text=f"🚫 Anti-Abuse {status('anti_abuse')}",
                                 callback_data="toggle_anti_abuse"),
            InlineKeyboardButton(text=f"🧹 Svc Clean {'✅' if config.get('service_cleaner',{}).get('clean_join_leave', True) else '❌'}",
                                 callback_data="toggle_svc_clean"),
        ],
        [
            InlineKeyboardButton(text=f"🔗 Anti-Link {status('anti_link')}",
                                 callback_data="toggle_anti_link"),
            InlineKeyboardButton(text=f"📢 Tagging {'✅' if config.get('tagging',{}).get('enabled', True) else '❌'}",
                                 callback_data="toggle_tagging"),
        ],
        [
            InlineKeyboardButton(text=f"📩 Anti-DM {'✅' if config.get('anti_dm_bio',{}).get('dm_enabled', True) else '❌'}",
                                 callback_data="toggle_dm"),
            InlineKeyboardButton(text=f"⚡ Anti-Flood {status('anti_flood')}",
                                 callback_data="toggle_anti_flood"),
        ],
        [
            InlineKeyboardButton(text=f"👤 User Tracker {'✅' if config.get('user_tracker',{}).get('enabled', True) else '❌'}",
                                 callback_data="toggle_tracker"),
            InlineKeyboardButton(text=f"🌙 Night Mode {'✅' if config.get('night_mode',{}).get('active', False) else '❌'}",
                                 callback_data="toggle_night"),
        ],
        [
            InlineKeyboardButton(text=f"🔞 Anti-Sticker {status('anti_sticker')}",
                                 callback_data="toggle_anti_sticker"),
            InlineKeyboardButton(text="❌ Close", callback_data="close_settings"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_start_keyboard(bot_username: str, is_owner: bool = False) -> InlineKeyboardMarkup:
    """स्टार्ट मेनू के बटन्स।"""
    buttons = [
        [
            InlineKeyboardButton(
                text="➕ Add Me to Your Group",
                url=f"https://t.me/{bot_username}?startgroup=true"
            )
        ],
        [
            InlineKeyboardButton(text="📖 All Commands & Help", callback_data="show_help"),
            InlineKeyboardButton(text="🛡️ Protection Features", callback_data="show_features"),
        ]
    ]
    if is_owner:
        buttons.append([
            InlineKeyboardButton(text="👑 Bot Owner God Panel", callback_data="show_owner_help")
        ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.message(CommandStart())
async def start_command(message: Message, bot: Bot):
    """
    /start कमांड (DM और ग्रुप दोनों में काम करेगा)
    """
    user = message.from_user
    bot_info = await bot.get_me()
    owner = is_bot_owner(user.id)

    # अगर ग्रुप में भेजा गया हो
    if message.chat.type in ("group", "supergroup"):
        await message.reply(
            f"👋 नमस्ते! मैं **{bot_info.first_name}** हूँ।\n"
            f"इस ग्रुप की सुरक्षा चालू है। सेटिंग्स के लिए `/settings` लिखें!",
            parse_mode="Markdown"
        )
        return

    # प्राइवेट चैट (DM) में स्वागत
    welcome_text = (
        f"👋 <b>नमस्ते {user.first_name}!</b>\n\n"
        f"मैं <b>{bot_info.first_name}</b> (@{bot_info.username}) हूँ — आपके टेलीग्राम ग्रुप्स और चैनल्स के लिए एक शक्तिशाली <b>11-in-1 सुरक्षा बॉट</b>!\n\n"
        f"🛡️ <b>मुख्य सुरक्षा फीचर्स:</b>\n"
        f"• ✏️ <b>Anti-Edit:</b> मैसेज एडिट होते ही 0.25s में डिलीट\n"
        f"• 🚫 <b>Anti-Abuse:</b> गाली-गलौज पर ऑटो-म्यूट सिस्टम\n"
        f"• 🔗 <b>Anti-Link:</b> स्पैम और प्रमोशन लिंक्स ब्लॉक\n"
        f"• 🧹 <b>Service Cleaner:</b> Join/Leave/VC मैसेज सफाई\n"
        f"• ⚡ <b>Anti-Flood:</b> 1 मिनट में 20+ स्पैम मैसेजेस पर एक्शन\n"
        f"• 👤 <b>User Tracker:</b> नाम/Username/DP बदलाव ट्रैकर\n"
        f"• 🌙 <b>Night Mode:</b> रात में ग्रुप का ऑटो-लॉकडाउन\n"
        f"• 📢 <b>Smart Tag:</b> @all और @alladmin टैगिंग\n"
        f"• ⚙️ <b>Admin Control:</b> Promote/Demote/Mute/Ban\n\n"
        f"💡 <i>मुझे अपने ग्रुप में जोड़ें और फुल एडमिन बनाएं। उसके बाद ग्रुप में <code>/settings</code> लिखें!</i>"
    )
    keyboard = get_start_keyboard(bot_info.username, is_owner=owner)
    await message.reply(welcome_text, reply_markup=keyboard, parse_mode="HTML")


@router.message(Command("settings"))
@router.message(F.text == "/settings")
async def settings_command(message: Message, bot: Bot):
    if message.chat.type == "private":
        await message.reply("ℹ️ `/settings` कमांड ग्रुप में इस्तेमाल करें जहाँ बॉट एडमिन हो।")
        return

    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह देख सकते हैं!")
        return

    config = load_chat_config(message.chat.id)
    await message.reply(
        "⚙️ **D Protection Settings Panel**\n\nकिसी भी फीचर को टॉगल करने के लिए बटन दबाएं:",
        reply_markup=build_settings_keyboard(config),
        parse_mode="Markdown"
    )


@router.message(Command("help"))
@router.message(F.text == "/help")
async def help_command(message: Message, bot: Bot):
    await message.reply(HELP_TEXT, parse_mode="Markdown")


# ─── INLINE BUTTON CALLBACKS ─────────────────────────────────────────────────

@router.callback_query(F.data == "show_help")
async def callback_show_help(callback: CallbackQuery, bot: Bot):
    bot_info = await bot.get_me()
    back_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Back to Main Menu", callback_data="back_to_start")]
    ])
    await callback.message.edit_text(HELP_TEXT, reply_markup=back_kb, parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data == "show_features")
async def callback_show_features(callback: CallbackQuery, bot: Bot):
    features_text = (
        "🛡️ **D Protection — 11 शक्तिशाली फीचर्स:**\n\n"
        "1️⃣ **Custom Welcome:** हर ग्रुप का अपना अलग वेलकम मैसेज\n"
        "2️⃣ **Anti-Edit:** एडिट किया हुआ मैसेज तुरंत डिलीट + चेतावनी\n"
        "3️⃣ **Anti-Abuse:** गाली पर 3=1m, 6=2m, 9=24h म्यूट\n"
        "4️⃣ **Service Cleaner:** Join, Leave, VC मैसेज सफाई + कस्टम VC अलर्ट\n"
        "5️⃣ **Anti-Link (2 Modes):** Standard (सदस्य) और Strict (एडमिन सहित)\n"
        "6️⃣ **Smart Tagging:** `@all` और `@alladmin` सुरक्षित बैच में\n"
        "7️⃣ **Anti-DM & Bio Link:** DM माँगने और बायो में लिंक वालों पर एक्शन\n"
        "8️⃣ **Anti-Flood:** 1 मिनट में 20+ मैसेज भेजने पर बल्क डिलीट + म्यूट\n"
        "9️⃣ **User Tracker:** नाम, यूज़रनेम, या DP बदलने पर तुरंत अलर्ट\n"
        "🔟 **Night Mode:** रात में ग्रुप को चैट के लिए पूरी तरह लॉक करना\n"
        "1️⃣1️⃣ **Admin Power:** `/promote`, `/demote`, `/mute`, `/ban`"
    )
    back_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Back to Main Menu", callback_data="back_to_start")]
    ])
    await callback.message.edit_text(features_text, reply_markup=back_kb, parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data == "show_owner_help")
async def callback_show_owner_help(callback: CallbackQuery, bot: Bot):
    if not is_bot_owner(callback.from_user.id):
        await callback.answer("❌ केवल बॉट ओनर!", show_alert=True)
        return
    owner_text = (
        "👑 **Bot Owner God Panel Commands:**\n\n"
        "• `/stats` — लाइव बॉट स्टैट्स (ग्रुप्स, मैसेजेस, फिल्टर्स)\n"
        "• `/broadcast <msg>` — सभी ग्रुप्स में एक साथ प्रसारण\n"
        "• `/gban @user [कारण]` — सभी ग्रुप्स से एक साथ हमेशा के लिए बैन\n"
        "• `/ungban @user` — ग्लोबल बैन हटाना\n"
        "• `/addsudo @user` — नया Sudo एडमिन जोड़ना\n"
        "• `/removesudo @user` — Sudo एडमिन हटाना"
    )
    back_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Back to Main Menu", callback_data="back_to_start")]
    ])
    await callback.message.edit_text(owner_text, reply_markup=back_kb, parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data == "back_to_start")
async def callback_back_to_start(callback: CallbackQuery, bot: Bot):
    bot_info = await bot.get_me()
    owner = is_bot_owner(callback.from_user.id)
    welcome_text = (
        f"👋 <b>नमस्ते {callback.from_user.first_name}!</b>\n\n"
        f"मैं <b>{bot_info.first_name}</b> (@{bot_info.username}) हूँ — आपके टेलीग्राम ग्रुप्स और चैनल्स के लिए एक शक्तिशाली <b>11-in-1 सुरक्षा बॉट</b>!\n\n"
        f"🛡️ <b>मुख्य सुरक्षा फीचर्स:</b>\n"
        f"• ✏️ <b>Anti-Edit:</b> मैसेज एडिट होते ही 0.25s में डिलीट\n"
        f"• 🚫 <b>Anti-Abuse:</b> गाली-गलौज पर ऑटो-म्यूट सिस्टम\n"
        f"• 🔗 <b>Anti-Link:</b> स्पैम और प्रमोशन लिंक्स ब्लॉक\n"
        f"• 🧹 <b>Service Cleaner:</b> Join/Leave/VC मैसेज सफाई\n"
        f"• ⚡ <b>Anti-Flood:</b> 1 मिनट में 20+ स्पैम मैसेजेस पर एक्शन\n"
        f"• 👤 <b>User Tracker:</b> नाम/Username/DP बदलाव ट्रैकर\n"
        f"• 🌙 <b>Night Mode:</b> रात में ग्रुप का ऑटो-लॉकडाउन\n"
        f"• 📢 <b>Smart Tag:</b> @all और @alladmin टैगिंग\n"
        f"• ⚙️ <b>Admin Control:</b> Promote/Demote/Mute/Ban\n\n"
        f"💡 <i>मुझे अपने ग्रुप में जोड़ें और फुल एडमिन बनाएं। उसके बाद ग्रुप में <code>/settings</code> लिखें!</i>"
    )
    keyboard = get_start_keyboard(bot_info.username, is_owner=owner)
    await callback.message.edit_text(welcome_text, reply_markup=keyboard, parse_mode="HTML")
    await callback.answer()


# ─── INLINE BUTTON CALLBACKS ─────────────────────────────────────────────────

TOGGLE_MAP = {
    "toggle_welcome":    ("welcome.enabled",                "👋 Welcome"),
    "toggle_anti_edit":  ("anti_edit.enabled",              "✏️ Anti-Edit"),
    "toggle_anti_abuse": ("anti_abuse.enabled",             "🚫 Anti-Abuse"),
    "toggle_svc_clean":  ("service_cleaner.clean_join_leave","🧹 Service Cleaner"),
    "toggle_anti_link":  ("anti_link.enabled",              "🔗 Anti-Link"),
    "toggle_tagging":    ("tagging.enabled",                "📢 Tagging"),
    "toggle_dm":         ("anti_dm_bio.dm_enabled",         "📩 Anti-DM"),
    "toggle_anti_flood": ("anti_flood.enabled",             "⚡ Anti-Flood"),
    "toggle_tracker":    ("user_tracker.enabled",           "👤 User Tracker"),
    "toggle_anti_sticker": ("anti_sticker.enabled",         "🔞 Anti-Sticker"),
}


@router.callback_query(F.data.startswith("toggle_"))
async def handle_toggle(callback: CallbackQuery, bot: Bot):
    if not await is_admin(bot, callback.message.chat.id, callback.from_user.id):
        await callback.answer("❌ केवल एडमिन/ओनर टॉगल कर सकते हैं!", show_alert=True)
        return

    action = callback.data
    chat_id = callback.message.chat.id

    if action == "toggle_night":
        config = load_chat_config(chat_id)
        current = config.get("night_mode", {}).get("active", False)
        new_val = not current
        update_chat_config(chat_id, "night_mode.active", new_val)
        from handlers.night_mode import lock_group, unlock_group
        if new_val:
            await lock_group(bot, chat_id)
        else:
            await unlock_group(bot, chat_id)
        status = "चालू" if new_val else "बंद"
        await callback.answer(f"🌙 Night Mode {status}!", show_alert=True)

    elif action in TOGGLE_MAP:
        key, name = TOGGLE_MAP[action]
        config = load_chat_config(chat_id)
        # Nested key support
        keys = key.split(".")
        d = config
        for k in keys[:-1]:
            d = d.setdefault(k, {})
        current = d.get(keys[-1], True)
        new_val = not current
        update_chat_config(chat_id, key, new_val)
        status = "चालू ✅" if new_val else "बंद ❌"
        await callback.answer(f"{name} {status}!", show_alert=True)

    # Settings panel refresh करें
    config = load_chat_config(chat_id)
    try:
        await callback.message.edit_reply_markup(
            reply_markup=build_settings_keyboard(config)
        )
    except Exception:
        pass


@router.callback_query(F.data == "close_settings")
async def close_settings(callback: CallbackQuery):
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.answer("Settings बंद कर दी गई।")


# ─── /remind COMMAND ─────────────────────────────────────────────────────────

@router.message(Command("remind"))
async def send_reminder_command(message: Message, bot: Bot):
    """ग्रुप में सुरक्षा स्थिति का रिमाइंडर मैसेज भेजें।"""
    if message.chat.type not in ("group", "supergroup"):
        await message.reply("⚠️ यह कमांड केवल ग्रुप्स में काम करता है।")
        return

    if not await is_admin(bot, message.chat.id, message.from_user.id) and not is_bot_owner(message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कमांड चला सकते हैं!")
        return

    online_msg = (
        "🟢 <b>D Protection Bot सक्रिय (Online) है!</b> 🛡️\n\n"
        "✨ <b>ग्रुप सुरक्षा स्थिति:</b>\n"
        "• 🔞 <b>18+ Media Guard:</b> सक्रिय (Dual-AI ViT Engine)\n"
        "• 🚫 <b>Anti-Abuse / गाली फिल्टर:</b> सक्रिय\n"
        "• 🔗 <b>Anti-Link & Anti-Spam:</b> सक्रिय\n"
        "• 🧹 <b>Service Cleaner:</b> सक्रिय\n"
        "• 🌙 <b>Night/Day Mode:</b> तैयार\n\n"
        "💡 <i>एडमिन्स सेटिंग्स के लिए <code>/settings</code> या <code>/help</code> टाइप कर सकते हैं।</i>"
    )
    await message.reply(online_msg, parse_mode="HTML")
