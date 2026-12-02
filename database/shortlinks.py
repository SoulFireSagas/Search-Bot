# database/shortlinks.py
# Per-user, single-use, expiring tokens for the shortener flow.
#
# A token is created when a non-privileged user opens a file link. The
# shortener link points at  ?start=sl_<token>  and the bot only delivers
# the files when that exact token comes back from the SAME user, once,
# before it expires and not faster than MIN_TOKEN_SECONDS.
import time
import secrets
import logging
from datetime import datetime, timezone, timedelta

from database.mongo import get_client
from config import DB_NAME, SHORT_TOKEN_TTL


class ShortLinkDB:

    def __init__(self, bot_id: str):
        self.bot_id = bot_id
        self.col = get_client()[DB_NAME][f"shortlinks_{bot_id}"]

    async def ensure_indexes(self):
        try:
            # Mongo removes each document some time after it expires
            await self.col.create_index("expires_at", expireAfterSeconds=0)
        except Exception as e:
            logging.warning(f"[{self.bot_id}] shortlink index error: {e}")

    async def create(self, user_id: int, code: str, ttl: int = None) -> str:
        """Store a new token for (user, file code) and return the token."""
        ttl = int(ttl or SHORT_TOKEN_TTL)
        now = time.time()
        token = secrets.token_urlsafe(9)          # 12 chars: A-Z a-z 0-9 _ -
        await self.col.insert_one({
            "_id": token,
            "user_id": int(user_id),
            "code": code,
            "created": now,
            "expires": now + ttl,
            # kept for an extra hour so an expired token can still be told apart
            "expires_at": datetime.now(timezone.utc) + timedelta(seconds=ttl + 3600),
            "used": False,
        })
        return token

    async def consume(self, token: str, user_id: int, min_age: int):
        """
        Try to redeem a token. Returns (status, code):
          ok        token is valid; it is now marked as used
          too_fast  redeemed sooner than min_age seconds after creation (not consumed)
          expired   past its lifetime (code returned so a fresh link can be made)
          invalid   unknown, belongs to another user, or already used
        """
        doc = await self.col.find_one({"_id": token})
        if not doc or doc.get("user_id") != int(user_id) or doc.get("used"):
            return "invalid", None

        now = time.time()
        if now > doc["expires"]:
            return "expired", doc["code"]
        if now - doc["created"] < min_age:
            return "too_fast", doc["code"]

        # atomic: only one request can flip used False -> True
        won = await self.col.find_one_and_update(
            {"_id": token, "used": False},
            {"$set": {"used": True}},
        )
        if not won:
            return "invalid", None
        return "ok", doc["code"]
