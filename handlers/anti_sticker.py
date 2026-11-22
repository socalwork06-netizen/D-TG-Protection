"""
╔══════════════════════════════════════════════╗
║   D Protection Bot - Feature: Anti-Sticker   ║
║   18+ Sticker, GIF & Photo Detection (AI)    ║
╚══════════════════════════════════════════════╝

यह मॉड्यूल 18+ स्टिकर (Static, Video, Animated) और GIFs/Photos को पहचानता है:
1. Sticker Set Blocklist (/blockset, /unblockset)
2. Dual-AI Engine:
   - ViT NSFW Classifier ONNX (224x224): Male genitalia (penis), intercourse, oral sex, explicit scene
   - NudeNet 320n ONNX: Female breasts, female genitalia, buttocks, anus exposed
   - AdamCodd ViT ONNX (384x384): Borderline detection & ensemble confirmation
3. Video/Animation Multi-Frame Extraction (up to 3 key frames across video duration)
4. Fast Thumbnail Scanning (sub-200ms deletion)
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

from database.db_manager import load_chat_config, update_chat_config
from utils.helpers import (
    is_admin, is_bot_owner, format_text,
    safe_delete, send_temp_message
)
from config.settings import DELETE_DELAY

logger = logging.getLogger(__name__)
router = Router()

# ─── NudeNet लेज़ी लोड ────────────────────────────────────────────────────────
_nude_detector = None

def get_detector():
    global _nude_detector
    if _nude_detector is None:
        try:
            from nudenet import NudeDetector
            _nude_detector = NudeDetector()
            logger.info("✅ NudeNet detector loaded successfully.")
        except Exception as e:
            logger.error(f"❌ NudeNet load error: {e}")
            _nude_detector = False
    return _nude_detector if _nude_detector is not False else None


# ─── ViT & AdamCodd ONNX लेज़ी लोड ──────────────────────────────────────────
_vit_session = None
_adam_session = None

def get_vit_session():
    """ViT NSFW Classifier (224x224) - Extremely fast (~130ms) & detects male genitalia/porn."""
    global _vit_session
    if _vit_session is None:
        try:
            import onnxruntime as ort
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            model_path = os.path.join(base_dir, "models", "nsfw_classifier.onnx")
            if os.path.exists(model_path):
                _vit_session = ort.InferenceSession(model_path)
                logger.info("✅ ViT NSFW Classifier ONNX loaded successfully.")
            else:
                logger.warning(f"⚠️ ViT model not found at {model_path}")
                _vit_session = False
        except Exception as e:
            logger.error(f"❌ ViT model load error: {e}")
            _vit_session = False
    return _vit_session if _vit_session is not False else None


def get_adam_session():
    """AdamCodd ViT (384x384) - High accuracy secondary verification."""
    global _adam_session
    if _adam_session is None:
        try:
            import onnxruntime as ort
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            model_path = os.path.join(base_dir, "models", "adamcodd_nsfw.onnx")
            if os.path.exists(model_path):
                _adam_session = ort.InferenceSession(model_path)
                logger.info("✅ AdamCodd NSFW Classifier ONNX loaded successfully.")
            else:
                logger.warning(f"⚠️ AdamCodd model not found at {model_path}")
                _adam_session = False
        except Exception as e:
            logger.error(f"❌ AdamCodd model load error: {e}")
            _adam_session = False
    return _adam_session if _adam_session is not False else None


# ─── 18+ लेबल्स और सेंसिटिविटी ────────────────────────────────────────────────
HIGH_SEVERITY_LABELS = {
    "FEMALE_GENITALIA_EXPOSED",
    "MALE_GENITALIA_EXPOSED",
    "FEMALE_BREAST_EXPOSED",
    "ANUS_EXPOSED",
    "BUTTOCKS_EXPOSED",
}

MEDIUM_SEVERITY_LABELS = {
    "FEMALE_GENITALIA_COVERED",
    "MALE_GENITALIA_COVERED",
    "MALE_BREAST_EXPOSED",
    "BUTTOCKS_COVERED",
    "FEMALE_BREAST_COVERED",
}

THRESHOLD_HIGH = 0.35      # नग्नता के लिए 35% से ऊपर होते ही 18+ माना जाएगा
THRESHOLD_MEDIUM = 0.60    # कवर्ड/कम रिस्क के लिए 60%


def check_detections(detections: list) -> tuple[bool, str]:
    """NudeNet Detections लिस्ट की जांच करें।"""
    for det in detections:
        label = det.get("class", "")
        score = float(det.get("score", 0.0))
        if label in HIGH_SEVERITY_LABELS and score >= THRESHOLD_HIGH:
            return True, f"{label} ({score:.0%})"
        if label in MEDIUM_SEVERITY_LABELS and score >= THRESHOLD_MEDIUM:
            return True, f"{label} ({score:.0%})"
    return False, ""


def run_vit_inference(img_rgb: np.ndarray) -> float:
    """ViT model (224x224) se NSFW probability निकालें।"""
    sess = get_vit_session()
    if sess is None or img_rgb is None:
        return 0.0
    try:
        resized = cv2.resize(img_rgb, (224, 224)).astype(np.float32) / 255.0
        norm = (resized - 0.5) / 0.5
        blob = np.transpose(norm, (2, 0, 1))[np.newaxis, ...]
        out = sess.run(None, {"pixel_values": blob})[0]
        exp = np.exp(out - np.max(out))
        probs = exp / np.sum(exp)
        # Index 1 is NSFW
        return float(probs[0][1])
    except Exception as e:
        logger.warning(f"ViT inference error: {e}")
        return 0.0


def run_adam_inference(img_rgb: np.ndarray) -> float:
    """AdamCodd model (384x384) se NSFW probability निकालें।"""
    sess = get_adam_session()
    if sess is None or img_rgb is None:
        return 0.0
    try:
        resized = cv2.resize(img_rgb, (384, 384)).astype(np.float32) / 255.0
        norm = (resized - 0.5) / 0.5
        blob = np.transpose(norm, (2, 0, 1))[np.newaxis, ...]
        input_name = sess.get_inputs()[0].name
        out = sess.run(None, {input_name: blob})[0]
        exp = np.exp(out - np.max(out))
        probs = exp / np.sum(exp)
        return float(probs[0][1])
    except Exception as e:
        logger.warning(f"AdamCodd inference error: {e}")
        return 0.0


def decode_image_bytes(data: bytes) -> tuple[np.ndarray | None, np.ndarray | None]:
    """Bytes से image को (BGR, RGB) numpy arrays में बदलें। Alpha channel को white background पर ब्लेंड करें।"""
    try:
        pil_img = Image.open(io.BytesIO(data))
        if pil_img.mode in ("RGBA", "LA") or (pil_img.mode == "P" and "transparency" in pil_img.info):
            bg = Image.new("RGB", pil_img.size, (255, 255, 255))
            if pil_img.mode != "RGBA":
                pil_img = pil_img.convert("RGBA")
            bg.paste(pil_img, mask=pil_img.split()[3])
            pil_img = bg
        else:
            pil_img = pil_img.convert("RGB")
        rgb = np.array(pil_img)
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        return bgr, rgb
    except Exception:
        pass

    try:
        nparr = np.frombuffer(data, np.uint8)
        bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if bgr is not None:
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            return bgr, rgb
    except Exception:
        pass

    return None, None


def extract_video_frames_from_bytes(data: bytes, max_frames: int = 3) -> list[tuple[np.ndarray, np.ndarray]]:
    """Video/Animation/WebM bytes से मुख्य फ्रेम्स निकालें (BGR, RGB)।"""
    frames = []
    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name

        cap = cv2.VideoCapture(tmp_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total_frames <= 0:
            total_frames = 30

        # Sample points at 15%, 50%, 80%
        indices = [
            max(0, int(total_frames * 0.15)),
            max(0, int(total_frames * 0.50)),
            min(total_frames - 1, int(total_frames * 0.80))
        ]
        
        for idx in sorted(set(indices)):
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame = cap.read()
            if ret and frame is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frames.append((frame, rgb))

        # Fallback if seek failed
        if not frames:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            for _ in range(max_frames):
                ret, frame = cap.read()
                if ret and frame is not None:
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    frames.append((frame, rgb))
                else:
                    break
        cap.release()
    except Exception as e:
        logger.warning(f"Video frame extract error: {e}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except Exception:
                pass
    return frames


async def scan_numpy_image(img_bgr: np.ndarray, img_rgb: np.ndarray = None) -> tuple[bool, str]:
    """
    BGR और RGB image numpy array को Dual-AI (ViT + NudeNet) से स्कैन करें:
    1. ViT Classifier (130ms): Male genitalia (penis), sex acts, intercourse, porn पहचानता है
    2. NudeNet Detector: Exposed female breasts, female genitalia, buttocks, anus पहचानता है
    3. AdamCodd Fallback: Borderline cases (15%-40%) को डबल-चेक करता है
    """
    if img_bgr is None:
        return False, ""

    if img_rgb is None:
        try:
            img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        except Exception:
            img_rgb = img_bgr

    loop = asyncio.get_event_loop()

    # Step 1: Run ViT Classifier (catches male genitalia, oral sex, intercourse, porn)
    vit_prob = await loop.run_in_executor(None, run_vit_inference, img_rgb)
    if vit_prob >= 0.40:
        return True, f"ViT NSFW ({vit_prob:.0%})"

    # Step 2: Run NudeNet Detector (catches exposed breasts, female genitalia, buttocks)
    detector = get_detector()
    if detector:
        try:
            detections = await loop.run_in_executor(None, detector.detect, img_bgr)
            is_nude, reason = check_detections(detections)
            if is_nude:
                return True, f"NudeNet {reason}"
        except Exception as e:
            logger.warning(f"NudeNet detect error: {e}")

    # Step 3: Secondary check with AdamCodd if ViT had moderate suspicion (>= 0.15)
    if vit_prob >= 0.15:
        adam_prob = await loop.run_in_executor(None, run_adam_inference, img_rgb)
        if adam_prob >= 0.45:
            return True, f"AdamCodd NSFW ({adam_prob:.0%})"

    return False, ""


async def download_file_bytes(bot: Bot, file_id: str) -> bytes | None:
    """Telegram से file bytes डाउनलोड करें।"""
    try:
        file = await bot.get_file(file_id)
        buf = io.BytesIO()
        await bot.download_file(file.file_path, buf)
        return buf.getvalue()
    except Exception as e:
        logger.warning(f"download_file_bytes error: {e}")
        return None


async def scan_media_item(bot: Bot, item, is_video: bool = False) -> tuple[bool, str]:
    """
    किसी भी sticker, photo, animation, video को Dual-AI से स्कैन करें:
    1. पहले thumbnail स्कैन (सुपर-फास्ट, 130ms)
    2. अगर thumbnail न मिले या क्लियर हो, तो पूरा कंटेंट स्कैन (Video में multiple frames)
    """
    # Step 1: Scan Thumbnail
    thumb = getattr(item, "thumbnail", None) or getattr(item, "thumb", None)
    if thumb:
        thumb_bytes = await download_file_bytes(bot, thumb.file_id)
        if thumb_bytes:
            bgr, rgb = decode_image_bytes(thumb_bytes)
            if bgr is not None:
                is_nsfw, reason = await scan_numpy_image(bgr, rgb)
                if is_nsfw:
                    return True, f"Thumbnail: {reason}"

    # Step 2: Full Content Scan
    full_bytes = await download_file_bytes(bot, item.file_id)
    if not full_bytes:
        return False, ""

    if is_video:
        frames = extract_video_frames_from_bytes(full_bytes, max_frames=3)
        for i, (f_bgr, f_rgb) in enumerate(frames):
            is_nsfw, reason = await scan_numpy_image(f_bgr, f_rgb)
            if is_nsfw:
                return True, f"Video Frame #{i+1}: {reason}"
    else:
        bgr, rgb = decode_image_bytes(full_bytes)
        if bgr is not None:
            return await scan_numpy_image(bgr, rgb)

    return False, ""


# ─── ADMIN COMMANDS ───────────────────────────────────────────────────────────

@router.message(F.text.regexp(r"^/antisticker\s+(on|off)$"))
async def toggle_antisticker(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return

    status = message.text.split()[-1].lower()
    enabled = (status == "on")
    update_chat_config(message.chat.id, "anti_sticker.enabled", enabled)
    emoji = "✅" if enabled else "❌"
    await message.reply(
        f"{emoji} Anti-Sticker (18+ Filter) **{'चालू' if enabled else 'बंद'}** कर दिया गया।",
        parse_mode="Markdown"
    )


@router.message(F.text.startswith("/blockset"))
async def block_sticker_set(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return

    set_name = ""
    if message.reply_to_message and message.reply_to_message.sticker:
        set_name = message.reply_to_message.sticker.set_name or ""
    else:
        parts = message.text.split(maxsplit=1)
        if len(parts) >= 2:
            set_name = parts[1].strip()

    if not set_name:
        await message.reply(
            "📝 **उपयोग:**\n"
            "• किसी स्टिकर पर reply करके `/blockset` लिखें\n"
            "• या `/blockset <set_name>` लिखें",
            parse_mode="Markdown"
        )
        return

    config = load_chat_config(message.chat.id)
    blocked = config.get("anti_sticker", {}).get("blocked_sets", [])
    if set_name.lower() not in [s.lower() for s in blocked]:
        blocked.append(set_name)
        update_chat_config(message.chat.id, "anti_sticker.blocked_sets", blocked)
        await message.reply(
            f"✅ Sticker Set **`{set_name}`** ब्लॉक कर दिया गया!\n"
            f"अब इस सेट का कोई भी स्टिकर तुरंत डिलीट होगा।",
            parse_mode="Markdown"
        )
    else:
        await message.reply(f"⚠️ `{set_name}` पहले से ब्लॉक है।", parse_mode="Markdown")


@router.message(F.text.startswith("/unblockset"))
async def unblock_sticker_set(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return

    set_name = ""
    if message.reply_to_message and message.reply_to_message.sticker:
        set_name = message.reply_to_message.sticker.set_name or ""
    else:
        parts = message.text.split(maxsplit=1)
        if len(parts) >= 2:
            set_name = parts[1].strip()

    if not set_name:
        await message.reply("📝 **उपयोग:** `/unblockset <set_name>`", parse_mode="Markdown")
        return

    config = load_chat_config(message.chat.id)
    blocked = config.get("anti_sticker", {}).get("blocked_sets", [])
    new_blocked = [s for s in blocked if s.lower() != set_name.lower()]
    if len(new_blocked) < len(blocked):
        update_chat_config(message.chat.id, "anti_sticker.blocked_sets", new_blocked)
        await message.reply(f"✅ `{set_name}` अनब्लॉक कर दिया गया!", parse_mode="Markdown")
    else:
        await message.reply(f"⚠️ `{set_name}` ब्लॉक लिस्ट में नहीं है।", parse_mode="Markdown")


@router.message(F.text == "/blockedsets")
async def show_blocked_sets(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        return
    config = load_chat_config(message.chat.id)
    blocked = config.get("anti_sticker", {}).get("blocked_sets", [])
    if blocked:
        text = "\n".join(f"• `{s}`" for s in blocked)
        await message.reply(f"🚫 **ब्लॉक किए गए Sticker Sets:**\n\n{text}", parse_mode="Markdown")
    else:
        await message.reply("📋 कोई भी sticker set ब्लॉक नहीं है।")


@router.message(F.text.startswith("/setstickerwarn"))
async def set_sticker_warn(message: Message, bot: Bot):
    if not await is_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("❌ केवल एडमिन/ओनर यह कर सकते हैं!")
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("📝 **उपयोग:** `/setstickerwarn <मैसेज>`", parse_mode="Markdown")
        return
    update_chat_config(message.chat.id, "anti_sticker.warn_text", parts[1].strip())
    await message.reply("✅ Sticker वार्निंग मैसेज सेट कर दिया गया!")
