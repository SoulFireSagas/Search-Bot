import motor
import motor.motor_asyncio
import pymongo
import logging
from datetime import datetime, timedelta

from config import DB_URI, DB_NAME

logging.basicConfig(level=logging.INFO)

# ═══════════════════════════════════════════════════════════════════════
#  DEFAULTS — used when a field is missing from bot_settings
# ═══════════════════════════════════════════════════════════════════════
default_verify = {
    'is_verified': False,
    'verified_time': 0,
    'verify_token': "",
    'link': "",
}

DEFAULT_AUTO_DELETE_TIMER = 300   # used when re-enabling after OFF


def new_user(id):
    return {
        '_id': id,
        'verify_status': {
            'is_verified': False,
            'verified_time': "",
            'verify_token': "",
            'link': "",
        },
    }


# ═══════════════════════════════════════════════════════════════════════
#  MAIN DB CLASS
# ═══════════════════════════════════════════════════════════════════════
class SS_BOTZ:

    def __init__(self, DB_URI, DB_NAME):
        self.dbclient = motor.motor_asyncio.AsyncIOMotorClient(DB_URI)
        self.database = self.dbclient[DB_NAME]

        # ── Per-user / per-row collections ──────────────────────────
        self.user_data              = self.database['users']
        self.count_data             = self.database['count']           # was 'sex'
        self.banned_user_data       = self.database['banned_user']
        self.rqst_fsub_Channel_data = self.database['request_forcesub_channel']
        # premium-users is managed by db_premium.py (separate module)

        # ── Single-collection, 3 documents ──────────────────────────
        self.bot_stgs               = self.database['bot_stgs']
        # docs: {"_id": "bot_settings"}, {"_id": "admins"}, {"_id": "fsub"}

    # ═════════════════════════════════════════════════════════════════
    #  INTERNAL HELPERS
    # ═════════════════════════════════════════════════════════════════
    async def _get_settings(self) -> dict:
        """Fetch the singleton settings doc (empty dict if missing)."""
        return await self.bot_stgs.find_one({"_id": "bot_settings"}) or {}

    async def _set_settings(self, patch: dict):
        """Patch the singleton settings doc with $set, upserting if needed."""
        await self.bot_stgs.update_one(
            {"_id": "bot_settings"},
            {"$set": patch},
            upsert=True,
        )


    # ═════════════════════════════════════════════════════════════════
    #  USER DATA
    # ═════════════════════════════════════════════════════════════════
    async def present_user(self, user_id: int):
        found = await self.user_data.find_one({'_id': user_id})
        return bool(found)

    async def add_user(self, user_id: int):
        await self.user_data.insert_one({'_id': user_id})
        return

    async def full_userbase(self):
        user_docs = await self.user_data.find().to_list(length=None)
        return [doc['_id'] for doc in user_docs]

    async def del_user(self, user_id: int):
        await self.user_data.delete_one({'_id': user_id})
        return


    # ═════════════════════════════════════════════════════════════════
    #  VERIFY COUNT  (collection: 'count', was 'sex')
    # ═════════════════════════════════════════════════════════════════
    async def set_verify_count(self, user_id: int, count: int):
        await self.count_data.update_one(
            {'_id': user_id}, {'$set': {'verify_count': count}}, upsert=True
        )

    async def get_verify_count(self, user_id: int):
        user = await self.count_data.find_one({'_id': user_id})
        return user.get('verify_count', 0) if user else 0

    async def reset_all_verify_counts(self):
        await self.count_data.update_many({}, {'$set': {'verify_count': 0}})

    async def get_total_verify_count(self):
        pipeline = [{"$group": {"_id": None, "total": {"$sum": "$verify_count"}}}]
        result = await self.count_data.aggregate(pipeline).to_list(length=1)
        return result[0]["total"] if result else 0


    # ═════════════════════════════════════════════════════════════════
    #  ADMINS  (bot_stgs : _id = "admins")
    # ═════════════════════════════════════════════════════════════════
    async def get_all_admins(self):
        doc = await self.bot_stgs.find_one({"_id": "admins"})
        return doc.get("ids", []) if doc else []

    async def admin_exist(self, admin_id: int):
        return admin_id in await self.get_all_admins()

    async def add_admin(self, admin_id: int):
        # $addToSet is atomic + idempotent
        await self.bot_stgs.update_one(
            {"_id": "admins"},
            {"$addToSet": {"ids": int(admin_id)}},
            upsert=True,
        )

    async def del_admin(self, admin_id: int):
        await self.bot_stgs.update_one(
            {"_id": "admins"},
            {"$pull": {"ids": int(admin_id)}},
        )


    # ═════════════════════════════════════════════════════════════════
    #  BANNED USERS  (collection: 'banned_user')
    # ═════════════════════════════════════════════════════════════════
    async def ban_user_exist(self, user_id: int):
        found = await self.banned_user_data.find_one({'_id': user_id})
        return bool(found)

    async def add_ban_user(self, user_id: int):
        if not await self.ban_user_exist(user_id):
            await self.banned_user_data.insert_one({'_id': user_id})

    async def del_ban_user(self, user_id: int):
        if await self.ban_user_exist(user_id):
            await self.banned_user_data.delete_one({'_id': user_id})

    async def get_ban_users(self):
        docs = await self.banned_user_data.find().to_list(length=None)
        return [doc['_id'] for doc in docs]


    # ═════════════════════════════════════════════════════════════════
    #  FORCE-SUB CHANNELS  (bot_stgs : _id = "fsub")
    #  Doc shape: { "_id": "fsub", "channels": [ {_id: int, mode: str}, ... ] }
    # ═════════════════════════════════════════════════════════════════
    async def show_channels(self):
        doc = await self.bot_stgs.find_one({"_id": "fsub"})
        return [c["_id"] for c in doc.get("channels", [])] if doc else []

    async def channel_exist(self, channel_id: int):
        return int(channel_id) in await self.show_channels()

    async def add_channel(self, channel_id: int):
        channel_id = int(channel_id)
        if await self.channel_exist(channel_id):
            return
        # $addToSet on array of objects works if the exact object doesn't exist.
        # To be idempotent by _id only, use $push with $ne filter — but since we
        # check channel_exist first, $addToSet is safe here.
        await self.bot_stgs.update_one(
            {"_id": "fsub"},
            {"$addToSet": {"channels": {"_id": channel_id, "mode": "off"}}},
            upsert=True,
        )

    async def rem_channel(self, channel_id: int):
        await self.bot_stgs.update_one(
            {"_id": "fsub"},
            {"$pull": {"channels": {"_id": int(channel_id)}}},
        )

    async def get_channel_mode(self, channel_id: int):
        doc = await self.bot_stgs.find_one({"_id": "fsub"})
        if not doc:
            return "off"
        for c in doc.get("channels", []):
            if c.get("_id") == int(channel_id):
                return c.get("mode", "off")
        return "off"

    async def set_channel_mode(self, channel_id: int, mode: str):
        """Atomic $set on one array element via arrayFilters."""
        await self.bot_stgs.update_one(
            {"_id": "fsub", "channels._id": int(channel_id)},
            {"$set": {"channels.$[el].mode": mode}},
            array_filters=[{"el._id": int(channel_id)}],
            upsert=False,
        )

    async def get_fsub_stats(self):
        doc = await self.bot_stgs.find_one({"_id": "fsub"})
        if not doc:
            return {"total": 0, "enabled": 0, "disabled": 0}
        channels = doc.get("channels", [])
        enabled = sum(1 for c in channels if c.get("mode") == "on")
        return {
            "total": len(channels),
            "enabled": enabled,
            "disabled": len(channels) - enabled,
        }

    # REQUEST FORCE-SUB — users who sent join-request per channel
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
            {'_id': int(channel_id)},
            {'$pull': {'user_ids': int(user_id)}},
        )

    async def req_user_exist(self, channel_id: int, user_id: int):
        try:
            found = await self.rqst_fsub_Channel_data.find_one({
                '_id': int(channel_id),
                'user_ids': int(user_id),
            })
            return bool(found)
        except Exception as e:
            print(f"[DB ERROR] req_user_exist: {e}")
            return False

    async def reqChannel_exist(self, channel_id: int):
        return int(channel_id) in await self.show_channels()


    # ═════════════════════════════════════════════════════════════════
    #  TIMERS
    # ═════════════════════════════════════════════════════════════════
    async def set_del_timer(self, value: int):
        """Auto-delete timer for delivered files (seconds). 0 = disabled."""
        await self._set_settings({"del_timer": int(value)})

    async def get_del_timer(self):
        """Returns 0 if never set (= auto-delete OFF)."""
        doc = await self._get_settings()
        return int(doc.get("del_timer", 0))

    async def get_auto_delete_status(self):
        return (await self.get_del_timer()) > 0

    async def toggle_auto_delete(self, enable: bool):
        """ON: restore configured value or DEFAULT_AUTO_DELETE_TIMER. OFF: set 0."""
        current = await self.get_del_timer()
        if enable:
            new = current if current > 0 else DEFAULT_AUTO_DELETE_TIMER
        else:
            new = 0
        await self.set_del_timer(new)

    async def set_fs_timer(self, value: int):
        """Invite-link expiry for force-sub channels (seconds). 0 = never expire."""
        await self._set_settings({"forcesub_exp": int(value)})

    async def get_fs_timer(self):
        doc = await self._get_settings()
        return int(doc.get("forcesub_exp", 0))


    # ═════════════════════════════════════════════════════════════════
    #  PROTECT CONTENT
    # ═════════════════════════════════════════════════════════════════
    async def get_protect_content(self):
        doc = await self._get_settings()
        return bool(doc.get("protect_content", True))

    async def set_protect_content(self, value: bool):
        await self._set_settings({"protect_content": bool(value)})

    async def toggle_protect_content(self, enable: bool):
        await self._set_settings({"protect_content": bool(enable)})


    # ═════════════════════════════════════════════════════════════════
    #  CAPTION  (nested in bot_settings.caption)
    # ═════════════════════════════════════════════════════════════════
    async def set_custom_caption(self, caption: str):
        await self._set_settings({"caption.custom_caption": caption})

    async def get_custom_caption(self):
        doc = await self._get_settings()
        return doc.get("caption", {}).get("custom_caption")

    async def toggle_hide_caption(self, enable: bool):
        await self._set_settings({"caption.hide_caption": bool(enable)})

    async def get_hide_caption(self):
        doc = await self._get_settings()
        return bool(doc.get("caption", {}).get("hide_caption", False))


    # ═════════════════════════════════════════════════════════════════
    #  CHANNEL BUTTON  (nested in bot_settings.button)
    # ═════════════════════════════════════════════════════════════════
    async def set_button(self, text: str, url: str):
        await self._set_settings({
            "button.text": text,
            "button.url":  url,
        })

    async def get_button(self):
        doc = await self._get_settings()
        btn = doc.get("button", {})
        return {
            "text":    btn.get("text", "Join Channel"),
            "url":     btn.get("url", "https://t.me/example"),
            "enabled": bool(btn.get("enabled", False)),
        }

    async def toggle_button(self, enable: bool):
        await self._set_settings({"button.enabled": bool(enable)})

    async def get_button_status(self):
        doc = await self._get_settings()
        return bool(doc.get("button", {}).get("enabled", False))


    # ═════════════════════════════════════════════════════════════════
    #  SHORTENER  (nested in bot_settings.shortener)
    # ═════════════════════════════════════════════════════════════════
    async def set_shortner(self, api: str, url: str):
        """Legacy alias — sets api + url only (keeps tutorial)."""
        await self._set_settings({
            "shortener.api": api,
            "shortener.url": url,
        })

    async def get_shortner(self):
        """Legacy alias — returns {api, url} (no tutorial)."""
        doc = await self._get_settings()
        s = doc.get("shortener", {})
        return {
            "api": s.get("api", "Not Set"),
            "url": s.get("url", "Not Set"),
        }

    async def set_shortener_cfg(self, api: str, url: str, tutorial: str = None):
        patch = {"shortener.api": api, "shortener.url": url}
        if tutorial is not None:
            patch["shortener.tutorial"] = tutorial
        await self._set_settings(patch)

    async def get_shortener_cfg(self):
        doc = await self._get_settings()
        s = doc.get("shortener", {})
        return {
            "api":      s.get("api", "Not Set"),
            "url":      s.get("url", "Not Set"),
            "tutorial": s.get("tutorial", "Not Set"),
            "enabled":  bool(s.get("enabled", False)),
        }

    async def toggle_shortner(self, enable: bool):
        await self._set_settings({"shortener.enabled": bool(enable)})

    async def get_shortner_status(self):
        doc = await self._get_settings()
        return bool(doc.get("shortener", {}).get("enabled", False))


    # ═════════════════════════════════════════════════════════════════
    #  TUTORIAL  (stored under shortener.tutorial for legacy compat)
    # ═════════════════════════════════════════════════════════════════
    async def set_tutorial(self, url: str):
        await self._set_settings({"shortener.tutorial": url})

    async def get_tutorial(self):
        doc = await self._get_settings()
        return doc.get("shortener", {}).get("tutorial", "https://t.me/example")


    # ═════════════════════════════════════════════════════════════════
    #  VERIFICATION  (nested in bot_settings.verification)
    # ═════════════════════════════════════════════════════════════════
    async def set_verification_cfg(self, api: str, url: str, tutorial: str = None):
        patch = {"verification.api": api, "verification.url": url}
        if tutorial is not None:
            patch["verification.tutorial"] = tutorial
        await self._set_settings(patch)

    async def get_verification_cfg(self):
        doc = await self._get_settings()
        v = doc.get("verification", {})
        return {
            "api":      v.get("api", "Not Set"),
            "url":      v.get("url", "Not Set"),
            "tutorial": v.get("tutorial", "Not Set"),
            "enabled":  bool(v.get("enabled", False)),
            "duration": int(v.get("duration", 86400)),
        }

    async def toggle_verification(self, enable: bool):
        await self._set_settings({"verification.enabled": bool(enable)})

    async def verification_status(self):
        doc = await self._get_settings()
        return bool(doc.get("verification", {}).get("enabled", False))

    async def set_verify_expire(self, duration: int):
        await self._set_settings({"verification.duration": int(duration)})

    async def get_verify_expire(self):
        doc = await self._get_settings()
        return int(doc.get("verification", {}).get("duration", 86400))


    # ═════════════════════════════════════════════════════════════════
    #  PER-USER VERIFY STATUS  (collection: 'users')
    # ═════════════════════════════════════════════════════════════════
    async def db_verify_status(self, user_id):
        user = await self.user_data.find_one({'_id': user_id})
        if user:
            return user.get('verify_status', default_verify.copy())
        return default_verify.copy()

    async def db_update_verify_status(self, user_id, verify):
        await self.user_data.update_one(
            {'_id': user_id}, {'$set': {'verify_status': verify}}
        )

    async def get_verify_status(self, user_id):
        return await self.db_verify_status(user_id)

    async def update_verify_status(self, user_id,
                                   verify_token="", is_verified=False,
                                   verified_time=0, link=""):
        current = await self.db_verify_status(user_id)
        current['verify_token']  = verify_token
        current['is_verified']   = is_verified
        current['verified_time'] = verified_time
        current['link']          = link
        await self.db_update_verify_status(user_id, current)


# ═══════════════════════════════════════════════════════════════════════
#  MODULE-LEVEL INSTANCE  (imported everywhere as `db`)
# ═══════════════════════════════════════════════════════════════════════
db = SS_BOTZ(DB_URI, DB_NAME)
