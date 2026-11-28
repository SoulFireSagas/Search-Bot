import os
from os import environ,getenv
import logging
from logging.handlers import RotatingFileHandler

#--------------------------------------------
#Bot token @Botfather
TG_BOT_TOKEN = os.environ.get("TG_BOT_TOKEN", "7205161672:AAFb6nzlZCG7JozZfaJr7uld62npJSIqClk")
APP_ID = int(os.environ.get("APP_ID", "22928570")) #Your API ID from my.telegram.org
API_HASH = os.environ.get("API_HASH", "60bb37bddecb48c27c3e86906a077603") #Your API Hash from my.telegram.org
#--------------------------------------------

CHANNEL_ID = int(os.environ.get("CHANNEL_ID", "-1002836652072")) #Your db channel Id
ADMIN_CHANNEL = int(os.environ.get("ADMIN_CHANNEL", "-1002393231735"))
OWNER = os.environ.get("OWNER", "AdultsArcBot") # Owner username without @
OWNER_ID = int(os.environ.get("OWNER_ID", "2010016480")) # Owner id
#--------------------------------------------
PORT = os.environ.get("PORT", "8080")
#--------------------------------------------
DB_URI = os.environ.get("DATABASE_URL", "mongodb+srv://aabaab:aabaab3333@33-cluster.9o0ih2t.mongodb.net/?retryWrites=true&w=majority&appName=33-Cluster")
DB_NAME = os.environ.get("DATABASE_NAME", 'ALYA-ARC')
#--------------------------------------------
#FSUB_LINK_EXPIRY = int(os.getenv("FSUB_LINK_EXPIRY", "300"))  # 0 means no expiry # seconds
BAN_SUPPORT = os.environ.get("BAN_SUPPORT", "https://t.me/SSbotz_Support")
TG_BOT_WORKERS = int(os.environ.get("TG_BOT_WORKERS", "200"))
#--------------------------------------------
START_PIC = os.environ.get("START_PIC", "img/start.jpg")
FORCE_PIC = os.environ.get("FORCE_PIC", "img/fsub.jpg")
HELP_PIC = os.environ.get("HELP_PIC", "img/help.jpg")
FS_PIC = os.environ.get("FS_PIC", "img/fsub.jpg")

#--------------------------------------------
SHORT_MSG = "<b>📊 ʜᴇʏ ʙʀᴏ/sɪs,\n\n‼️ ɢᴇᴛ ᴀʟʟ ꜰɪʟᴇꜱ ɪɴ ᴀ ꜱɪɴɢʟᴇ ʟɪɴᴋ ‼️\n\n⌯ ʏᴏᴜʀ ʟɪɴᴋ ɪꜱ ʀᴇᴀᴅʏ, ᴋɪɴᴅʟʏ ᴄʟɪᴄᴋ ᴏɴ ᴏᴘᴇɴ ʟɪɴᴋ ʙᴜᴛᴛᴏɴ..</b>"
NON_SHORT_MSG = '⌯ ʏᴏᴜʀ ʟɪɴᴋ ɪꜱ ʀᴇᴀᴅʏ, ᴋɪɴᴅʟʏ ᴄʟɪᴄᴋ ᴏɴ ᴏᴘᴇɴ ʟɪɴᴋ ʙᴜᴛᴛᴏɴ..'
SHORTENER_PIC = os.environ.get("SHORTENER_PIC", "img/shortner.jpg")

#--------------------------------------------
START_MSG = os.environ.get("START_MESSAGE", "<b>◈ ʜᴇʏ!!, {mention} ~\n\n<blockquote>ʟᴏᴠᴇ ᴄᴏʀɴ? ɪ ᴀᴍ ᴍᴀᴅᴇ ᴛᴏ ʜᴇʟᴘ ʏᴏᴜ ᴛᴏ ғɪɴᴅ ᴡʜᴀᴛ ʏᴏᴜ'ʀᴇ ʟᴏᴏᴋɪɴɢ ꜰᴏʀ.</blockquote></b>")
FORCE_MSG = os.environ.get("FORCE_SUB_MESSAGE", "<blockquote>◈ ʜᴇʏ {mention} ×</blockquote>\n\n<b>ʏᴏᴜʀ ғɪʟᴇ ɪs ʀᴇᴀᴅʏ ‼️ ʟᴏᴏᴋs ʟɪᴋᴇ ʏᴏᴜ ʜᴀᴠᴇɴ'ᴛ sᴜʙsᴄʀɪʙᴇᴅ ᴛᴏ ᴏᴜʀ ᴄʜᴀɴɴᴇʟs ʏᴇᴛ, sᴜʙsᴄʀɪʙᴇ ɴᴏᴡ ᴛᴏ ɢᴇᴛ ʏᴏᴜʀ ғɪʟᴇs.</b>")
FALLBACK_MSG = os.environ.get("FALLBACK_MSG", "<b><blockquote>ғᴏʀ ᴍᴏʀᴇ ᴊᴏɪɴ - @AdultsArcBot</blockquote></b>")

