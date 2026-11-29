# config.py
import os
from os import environ, getenv
import logging
from logging.handlers import RotatingFileHandler


# ═══════════════════════════════════════════════════════════════════════
#  PER-BOT CONFIG  (token, channel, branding — each bot unique)
# ═══════════════════════════════════════════════════════════════════════
BOTS = [
    {
        "bot_id":      "bot1",
        "token":       os.environ.get("TG_BOT_TOKEN_1", "7205161672:AAFb6nzlZCG7JozZfaJr7uld62npJSIqClk"),
        "channel_id":  int(os.environ.get("CHANNEL_ID_1", "-1002836652072")),

        "start_pic":     os.environ.get("START_PIC_1",  "img/start.png"),
        "force_pic":     os.environ.get("FORCE_PIC_1",  "img/fsub.png"),
        "shortener_pic": os.environ.get("SHORTENER_PIC_1", "img/shortner.jpg"),

        "short_msg":     os.environ.get(
            "SHORT_MSG_1",
            "<b>📊 ʜᴇʏ ʙʀᴏ/ꜱɪꜱ,\n\n‼️ ɢᴇᴛ ᴀʟʟ ꜰɪʟᴇꜱ ɪɴ ᴀ ꜱɪɴɢʟᴇ ʟɪɴᴋ ‼️\n\n"
            "⌯ ʏᴏᴜʀ ʟɪɴᴋ ɪꜱ ʀᴇᴀᴅʏ, ᴋɪɴᴅʟʏ ᴄʟɪᴄᴋ ᴏɴ ᴏᴘᴇɴ ʟɪɴᴋ ʙᴜᴛᴛᴏɴ..</b>"
        ),
        "non_short_msg": os.environ.get(
            "NON_SHORT_MSG_1",
            "⌯ ʏᴏᴜʀ ʟɪɴᴋ ɪꜱ ʀᴇᴀᴅʏ, ᴋɪɴᴅʟʏ ᴄʟɪᴄᴋ ᴏɴ ᴏᴘᴇɴ ʟɪɴᴋ ʙᴜᴛᴛᴏɴ.."
        ),
        "start_msg":     os.environ.get(
            "START_MSG_1",
            "<b>◈ ʜᴇʏ!!, {mention} ~\n\n"
            "<blockquote>ʟᴏᴠᴇ ᴄᴏʀɴ? ɪ ᴀᴍ ᴍᴀᴅᴇ ᴛᴏ ʜᴇʟᴘ ʏᴏᴜ "
            "ᴛᴏ ғɪɴᴅ ᴡʜᴀᴛ ʏᴏᴜ'ʀᴇ ʟᴏᴏᴋɪɴɢ ꜰᴏʀ.</blockquote></b>"
        ),
        "force_msg":     os.environ.get(
            "FORCE_MSG_1",
            "<blockquote>◈ ʜᴇʏ {mention} ×</blockquote>\n\n"
            "<b>ʏᴏᴜʀ ғɪʟᴇ ɪꜱ ʀᴇᴀᴅʏ ‼️ ʟᴏᴏᴋꜱ ʟɪᴋᴇ ʏᴏᴜ ʜᴀᴠᴇɴ'ᴛ "
            "ꜱᴜʙꜱᴄʀɪʙᴇᴅ ᴛᴏ ᴏᴜʀ ᴄʜᴀɴɴᴇʟꜱ ʏᴇᴛ, ꜱᴜʙꜱᴄʀɪʙᴇ ɴᴏᴡ "
            "ᴛᴏ ɢᴇᴛ ʏᴏᴜʀ ғɪʟᴇꜱ.</b>"
        ),
        "fallback_msg":  os.environ.get(
            "FALLBACK_MSG_1",
            "<b><blockquote>ғᴏʀ ᴍᴏʀᴇ ᴊᴏɪɴ - @AdultsArcBot</blockquote></b>"
        ),
        "about_txt":     os.environ.get(
            "ABOUT_TXT_1",
            "<b><i>ᴀʙᴏᴜᴛ ᴜs...\n\n"
            "‣ ᴍᴀᴅᴇ ғᴏʀ : @Adults_Arc\n"
            "‣ ᴏᴡɴᴇʀ : @AdultsArcBot\n"
            "‣ ᴘᴏᴡᴇʀᴇᴅ ʙʏ : @FP_Networks\n"
            "‣ ᴅᴇᴠᴇʟᴏᴘᴇʀ : @Adults_Arc\n\n"
            "ᴀᴅɪᴏs !!</i></b>"
        ),
        "help_txt":      os.environ.get(
            "HELP_TXT_1",
            "<b>📖 ʜᴇʟᴘ...\n\n"
            "• /start — start the bot\n"
            "• /profile — your premium status and plan\n"
            "• /request &lt;name&gt; — request content (premium only)\n"
            "• /help — this list</b>"
        ),
    },

    {
        "bot_id":      "bot2",
        "token":       os.environ.get("TG_BOT_TOKEN_2", "7802988016:AAE9GZsuCugjtmPQWCNNryL_LDdNNwsF0x0"),
        "channel_id":  int(os.environ.get("CHANNEL_ID_2", "-1002791276854")),

        "start_pic":     os.environ.get("START_PIC_2",  "img/start.png"),
        "force_pic":     os.environ.get("FORCE_PIC_2",  "img/fsub.png"),
        "shortener_pic": os.environ.get("SHORTENER_PIC_2", "img/shortner.jpg"),

        "short_msg":     os.environ.get(
            "SHORT_MSG_2",
            "<b>📊 ʜᴇʏ ʙʀᴏ/ꜱɪꜱ,\n\n‼️ ɢᴇᴛ ᴀʟʟ ꜰɪʟᴇꜱ ɪɴ ᴀ ꜱɪɴɢʟᴇ ʟɪɴᴋ ‼️\n\n"
            "⌯ ʏᴏᴜʀ ʟɪɴᴋ ɪꜱ ʀᴇᴀᴅʏ, ᴋɪɴᴅʟʏ ᴄʟɪᴄᴋ ᴏɴ ᴏᴘᴇɴ ʟɪɴᴋ ʙᴜᴛᴛᴏɴ..</b>"
        ),
        "non_short_msg": os.environ.get(
            "NON_SHORT_MSG_2",
            "⌯ ʏᴏᴜʀ ʟɪɴᴋ ɪꜱ ʀᴇᴀᴅʏ, ᴋɪɴᴅʟʏ ᴄʟɪᴄᴋ ᴏɴ ᴏᴘᴇɴ ʟɪɴᴋ ʙᴜᴛᴛᴏɴ.."
        ),
        "start_msg":     os.environ.get(
            "START_MSG_2",
            "<b>◈ ʜᴇʏ!!, {mention} ~\n\n"
            "<blockquote>ʟᴏᴠᴇ ᴄᴏʀɴ? ɪ ᴀᴍ ᴍᴀᴅᴇ ᴛᴏ ʜᴇʟᴘ ʏᴏᴜ "
            "ᴛᴏ ғɪɴᴅ ᴡʜᴀᴛ ʏᴏᴜ'ʀᴇ ʟᴏᴏᴋɪɴɢ ꜰᴏʀ.</blockquote></b>"
        ),
        "force_msg":     os.environ.get(
            "FORCE_MSG_2",
            "<blockquote>◈ ʜᴇʏ {mention} ×</blockquote>\n\n"
            "<b>ʏᴏᴜʀ ғɪʟᴇ ɪꜱ ʀᴇᴀᴅʏ ‼️ ʟᴏᴏᴋꜱ ʟɪᴋᴇ ʏᴏᴜ ʜᴀᴠᴇɴ'ᴛ "
            "ꜱᴜʙꜱᴄʀɪʙᴇᴅ ᴛᴏ ᴏᴜʀ ᴄʜᴀɴɴᴇʟꜱ ʏᴇᴛ, ꜱᴜʙꜱᴄʀɪʙᴇ ɴᴏᴡ "
            "ᴛᴏ ɢᴇᴛ ʏᴏᴜʀ ғɪʟᴇꜱ.</b>"
        ),
        "fallback_msg":  os.environ.get(
            "FALLBACK_MSG_2",
            "<b><blockquote>ғᴏʀ ᴍᴏʀᴇ ᴊᴏɪɴ - @AdultsArcBot</blockquote></b>"
        ),
        "about_txt":     os.environ.get(
            "ABOUT_TXT_2",
            "<b><i>ᴀʙᴏᴜᴛ ᴜs...\n\n"
            "‣ ᴍᴀᴅᴇ ғᴏʀ : @Adults_Arc\n"
            "‣ ᴏᴡɴᴇʀ : @AdultsArcBot\n"
            "‣ ᴘᴏᴡᴇʀᴇᴅ ʙʏ : @FP_Networks\n"
            "‣ ᴅᴇᴠᴇʟᴏᴘᴇʀ : @Adults_Arc\n\n"
            "ᴀᴅɪᴏs !!</i></b>"
        ),
        "help_txt":      os.environ.get(
            "HELP_TXT_2",
            "<b>📖 ʜᴇʟᴘ...\n\n"
            "• /start — start the bot\n"
            "• /profile — your premium status and plan\n"
            "• /request &lt;name&gt; — request content (premium only)\n"
            "• /help — this list</b>"
        ),
    },
]


