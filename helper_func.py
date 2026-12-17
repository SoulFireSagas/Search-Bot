# helper_func.py
import asyncio
import time
from pyrogram import filters
from pyrogram.enums import ChatMemberStatus
from pyrogram.errors import FloodWait, UserNotParticipant
from pyrogram.types import Message

from bot import Bot
from config import OWNER_ID


def flood_wait(err) -> float:
    val = getattr(err, "value", None)
    try:
        return max(1.0, float(val))
    except (TypeError, ValueError):
        return 2.0


def get_exp_time(seconds: int) -> str:
    seconds = int(seconds or 0)
    if seconds <= 0:
        return "0s"
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days: parts.append(f"{days}d")
    if hours: parts.append(f"{hours}h")
    if minutes: parts.append(f"{minutes}m")
    if secs or not parts: parts.append(f"{secs}s")
    return " ".join(parts)


def get_readable_time(seconds: int) -> str:
    return get_exp_time(seconds)


async def is_sub(client: Bot, user_id: int, chat_id: int) -> bool:
    if user_id == OWNER_ID:
        return True
    try:
        member = await client.get_chat_member(chat_id, user_id)
        if member.status in {
            ChatMemberStatus.OWNER, ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.MEMBER, ChatMemberStatus.RESTRICTED,
        }:
            return True
    except UserNotParticipant:
        pass
    except Exception:
        pass
    try:
        return await client.db.req_user_exist(chat_id, user_id)
    except Exception:
        return False


async def is_subscribed(client: Bot, user_id: int) -> bool:
    if user_id == OWNER_ID or await client.db.admin_exist(user_id):
        return True
    if not await client.db.get_fs_enabled():
        return True
    channels = await client.db.show_channels()
    for cid in channels:
        if not await is_sub(client, user_id, cid):
            return False
    return True


async def _is_admin(_, client: Bot, update) -> bool:
    user = getattr(update, "from_user", None)
    if not user:
        return False
    if user.id == OWNER_ID:
        return True
    try:
        return await client.db.admin_exist(user.id)
    except Exception:
        return False


async def _is_owner(_, client: Bot, update) -> bool:
    user = getattr(update, "from_user", None)
    return bool(user and user.id == OWNER_ID)


admin = filters.create(_is_admin)
owner_only = filters.create(_is_owner)
