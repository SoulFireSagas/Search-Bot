# plugins/panel.py
import time
from pyrogram import Client
from pyrogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
)
from pyrogram.errors import MessageNotModified

from bot import Bot
from config import OWNER_ID
from helper_func import get_exp_time, get_readable_time
from database.fsettings_helper import (
    global_add_admin, global_del_admin, global_list_admins,
    global_add_ban, global_del_ban, global_list_bans,
)


PENDING_TTL = 30
BAN_SPLIT_LIMIT = 50


def _set_pending(client, chat_id, user_id, action, extra=None, msg_id=None):
    client.pending[(chat_id, user_id)] = {
        "action": action,
        "extra": extra or {},
        "msg_id": msg_id,
        "deadline": time.time() + PENDING_TTL,
    }


def _expired(entry):
    return time.time() > entry["deadline"]


def _try_int(s):
    try:
        return int(s.strip())
    except Exception:
        return None


def mark(b):
    return "✅ ON" if b else "❌ OFF"


def short(s, n=60):
    s = str(s)
    return s if len(s) <= n else s[:n] + "…"


def back_kb(target, label="« ʙᴀᴄᴋ"):
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, callback_data=target)]])


async def safe_edit(query, text, markup=None, disable_preview=True):
    try:
        await query.message.edit_text(
            text=text, reply_markup=markup, disable_web_page_preview=disable_preview
        )
        return
    except MessageNotModified:
        return
    except Exception:
        pass
    try:
        await query.message.edit_caption(caption=text, reply_markup=markup)
    except MessageNotModified:
        pass
    except Exception:
        pass


