# database/database.py
import time
import logging

from database.mongo import get_client
from config import (
    DB_URI, DB_NAME, _DEFAULTS, MEDIA_KEYS, TEXT_KEYS,
    SHORT_TOKEN_TTL, MIN_TOKEN_SECONDS,
)


DEFAULT_AUTO_DELETE_TIMER = 300
DEFAULT_FS_EXPIRY_TIMER   = 600

# Settings/admins/fsub docs are cached in memory for this many seconds.
# Every write through this class clears the cache immediately.
CACHE_TTL = 30

_REGISTRY = {}   # bot_id -> SS_BOTZ  (so /fsettings writes hit the live cache)


def get_db(bot_id: str):
    db = _REGISTRY.get(bot_id)
    if db is None:
        db = SS_BOTZ(DB_URI, DB_NAME, bot_id)
    return db


# ═══════════════════════════════════════════════════════════════════════
#  MAIN DB CLASS  (per-bot — pass bot_id at construction)
# ═══════════════════════════════════════════════════════════════════════
class SS_BOTZ:

    def __init__(self, DB_URI, DB_NAME, bot_id: str):
        self.dbclient = get_client()            # shared client
        self.database = self.dbclient[DB_NAME]
        self.bot_id = bot_id

        self.user_data              = self.database[f'users_{bot_id}']
        self.banned_user_data       = self.database[f'banned_user_{bot_id}']
        self.rqst_fsub_Channel_data = self.database[f'request_fsub_{bot_id}']
        self.bot_stgs               = self.database[f'bot_settings_{bot_id}']
        self.autodel                = self.database[f'autodel_{bot_id}']

        self._cache = {}
        _REGISTRY[bot_id] = self

    async def ensure_indexes(self):
        try:
            await self.autodel.create_index("due")
        except Exception as e:
            logging.warning(f"[{self.bot_id}] index error: {e}")

    # ═════════════════════════════════════════════════════════════════
    #  CACHE + INTERNAL HELPERS
    # ═════════════════════════════════════════════════════════════════
    async def _cached(self, doc_id: str):
        now = time.monotonic()
        hit = self._cache.get(doc_id)
        if hit and now - hit[0] < CACHE_TTL:
            return hit[1]
        doc = await self.bot_stgs.find_one({"_id": doc_id})
        self._cache[doc_id] = (now, doc)
        return doc

    def _invalidate(self):
        self._cache.clear()

    async def _get_settings(self) -> dict:
        return await self._cached("bot_settings") or {}

    async def _set_settings(self, patch: dict):
        await self.bot_stgs.update_one(
            {"_id": "bot_settings"}, {"$set": patch}, upsert=True,
        )
        self._invalidate()



    # ═════════════════════════════════════════════════════════════════
    #  USER DATA
    # ═════════════════════════════════════════════════════════════════
    async def present_user(self, user_id: int):
        return bool(await self.user_data.find_one({'_id': user_id}, {'_id': 1}))

    async def add_user(self, user_id: int):
        await self.user_data.insert_one({'_id': user_id})

    async def full_userbase(self):
        docs = await self.user_data.find({}, {'_id': 1}).to_list(length=None)
        return [d['_id'] for d in docs]

    async def del_user(self, user_id: int):
        await self.user_data.delete_one({'_id': user_id})


    # ═════════════════════════════════════════════════════════════════
    #  ADMINS
    # ═════════════════════════════════════════════════════════════════
    async def get_all_admins(self):
        doc = await self._cached("admins")
        return list(doc.get("ids", [])) if doc else []

    async def admin_exist(self, admin_id: int):
        return admin_id in await self.get_all_admins()

    async def add_admin(self, admin_id: int):
        await self.bot_stgs.update_one(
            {"_id": "admins"}, {"$addToSet": {"ids": int(admin_id)}}, upsert=True,
        )
        self._invalidate()

    async def del_admin(self, admin_id: int):
        await self.bot_stgs.update_one(
            {"_id": "admins"}, {"$pull": {"ids": int(admin_id)}},
        )
        self._invalidate()

    # ═════════════════════════════════════════════════════════════════
    #  BANNED USERS
    # ═════════════════════════════════════════════════════════════════
    async def ban_user_exist(self, user_id: int):
        return bool(await self.banned_user_data.find_one({'_id': user_id}, {'_id': 1}))

    async def add_ban_user(self, user_id: int):
        if not await self.ban_user_exist(user_id):
            await self.banned_user_data.insert_one({'_id': user_id})

    async def del_ban_user(self, user_id: int):
        if await self.ban_user_exist(user_id):
            await self.banned_user_data.delete_one({'_id': user_id})

    async def get_ban_users(self):
        docs = await self.banned_user_data.find({}, {'_id': 1}).to_list(length=None)
        return [d['_id'] for d in docs]

    # ═════════════════════════════════════════════════════════════════
    #  FORCE-SUB CHANNELS
    # ═════════════════════════════════════════════════════════════════
    async def show_channels(self):
        doc = await self._cached("fsub")
        return [c["_id"] for c in doc.get("channels", [])] if doc else []

    async def channel_exist(self, channel_id: int):
        return int(channel_id) in await self.show_channels()

    async def add_channel(self, channel_id: int):
        channel_id = int(channel_id)
        if await self.channel_exist(channel_id):
            return
        await self.bot_stgs.update_one(
            {"_id": "fsub"},
            {"$addToSet": {"channels": {"_id": channel_id, "mode": "off"}}},
            upsert=True,
        )
        self._invalidate()

    async def rem_channel(self, channel_id: int):
        await self.bot_stgs.update_one(
            {"_id": "fsub"},
            {"$pull": {"channels": {"_id": int(channel_id)}}},
        )
        self._invalidate()

    async def get_channel_mode(self, channel_id: int):
        doc = await self._cached("fsub")
        if not doc:
            return "off"
        for c in doc.get("channels", []):
            if c.get("_id") == int(channel_id):
                return c.get("mode", "off")
        return "off"

    async def set_channel_mode(self, channel_id: int, mode: str):
        await self.bot_stgs.update_one(
            {"_id": "fsub", "channels._id": int(channel_id)},
            {"$set": {"channels.$[el].mode": mode}},
            array_filters=[{"el._id": int(channel_id)}],
        )
        self._invalidate()

    async def get_fsub_stats(self):
        doc = await self._cached("fsub")
        if not doc:
            return {"total": 0, "enabled": 0, "disabled": 0}
        channels = doc.get("channels", [])
        enabled = sum(1 for c in channels if c.get("mode") == "on")
        return {
            "total": len(channels),
            "enabled": enabled,
            "disabled": len(channels) - enabled,
        }

    # request sub
    async def req_user(self, channel_id: int, user_id: int):
        try:
            await self.rqst_fsub_Channel_data.update_one(
                {'_id': int(channel_id)},
                {'$addToSet': {'user_ids': int(user_id)}},
                upsert=True,
            )
        except Exception as e:
            print(f"[DB ERROR] req_user: {e}")

    async def del_req_user(self, channel_id: int, user_id: int):
        await self.rqst_fsub_Channel_data.update_one(
            {'_id': int(channel_id)}, {'$pull': {'user_ids': int(user_id)}},
        )

    async def req_user_exist(self, channel_id: int, user_id: int):
        try:
            found = await self.rqst_fsub_Channel_data.find_one({
                '_id': int(channel_id), 'user_ids': int(user_id),
            }, {'_id': 1})
            return bool(found)
        except Exception as e:
            print(f"[DB ERROR] req_user_exist: {e}")
            return False

    async def reqChannel_exist(self, channel_id: int):
        return await self.channel_exist(channel_id)

    # ═════════════════════════════════════════════════════════════════
    #  TIMERS  (auto-delete + fsub expiry)
    # ═════════════════════════════════════════════════════════════════
    async def set_del_timer(self, value: int):
        value = int(value)
        patch = {"del_timer": value}
        if value > 0:
            patch["del_timer_saved"] = value
        await self._set_settings(patch)

    async def get_del_timer(self):
        doc = await self._get_settings()
        return int(doc.get("del_timer", 0))

    async def get_del_timer_saved(self):
        doc = await self._get_settings()
        return int(doc.get("del_timer_saved", DEFAULT_AUTO_DELETE_TIMER))

    async def get_auto_delete_status(self):
        return (await self.get_del_timer()) > 0

    async def toggle_auto_delete(self, enable: bool):
        if enable:
            saved = await self.get_del_timer_saved()
            await self._set_settings({"del_timer": saved})
        else:
            cur = await self.get_del_timer()
            patch = {"del_timer": 0}
            if cur > 0:
                patch["del_timer_saved"] = cur
            await self._set_settings(patch)

    async def set_fs_timer(self, value: int):
        value = int(value)
        patch = {"forcesub_exp": value}
        if value > 0:
            patch["forcesub_exp_saved"] = value
        await self._set_settings(patch)

    async def get_fs_timer(self):
        doc = await self._get_settings()
        return int(doc.get("forcesub_exp", 0))

    async def get_fs_timer_saved(self):
        doc = await self._get_settings()
        return int(doc.get("forcesub_exp_saved", DEFAULT_FS_EXPIRY_TIMER))

    async def toggle_fs_timer(self, enable: bool):
        if enable:
            saved = await self.get_fs_timer_saved()
            await self._set_settings({"forcesub_exp": saved})
        else:
            cur = await self.get_fs_timer()
            patch = {"forcesub_exp": 0}
            if cur > 0:
                patch["forcesub_exp_saved"] = cur
            await self._set_settings(patch)

    # ═════════════════════════════════════════════════════════════════
    #  AUTO-DELETE QUEUE  (persisted — survives restarts / sleep)
    # ═════════════════════════════════════════════════════════════════
    async def add_autodel(self, chat_id: int, ids: list, delay: int):
        await self.autodel.insert_one({
            "chat_id": int(chat_id),
            "ids": [int(i) for i in ids],
            "due": time.time() + int(delay),
        })

    async def pop_due_autodel(self, limit: int = 100):
        docs = await self.autodel.find(
            {"due": {"$lte": time.time()}}
        ).limit(limit).to_list(length=limit)
        if docs:
            await self.autodel.delete_many({"_id": {"$in": [d["_id"] for d in docs]}})
        return docs

