# plugins/broadcast.py
"""
All broadcast commands + the shared engine (merged from fbroadcast.py).

/broadcast             copy the replied message to every user of THIS bot
/dbroadcast <time>     same, auto-delete after <time>
/pbroadcast            same, and pin it in each chat
/fbroadcast            send to the users of EVERY running bot   (owner only)
/fdbroadcast <time>    same, auto-delete after <time>           (owner only)
"""
import asyncio
import os
from dataclasses import dataclass

from pyrogram import filters
from pyrogram.types import Message
from pyrogram.errors import FloodWait, InputUserDeactivated, UserIsBlocked

from bot import Bot
from config import OWNER_ID
from helper_func import admin, parse_duration, get_exp_time, flood_wait

_RUNNING: set = set()          # bot_ids that currently have a broadcast running

# media kinds a *different* bot can re-send (file_ids are bot-specific)
_CAPTIONABLE = {"photo", "video", "document", "audio", "voice", "animation"}
_RESENDABLE = _CAPTIONABLE | {"sticker", "video_note"}


@dataclass
class Stats:
    total: int = 0
    sent: int = 0
    blocked: int = 0
    deleted: int = 0
    failed: int = 0


# ═══════════════════════════════════════════════════════════════════════
#  SENDER  — one object per (target bot, source message)
# ═══════════════════════════════════════════════════════════════════════
class _Sender:
    """
    Same bot as the one that received the command -> plain msg.copy().

    Another bot -> msg.copy() CANNOT work: a Message is bound to the client
    that received it, so it would be sent by the WRONG bot (to users who may
    never have started it) and the target bot cannot read the admin's chat.
    So the target bot re-sends the content itself: text is rebuilt from
    html, media is uploaded once from a temp file, then re-used by file_id.
    """

    def __init__(self, bot, src: Message, origin, path=None):
        self.bot, self.src, self.origin, self.path = bot, src, origin, path
        self.file_id = None

    async def __call__(self, uid: int, protect: bool):
        if self.bot is self.origin:
            return await self.src.copy(chat_id=uid, protect_content=protect)

        src, kw = self.src, {"protect_content": protect}
        if src.text:
            return await self.bot.send_message(
                uid, src.text.html, disable_web_page_preview=True, **kw)

        kind = src.media.value if src.media else None
        if kind not in _RESENDABLE:
            raise ValueError(f"unsupported media type for fleet broadcast: {kind}")
        if src.caption and kind in _CAPTIONABLE:
            kw["caption"] = src.caption.html

        sent = await getattr(self.bot, f"send_{kind}")(uid, self.file_id or self.path, **kw)
        if not self.file_id:                       # upload once, then reuse
            self.file_id = getattr(getattr(sent, kind, None), "file_id", None)
        return sent


# ═══════════════════════════════════════════════════════════════════════
#  ENGINE
# ═══════════════════════════════════════════════════════════════════════
async def _pin(bot, uid, mid):
    for kw in ({"both_sides": True}, {}):
        try:
            return await bot.pin_chat_message(uid, mid, **kw)
        except Exception:
            continue


async def _deliver(bot, uid, send, protect, auto_delete, pin, st: Stats):
    """Send to one user (one FloodWait retry), update stats, run post-actions."""
    for attempt in (1, 2):
        try:
            sent = await send(uid, protect)
            break
        except FloodWait as e:
            if attempt == 2:
                st.failed += 1
                return
            await asyncio.sleep(flood_wait(e))
        except UserIsBlocked:
            await bot.db.del_user(uid)
            st.blocked += 1
            return
        except InputUserDeactivated:
            await bot.db.del_user(uid)
            st.deleted += 1
            return
        except Exception:
            st.failed += 1
            return

    st.sent += 1
    if not sent:
        return
    if pin:
        await _pin(bot, uid, sent.id)
    if auto_delete > 0:
        try:
            await bot.db.add_autodel(uid, [sent.id], auto_delete)
        except Exception:
            pass


async def broadcast_to_bot(bot, sender, *, auto_delete=0, pin=False, on_progress=None) -> Stats:
    users = await bot.db.full_userbase()
    protect = await bot.db.get_protect_content()
    st = Stats(total=len(users))
    for idx, uid in enumerate(users, 1):
        await _deliver(bot, uid, sender, protect, auto_delete, pin, st)
        if on_progress and (idx % 25 == 0 or idx == st.total):
            await on_progress(st, idx)
        await asyncio.sleep(0.05)
    return st


def _detail(title, bot, st: Stats, idx=None):
    prog = f"• Progress: <code>{idx}/{st.total}</code>\n" if idx else f"• Total Users: <code>{st.total}</code>\n"
    return (
        f"<b>{title} ({bot.bot_id})</b>\n\n{prog}"
        f"• Sent: <code>{st.sent}</code>\n"
        f"• Blocked (removed): <code>{st.blocked}</code>\n"
        f"• Deleted accts (removed): <code>{st.deleted}</code>\n"
        f"• Failed: <code>{st.failed}</code>"
    )


