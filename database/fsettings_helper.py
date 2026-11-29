# database/fsettings_helper.py
# Global settings helpers — used by /fsettings (owner-only).
# Every function here writes to ALL bots' collections at once.

from config import BOTS, DB_URI, DB_NAME
from database.database import SS_BOTZ
from database.db_premium import PremiumDB


# ═══════════════════════════════════════════════════════════════════
#  ADMINS  (global — writes to every bot's bot_settings_<bot_id>/admins)
# ═══════════════════════════════════════════════════════════════════
async def global_add_admin(user_id: int):
    for cfg in BOTS:
        if not cfg.get("token"):
            continue
        db = SS_BOTZ(DB_URI, DB_NAME, cfg["bot_id"])
        await db.add_admin(user_id)


async def global_del_admin(user_id: int):
    for cfg in BOTS:
        if not cfg.get("token"):
            continue
        db = SS_BOTZ(DB_URI, DB_NAME, cfg["bot_id"])
        await db.del_admin(user_id)


async def global_list_admins() -> list:
    """Union of admins across all bots (deduplicated)."""
    seen = set()
    for cfg in BOTS:
        if not cfg.get("token"):
            continue
        db = SS_BOTZ(DB_URI, DB_NAME, cfg["bot_id"])
        for uid in await db.get_all_admins():
            seen.add(uid)
    return sorted(seen)


# ═══════════════════════════════════════════════════════════════════
#  BANS  (global — writes to every bot's banned_user_<bot_id>)
# ═══════════════════════════════════════════════════════════════════
async def global_add_ban(user_id: int):
    for cfg in BOTS:
        if not cfg.get("token"):
            continue
        db = SS_BOTZ(DB_URI, DB_NAME, cfg["bot_id"])
        await db.add_ban_user(user_id)


async def global_del_ban(user_id: int):
    for cfg in BOTS:
        if not cfg.get("token"):
            continue
        db = SS_BOTZ(DB_URI, DB_NAME, cfg["bot_id"])
        await db.del_ban_user(user_id)


async def global_list_bans() -> list:
    """Union of banned users across all bots (deduplicated)."""
    seen = set()
    for cfg in BOTS:
        if not cfg.get("token"):
            continue
        db = SS_BOTZ(DB_URI, DB_NAME, cfg["bot_id"])
        for uid in await db.get_ban_users():
            seen.add(uid)
    return sorted(seen)


# ═══════════════════════════════════════════════════════════════════
#  PREMIUM  (global — writes to every bot's premium-users_<bot_id>)
# ═══════════════════════════════════════════════════════════════════
async def global_add_premium(user_id: int, time_value: int, time_unit: str):
    results = []
    for cfg in BOTS:
        if not cfg.get("token"):
            continue
        prem = PremiumDB(DB_URI, DB_NAME, cfg["bot_id"])
        exp = await prem.add_premium(user_id, time_value, time_unit)
        results.append((cfg["bot_id"], exp))
    return results


async def global_remove_premium(user_id: int):
    for cfg in BOTS:
        if not cfg.get("token"):
            continue
        prem = PremiumDB(DB_URI, DB_NAME, cfg["bot_id"])
        await prem.remove_premium(user_id)


async def global_list_premium() -> list:
    """Union of premium users across all bots (deduplicated)."""
    seen = set()
    for cfg in BOTS:
        if not cfg.get("token"):
            continue
        prem = PremiumDB(DB_URI, DB_NAME, cfg["bot_id"])
        users = await prem.list_premium_users()
        for line in users:
            # line starts "UserID: <id> - ..." — extract id
            try:
                uid = int(line.split()[1])
                seen.add(uid)
            except Exception:
                pass
    return sorted(seen)
