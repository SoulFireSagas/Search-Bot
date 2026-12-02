# config.py
import os
import logging


def _int(name: str, default: int = 0) -> int:
    try:
        return int(os.environ.get(name, "").strip())
    except ValueError:
        return default


# ═══════════════════════════════════════════════════════════════════════
#  PER-BOT DEFAULTS  (override any of them with <NAME>_<N> env variables)
# ═══════════════════════════════════════════════════════════════════════
_DEFAULTS = {
    "start_pic":     "img/start.png",
    "force_pic":     "img/fsub.png",
    "shortener_pic": "img/shortner.jpg",

    "short_msg": (
        "<b>📊 ʜᴇʏ ʙʀᴏ/ꜱɪꜱ,\n\n‼️ ɢᴇᴛ ᴀʟʟ ꜰɪʟᴇꜱ ɪɴ ᴀ ꜱɪɴɢʟᴇ ʟɪɴᴋ ‼️\n\n"
        "⌯ ʏᴏᴜʀ ʟɪɴᴋ ɪꜱ ʀᴇᴀᴅʏ, ᴋɪɴᴅʟʏ ᴄʟɪᴄᴋ ᴏɴ ᴏᴘᴇɴ ʟɪɴᴋ ʙᴜᴛᴛᴏɴ..</b>"
    ),
    "non_short_msg": (
        "⌯ ʏᴏᴜʀ ʟɪɴᴋ ɪꜱ ʀᴇᴀᴅʏ, ᴋɪɴᴅʟʏ ᴄʟɪᴄᴋ ᴏɴ ᴏᴘᴇɴ ʟɪɴᴋ ʙᴜᴛᴛᴏɴ.."
    ),
    "start_msg": (
        "<b>◈ ʜᴇʏ!!, {mention} ~\n\n"
        "<blockquote>ʟᴏᴠᴇ ᴄᴏʀɴ? ɪ ᴀᴍ ᴍᴀᴅᴇ ᴛᴏ ʜᴇʟᴘ ʏᴏᴜ "
        "ᴛᴏ ғɪɴᴅ ᴡʜᴀᴛ ʏᴏᴜ'ʀᴇ ʟᴏᴏᴋɪɴɢ ꜰᴏʀ.</blockquote></b>"
    ),
    "force_msg": (
        "<blockquote>◈ ʜᴇʏ {mention} ×</blockquote>\n\n"
        "<b>ʏᴏᴜʀ ғɪʟᴇ ɪꜱ ʀᴇᴀᴅʏ ‼️ ʟᴏᴏᴋꜱ ʟɪᴋᴇ ʏᴏᴜ ʜᴀᴠᴇɴ'ᴛ "
        "ꜱᴜʙꜱᴄʀɪʙᴇᴅ ᴛᴏ ᴏᴜʀ ᴄʜᴀɴɴᴇʟꜱ ʏᴇᴛ, ꜱᴜʙꜱᴄʀɪʙᴇ ɴᴏᴡ "
        "ᴛᴏ ɢᴇᴛ ʏᴏᴜʀ ғɪʟᴇꜱ.</b>"
    ),
    "fallback_msg": (
        "<b><blockquote>ғᴏʀ ᴍᴏʀᴇ ᴊᴏɪɴ - @AdultsArcBot</blockquote></b>"
    ),
    "about_txt": (
        "<b><i>ᴀʙᴏᴜᴛ ᴜs...\n\n"
        "‣ ᴍᴀᴅᴇ ғᴏʀ : @Adults_Arc\n"
        "‣ ᴏᴡɴᴇʀ : @AdultsArcBot\n"
        "‣ ᴘᴏᴡᴇʀᴇᴅ ʙʏ : @FP_Networks\n"
        "‣ ᴅᴇᴠᴇʟᴏᴘᴇʀ : @Adults_Arc\n\n"
        "ᴀᴅɪᴏs !!</i></b>"
    ),
    "help_txt": (
        "<b>📖 ʜᴇʟᴘ...\n\n"
        "• /start — start the bot\n"
        "• /profile — your premium status and plan\n"
        "• /request &lt;name&gt; — request content (premium only)\n"
        "• /help — this list</b>"
    ),
}