# ═══════════════════════════════════════════════════════════════════════
#  SHARED CONFIG  (same for all bots — do not suffix)
# ═══════════════════════════════════════════════════════════════════════
APP_ID      = int(os.environ.get("APP_ID", "22928570"))
API_HASH    = os.environ.get("API_HASH", "60bb37bddecb48c27c3e86906a077603")

OWNER       = os.environ.get("OWNER", "AdultsArcBot")
OWNER_ID    = int(os.environ.get("OWNER_ID", "2010016480"))
ADMIN_CHANNEL = int(os.environ.get("ADMIN_CHANNEL", "-1002393231735"))

PORT        = os.environ.get("PORT", "8080")
DB_URI      = os.environ.get("DATABASE_URL",
              "mongodb+srv://aabaab:aabaab3333@33-cluster.9o0ih2t.mongodb.net/?retryWrites=true&w=majority&appName=33-Cluster")
DB_NAME     = os.environ.get("DATABASE_NAME", "ALYA-ARC")

BAN_SUPPORT    = os.environ.get("BAN_SUPPORT", "https://t.me/SSbotz_Support")
TG_BOT_WORKERS = int(os.environ.get("TG_BOT_WORKERS", "200"))


# ═══════════════════════════════════════════════════════════════════════
#  LOGGING
# ═══════════════════════════════════════════════════════════════════════
LOG_FILE_NAME = "filesharingbot.txt"

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s - %(levelname)s] - %(name)s - %(message)s",
    datefmt='%d-%b-%y %H:%M:%S',
    handlers=[
        RotatingFileHandler(
            LOG_FILE_NAME,
            maxBytes=50000000,
            backupCount=10
        ),
        logging.StreamHandler()
    ]
)
logging.getLogger("pyrogram").setLevel(logging.WARNING)


def LOGGER(name: str) -> logging.Logger:
    return logging.getLogger(name)
