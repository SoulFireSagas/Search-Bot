# helper_func.py
import base64
import re
import asyncio
import time as _time
from pyrogram import filters
from pyrogram.enums import ChatMemberStatus
from config import OWNER_ID
from pyrogram.errors.exceptions.bad_request_400 import UserNotParticipant
from shortzy import Shortzy
from pyrogram.errors import FloodWait


# ═══════════════════════════════════════════════════════════════════════
#  FLOODWAIT  (works with both the old `.x` and the new `.value` attribute)
# ═══════════════════════════════════════════════════════════════════════
def flood_wait(e) -> int:
    return int(getattr(e, "value", None) or getattr(e, "x", None) or 1)


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN FILTER  (per-bot — checks the bot's own admin list)
# ═══════════════════════════════════════════════════════════════════════
async def check_admin(filter, client, update):
    try:
        user_id = update.from_user.id
        return any([
            user_id == OWNER_ID,
            await client.db.admin_exist(user_id),
        ])
    except Exception as e:
        print(f"! Exception in check_admin: {e}")
        return False


# ═══════════════════════════════════════════════════════════════════════
#  PRIVILEGED USERS  (owner, this bot's admins, active premium users)
#  They skip force-sub, the shortener and verification.
# ═══════════════════════════════════════════════════════════════════════
async def is_privileged(client, user_id) -> bool:
    if user_id == OWNER_ID:
        return True
    if await client.db.admin_exist(user_id):
        return True
    return await client.prem.is_premium_user(user_id)


# ═══════════════════════════════════════════════════════════════════════
#  FORCE-SUB FILTERS  (per-bot — uses client.db)
# ═══════════════════════════════════════════════════════════════════════
async def is_subscribed(client, user_id):
    channel_ids = await client.db.show_channels()
    if not channel_ids:
        return True
    if await is_privileged(client, user_id):
        return True
    for cid in channel_ids:
        if not await is_sub(client, user_id, cid):
            mode = await client.db.get_channel_mode(cid)
            if mode == "on":
                await asyncio.sleep(2)
                if await is_sub(client, user_id, cid):
                    continue
            return False
    return True


async def is_sub(client, user_id, channel_id):
    try:
        member = await client.get_chat_member(channel_id, user_id)
        return member.status in {
            ChatMemberStatus.OWNER,
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.MEMBER,
        }
    except UserNotParticipant:
        mode = await client.db.get_channel_mode(channel_id)
        if mode == "on":
            return await client.db.req_user_exist(channel_id, user_id)
        return False
    except Exception as e:
        print(f"[!] Error in is_sub(): {e}")
        return False


# ═══════════════════════════════════════════════════════════════════════
#  ENCODE / DECODE
# ═══════════════════════════════════════════════════════════════════════
async def encode(string):
    return base64.urlsafe_b64encode(string.encode("ascii")).decode("ascii").strip("=")


async def decode(base64_string):
    base64_string = base64_string.strip("=")
    padded = base64_string + "=" * (-len(base64_string) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii")).decode("ascii")


# ═══════════════════════════════════════════════════════════════════════
#  MESSAGE FETCHING  (per-bot db_channel)
# ═══════════════════════════════════════════════════════════════════════
async def get_messages(client, message_ids):
    message_ids = list(message_ids)
    messages = []
    total = 0
    while total != len(message_ids):
        batch = message_ids[total:total + 200]
        try:
            msgs = await client.get_messages(
                chat_id=client.db_channel.id, message_ids=batch
            )
        except FloodWait as e:
            await asyncio.sleep(flood_wait(e))
            msgs = await client.get_messages(
                chat_id=client.db_channel.id, message_ids=batch
            )
        total += len(batch)
        messages.extend(msgs)
    return messages


async def get_message_id(client, message):
    if message.forward_from_chat:
        if message.forward_from_chat.id == client.db_channel.id:
            return message.forward_from_message_id
        return 0
    if message.forward_sender_name:
        return 0
    if message.text:
        pattern = r"https://t.me/(?:c/)?(.*)/(\d+)"
        m = re.match(pattern, message.text)
        if not m:
            return 0
        ch, msg_id = m.group(1), int(m.group(2))
        if ch.isdigit():
            if f"-100{ch}" == str(client.db_channel.id):
                return msg_id
        else:
            if ch == client.db_channel.username:
                return msg_id
    return 0


# ═══════════════════════════════════════════════════════════════════════
#  TIME FORMATTERS  (no state)
# ═══════════════════════════════════════════════════════════════════════
def get_readable_time(seconds: int) -> str:
    count = 0
    up = ""
    lst = []
    sfx = ["s", "m", "h", "days"]
    while count < 4:
        count += 1
        rem, res = divmod(seconds, 60) if count < 3 else divmod(seconds, 24)
        if seconds == 0 and rem == 0:
            break
        lst.append(int(res))
        seconds = int(rem)
    for i in range(len(lst)):
        lst[i] = str(lst[i]) + sfx[i]
    if len(lst) == 4:
        up += f"{lst.pop()}, "
    lst.reverse()
    up += ":".join(lst)
    return up


def get_exp_time(seconds):
    periods = [('days', 86400), ('hours', 3600), ('mins', 60), ('secs', 1)]
    parts = []
    seconds = int(seconds)
    for name, secs in periods:
        if seconds >= secs:
            v, seconds = divmod(seconds, secs)
            parts.append(f'{v} {name}')
    return ' '.join(parts) or "0 secs"


# ═══════════════════════════════════════════════════════════════════════
#  SHORTLINK WRAPPER  (no state)
# ═══════════════════════════════════════════════════════════════════════
async def get_shortlink(url, api, link):
    shortzy = Shortzy(api_key=api, base_site=url)
    return await shortzy.convert(link)


# ═══════════════════════════════════════════════════════════════════════
#  /request FLOOD CONTROL  (per-bot — uses client.request_log)
# ═══════════════════════════════════════════════════════════════════════
REQUEST_LIMIT  = 3
REQUEST_WINDOW = 3600


async def is_request_flood(client, user_id: int) -> bool:
    """True if the user already used up their requests on THIS bot."""
    now = _time.time()
    stamps = [t for t in client.request_log.get(user_id, []) if now - t < REQUEST_WINDOW]
    client.request_log[user_id] = stamps
    return len(stamps) >= REQUEST_LIMIT


async def log_request_attempt(client, user_id: int):
    """Record one request for the user on THIS bot."""
    client.request_log.setdefault(user_id, []).append(_time.time())


# ═══════════════════════════════════════════════════════════════════════
#  FILTERS
# ═══════════════════════════════════════════════════════════════════════
async def check_subscribed(flt, client, update):
    try:
        return await is_subscribed(client, update.from_user.id)
    except Exception as e:
        print(f"! Exception in check_subscribed: {e}")
        return False


subscribed = filters.create(check_subscribed)
admin      = filters.create(check_admin)