MEDIA_KEYS = ("start_pic", "force_pic", "shortener_pic")
TEXT_KEYS = (
    "start_msg",
    "force_msg",
    "short_msg",
    "non_short_msg",
    "fallback_msg",
    "about_txt",
    "help_txt",
)

# env-variable prefix for each per-bot text/picture setting
_ENV_NAMES = {
    "start_pic":     "START_PIC",
    "force_pic":     "FORCE_PIC",
    "shortener_pic": "SHORTENER_PIC",
    "short_msg":     "SHORT_MSG",
    "non_short_msg": "NON_SHORT_MSG",
    "start_msg":     "START_MSG",
    "force_msg":     "FORCE_MSG",
    "fallback_msg":  "FALLBACK_MSG",
    "about_txt":     "ABOUT_TXT",
    "help_txt":      "HELP_TXT",
}


def _bot_cfg(n: int) -> dict:
    cfg = {
        "bot_id":     f"bot{n}",
        "token":      os.environ.get(f"TG_BOT_TOKEN_{n}", "").strip(),
        "channel_id": _int(f"CHANNEL_ID_{n}"),
    }
    for key, env in _ENV_NAMES.items():
        cfg[key] = os.environ.get(f"{env}_{n}", _DEFAULTS[key])
    return cfg


# ═══════════════════════════════════════════════════════════════════════
#  BOTS  — bot1 … botN, read from TG_BOT_TOKEN_N / CHANNEL_ID_N.
#  A slot with neither a token nor a channel id is ignored; a slot with
#  only one of the two is kept so main.py can warn about it.
# ═══════════════════════════════════════════════════════════════════════
MAX_BOTS = _int("MAX_BOTS", 10)
BOTS = [
    c for c in (_bot_cfg(n) for n in range(1, MAX_BOTS + 1))
    if c["token"] or c["channel_id"]
]


# ═══════════════════════════════════════════════════════════════════════
#  SHARED CONFIG  (same for all bots — do not suffix)
#  No secrets are stored here. Set everything through environment variables.
# ═══════════════════════════════════════════════════════════════════════
APP_ID        = _int("APP_ID")
API_HASH      = os.environ.get("API_HASH", "").strip()
IMGBB_API_KEY = os.environ.get("IMGBB_API_KEY", "").strip()

OWNER         = os.environ.get("OWNER", "AdultsArcBot")
OWNER_ID      = _int("OWNER_ID")
ADMIN_CHANNEL = _int("ADMIN_CHANNEL")

PORT          = os.environ.get("PORT", "5000")
DB_URI        = os.environ.get("DATABASE_URL", "").strip()
DB_NAME       = os.environ.get("DATABASE_NAME", "ALYA-ARC")

BAN_SUPPORT    = os.environ.get("BAN_SUPPORT", "https://t.me/AdultsArcBot")
TG_BOT_WORKERS = _int("TG_BOT_WORKERS", 20)

# Fallback shortener / verification token timings (used when per-bot values are not set)
SHORT_TOKEN_TTL   = _int("SHORT_TOKEN_TTL", 660)   # seconds a token stays valid
MIN_TOKEN_SECONDS = _int("MIN_TOKEN_SECONDS", 60)   # earliest a token may be redeemed

# main.py refuses to start while any of these is empty
REQUIRED_SETTINGS = {
    "APP_ID": APP_ID,
    "API_HASH": API_HASH,
    "OWNER_ID": OWNER_ID,
    "DATABASE_URL": DB_URI,
}


# ═══════════════════════════════════════════════════════════════════════
#  LOGGING
# ═══════════════════════════════════════════════════════════════════════
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s - %(levelname)s] - %(name)s - %(message)s",
    datefmt='%d-%b-%y %H:%M:%S',
    handlers=[logging.StreamHandler()]
)
logging.getLogger("pyrogram").setLevel(logging.WARNING)
logging.getLogger("apscheduler").setLevel(logging.WARNING)
logging.getLogger("aiohttp.access").setLevel(logging.WARNING)  # keeps UptimeRobot pings out of the logs


def LOGGER(name: str) -> logging.Logger:
    return logging.getLogger(name)