# ═══════════════════════════════════════════════════════════════════════
#  MAIN PANEL
# ═══════════════════════════════════════════════════════════════════════
async def build_main_panel(client):
    text = (
        f"<b>⚙️ Bᴏᴛ Sᴇᴛᴛɪɴɢs</b> <code>({client.bot_id})</code>\n\n"
        "<blockquote>Tᴀᴘ sᴇᴄᴛɪᴏɴ ᴛᴏ ᴍᴀɴᴀɢᴇ.</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("👤 Aᴅᴍ",   callback_data="p_admin"),
         InlineKeyboardButton("📢 Fsᴜʙ",  callback_data="p_fsub"),
         InlineKeyboardButton("🚫 Bᴀɴ",   callback_data="p_bans")],
        [InlineKeyboardButton("🔍 Sᴇᴀʀᴄʜ", callback_data="p_search"),
         InlineKeyboardButton("📊 Sᴛᴀᴛs", callback_data="p_stats"),
         InlineKeyboardButton("✖ Cʟᴏsᴇ",  callback_data="close")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ── admins ──────────────────────────────────────────────────────────
async def _admins_panel_text(client):
    admins = await client.db.get_all_admins()
    body = "\n".join(f"• <code>{a}</code>" for a in admins) or "<i>— none —</i>"
    text = (
        f"<b>👤 Aᴅᴍɪɴs ({len(admins)})</b> <code>({client.bot_id})</code>\n\n"
        f"<blockquote>{body}</blockquote>\n\n"
        f"<i>Oɴʟʏ <b>{client.bot_id}</b>. Usᴇ /fstgs ꜰᴏʀ ɢʟᴏʙᴀʟ.</i>"
    )
    kb = [
        [InlineKeyboardButton("➕ Aᴅᴅ", callback_data="p_admin_add"),
         InlineKeyboardButton("➖ Rᴇᴍ", callback_data="p_admin_rm")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ── fsub ────────────────────────────────────────────────────────────
async def _fsub_panel(client):
    channels = await client.db.show_channels()
    enabled = await client.db.get_fs_enabled()
    timer = await client.db.get_fs_timer()

    if not channels:
        body = "<i>— no channels —</i>"
    else:
        lines = []
        for cid in channels:
            try:
                chat = await client.get_chat(cid)
                mode = await client.db.get_channel_mode(cid)
                tag = "🟢 ON " if mode == "on" else "🔴 OFF"
                lines.append(f"{tag} · <b>{chat.title}</b> · <code>{cid}</code>")
            except Exception:
                lines.append(f"⚠️ <code>{cid}</code> (unavailable)")
        body = "\n".join(lines)

    timer_txt = (
        f"<code>{timer}s</code> ({get_exp_time(timer)})" if timer > 0
        else "<code>0s</code> (never expires)"
    )

    text = (
        f"<b>📢 Fᴏʀᴄᴇ-Sᴜʙ ({len(channels)})</b>\n\n"
        f"<blockquote expandable>{body}</blockquote>\n\n"
        f"🟢 Rᴇǫᴜᴇsᴛ ON · 🔴 Rᴇǫᴜᴇsᴛ OFF\n\n"
        f"<b>Force-Sub:</b> {'✅ ON' if enabled else '❌ OFF'}\n"
        f"<b>Invite Timer:</b> {timer_txt}"
    )
    kb = [
        [InlineKeyboardButton("➕ Aᴅᴅ", callback_data="p_fsub_add"),
         InlineKeyboardButton("➖ Rᴇᴍ", callback_data="p_fsub_rm"),
         InlineKeyboardButton("🔀 Mᴏᴅᴇ", callback_data="p_fsub_mode")],
        [InlineKeyboardButton(
            "❌ Oꜰꜰ Fsᴜʙ" if enabled else "✅ Oɴ Fsᴜʙ",
            callback_data="tog_fs_enabled")],
        [InlineKeyboardButton("⏱ Iɴᴠɪᴛᴇ Tɪᴍᴇʀ", callback_data="p_fs_timer")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)

# ── bans ────────────────────────────────────────────────────────────
async def _bans_panel(client):
    banned = await client.db.get_ban_users()
    text = (
        f"<b>🚫 Bᴀɴ Lɪsᴛ ({len(banned)})</b> <code>({client.bot_id})</code>\n\n"
        f"<blockquote>Oɴʟʏ <b>{client.bot_id}</b>. Usᴇ /fstgs ꜰᴏʀ ɢʟᴏʙᴀʟ.</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("📄 Lɪsᴛ", callback_data="p_ban_list"),
         InlineKeyboardButton("➕ Bᴀɴ", callback_data="p_ban_add"),
         InlineKeyboardButton("➖ Uɴʙᴀɴ", callback_data="p_ban_rm")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


async def _send_ban_list(client, chat_id: int, reply_to: int = None):
    banned = await client.db.get_ban_users()
    if not banned:
        return await client.send_message(
            chat_id, "<b>🚫 Bᴀɴ Lɪsᴛ</b>\n\n<i>— empty —</i>",
            reply_to_message_id=reply_to,
        )
    lines = []
    for i, uid in enumerate(banned, 1):
        try:
            u = await client.get_users(uid)
            name = f"{u.first_name or ''} {u.last_name or ''}".strip() or "?"
            user = f"@{u.username}" if u.username else "—"
            lines.append(f"{i}. {uid}  |  {name}  |  {user}")
        except Exception:
            lines.append(f"{i}. {uid}  |  (unresolved)")
    body = "\n".join(f"<code>{l}</code>" for l in lines)
    return await client.send_message(
        chat_id,
        f"<b>🚫 Bᴀɴ Lɪsᴛ ({len(banned)})</b>\n\n<blockquote expandable>{body}</blockquote>",
        reply_to_message_id=reply_to,
    )


# ── stats ───────────────────────────────────────────────────────────
async def _stats_panel(client):
    users = await client.db.full_userbase()
    admins = await client.db.get_all_admins()
    banned = await client.db.get_ban_users()
    channels = await client.db.show_channels()
    fsub_stats = await client.db.get_fsub_stats()
    uptime = get_readable_time(int((__import__('datetime').datetime.now() - client.uptime).total_seconds()))
    text = f"""<b>📊 Bᴏᴛ Sᴛᴀᴛs</b> <code>({client.bot_id})</code>

<blockquote expandable><b>⏳ Uᴘᴛɪᴍᴇ:</b> <code>{uptime}</code>
<b>👥 Usᴇʀs:</b> <code>{len(users)}</code>
<b>👤 Aᴅᴍɪɴs:</b> <code>{len(admins)}</code>
<b>🚫 Bᴀɴɴᴇᴅ:</b> <code>{len(banned)}</code>
<b>📢 Fᴏʀᴄᴇ-Sᴜʙ:</b> <code>{len(channels)}</code> (enabled {fsub_stats['enabled']})</blockquote>"""
    kb = [[InlineKeyboardButton("🔄 Rᴇꜰʀᴇsʜ", callback_data="p_stats"),
           InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")]]
    return text, InlineKeyboardMarkup(kb)


# ── search settings ─────────────────────────────────────────────────
async def _search_panel(client):
    mode = await client.db.get_search_mode()
    fmode = await client.db.get_filter_mode()
    max_btn = await client.db.get_max_btn()
    del_time = await client.db.get_del_time()
    fsub = await client.db.get_fsub_bots()
    fsub_txt = ", ".join(f"@{x}" for x in fsub) if fsub else "<i>— none —</i>"

    text = (
        f"<b>🔍 Sᴇᴀʀᴄʜ Sᴇᴛᴛɪɴɢs</b>\n\n"
        f"<blockquote>"
        f"<b>Mᴏᴅᴇ:</b> <code>{mode}</code>\n"
        f"<b>Fɪʟᴛᴇʀ:</b> <code>{fmode}</code>\n"
        f"<b>Mᴀx ʙᴜᴛᴛᴏɴs:</b> <code>{max_btn}</code>\n"
        f"<b>Aᴜᴛᴏ-ᴅᴇʟᴇᴛᴇ:</b> <code>{del_time}s</code> ({get_exp_time(del_time)})\n"
        f"<b>Fᴤᴜʙ ʙᴏᴛs:</b> {fsub_txt}"
        f"</blockquote>"
    )
    kb = [
        [InlineKeyboardButton(
            f"🖼 Mᴏᴅᴇ: {mode.upper()}",
            callback_data="tog_search_mode")],
        [InlineKeyboardButton(
            f"🎯 Fɪʟᴛᴇʀ: {fmode.upper()}",
            callback_data="tog_filter_mode")],
        [InlineKeyboardButton("⏱ Dᴇʟᴇᴛᴇ Tɪᴍᴇ", callback_data="p_del_time"),
         InlineKeyboardButton("✏️ Mᴀx Bᴛɴs", callback_data="p_max_btn")],
        [InlineKeyboardButton("➕ Aᴅᴅ Fsub", callback_data="p_fsub_bot_add"),
         InlineKeyboardButton("➖ Rᴇᴍ Fsub", callback_data="p_fsub_bot_rm")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ── global ──────────────────────────────────────────────────────────
async def _fs_main_panel(client):
    text = (
        "<b>🌐 Gʟᴏʙᴀʟ Sᴇᴛᴛɪɴɢs</b>\n\n"
        "<blockquote>Wʀɪᴛᴇs ᴛᴏ <b>ALL ʙᴏᴛs</b>. Oᴡɴᴇʀ ᴏɴʟʏ.</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("👤 Aᴅᴍɪɴs", callback_data="fs_admin"),
         InlineKeyboardButton("🚫 Bᴀɴs",   callback_data="fs_ban")],
        [InlineKeyboardButton("✖ Cʟᴏsᴇ", callback_data="close")],
    ]
    return text, InlineKeyboardMarkup(kb)


async def _fs_admins_panel(client):
    admins = await global_list_admins()
    body = "\n".join(f"• <code>{a}</code>" for a in admins) or "<i>— none —</i>"
    text = (
        f"<b>👤 Gʟᴏʙᴀʟ Aᴅᴍɪɴs ({len(admins)})</b>\n\n"
        f"<blockquote>{body}</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("➕ Aᴅᴅ", callback_data="fs_admin_add"),
         InlineKeyboardButton("➖ Rᴇᴍ", callback_data="fs_admin_rm")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="fs_main")],
    ]
    return text, InlineKeyboardMarkup(kb)


async def _fs_bans_panel(client):
    bans = await global_list_bans()
    text = (
        f"<b>🚫 Gʟᴏʙᴀʟ Bᴀɴs ({len(bans)})</b>\n\n"
        f"<blockquote>Bᴀɴɴᴇᴅ ᴏɴ <b>ALL ʙᴏᴛs</b>.</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("📄 Lɪsᴛ", callback_data="fs_ban_list"),
         InlineKeyboardButton("➕ Bᴀɴ", callback_data="fs_ban_add"),
         InlineKeyboardButton("➖ Uɴʙᴀɴ", callback_data="fs_ban_rm")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="fs_main")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  PENDING INPUT
# ═══════════════════════════════════════════════════════════════════════
def _valid_uid(s):
    n = _try_int(s)
    return n if n is not None and len(str(abs(n))) >= 6 else None


def _ids(text):
    return [i for i in (_try_int(t) for t in text.split()) if i]


async def _h_admin_add(client, message, text, extra):
    uid = _valid_uid(text)
    if uid is None:
        return False, "❌ Invalid user ID.", "p_admin"
    if await client.db.admin_exist(uid):
        return False, f"⚠️ <code>{uid}</code> already admin.", "p_admin"
    await client.db.add_admin(uid)
    return True, f"✅ Admin <code>{uid}</code> added.", "p_admin"


async def _h_fsub_add(client, message, text, extra):
    from pyrogram.enums import ChatMemberStatus, ChatType
    cid = _try_int(text)
    if cid is None or not str(cid).startswith("-100"):
        return False, "❌ Invalid channel ID (must start -100).", "p_fsub"
    if await client.db.channel_exist(cid):
        return False, "⚠️ Already exists.", "p_fsub"
    try:
        chat = await client.get_chat(cid)
        if chat.type not in (ChatType.CHANNEL, ChatType.SUPERGROUP):
            return False, "❌ Not a channel/supergroup.", "p_fsub"
        me = await client.get_chat_member(chat.id, "me")
        if me.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER):
            return False, "❌ Bot must be admin there.", "p_fsub"
    except Exception as e:
        return False, f"❌ Cannot access: <code>{e}</code>", "p_fsub"
    await client.db.add_channel(cid)
    return True, f"✅ Channel <code>{cid}</code> added.", "p_fsub"

async def _h_fs_timer(client, message, text, extra):
    n = _try_int(text)
    if n is None or n < 0 or n > 79200:
        return False, "❌ Send 0–79200 seconds (0 = no expiry).", "p_fsub"
    await client.db.set_fs_timer(n)
    return True, (f"✅ Invite timer: <code>{n}s</code> ({get_exp_time(n)})." if n > 0
                  else "✅ Invite timer disabled (no expiry)."), "p_fsub"

def _ban_add(skip, add, back, label):
    async def h(client, message, text, extra):
        toks = text.split()
        if not toks:
            return False, "❌ No IDs given.", back
        added = skipped = 0
        for tok in toks:
            uid = _valid_uid(tok)
            if uid is None or await skip(client, uid):
                skipped += 1
                continue
            await add(client, uid)
            added += 1
        return True, f"✅ {label} {added}, skipped {skipped}.", back
    return h


def _unban(list_all, remove, back, label, exists=None):
    async def h(client, message, text, extra):
        if text.lower() == "all":
            for uid in await list_all(client):
                await remove(client, uid)
            return True, f"✅ {label} list cleared.", back
        ids = _ids(text)
        if not ids:
            return False, "❌ Send <code>all</code> or user IDs.", back
        n = 0
        for uid in ids:
            if exists is None or await exists(client, uid):
                await remove(client, uid)
                n += 1
        return True, f"✅ {label} unbanned {n}.", back
    return h


async def _is_protected(client, uid):
    return (uid == OWNER_ID or await client.db.admin_exist(uid)
            or await client.db.ban_user_exist(uid))


async def _is_privileged_anywhere(user_id: int) -> bool:
    if user_id == OWNER_ID:
        return True
    if user_id in (await global_list_admins()):
        return True
    return False


async def _h_fs_admin_add(client, message, text, extra):
    uid = _valid_uid(text)
    if uid is None:
        return False, "❌ Invalid user ID.", "fs_admin"
    await global_add_admin(uid)
    return True, f"✅ Global admin <code>{uid}</code> added.", "fs_admin"


async def _h_max_btn(client, message, text, extra):
    n = _try_int(text)
    if n is None or n < 1 or n > 50:
        return False, "❌ Send a number 1–50.", "p_search"
    await client.db.set_max_btn(n)
    return True, f"✅ Max buttons: <code>{n}</code>.", "p_search"


async def _h_fsub_bot_add(client, message, text, extra):
    uname = text.strip().lstrip("@")
    if not uname or " " in uname:
        return False, "❌ Invalid username.", "p_search"
    cur = await client.db.get_fsub_bots()
    if uname in cur:
        return False, f"⚠️ @{uname} already added.", "p_search"
    await client.db.add_fsub_bot(uname)
    return True, f"✅ Added @{uname}.", "p_search"


async def _h_del_time(client, message, text, extra):
    n = _try_int(text)
    if n is None or n < 0 or n > 79200:
        return False, "❌ Send 0–79200 seconds (0 = off).", "p_search"
    await client.db.set_del_time(n)
    return True, (f"✅ Auto-delete: <code>{n}s</code> ({get_exp_time(n)})." if n > 0
                  else "✅ Auto-delete disabled."), "p_search"


_PENDING = {
    "admin_add":     _h_admin_add,
    "fsub_add":      _h_fsub_add,
    "fs_admin_add":  _h_fs_admin_add,
    "max_btn":       _h_max_btn,
    "fsub_bot_add":  _h_fsub_bot_add,
    "del_time":      _h_del_time,
    "ban_add":       _ban_add(_is_protected,
                              lambda c, u: c.db.add_ban_user(u), "p_bans", "Banned"),
    "fs_ban_add":    _ban_add(lambda c, u: _is_privileged_anywhere(u),
                              lambda c, u: global_add_ban(u), "fs_ban", "Globally banned"),
    "unban_all":     _unban(lambda c: c.db.get_ban_users(),
                            lambda c, u: c.db.del_ban_user(u),
                            "p_bans", "Ban", exists=lambda c, u: c.db.ban_user_exist(u)),
    "fs_ban_rm":     _unban(lambda c: global_list_bans(),
                            lambda c, u: global_del_ban(u), "fs_ban", "Global ban"),
}


async def _process_pending(client, message, entry):
    handler = _PENDING.get(entry["action"])
    if not handler:
        return False, "⚠️ Unknown action.", "settings"
    text = (message.text or "").strip()
    return await handler(client, message, text, entry.get("extra") or {})


# ═══════════════════════════════════════════════════════════════════════
#  PANEL ROUTER
# ═══════════════════════════════════════════════════════════════════════
_PANELS = {
    "settings": build_main_panel,
    "p_admin":  _admins_panel_text,
    "p_fsub":   _fsub_panel,
    "fs_timer": _h_fs_timer,
    "p_bans":   _bans_panel,
    "p_search": _search_panel,
    "p_stats":  _stats_panel,
    "fs_main":  _fs_main_panel,
    "fs_admin": _fs_admins_panel,
    "fs_ban":   _fs_bans_panel,
}
PANEL_KEYS = frozenset(_PANELS)
PANEL_PREFIXES = ()
_PANEL_PREFIXES = {}


async def _render_panel_by_key(client, key):
    fn = _PANELS.get(key)
    if fn:
        return await fn(client)
    return await build_main_panel(client)
