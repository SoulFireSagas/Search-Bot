# helper_func.py
import asyncio
import base64
import re
import time
import aiohttp
from pyrogram import Client, filters
from pyrogram.enums import ChatMemberStatus
from pyrogram.errors import FloodWait, UserNotParticipant
from pyrogram.types import Message, CallbackQuery

from bot import Bot
from config import OWNER_ID


async def encode(string: str) -> str:
    data = base64.urlsafe_b64encode(string.encode("ascii")).decode("ascii")
    return data.rstrip("=")


async def decode(base64_string: str) -> str:
    pad = "=" * (-len(base64_string) % 4)
    return base64.urlsafe_b64decode((base64_string + pad).encode("ascii")).decode("ascii")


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
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if secs or not parts:
        parts.append(f"{secs}s")
    return " ".join(parts)

def get_readable_time(seconds: int) -> str:
    seconds = int(seconds or 0)
    if seconds <= 0:
        return "0s"
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if secs or not parts:
        parts.append(f"{secs}s")
    return " ".join(parts)

def parse_duration(raw: str):
    if not raw:
        return None
    s = raw.strip().lower()
    if s.isdigit():
        return int(s)
    total = 0
    matches = re.findall(r"(\d+)\s*([dhms])", s)
    if not matches or "".join(f"{n}{u}" for n, u in matches) != s.replace(" ", ""):
        return None
    mult = {"d": 86400, "h": 3600, "m": 60, "s": 1}
    for num, unit in matches:
        total += int(num) * mult[unit]
    return total


async def get_message_id(client: Bot, message: Message) -> int:
    if message.forward_from_chat and message.forward_from_chat.id == client.db_channel.id:
        return message.forward_from_message_id
    if message.forward_from_chat or message.forward_sender_name or not message.text:
        return 0
    pattern = r"https://t\.me/(?:c/)?(?:\w+)/(\d+)"
    matches = re.findall(pattern, message.text)
    if not matches:
        return 0
    msg_id = int(matches[0])
    db_username = getattr(client.db_channel, "username", None)
    if db_username and message.text.startswith(f"https://t.me/{db_username}/"):
        return msg_id
    raw_id = str(client.db_channel.id)
    internal_id = raw_id[4:] if raw_id.startswith("-100") else raw_id.lstrip("-")
    if f"https://t.me/c/{internal_id}/" in message.text:
        return msg_id
    return 0


async def get_messages(client: Bot, message_ids):
    ids = list(message_ids)
    out = []
    chunk_size = 200
    for i in range(0, len(ids), chunk_size):
        batch = ids[i:i + chunk_size]
        try:
            msgs = await client.get_messages(client.db_channel.id, batch)
            if not isinstance(msgs, list):
                msgs = [msgs] if msgs else []
            for m in msgs:
                if m and not getattr(m, "empty", False):
                    out.append(m)
        except FloodWait as e:
            await asyncio.sleep(flood_wait(e))
            msgs = await client.get_messages(client.db_channel.id, batch)
            if not isinstance(msgs, list):
                msgs = [msgs] if msgs else []
            for m in msgs:
                if m and not getattr(m, "empty", False):
                    out.append(m)
    return out


async def is_sub(client: Bot, user_id: int, chat_id: int) -> bool:
    if user_id == OWNER_ID:
        return True
    try:
        member = await client.get_chat_member(chat_id, user_id)
        if member.status in {
            ChatMemberStatus.OWNER,
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.MEMBER,
            ChatMemberStatus.RESTRICTED,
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
    channels = await client.db.show_channels()
    for cid in channels:
        if not await is_sub(client, user_id, cid):
            return False
    return True


async def get_shortlink(url: str, api: str, link: str) -> str:
    domain = url.strip().removeprefix("https://").removeprefix("http://").rstrip("/")
    endpoint = f"https://{domain}/api"
    params = {"api": api.strip(), "url": link}
    async with aiohttp.ClientSession() as session:
        async with session.get(endpoint, params=params, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            data = await resp.json(content_type=None)
            shortened = data.get("shortenedUrl") or data.get("shortlink") or data.get("url")
            if resp.status != 200 or data.get("status") == "error" or not shortened:
                raise RuntimeError(f"Shortener error: {data}")
            return shortened


async def is_request_flood(client: Bot, user_id: int, limit: int = 3, window: int = 3600) -> bool:
    now = time.time()
    entries = [t for t in client.request_log.get(user_id, []) if now - t < window]
    client.request_log[user_id] = entries
    return len(entries) >= limit


async def log_request_attempt(client: Bot, user_id: int, window: int = 3600):
    now = time.time()
    entries = [t for t in client.request_log.get(user_id, []) if now - t < window]
    entries.append(now)
    client.request_log[user_id] = entries


async def ask_input(client: Bot, chat_id: int, user_id: int, prompt: str, cancel_cb: str = "settings", timeout: int = 120):
    try:
        q = await client.ask(chat_id=chat_id, text=prompt, timeout=timeout)
        return q.text.strip() if q and q.text else None
    except Exception:
        return None


async def ask_photo(client: Bot, chat_id: int, user_id: int, prompt: str, cancel_cb: str = "settings", timeout: int = 120):
    try:
        q = await client.ask(chat_id=chat_id, text=prompt, timeout=timeout)
        return q if (q and q.photo) else None
    except Exception:
        return None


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