ABOUT_TXT = (
    "<b><i>ᴀʙᴏᴜᴛ ᴜs...\n\n"
    "‣ ᴍᴀᴅᴇ ғᴏʀ : @Adults_Arc\n"
    "‣ ᴏᴡɴᴇʀ : @AdultsArcBot\n"
    "‣ ᴘᴏᴡᴇʀᴇᴅ ʙʏ : @FP_Networks\n"
    "‣ ᴅᴇᴠᴇʟᴏᴘᴇʀ : @Adults_Arc\n\n"
    "ᴀᴅɪᴏs !!</i></b>"
)

HELP_TXT = (
    "<b>📖 ʜᴇʟᴘ...\n\n"
    "• /start — start the bot\n"
    "• /profile — your premium status and plan\n"
    "• /request &lt;name&gt; — request content (premium only)\n"
    "• /help — this list</b>"
)
#--------------------------------------------
BOT_STATS_TEXT = "<b>BOT UPTIME</b>\n{uptime}"
USER_REPLY_TEXT = "ʙᴀᴋᴋᴀ ! ʏᴏᴜ ᴀʀᴇ ɴᴏᴛ ᴍʏ ꜱᴇɴᴘᴀɪ!!"

#==========================(BUY PREMIUM)====================#

OWNER_TAG = os.environ.get("OWNER_TAG", "AdultsArcBot")
#UPI_ID = os.environ.get("UPI_ID", "san-shne@axl")
#QR_PIC = os.environ.get("QR_PIC", "http://postimg.cc/BjnSpHpt")
SCREENSHOT_URL = os.environ.get("SCREENSHOT_URL", f"t.me/AdultsArcBot")
PREMIUM_URL = os.environ.get("PREMIUM_URL", f"t.me/AdultsArcBot")
#--------------------------------------------

PREMIUM_TXT = """👋 ʜɪ ʙʀᴏ ᴏʀ sɪs

<blockquotes>🎁 ᴘʀᴇᴍɪᴜᴍ ғᴇᴀᴛᴜʀᴇ ʙᴇɴᴇғɪᴛs:</blockquotes>

<blockquote>›› ɴᴏ ɴᴇᴇᴅ ᴛᴏ ᴏᴘᴇɴ ʟɪɴᴋꜱ
❏ ɢᴇᴛ ᴅɪʀᴇᴄᴛ ғɪʟᴇs
›› ᴀᴅ-ғʀᴇᴇ ᴇxᴘᴇʀɪᴇɴᴄᴇ
❏ ᴜɴʟɪᴍɪᴛᴇᴅ ᴀᴅᴜʟᴛ ᴄᴏɴᴛᴇɴᴛ
›› ꜰᴜʟʟ ᴀᴅᴍɪɴ sᴜᴘᴘᴏʀᴛ
❏ ʀᴇǫᴜᴇsᴛ ᴡɪʟʟ ʙᴇ ᴄᴏᴍᴘʟᴇᴛᴇᴅ ɪɴ 𝟷ʜ [ ɪꜰ ᴀᴠᴀɪʟᴀʙʟᴇ ]</blockquote>

›› ᴄʜᴇᴄᴋᴏᴜᴛ ᴘʀᴇᴍɪᴜᴍ ᴘʟᴀɴs ᴘʀɪᴄᴇs: <b><a href=https://t.me/Premium_Arc/5>ᴄʟɪᴄᴋ ʜᴇʀᴇ</a></b>

<u>‼️ ᴀғᴛᴇʀ sᴇɴᴅɪɴɢ ᴀ sᴄʀᴇᴇɴsʜᴏᴛ ᴘʟᴇᴀsᴇ ɢɪᴠᴇ ᴜs sᴏᴍᴇ ᴛɪᴍᴇ ᴛᴏ ᴀᴅᴅ ʏᴏᴜ ɪɴ ᴛʜᴇ ᴘʀᴇᴍɪᴜᴍ ʟɪsᴛ.</u>"""

#===================(END)========================#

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
   
