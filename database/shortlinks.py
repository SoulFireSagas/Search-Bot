# database/shortlinks.py
import secrets
import string as _string
import time

from config import SHORT_TOKEN_TTL, DB_NAME
from database.mongo import get_client


def _gen_token(length: int = 12) -> str:
    alphabet = _string.ascii_letters + _string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


class ShortLinkDB:
    """One-time shortener tokens, scoped per bot and per user."""

    def __init__(self, bot_id: str, db_name: str = None):
        client = get_client()
        target_db = db_name or DB_NAME
        db = client[target_db] if target_db else client.get_default_database()
        self.col = db[f"shortlink_tokens_{bot_id}"]
        self._indexed = False

    async def ensure_indexes(self):
        if self._indexed:
            return
        try:
            await self.col.create_index("expires_at", expireAfterSeconds=0)
            self._indexed = True
        except Exception as e:
            print(f"[ShortLinkDB] index warning: {e}")

    async def create(self, user_id: int, code: str, ttl: int = None) -> str:
        await self.ensure_indexes()
        effective_ttl = int(ttl) if ttl is not None else int(SHORT_TOKEN_TTL)
        now = time.time()
        token = _gen_token()
        doc = {
            "_id": token,
            "user_id": int(user_id),
            "code": str(code),
            "created_at": now,
            "expires_at": now + max(1, effective_ttl),
            "used": False,
        }
        await self.col.insert_one(doc)
        return token

    async def consume(self, token: str, user_id: int, min_seconds: int, ttl: int = None):
        """
        Validate and burn a token.

        Returns (status, code):
          ("ok", code)        — valid and marked used
          ("too_fast", None)  — completed faster than min_seconds (token left usable)
          ("expired", None)   — token passed its TTL
          ("invalid", None)   — unknown, wrong user, or already used
        """
        if not token:
            return "invalid", None

        doc = await self.col.find_one({"_id": token, "user_id": int(user_id)})
        if not doc or doc.get("used"):
            return "invalid", None

        now = time.time()
        created_at = float(doc.get("created_at") or now)
        effective_ttl = int(ttl) if ttl is not None else int(SHORT_TOKEN_TTL)
        expires_at = min(float(doc.get("expires_at") or (created_at + effective_ttl)), created_at + effective_ttl)

        if now > expires_at:
            await self.col.update_one({"_id": token}, {"$set": {"used": True}})
            return "expired", None

        if now - created_at < int(min_seconds):
            return "too_fast", None

        res = await self.col.update_one(
            {"_id": token, "user_id": int(user_id), "used": False},
            {"$set": {"used": True, "used_at": now}},
        )
        if res.modified_count == 0:
            return "invalid", None

        return "ok", doc.get("code")
