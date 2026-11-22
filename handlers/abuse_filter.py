"""
╔══════════════════════════════════════════════════════════════╗
║   Abuse Protection Bot v1.4 — Abuse Filter Handler          ║
║                                                              ║
║   Features:                                                  ║
║   1. Auto-delete abuse text messages (abuse_words.txt)       ║
║   2. /abuse command → reply pe → word backend me save + del  ║
║   3. Auto-delete 18+ stickers & media (Dual-AI: ViT+NudeNet) ║
║   4. /addshadow → Shadow Owner बनाएं (Bot Owner only)       ║
║   5. /removeshadow → Shadow Owner हटाएं                     ║
║   6. /shadows → Shadow Owners list देखें                    ║
╚══════════════════════════════════════════════════════════════╝
"""

import asyncio
import io
import logging
import os
import tempfile

import cv2
import numpy as np
from PIL import Image

from aiogram import Router, Bot, F
from aiogram.types import Message

from database.db_manager import (
    load_chat_config,
    add_warning, get_warnings,
    save_abuse_word, get_abuse_words, delete_abuse_word,
    add_shadow_owner, remove_shadow_owner, get_all_shadow_owners,
    is_shadow_owner
)
from utils.helpers import (
    is_admin, is_bot_owner, is_privileged,
    text_has_abuse, safe_delete, send_temp_message
)
from config.settings import DELETE_DELAY

logger = logging.getLogger(__name__)
router = Router()


# ════════════════════════════════════════════════════════════
#   AI NSFW MODELS — Lazy Load
# ════════════════════════════════════════════════════════════

_nude_detector   = None
_vit_session     = None
_adam_session    = None


def get_nude_detector():
    global _nude_detector
    if _nude_detector is None:
        try:
            from nudenet import NudeDetector
            _nude_detector = NudeDetector()
            logger.info("✅ NudeNet detector loaded.")
        except Exception as e:
            logger.error(f"NudeNet load error: {e}")
            _nude_detector = False
    return _nude_detector if _nude_detector is not False else None


def get_vit_session():
    global _vit_session
    if _vit_session is None:
        try:
            import onnxruntime as ort
            base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            path = os.path.join(base, "models", "nsfw_classifier.onnx")
            if os.path.exists(path):
                _vit_session = ort.InferenceSession(path)
                logger.info("✅ ViT NSFW Classifier loaded.")
            else:
                _vit_session = False
        except Exception as e:
            logger.error(f"ViT load error: {e}")
            _vit_session = False
    return _vit_session if _vit_session is not False else None


def get_adam_session():
    global _adam_session
    if _adam_session is None:
        try:
            import onnxruntime as ort
            base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            path = os.path.join(base, "models", "adamcodd_nsfw.onnx")
            if os.path.exists(path):
                _adam_session = ort.InferenceSession(path)
                logger.info("✅ AdamCodd NSFW Classifier loaded.")
            else:
                _adam_session = False
        except Exception as e:
            logger.error(f"AdamCodd load error: {e}")
            _adam_session = False
    return _adam_session if _adam_session is not False else None


# ─── NudeNet Labels ───────────────────────────────────────────────────────────
# HIGH: इनमें से कोई भी मिला → तुरंत delete (low threshold)
HIGH_LABELS = {
    "FEMALE_GENITALIA_EXPOSED",
    "MALE_GENITALIA_EXPOSED",
    "FEMALE_BREAST_EXPOSED",
    "ANUS_EXPOSED",
    "BUTTOCKS_EXPOSED",
    "ORAL_SEX_EXPOSED",        # oral sex stickers
    "ORAL_SEX_COVERED",        # partial oral
    "MALE_GENITALIA_COVERED",  # covered penis भी delete
}
# MED: इनमें से कोई मिला + score 50% → delete
MED_LABELS  = {
    "FEMALE_GENITALIA_COVERED",
    "MALE_BREAST_EXPOSED",
    "BUTTOCKS_COVERED",
    "FEMALE_BREAST_COVERED",
}


# ─── Image decode ─────────────────────────────────────────────────────────────

