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
    DB_URI, DB_NAME, LOGGER, BOTS, FSUB_BOTS,
)
from database.database import SS_BOTZ


class Bot(Client):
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
        self.LOGGER = LOGGER
        self.channel_id = channel_id
        self.bot_id = bot_id

        self.db = SS_BOTZ(DB_URI, DB_NAME, bot_id)

        # in-memory state
        self.pending = {}
        self.chat_data_cache = {}
        self.fallback_log = {}
        self.waiter = {}          # (chat_id, user_id) -> future
        self.rr = 0               # round-robin counter for FSUB_BOTS

    async def start(self):
        self.loop = asyncio.get_running_loop()
        await super().start()
        usr_bot_me = await self.get_me()
        self.uptime = datetime.now()
        self.set_parse_mode(ParseMode.HTML)
        self.username = usr_bot_me.username
        await self.db.ensure_indexes()

        self.LOGGER(__name__).info(
            f"[{self.bot_id}] Bot @{self.username} running."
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
        try:
            await super().stop()
            self.LOGGER(__name__).info(f"[{self.bot_id}] Bot stopped.")
        except Exception as e:
            self.LOGGER(__name__).debug(f"[{self.bot_id}] stop ignored: {e}")
