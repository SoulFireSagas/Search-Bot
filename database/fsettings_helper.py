# database/fsettings_helper.py
from config import BOTS
from database.database import get_db


def _bot_ids():
    return [c["bot_id"] for c in BOTS if c.get("token")]


async def global_add_admin(user_id: int):
    for bid in _bot_ids():
        await get_db(bid).add_admin(user_id)


async def global_del_admin(user_id: int):
    for bid in _bot_ids():
        await get_db(bid).del_admin(user_id)


async def global_list_admins() -> list:
    seen = set()
    for bid in _bot_ids():
        for uid in await get_db(bid).get_all_admins():
            seen.add(uid)
    return sorted(seen)


async def global_add_ban(user_id: int):
    for bid in _bot_ids():
        await get_db(bid).add_ban_user(user_id)


async def global_del_ban(user_id: int):
    for bid in _bot_ids():
        await get_db(bid).del_ban_user(user_id)


async def global_list_bans() -> list:
    seen = set()
    for bid in _bot_ids():
        for uid in await get_db(bid).get_ban_users():
            seen.add(uid)
    return sorted(seen)