def decode_bytes(data: bytes):
    """bytes → (BGR ndarray, RGB ndarray)"""
    try:
        pil = Image.open(io.BytesIO(data))
        if pil.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", pil.size, (255, 255, 255))
            if pil.mode != "RGBA":
                pil = pil.convert("RGBA")
            bg.paste(pil, mask=pil.split()[3])
            pil = bg
        else:
            pil = pil.convert("RGB")
        rgb = np.array(pil)
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        return bgr, rgb
    except Exception:
        pass
    try:
        arr = np.frombuffer(data, np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if bgr is not None:
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            return bgr, rgb
    except Exception:
        pass
    return None, None


def extract_video_frames(data: bytes, n: int = 3):
    """Video bytes से n frames निकालें — .webm/.mp4 दोनों try करें।"""
    frames = []
    for suffix in [".mp4", ".webm", ".avi"]:
        tmp = ""
        try:
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
                f.write(data)
                tmp = f.name
            cap = cv2.VideoCapture(tmp)
            if not cap.isOpened():
                cap.release()
                continue
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 30
            # 15%, 50%, 80% positions से frames लें
            for pct in [0.15, 0.50, 0.80]:
                idx = max(0, min(total - 1, int(total * pct)))
                cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                ret, fr = cap.read()
                if ret and fr is not None:
                    rgb = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
                    frames.append((fr, rgb))
            cap.release()
            if frames:
                break  # Frames मिल गए, loop exit
        except Exception as e:
            logger.debug(f"extract_video_frames({suffix}) error: {e}")
        finally:
            if tmp and os.path.exists(tmp):
                try: os.unlink(tmp)
                except: pass
    return frames


def run_vit(rgb: np.ndarray) -> float:
    sess = get_vit_session()
    if sess is None or rgb is None: return 0.0
    try:
        r = cv2.resize(rgb, (224, 224)).astype(np.float32) / 255.0
        r = (r - 0.5) / 0.5
        b = np.transpose(r, (2, 0, 1))[np.newaxis]
        out = sess.run(None, {"pixel_values": b})[0]
        exp = np.exp(out - np.max(out))
        return float((exp / np.sum(exp))[0][1])
    except Exception: return 0.0


def run_adam(rgb: np.ndarray) -> float:
    sess = get_adam_session()
    if sess is None or rgb is None: return 0.0
    try:
        r = cv2.resize(rgb, (384, 384)).astype(np.float32) / 255.0
        r = (r - 0.5) / 0.5
        b = np.transpose(r, (2, 0, 1))[np.newaxis]
        inp = sess.get_inputs()[0].name
        out = sess.run(None, {inp: b})[0]
        exp = np.exp(out - np.max(out))
        return float((exp / np.sum(exp))[0][1])
    except Exception: return 0.0


async def scan_image(bgr: np.ndarray, rgb: np.ndarray) -> tuple[bool, str]:
    """Dual-AI scan: ViT → NudeNet → AdamCodd (fallback)"""
    if bgr is None: return False, ""
    if rgb is None: rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    loop = asyncio.get_event_loop()

    # Step 1: ViT (catches male genitalia, sex acts, porn)
    # Threshold: 20% — agar model 1/5 chance bolta hai NSFW to delete kar do
    p_vit = await loop.run_in_executor(None, run_vit, rgb)
    if p_vit >= 0.20:
        return True, f"ViT NSFW ({p_vit:.0%})"

    # Step 2: NudeNet (catches exposed breasts, female genitalia, oral sex)
    nd = get_nude_detector()
    if nd:
        try:
            dets = await loop.run_in_executor(None, nd.detect, bgr)
            for d in dets:
                lbl   = d.get("class", "")
                score = float(d.get("score", 0.0))
                if lbl in HIGH_LABELS and score >= 0.25:   # HIGH: 25% score काफी है
                    return True, f"NudeNet {lbl} ({score:.0%})"
                if lbl in MED_LABELS and score >= 0.50:    # MED: 50% threshold
                    return True, f"NudeNet {lbl} ({score:.0%})"
        except Exception as e:
            logger.debug(f"NudeNet detect error: {e}")

    # Step 3: AdamCodd fallback (borderline cases — agar ViT 10%+ tha)
    if p_vit >= 0.10:
        p_adam = await loop.run_in_executor(None, run_adam, rgb)
        if p_adam >= 0.35:
            return True, f"AdamCodd NSFW ({p_adam:.0%})"

    return False, ""


async def download_bytes(bot: Bot, file_id: str) -> bytes | None:
    try:
        f   = await bot.get_file(file_id)
        buf = io.BytesIO()
        await bot.download_file(f.file_path, buf)
        return buf.getvalue()
    except Exception as e:
        logger.debug(f"download_bytes error: {e}")
        return None


async def scan_media(bot: Bot, item, is_video: bool = False) -> tuple[bool, str]:
    """किसी भी media item को Dual-AI से स्कैन करें।"""
    # Thumbnail पहले (fastest) — static sticker thumbnail
    thumb = getattr(item, "thumbnail", None) or getattr(item, "thumb", None)
    if thumb:
        data = await download_bytes(bot, thumb.file_id)
        if data:
            bgr, rgb = decode_bytes(data)
            if bgr is not None:
                ok, reason = await scan_image(bgr, rgb)
                if ok: return True, f"Thumb: {reason}"

    # Full file download
    data = await download_bytes(bot, item.file_id)
    if not data: return False, ""

    # Animated/video sticker, GIF, Video → frame extraction
    if is_video:
        frames = extract_video_frames(data)
        for i, (bgr, rgb) in enumerate(frames):
            ok, reason = await scan_image(bgr, rgb)
            if ok: return True, f"Frame#{i+1}: {reason}"
        # Agar frames nahi nikle, full bytes ko image maan ke try karo
        bgr, rgb = decode_bytes(data)
        if bgr is not None:
            return await scan_image(bgr, rgb)
    else:
        # Static image (photo, sticker)
        bgr, rgb = decode_bytes(data)
        if bgr is not None:
            return await scan_image(bgr, rgb)

    return False, ""


# ════════════════════════════════════════════════════════════
#   MIDDLEWARE-STYLE FUNCTION (called from main middleware)
# ════════════════════════════════════════════════════════════

async def process_message_for_abuse(bot: Bot, event: Message) -> bool:
    """
    हर ग्रुप मैसेज को check करें।
    Returns True अगर मैसेज delete हुआ (chain रोकें), False अगर safe था।
    """
    user = event.from_user
    chat = event.chat
    if not user or user.is_bot: return False

    # Privileged users को abuse word check से exempt (18+ AI scan सबके लिए है)
    user_privileged = await is_privileged(bot, chat.id, user.id)

    text = event.text or event.caption or ""

    # ── 1. Text Abuse Filter ──────────────────────────────────────────────────
    if not user_privileged and text:
        db_words    = await get_abuse_words(chat.id)
        if text_has_abuse(text, db_words):
            deleted = await safe_delete(bot, chat.id, event.message_id)
            warn_count = await add_warning(chat.id, user.id, "abuse_text")
            mention = f'<a href="tg://user?id={user.id}">{user.first_name}</a>'
            warn_msg = (
                f"🚫 {mention}, abuse/bad language is <b>not allowed</b> here!\n"
                f"⚠️ Warning: <b>{warn_count}</b>"
            )
            if not deleted:
                warn_msg += "\n\n<i>(Note: Give me 'Delete Messages' admin permission!)</i>"
            await send_temp_message(bot, chat.id, warn_msg, parse_mode="HTML")
            return True

    # ── 2. 18+ Sticker / Media AI Scan ───────────────────────────────────────
    # (18+ scan सबके लिए — privileged भी, क्योंकि यह community safety है)
    media_item = (
        event.sticker
        or event.animation
        or event.video
        or (event.photo[-1] if event.photo else None)
        or event.video_note
        or (event.document if event.document
            and (event.document.mime_type or "").startswith(("image/", "video/"))
            else None)
    )
    if media_item:
        # Is it video/animated content?
        is_video = bool(
            event.animation
            or event.video
            or event.video_note
            or getattr(event.sticker, "is_video", False)
            or getattr(event.sticker, "is_animated", False)
            or (
                event.document
                and (event.document.mime_type or "").startswith("video/")
            )
        )
        set_name = getattr(event.sticker, "set_name", "") or ""
        # Blocklist से चेक करें
        db_config     = load_chat_config(chat.id)
        blocked_sets  = [s.lower() for s in db_config.get("blocked_sets", [])]
        is_nsfw       = False
        reason        = ""
        if set_name and set_name.lower() in blocked_sets:
            is_nsfw = True
            reason  = f"Blocked set: {set_name}"
        else:
            mtype = "sticker" if event.sticker else ("video" if is_video else "photo")
            logger.info(f"🔍 Scanning {mtype} from {user.id} in {chat.id}...")
            try:
                is_nsfw, reason = await scan_media(bot, media_item, is_video=is_video)
            except Exception as e:
                logger.error(f"scan_media error: {e}", exc_info=True)
            logger.info(f"🔍 Result: nsfw={is_nsfw}, reason='{reason}'")

        if is_nsfw:
            logger.info(f"🔞 NSFW deleted in {chat.id} from {user.id}: {reason}")
            deleted = await safe_delete(bot, chat.id, event.message_id)
            import html
            safe_name = html.escape(user.first_name or "User")
            mention = f'<a href="tg://user?id={user.id}">{safe_name}</a>'
            warn_msg = f"🔞 {mention}, <b>18+ stickers/media are strictly prohibited!</b>"
            if not deleted:
                warn_msg += "\n\n<b>⚠️ Give me 'Delete Messages' admin permission!</b>"
            await send_temp_message(bot, chat.id, warn_msg, parse_mode="HTML")
            return True

    return False


# ════════════════════════════════════════════════════════════
#   COMMANDS
# ════════════════════════════════════════════════════════════

# ─── /abuse command ───────────────────────────────────────────────────────────

@router.message(F.text.startswith("/abuse"))
async def abuse_command(message: Message, bot: Bot):
    """
    किसी मैसेज पर reply करके /abuse → वह content backend DB में save हो जाएगा
    और वह मैसेज group से delete हो जाएगा।
    Allowed: Bot Owner, Shadow Owner, Group Owner, Group Admin
    """
    chat = message.chat
    if chat.type not in ("group", "supergroup"):
        await message.reply("⚠️ This command works in groups only.")
        return

    if not await is_privileged(bot, chat.id, message.from_user.id):
        await message.reply("❌ Only admins/owners can use this command!")
        return

    if not message.reply_to_message:
        await message.reply(
            "📝 <b>Usage:</b> Reply to any message with <code>/abuse</code>\n\n"
            "Bot will:\n"
            "• Save that word/content to backend\n"
            "• Delete the message from group\n"
            "• Send warning to the sender",
            parse_mode="HTML"
        )
        return

    target = message.reply_to_message
    target_user  = target.from_user
    target_text  = target.text or target.caption or ""

    # Save word to DB
    if target_text.strip():
        # Save each significant word
        for word in target_text.split():
            w = word.strip().lower()
            if len(w) >= 2:
                await save_abuse_word(chat.id, w, message.from_user.id)
        logger.info(f"💾 Abuse words saved from msg {target.message_id} in {chat.id}")

    # Delete the target message
    deleted = await safe_delete(bot, chat.id, target.message_id)

    # Delete /abuse command message itself
    await safe_delete(bot, chat.id, message.message_id)

    # Warning to target user
    if target_user and not target_user.is_bot:
        warn_count = await add_warning(chat.id, target_user.id, "manual_abuse")
        mention    = f'<a href="tg://user?id={target_user.id}">{target_user.first_name}</a>'
        warn_text  = (
            f"⛔ {mention}, your message was flagged as <b>abuse</b> by an admin!\n"
            f"⚠️ Warning: <b>{warn_count}</b>\n"
            f"<i>Please follow group rules.</i>"
        )
        await send_temp_message(bot, chat.id, warn_text, parse_mode="HTML")

    if not deleted:
        await send_temp_message(
            bot, chat.id,
            "⚠️ <b>Could not delete message!</b> Please give me 'Delete Messages' permission.",
            parse_mode="HTML", auto_delete=10
        )


# ─── /shadow commands (Bot Owner Only) ───────────────────────────────────────

@router.message(F.text.startswith("/addshadow"))
async def add_shadow_command(message: Message, bot: Bot):
    """Shadow Owner बनाएं — केवल Bot Owner चला सकता है।"""
    if not is_bot_owner(message.from_user.id):
        return  # Silently ignore

    target_id = None
    # Reply से ID लें
    if message.reply_to_message and message.reply_to_message.from_user:
        target_id = message.reply_to_message.from_user.id
    else:
        # /addshadow 123456789 format
        parts = message.text.split()
        if len(parts) >= 2:
            try: target_id = int(parts[1])
            except: pass

    if not target_id:
        await message.reply(
            "📝 <b>Usage:</b>\n"
            "• Reply to user: <code>/addshadow</code>\n"
            "• By ID: <code>/addshadow 123456789</code>",
            parse_mode="HTML"
        )
        return

    await add_shadow_owner(target_id, message.from_user.id)
    await message.reply(
        f"✅ <b>Shadow Owner Added!</b>\n"
        f"User ID: <code>{target_id}</code> now has shadow-owner privileges.",
        parse_mode="HTML"
    )
    logger.info(f"👤 Shadow owner added: {target_id} by {message.from_user.id}")


@router.message(F.text.startswith("/removeshadow"))
async def remove_shadow_command(message: Message, bot: Bot):
    """Shadow Owner हटाएं — केवल Bot Owner।"""
    if not is_bot_owner(message.from_user.id):
        return

    target_id = None
    if message.reply_to_message and message.reply_to_message.from_user:
        target_id = message.reply_to_message.from_user.id
    else:
        parts = message.text.split()
        if len(parts) >= 2:
            try: target_id = int(parts[1])
            except: pass

    if not target_id:
        await message.reply("📝 Usage: Reply or <code>/removeshadow 123456789</code>", parse_mode="HTML")
        return

    await remove_shadow_owner(target_id)
    await message.reply(
        f"✅ User <code>{target_id}</code> removed from Shadow Owners.",
        parse_mode="HTML"
    )


@router.message(F.text == "/shadows")
async def list_shadows_command(message: Message, bot: Bot):
    """Shadow Owners की लिस्ट — केवल Bot Owner।"""
    if not is_bot_owner(message.from_user.id):
        return
    owners = await get_all_shadow_owners()
    if owners:
        lines = "\n".join(f"• <code>{uid}</code>" for uid in owners)
        await message.reply(f"👥 <b>Shadow Owners:</b>\n\n{lines}", parse_mode="HTML")
    else:
        await message.reply("📋 No shadow owners added yet.")


# ─── /blockset / /unblockset (block 18+ sticker set) ─────────────────────────

@router.message(F.text.startswith("/blockset"))
async def block_sticker_set(message: Message, bot: Bot):
    if not await is_privileged(bot, message.chat.id, message.from_user.id):
        return
    set_name = ""
    if message.reply_to_message and message.reply_to_message.sticker:
        set_name = message.reply_to_message.sticker.set_name or ""
    else:
        parts = message.text.split(maxsplit=1)
        if len(parts) >= 2: set_name = parts[1].strip()

    if not set_name:
        await message.reply("📝 Reply to a sticker with <code>/blockset</code>", parse_mode="HTML")
        return

    cfg = load_chat_config(message.chat.id)
    blocked = cfg.get("blocked_sets", [])
    if set_name.lower() not in [s.lower() for s in blocked]:
        blocked.append(set_name)
        from database.db_manager import update_chat_config
        update_chat_config(message.chat.id, "blocked_sets", blocked)
        await message.reply(f"🚫 Sticker set <code>{set_name}</code> blocked!", parse_mode="HTML")
    else:
        await message.reply(f"⚠️ Already blocked.", parse_mode="HTML")


@router.message(F.text.startswith("/unblockset"))
async def unblock_sticker_set(message: Message, bot: Bot):
    if not await is_privileged(bot, message.chat.id, message.from_user.id):
        return
    set_name = ""
    if message.reply_to_message and message.reply_to_message.sticker:
        set_name = message.reply_to_message.sticker.set_name or ""
    else:
        parts = message.text.split(maxsplit=1)
        if len(parts) >= 2: set_name = parts[1].strip()

    if not set_name:
        await message.reply("📝 Reply to a sticker with <code>/unblockset</code>", parse_mode="HTML")
        return

    cfg = load_chat_config(message.chat.id)
    blocked = cfg.get("blocked_sets", [])
    new_blocked = [s for s in blocked if s.lower() != set_name.lower()]
    from database.db_manager import update_chat_config
    update_chat_config(message.chat.id, "blocked_sets", new_blocked)
    await message.reply(f"✅ Sticker set <code>{set_name}</code> unblocked.", parse_mode="HTML")
