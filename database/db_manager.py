"""
╔══════════════════════════════════════════════════╗
║   Abuse Protection Bot v1.4 — Database Manager  ║
╚══════════════════════════════════════════════════╝
"""

import aiosqlite
import json
import os
import logging
from pathlib import Path
from config.settings import DATABASE_PATH, CHAT_DATA_DIR

logger = logging.getLogger(__name__)


# ─── CHAT CONFIG (JSON per Group) ────────────────────────────────────────────

def get_chat_config_path(chat_id: int) -> str:
    return os.path.join(CHAT_DATA_DIR, f"{chat_id}.json")


def _default_config(chat_id: int) -> dict:
    return {
        "chat_id":   chat_id,
        "chat_title": "",
        "welcome": {
            "enabled": True,
            "group_text": "Welcome, <a href='tg://user?id={user_id}'>{name}</a>! 👋"
        },
        "abuse_filter": {
            "enabled": True
        }
    }


def load_chat_config(chat_id: int) -> dict:
    path = get_chat_config_path(chat_id)
    default = _default_config(chat_id)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                saved = json.load(f)
            # Merge missing keys
            for k, v in default.items():
                if k not in saved:
                    saved[k] = v
                elif isinstance(v, dict) and isinstance(saved.get(k), dict):
                    for sk, sv in v.items():
                        if sk not in saved[k]:
                            saved[k][sk] = sv
            return saved
        except Exception as e:
            logger.warning(f"Config load error {chat_id}: {e}")
    save_chat_config(chat_id, default)
    return default


def save_chat_config(chat_id: int, config: dict):
    Path(CHAT_DATA_DIR).mkdir(parents=True, exist_ok=True)
    path = get_chat_config_path(chat_id)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def update_chat_config(chat_id: int, key: str, value):
    config = load_chat_config(chat_id)
    keys = key.split(".")
    d = config
    for k in keys[:-1]:
        d = d.setdefault(k, {})
    d[keys[-1]] = value
    save_chat_config(chat_id, config)


def create_default_config(chat_id: int) -> dict:
    cfg = _default_config(chat_id)
    save_chat_config(chat_id, cfg)
    return cfg


# ─── DATABASE INIT ────────────────────────────────────────────────────────────

async def init_db():
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(DATABASE_PATH) as db:

        # Warnings Table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS warnings (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id    INTEGER NOT NULL,
                user_id    INTEGER NOT NULL,
                reason     TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Abuse words saved via /abuse command (per-group)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS abuse_words (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id    INTEGER NOT NULL,
                word       TEXT NOT NULL,
                added_by   INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(chat_id, word)
            )
        """)

        # Shadow Owners (Bot-level, god-mode users added by bot owner)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS shadow_owners (
                user_id    INTEGER PRIMARY KEY,
                added_by   INTEGER,
                added_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.commit()
    logger.info("✅ Database initialized successfully.")


# ─── WARNINGS ─────────────────────────────────────────────────────────────────

async def add_warning(chat_id: int, user_id: int, reason: str = "") -> int:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "INSERT INTO warnings (chat_id, user_id, reason) VALUES (?, ?, ?)",
            (chat_id, user_id, reason)
        )
        await db.commit()
        cur = await db.execute(
            "SELECT COUNT(*) FROM warnings WHERE chat_id=? AND user_id=?",
            (chat_id, user_id)
        )
        row = await cur.fetchone()
        return row[0] if row else 0


async def get_warnings(chat_id: int, user_id: int) -> int:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute(
            "SELECT COUNT(*) FROM warnings WHERE chat_id=? AND user_id=?",
            (chat_id, user_id)
        )
        row = await cur.fetchone()
        return row[0] if row else 0


async def reset_warnings(chat_id: int, user_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "DELETE FROM warnings WHERE chat_id=? AND user_id=?",
            (chat_id, user_id)
        )
        await db.commit()


# ─── ABUSE WORDS (per-group, saved via /abuse command) ───────────────────────

async def save_abuse_word(chat_id: int, word: str, added_by: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO abuse_words (chat_id, word, added_by) VALUES (?, ?, ?)",
            (chat_id, word.lower().strip(), added_by)
        )
        await db.commit()


async def get_abuse_words(chat_id: int) -> list[str]:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute(
            "SELECT word FROM abuse_words WHERE chat_id=?",
            (chat_id,)
        )
        rows = await cur.fetchall()
        return [r[0] for r in rows]


async def delete_abuse_word(chat_id: int, word: str):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "DELETE FROM abuse_words WHERE chat_id=? AND word=?",
            (chat_id, word.lower().strip())
        )
        await db.commit()


# ─── SHADOW OWNERS ────────────────────────────────────────────────────────────

async def add_shadow_owner(user_id: int, added_by: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO shadow_owners (user_id, added_by) VALUES (?, ?)",
            (user_id, added_by)
        )
        await db.commit()


async def remove_shadow_owner(user_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM shadow_owners WHERE user_id=?", (user_id,))
        await db.commit()


async def get_all_shadow_owners() -> list[int]:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute("SELECT user_id FROM shadow_owners")
        rows = await cur.fetchall()
        return [r[0] for r in rows]


async def is_shadow_owner(user_id: int) -> bool:
    owners = await get_all_shadow_owners()
    return user_id in owners
