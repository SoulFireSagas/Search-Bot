# config.py
import os
import logging


def _int(name: str, default: int = 0) -> int:
    try:
        return int(os.environ.get(name, "").strip())
    except ValueError:
        return default


# ═══════════════════════════════════════════════════════════════════════
#  BOTS  — bot1 … botN, read from TG_BOT_TOKEN_N / CHANNEL_ID_N
# ═══════════════════════════════════════════════════════════════════════
def _bot_cfg(n: int) -> dict:
    return {
        "bot_id":     f"bot{n}",
        "token":      os.environ.get(f"TG_BOT_TOKEN_{n}", "").strip(),
        "channel_id": _int(f"CHANNEL_ID_{n}"),
    }


MAX_BOTS = _int("MAX_BOTS", 10)
BOTS = [c for c in (_bot_cfg(n) for n in range(1, MAX_BOTS + 1)) if c["token"]]


# ═══════════════════════════════════════════════════════════════════════
#  SHARED CONFIG
# ═══════════════════════════════════════════════════════════════════════
APP_ID        = _int("APP_ID")
API_HASH      = os.environ.get("API_HASH", "").strip()
OWNER         = os.environ.get("OWNER", "Admin")
OWNER_ID      = _int("OWNER_ID")

PORT          = os.environ.get("PORT", "5000")
DB_URI        = os.environ.get("DATABASE_URL", "").strip()
DB_NAME       = os.environ.get("DATABASE_NAME", "search_bot")
TG_BOT_WORKERS = _int("TG_BOT_WORKERS", 20)


# ═══════════════════════════════════════════════════════════════════════
#  COMMON PICS & TEXTS (env — same for all bots)
# ═══════════════════════════════════════════════════════════════════════
START_PIC = os.environ.get("START_PIC", "img/start.png")
FORCE_PIC = os.environ.get("FORCE_PIC", "img/fsub.png")

START_MSG = os.environ.get(
    "START_MSG",
    "<b>◈ ʜᴇʏ!!, {mention} ~\n\n"
    "<blockquote>ʟᴏᴠᴇ ᴄᴏʀɴ? ɪ ᴀᴍ ᴍᴀᴅᴇ ᴛᴏ ʜᴇʟᴘ ʏᴏᴜ "
    "ᴛᴏ ғɪɴᴅ ᴡʜᴀᴛ ʏᴏᴜ'ʀᴇ ʟᴏᴏᴋɪɴɢ ꜰᴏʀ.</blockquote></b>",
)
FORCE_MSG = os.environ.get(
    "FORCE_MSG",
    "<blockquote>◈ ʜᴇʏ {mention} ×</blockquote>\n\n"
    "<b>ʏᴏᴜʀ ғɪʟᴇ ɪꜱ ʀᴇᴀᴅʏ ‼️ ʟᴏᴏᴋꜱ ʟɪᴋᴇ ʏᴏᴜ ʜᴀᴠᴇɴ'ᴛ "
    "ꜱᴜʙꜱᴄʀɪʙᴇᴅ ᴛᴏ ᴏᴜʀ ᴄʜᴀɴɴᴇʟꜱ ʏᴇᴛ, ꜱᴜʙꜱᴄʀɪʙᴇ ɴᴏᴡ "
    "ᴛᴏ ɢᴇᴛ ʏᴏᴜʀ ғɪʟᴇꜱ.</b>",
)
FALLBACK_MSG = os.environ.get(
    "FALLBACK_MSG",
    "<b><blockquote>ғᴏʀ ᴍᴏʀᴇ ɪɴꜰᴏ ᴊᴏɪɴ - @YourChannel</blockquote></b>",
)
ABOUT_TXT = os.environ.get("ABOUT_TXT", "<b>ᴀʙᴏᴜᴛ ᴜs…</b>")
HELP_TXT  = os.environ.get(
    "HELP_TXT",
    "<b>📖 ʜᴇʟᴘ\n\n• /start — start the bot\n• /search &lt;query&gt; — search files\n"
    "• /help — this list</b>",
)
BAN_SUPPORT = os.environ.get("BAN_SUPPORT", "https://t.me/YourSupport")


# ═══════════════════════════════════════════════════════════════════════
#  SEARCH INDEX (shared file DB — read-only)
# ═══════════════════════════════════════════════════════════════════════
FILE_URIS = []
for i in range(1, 11):
    uri = os.environ.get(f"FILE_URI_{i}", "").strip()
    if uri:
        FILE_URIS.append(uri)
FILE_DB_NAME = os.environ.get("FILE_DB_NAME", "index_bot").strip()
FILE_COLLECTION_NAME = os.environ.get("FILE_COLLECTION_NAME", "indexed_files").strip()

# These are defaults — the actual values come from per-bot DB settings.
MAX_BTN_DEFAULT   = _int("MAX_BTN", 10)
DEL_TIME_DEFAULT  = _int("DEL_TIME", 300)

LANGUAGES = [x.strip() for x in os.environ.get("LANGUAGES", "").split(",") if x.strip()]
QUALITY   = [x.strip() for x in os.environ.get("QUALITY", "").split(",") if x.strip()]

# Fallback fsub bot list (used only if DB has none)
FSUB_BOTS = [x.strip() for x in os.environ.get("FSUB_BOTS", "").split(",") if x.strip()]


# ═══════════════════════════════════════════════════════════════════════
#  REQUIRED SETTINGS
# ═══════════════════════════════════════════════════════════════════════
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
logging.getLogger("aiohttp.access").setLevel(logging.WARNING)


def LOGGER(name: str) -> logging.Logger:
    return logging.getLogger(name)