def _line(bot, st: Stats, idx=None):
    done = f"{idx}/{st.total}" if idx else f"{st.sent}/{st.total}"
    return (f"• <b>@{getattr(bot, 'username', bot.bot_id)}</b> (<code>{bot.bot_id}</code>): "
            f"<code>{done}</code> (ok {st.sent}, blk {st.blocked}, del {st.deleted}, err {st.failed})")


async def _edit(status, text):
    try:
        await status.edit_text(text)
    except Exception:
        pass


async def run_broadcast(origin, message: Message, src: Message, bots: list,
                        *, auto_delete=0, pin=False, fleet=False):
    """Used by every broadcast command. `bots` = [origin] or the whole fleet."""
    ids = {b.bot_id for b in bots}
    if ids & _RUNNING:
        return await message.reply_text(
            "<b>⏳ A broadcast is already running. Wait for it to finish.</b>", quote=True)
    _RUNNING.update(ids)

    path = None
    try:
        status = await message.reply_text(
            f"<b>{'🌐 Fleet Broadcast' if fleet else '📣 Broadcasting'} started</b>\n"
            f"Bots: <code>{len(bots)}</code>", quote=True)

        if src.media and any(b is not origin for b in bots):
            path = await origin.download_media(src)       # once, shared by all bots

        done_lines = []
        for bot in bots:
            sender = _Sender(bot, src, origin, path)

            async def progress(st, idx, bot=bot):
                if fleet:
                    text = "<b>🌐 Fleet Broadcast Progress</b>\n\n" + "\n".join(done_lines + [_line(bot, st, idx)])
                else:
                    text = _detail("📣 Broadcasting", bot, st, idx)
                await _edit(status, text)

            try:
                st = await broadcast_to_bot(bot, sender, auto_delete=auto_delete,
                                            pin=pin, on_progress=progress)
            except Exception as e:
                done_lines.append(f"• <code>{bot.bot_id}</code>: error <code>{e}</code>")
                continue

            if not fleet:
                extra = ""
                if auto_delete > 0:
                    extra += f"\n• Auto-Delete: <code>{get_exp_time(auto_delete)}</code> (persisted)"
                if pin:
                    extra += "\n• Pinned: <code>Yes</code>"
                return await _edit(status, _detail("✅ Broadcast Completed", bot, st) + extra)
            done_lines.append(_line(bot, st))

        ad = (f"\n\n<b>Auto-Delete:</b> <code>{get_exp_time(auto_delete)}</code> (persisted)"
              if auto_delete > 0 else "")
        await _edit(status, "<b>✅ Fleet Broadcast Complete</b>\n\n" + "\n".join(done_lines) + ad)
    finally:
        _RUNNING.difference_update(ids)
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass


async def get_reply_and_delay(message: Message, need_delay: bool):
    """Validate command input. -> (reply_msg, delay_seconds) or None (error already sent)."""
    cmd = message.command[0]
    if not message.reply_to_message:
        hint = f"\nExample: <code>/{cmd} 60</code> or <code>/{cmd} 10m</code>" if need_delay else ""
        await message.reply_text(f"<b>❌ Reply to the message you want to broadcast.</b>{hint}", quote=True)
        return None
    if not need_delay:
        return message.reply_to_message, 0
    sec = parse_duration(message.command[1]) if len(message.command) > 1 else None
    if not sec or sec <= 0:
        await message.reply_text(
            f"<b>❌ Invalid duration.</b> Example: <code>/{cmd} 120</code> or <code>/{cmd} 10m</code>",
            quote=True)
        return None
    return message.reply_to_message, int(sec)


# ═══════════════════════════════════════════════════════════════════════
#  COMMANDS  (one handler, behaviour from a table)
# ═══════════════════════════════════════════════════════════════════════
def active_bots(client) -> list:
    """Live registry filled by main.py; falls back to just this bot."""
    seen, bots = set(), []
    for b in (getattr(Bot, "_ALL_BOTS", None) or []):
        bid = getattr(b, "bot_id", None)
        if bid and bid not in seen:
            seen.add(bid)
            bots.append(b)
    if client.bot_id not in seen:
        bots.insert(0, client)
    return bots


_MODES = {                      # command -> (needs duration, pin, fleet)
    "broadcast":   (False, False, False),
    "dbroadcast":  (True,  False, False),
    "pbroadcast":  (False, True,  False),
    "fbroadcast":  (False, False, True),
    "fdbroadcast": (True,  False, True),
}


@Bot.on_message(filters.command(list(_MODES)) & filters.private & admin)
async def broadcast_cmd(client, message: Message):
    need_delay, pin, fleet = _MODES[message.command[0].lower()]

    # fleet = every bot's users, so owner only
    # (to allow normal admins, delete this check)
    if fleet and message.from_user.id != OWNER_ID:
        return await message.reply_text("⛔ Owner only.", quote=True)

    got = await get_reply_and_delay(message, need_delay)
    if not got:
        return
    src, delay = got
    bots = active_bots(client) if fleet else [client]
    await run_broadcast(client, message, src, bots,
                        auto_delete=delay, pin=pin, fleet=fleet)
