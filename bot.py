# bot.py
import asyncio
import time
import pyromod.listen
import pytz
from datetime import datetime
from pyrogram import Client
from pyrogram.enums import ParseMode

from config import (
    APP_ID, API_HASH, TG_BOT_WORKERS, OWNER_ID,
    DB_URI, DB_NAME, LOGGER, BOTS, _DEFAULTS,
    SHORT_TOKEN_TTL, MIN_TOKEN_SECONDS,
)
from database.database import SS_BOTZ
from database.db_premium import PremiumDB
from database.shortlinks import ShortLinkDB


name = """
 BY SS BOTZ
"""


def get_indian_time():
    """Returns the current time in IST."""
    ist = pytz.timezone("Asia/Kolkata")
    return datetime.now(ist)


class Bot(Client):
    # H3: shared registry populated by main.py after all bots start
    _ALL_BOTS = []

    def __init__(self, token: str, channel_id: int, bot_id: str):
        super().__init__(
            name=f"bot_{bot_id}",
            api_hash=API_HASH,
            api_id=APP_ID,
            plugins={"root": "plugins"},
            workers=TG_BOT_WORKERS,
            bot_token=token,
        )
        self.LOGGER   = LOGGER
        self.channel_id = channel_id
        self.bot_id   = bot_id

        # Per-bot DB instances (they share ONE Mongo client)
        self.db   = SS_BOTZ(DB_URI, DB_NAME, bot_id)
        self.prem = PremiumDB(DB_URI, DB_NAME, bot_id)
        self.sl   = ShortLinkDB(bot_id, DB_NAME)        # shortener tokens

        # Per-bot in-memory state
        self.pending          = {}
        self.request_log      = {}
        self.chat_data_cache  = {}
        self.photo_cache      = {}   # local path/url -> Telegram file_id
        self.waiters          = {}   # (chat_id, user_id) -> (future, filter)
        self.fallback_log     = {}

        cfg = next((c for c in BOTS if c["bot_id"] == bot_id), {})
        self._cfg = cfg

    # ═════════════════════════════════════════════════════════════════
    #  DYNAMIC BRANDING & BYPASS HELPERS
    # ═════════════════════════════════════════════════════════════════
    async def get_bypass_cfg(self) -> dict:
        try:
            return await self.db.get_bypass_cfg()
        except Exception:
            return {
                "token_ttl": SHORT_TOKEN_TTL,
                "min_seconds": MIN_TOKEN_SECONDS,
            }

    async def resolve_media(self, key: str) -> tuple[str, str | None]:
        fallback = self._cfg.get(key) or _DEFAULTS.get(key, "")
        try:
            entry = await self.db.get_media_entry(key, fallback_default=fallback)
            return entry.get("mode", "default"), entry.get("value")
        except Exception:
            return ("default", fallback) if fallback else ("none", None)

    async def resolve_text(self, key: str) -> str:
        fallback = self._cfg.get(key) or _DEFAULTS.get(key, "")
        try:
            entry = await self.db.get_text_entry(key, fallback_default=fallback)
            val = entry.get("value")
            return val if val is not None else fallback
        except Exception:
            return fallback

    # ═════════════════════════════════════════════════════════════════
    #  BRANDING ACCESSORS (static fallback properties)
    # ═════════════════════════════════════════════════════════════════
    @property
    def start_pic(self):      return self._cfg.get("start_pic", "")
    @property
    def force_pic(self):      return self._cfg.get("force_pic", "")
    @property
    def shortener_pic(self):  return self._cfg.get("shortener_pic", "")
    @property
    def short_msg(self):      return self._cfg.get("short_msg", "")
    @property
    def non_short_msg(self):  return self._cfg.get("non_short_msg", "")
    @property
    def start_msg(self):      return self._cfg.get("start_msg", "")
    @property
    def force_msg(self):      return self._cfg.get("force_msg", "")
    @property
    def fallback_msg(self):   return self._cfg.get("fallback_msg", "")
    @property
    def about_txt(self):      return self._cfg.get("about_txt", "")
    @property
    def help_txt(self):       return self._cfg.get("help_txt", "")

    # ═════════════════════════════════════════════════════════════════
    #  LIFECYCLE
    # ═════════════════════════════════════════════════════════════════
    async def start(self):
        self.loop = asyncio.get_running_loop()
        await super().start()
        self.loop = asyncio.get_running_loop()
        usr_bot_me = await self.get_me()
        self.uptime = datetime.now()

        try:
            db_channel = await self.get_chat(self.channel_id)
            self.db_channel = db_channel
            # L8 FIX: just verify we can read the channel; don't post a test
            # message every restart (noise + permission requirement).
            _ = db_channel.id
        except Exception as e:
            self.LOGGER(__name__).warning(e)
            self.LOGGER(__name__).warning(
                f"[{self.bot_id}] Make Sure bot is Admin in DB Channel, "
                f"and Double check the CHANNEL_ID_<N> value. "
                f"Current Value: {self.channel_id}"
            )
            self.LOGGER(__name__).info("\nBot Stopped. Join https://t.me/SSbotz_Support")
            try:
                await super().stop()
            except Exception:
                pass
            raise RuntimeError(f"[{self.bot_id}] DB channel check failed") from e

        self.set_parse_mode(ParseMode.HTML)
        self.username = usr_bot_me.username

        await self.db.ensure_indexes()
        await self.sl.ensure_indexes()

        self.LOGGER(__name__).info(
            f"[{self.bot_id}] Bot @{self.username} running. "
            f"DB channel: {self.channel_id}"
        )

        try:
            await self.send_message(
                OWNER_ID,
                text=f"<b><blockquote> Bᴏᴛ @{self.username} Rᴇsᴛᴀʀᴛᴇᴅ "
                     f"(id={self.bot_id})</blockquote></b>"
            )
        except Exception:
            pass

    async def stop(self, *args):
        # L7 FIX: guard against double-stop (start() may have already stopped)
        try:
            await super().stop()
            self.LOGGER(__name__).info(f"[{self.bot_id}] Bot stopped.")
        except Exception as e:
            self.LOGGER(__name__).debug(f"[{self.bot_id}] stop ignored: {e}")
