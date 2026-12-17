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
    text = (
        f"<b>📢 Fᴏʀᴄᴇ-Sᴜʙ ({len(channels)})</b>\n\n"
        f"<blockquote expandable>{body}</blockquote>\n\n"
        f"🟢 Rᴇǫᴜᴇsᴛ ON · 🔴 Rᴇǫᴜᴇsᴛ OFF"
    )
    kb = [
        [InlineKeyboardButton("➕ Aᴅᴅ", callback_data="p_fsub_add"),
         InlineKeyboardButton("➖ Rᴇᴍ", callback_data="p_fsub_rm"),
         InlineKeyboardButton("🔀 Mᴏᴅᴇ", callback_data="p_fsub_mode")],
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
    cid = _try_int(text
