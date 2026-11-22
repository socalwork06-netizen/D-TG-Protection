# 🛡️ D Protection Bot

Telegram Group & Channel Protection Bot — सभी 11 फीचर्स के साथ।

---

## 📁 Project Structure
```
D Protection/
├── main.py                    ← बॉट शुरू करने की मुख्य फाइल
├── requirements.txt           ← सभी Python dependencies
├── .env                       ← Bot Token & Owner ID (यहाँ भरें!)
│
├── config/
│   └── settings.py            ← सभी कॉन्फ़िगरेशन और डिफ़ॉल्ट वैल्यूज़
│
├── database/
│   └── db_manager.py          ← SQLite DB + JSON per-chat config manager
│
├── utils/
│   └── helpers.py             ← साझा utility functions (delete, format, detect)
│
├── handlers/
│   ├── welcome.py             ← Feature 1: Custom Welcome + Auto-Setup
│   ├── anti_edit.py           ← Feature 2: Anti-Message-Edit
│   ├── anti_abuse.py          ← Feature 3: Anti-Abuse + Progressive Warn
│   ├── service_cleaner.py     ← Feature 4: Clean Service Msgs + Goodbye/VC
│   ├── anti_link.py           ← Feature 5: Anti-Link (2 Modes + Whitelist)
│   ├── tagging.py             ← Feature 6: @all & @alladmin Smart Tagging
│   ├── anti_dm_bio.py         ← Feature 7: Anti-DM + Bio Link Protection
│   ├── anti_flood.py          ← Feature 8: Anti-Spam/Flood
│   ├── user_tracker.py        ← Feature 9: Name/Username/DP Tracker
│   ├── night_mode.py          ← Feature 10: Night/Day Mode Lockdown
│   ├── promote_demote.py      ← Feature 11: Promote/Demote/Mute/Ban
│   ├── owner_panel.py         ← Bot Owner: GBan/Broadcast/Stats/Sudo
│   └── help_settings.py       ← /help & /settings Interactive Panel
│
└── data/
    ├── bot_database.db        ← SQLite DB (auto-create)
    └── chats/                 ← हर ग्रुप की अलग JSON config
        ├── -100123456.json
        └── ...
```

---

## 🚀 Setup Guide (कैसे चलाएं)

### Step 1: Python Install करें
Python 3.11+ इंस्टॉल होना चाहिए।
```
python --version
```

### Step 2: Dependencies Install करें
```bash
pip install -r requirements.txt
```

### Step 3: .env फाइल भरें
`.env` फाइल खोलें और अपनी जानकारी भरें:
```
BOT_TOKEN=आपका_बॉट_टोकन_यहाँ
BOT_OWNER_ID=आपकी_टेलीग्राम_ID
```

> **Bot Token कहाँ मिलेगा?**
> Telegram पर `@BotFather` को `/newbot` भेजें → नाम दें → Token मिलेगा।

> **Telegram ID कहाँ मिलेगी?**
> `@userinfobot` को कोई भी मैसेज भेजें → आपकी ID मिल जाएगी।

### Step 4: Bot चलाएं
```bash
python main.py
```

---

## ⚙️ Bot को Group में कैसे ऐड करें?

1. अपने ग्रुप में बॉट को ऐड करें।
2. बॉट को **Admin** बनाएं और ये permissions दें:
   - ✅ Delete Messages
   - ✅ Restrict Members
   - ✅ Promote Members (Promote/Demote फीचर के लिए)
   - ✅ Manage Video Chats (VC फीचर के लिए)
3. बस! बॉट अपने आप ग्रुप की config फाइल बना लेगा।

---

## 📋 सभी Commands Quick Reference

| Command | काम |
|---------|-----|
| `/help` | सभी commands की लिस्ट |
| `/settings` | Interactive Settings Panel |
| `/setwelcome <msg>` | Welcome मैसेज सेट करें |
| `/addword <word>` | Abuse word जोड़ें |
| `/linkmode 1\|2` | Link protection mode |
| `/nightmode` | Night mode चालू |
| `/promote @user` | एडमिन बनाएं |
| `/ban @user` | बैन करें |
| `/gban @user` | Global ban (Owner only) |
| `/broadcast <msg>` | सभी ग्रुप्स में मैसेज (Owner only) |
| `/stats` | Bot statistics (Owner only) |
