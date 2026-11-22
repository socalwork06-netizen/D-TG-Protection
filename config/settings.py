"""
╔══════════════════════════════════════════════════╗
║   Abuse Protection Bot v1.4 — Config Settings   ║
╚══════════════════════════════════════════════════╝
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ─── BOT INFO ─────────────────────────────────────────
BOT_NAME    = "Abuse Protection"
BOT_VERSION = "1.4"

# ─── CREDENTIALS ──────────────────────────────────────
BOT_TOKEN:    str      = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
BOT_OWNER_ID: int      = int(os.getenv("BOT_OWNER_ID", "0"))

# ─── DATABASE ─────────────────────────────────────────
DATABASE_PATH  = "data/bot_database.db"
CHAT_DATA_DIR  = "data/chats"

# ─── ABUSE WORDS FILE (manually editable) ─────────────
# इस फाइल में आप हाथ से गाली/abuse words लिख सकते हैं (एक शब्द प्रति लाइन)
ABUSE_WORDS_FILE = "data/abuse_words.txt"

# ─── TIMINGS ──────────────────────────────────────────
DELETE_DELAY          = 0.0   # तुरंत डिलीट (0 सेकंड)
WARN_MSG_AUTO_DELETE  = 15    # वार्निंग मैसेज 15 सेकंड में ऑटो-डिलीट

# ─── LINKS (Inline Buttons के लिए) ───────────────────
BOT_ADD_LINK    = "https://t.me/wjeijwe_bot?startgroup=true"  # Add me to group link
UPDATES_CHANNEL = "https://t.me/+NF121GgCSRBjMzU9"            # Channel link
SUPPORT_GROUP   = "https://t.me/+4HyhtOejo4s4YTU1"            # Group link
