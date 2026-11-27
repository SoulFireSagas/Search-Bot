# plugins/panel.py
import asyncio
import time
import os
from datetime import datetime
from pyrogram import Client, filters
from pyrogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
)
from pyrogram.errors import MessageNotModified

from bot import Bot, db
from config import *
from helper_func import get_exp_time, get_readable_time, admin


# ═══════════════════════════════════════════════════════════════════════
#  PENDING INPUT
# ═══════════════════════════════════════════════════════════════════════
PENDING = {}
PENDING_TTL = 30


def _set_pending(chat_id, user_id, action, extra=None, msg_id=None):
    PENDING[(chat_id, user_id)] = {
        "action": action,
        "extra": extra or {},
        "msg_id": msg_id,                       # panel message to edit in place
        "deadline": time.time() + PENDING_TTL,
    }


def _expired(entry):
    return time.time() > entry["deadline"]


def _try_int(s):
    try:
        return int(s.strip())
    except Exception:
        return None


# ═══════════════════════════════════════════════════════════════════════
#  HELPERS
# ═══════════════════════════════════════════════════════════════════════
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
    except MessageNotModified:
        pass


async def _render_panel_by_key(client, key):
    """Return (text, markup) for a given panel key — used to re-render after pending input."""
    if key == "settings":
        return await build_main_panel()
    if key == "p_admin":
        return await _admins_panel_text()
    if key == "p_fsub":
        return await _fsub_panel(client)
    if key == "p_caption":
        return await _caption_panel()
    if key == "p_button":
        return await _button_panel()
    if key == "p_shortener":
        return await _shortener_panel()
    if key == "p_verification":
        return await _verification_panel()
    if key == "p_autodel":
        return await _autodel_panel()
    if key == "p_bans":
        return await _bans_panel(client)
    if key == "p_premium":
        return await _premium_panel(client)
    if key == "p_stats":
        return await _stats_panel(client)
    return await build_main_panel()


# ═══════════════════════════════════════════════════════════════════════
#  MAIN PANEL — 3 columns
# ═══════════════════════════════════════════════════════════════════════
async def build_main_panel():
    protect_on = await db.get_protect_content()
    text = (
        "<b>⚙️ Bᴏᴛ Sᴇᴛᴛɪɴɢs</b>\n\n"
        "<blockquote>Tap a section to manage.</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("👤 Aᴅᴍ",  callback_data="p_admin"),
         InlineKeyboardButton("📢 Fsᴜʙ", callback_data="p_fsub"),
         InlineKeyboardButton("📝 Cᴀᴘ",  callback_data="p_caption")],
        [InlineKeyboardButton("🔘 Bᴛɴ",   callback_data="p_button"),
         InlineKeyboardButton("🔗 Sʜʀ",   callback_data="p_shortener"),
         InlineKeyboardButton("✅ Vᴇʀ",   callback_data="p_verification")],
        [InlineKeyboardButton("⏱ Aᴜᴛᴏ-D", callback_data="p_autodel"),
         InlineKeyboardButton("🚫 Bᴀɴ",   callback_data="p_bans"),
         InlineKeyboardButton("💎 Pʀᴇᴍ",  callback_data="p_premium")],
        [InlineKeyboardButton(
            f"🛡 Pʀᴏᴛᴇᴄᴛ: {mark(protect_on)}",
            callback_data=f"toggle_protect_{'off' if protect_on else 'on'}"),
         InlineKeyboardButton("📊 Sᴛᴀᴛs", callback_data="p_stats")],
        [InlineKeyboardButton("🔄 Rᴇғʀᴇsʜ", callback_data="settings"),
         InlineKeyboardButton("✖ Cʟᴏsᴇ", callback_data="close")],
    ]
    return text, InlineKeyboardMarkup(kb)


@Bot.on_message(filters.command("settings") & filters.private & admin)
async def settings_cmd(client: Client, message: Message):
    text, kb = await build_main_panel()
    await message.reply(text=text, reply_markup=kb, disable_web_page_preview=True)


# ═══════════════════════════════════════════════════════════════════════
#  ADMINS
# ═══════════════════════════════════════════════════════════════════════
async def _admins_panel_text():
    admins = await db.get_all_admins()
    body = "\n".join(f"• <code>{a}</code>" for a in admins) or "<i>— none —</i>"
    text = (
        f"<b>👤 Aᴅᴍɪɴs ({len(admins)})</b>\n\n"
        f"<blockquote>{body}</blockquote>\n\n"
        f"<i>Admins can use every panel button and run admin commands.</i>"
    )
    kb = [
        [InlineKeyboardButton("➕ Aᴅᴅ", callback_data="p_admin_add"),
         InlineKeyboardButton("➖ Rᴇᴍᴏᴠᴇ", callback_data="p_admin_rm")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  FORCE-SUB  (with embedded expiry)
# ═══════════════════════════════════════════════════════════════════════
async def _fsub_panel(client: Client):
    channels = await db.show_channels()
    fs_on = (await db.get_fs_timer()) > 0
    fs_t = await db.get_fs_timer()
    fs_saved = await db.get_fs_timer_saved()

    if not channels:
        body = "<i>— no channels —</i>"
    else:
        lines = []
        for cid in channels:
            try:
                chat = await client.get_chat(cid)
                mode = await db.get_channel_mode(cid)
                tag = "🟢 ON " if mode == "on" else "🔴 OFF"
                lines.append(f"{tag} · <b>{chat.title}</b> · <code>{cid}</code>")
            except Exception:
                lines.append(f"⚠️ <code>{cid}</code> (unavailable)")
        body = "\n".join(lines)

    fs_detail = (
        f"✅ ON — invite links expire after <b>{fs_t}s</b> ({get_exp_time(fs_t)})."
        if fs_on else
        f"❌ OFF — invite links never expire.\n"
        f"   <i>Saved: {fs_saved}s ({get_exp_time(fs_saved)}) — restores on Enable.</i>"
    )

    text = (
        f"<b>📢 Fᴏʀᴄᴇ-Sᴜʙ Cʜᴀɴɴᴇʟs ({len(channels)})</b>\n\n"
        f"<blockquote expandable>{body}</blockquote>\n\n"
        f"<b>Wʜᴀᴛ ᴛʜᴇ ᴄᴏʟᴏʀs ᴍᴇᴀɴ:</b>\n"
        f"🟢 Request ON — join-request counts as subscribed.\n"
        f"🔴 Request OFF — must actually join.\n\n"
        f"<b>📢 Iɴᴠɪᴛᴇ Lɪɴᴋ Exᴘɪʀʏ</b>\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(fs_on)}\n"
        f"<b>Tɪᴍᴇʀ:</b> <code>{fs_t}s</code> "
        f"(<code>{get_exp_time(fs_t)}</code>)\n\n"
        f"{fs_detail}\n"
        f"<b>Rᴀɴɢᴇ:</b> <code>60s</code> to <code>79200s</code></blockquote>"
    )

    kb = [
        [InlineKeyboardButton("➕ Aᴅᴅ Cʜᴀɴɴᴇʟ", callback_data="p_fsub_add"),
         InlineKeyboardButton("➖ Rᴇᴍᴏᴠᴇ", callback_data="p_fsub_rm")],
        [InlineKeyboardButton("🔀 Tᴏɢɢʟᴇ Mᴏᴅᴇ", callback_data="p_fsub_mode")],
        [InlineKeyboardButton(
            "❌ Disable Expiry" if fs_on else "✅ Enable Expiry",
            callback_data=f"toggle_fs_timer_{'off' if fs_on else 'on'}")],
        [InlineKeyboardButton("✏️ Change Expiry", callback_data="p_fs_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  CAPTION
# ═══════════════════════════════════════════════════════════════════════
async def _caption_panel():
    cap = await db.get_custom_caption()
    hide = await db.get_hide_caption()
    preview = short(cap, 120) if cap else "<i>— not set —</i>"
    text = (
        f"<b>📝 Cᴀᴘᴛɪᴏɴ Sᴇᴛᴛɪɴɢs</b>\n\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(not hide)}\n"
        f"<b>Cᴜʀʀᴇɴᴛ:</b>\n<code>{preview}</code></blockquote>\n\n"
        f"<b>Wʜᴀᴛ ᴛʜᴇ ᴛᴏɢɢʟᴇ ᴅᴏᴇs:</b>\n"
        f"✅ ON → custom caption appended to every file.\n"
        f"❌ OFF → files send with original caption only."
    )
    kb = [
        [InlineKeyboardButton(f"🙈 Hɪᴅᴇ Cᴀᴘᴛɪᴏɴ: {mark(hide)}",
                              callback_data=f"toggle_hidecap_{'off' if hide else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ Cᴀᴘᴛɪᴏɴ", callback_data="p_caption_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  CHANNEL BUTTON
# ═══════════════════════════════════════════════════════════════════════
async def _button_panel():
    data = await db.get_button()
    on = data["enabled"]
    text = (
        f"<b>🔘 Cʜᴀɴɴᴇʟ Bᴜᴛᴛᴏɴ</b>\n\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(on)}\n"
        f"<b>Tᴇxᴛ:</b> <code>{data['text']}</code>\n"
        f"<b>URL:</b> <code>{data['url']}</code></blockquote>\n\n"
        f"<b>Wʜᴀᴛ ɪᴛ ᴅᴏᴇs:</b> inline button under every delivered file."
    )
    kb = [
        [InlineKeyboardButton(f"🔘 Tᴏɢɢʟᴇ: {mark(on)}",
                              callback_data=f"toggle_button_{'off' if on else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ Bᴜᴛᴛᴏɴ", callback_data="p_button_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SHORTENER
# ═══════════════════════════════════════════════════════════════════════
async def _shortener_panel():
    cfg = await db.get_shortener_cfg()
    on = await db.get_shortner_status()
    text = (
        f"<b>🔗 Sʜᴏʀᴛᴇɴᴇʀ</b>\n\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(on)}\n"
        f"<b>API:</b> <code>{cfg['api']}</code>\n"
        f"<b>URL:</b> <code>{cfg['url']}</code>\n"
        f"<b>Tᴜᴛᴏʀɪᴀʟ:</b> <code>{cfg['tutorial']}</code></blockquote>\n\n"
        f"<b>Wʜᴀᴛ ɪᴛ ᴅᴏᴇs:</b> when ON, file links are wrapped through your shortener."
    )
    kb = [
        [InlineKeyboardButton(f"🔗 Sʜᴏʀᴛ: {mark(on)}",
                              callback_data=f"toggle_shortner_{'off' if on else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ API+URL", callback_data="p_shtr_api"),
         InlineKeyboardButton("🎓 Sᴇᴛ Tᴜᴛ", callback_data="p_shtr_tut")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  VERIFICATION
# ═══════════════════════════════════════════════════════════════════════
async def _verification_panel():
    cfg = await db.get_verification_cfg()
    on = await db.verification_status()
    expiry = await db.get_verify_expire()
    text = (
        f"<b>✅ Vᴇʀɪғɪᴄᴀᴛɪᴏɴ</b>\n\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(on)}\n"
        f"<b>API:</b> <code>{cfg['api']}</code>\n"
        f"<b>URL:</b> <code>{cfg['url']}</code>\n"
        f"<b>Tᴜᴛᴏʀɪᴀʟ:</b> <code>{cfg['tutorial']}</code>\n"
        f"<b>Tᴏᴋᴇɴ Vᴀʟɪᴅɪᴛʏ:</b> <code>{get_exp_time(expiry)}</code> "
        f"(<code>{expiry}s</code>)</blockquote>\n\n"
        f"<b>Wʜᴀᴛ ɪᴛ ᴅᴏᴇs:</b> when ON, non-premium users must pass one shortlink."
    )
    kb = [
        [InlineKeyboardButton(f"✅ Vᴇʀɪғʏ: {mark(on)}",
                              callback_data=f"toggle_verification_{'off' if on else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ API+URL", callback_data="p_vry_api"),
         InlineKeyboardButton("🎓 Sᴇᴛ Tᴜᴛ", callback_data="p_vry_tut")],
        [InlineKeyboardButton("⏱ Sᴇᴛ Exᴘɪʀʏ", callback_data="p_vry_exp")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  AUTO-DELETE
# ═══════════════════════════════════════════════════════════════════════
async def _autodel_panel():
    on = await db.get_auto_delete_status()
    t = await db.get_del_timer()
    saved = await db.get_del_timer_saved()
    detail = (
        f"✅ ON — every delivered file is deleted after <b>{t}s</b> "
        f"({get_exp_time(t)})."
        if on else
        f"❌ OFF — delivered files are never auto-deleted.\n"
        f"   <i>Saved timer: {saved}s ({get_exp_time(saved)}) — "
        f"restores on Enable.</i>"
    )
    text = (
        f"<b>⏱ Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ Fɪʟᴇs</b>\n\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(on)}\n"
        f"<b>Tɪᴍᴇʀ:</b> <code>{t}s</code> "
        f"(<code>{get_exp_time(t)}</code>)</blockquote>\n\n"
        f"<b>Wʜᴀᴛ ɪᴛ ᴅᴏᴇs:</b>\n{detail}\n\n"
        f"<b>Rᴀɴɢᴇ:</b> <code>60s</code> to <code>79200s</code> "
        f"(1 min – 22 hrs)."
    )
    kb = [
        [InlineKeyboardButton(
            "❌ Dɪsᴀʙʟᴇ" if on else "✅ Eɴᴀʙʟᴇ",
            callback_data=f"toggle_auto_delete_{'off' if on else 'on'}")],
        [InlineKeyboardButton("✏️ Cʜᴀɴɢᴇ", callback_data="p_dlt_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  BANS
# ═══════════════════════════════════════════════════════════════════════
async def _bans_panel(client: Client):
    banned = await db.get_ban_users()
    text = (
        f"<b>🚫 Bᴀɴ Lɪsᴛ ({len(banned)})</b>\n\n"
        f"<blockquote>Banned users cannot use the bot at all.</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("📄 Vɪᴇᴡ Lɪsᴛ", callback_data="p_ban_list")],
        [InlineKeyboardButton("➕ Bᴀɴ", callback_data="p_ban_add"),
         InlineKeyboardButton("➖ Uɴʙᴀɴ", callback_data="p_ban_rm")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


BAN_SPLIT_LIMIT = 50


async def _send_ban_list(client: Client, chat_id: int, reply_to: int = None):
    banned = await db.get_ban_users()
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

    if len(banned) <= BAN_SPLIT_LIMIT:
        body = "\n".join(f"<code>{l}</code>" for l in lines)
        return await client.send_message(
            chat_id,
            f"<b>🚫 Bᴀɴ Lɪsᴛ ({len(banned)})</b>\n\n<blockquote expandable>{body}</blockquote>",
            reply_to_message_id=reply_to,
        )

    fname = f"banlist_{int(time.time())}.txt"
    with open(fname, "w", encoding="utf-8") as f:
        f.write(f"Ban list — {len(banned)} users\nGenerated: {datetime.now().isoformat()}\n\n")
        f.write("\n".join(lines))
    await client.send_document(
        chat_id, fname,
        caption=f"<b>🚫 Bᴀɴ Lɪsᴛ ({len(banned)} users)</b>\nToo long — attached as .txt.",
        reply_to_message_id=reply_to,
    )
    try:
        os.remove(fname)
    except Exception:
        pass


# ═══════════════════════════════════════════════════════════════════════
#  PREMIUM
# ═══════════════════════════════════════════════════════════════════════
async def _premium_panel(client: Client):
    from database.db_premium import list_premium_users
    active = await list_premium_users()
    text = (
        f"<b>💎 Pʀᴇᴍɪᴜᴍ Usᴇʀs ({len(active)})</b>\n\n"
        f"<blockquote>Premium users skip verification and shortener.</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("📄 Vɪᴇᴡ Lɪsᴛ", callback_data="p_prem_list")],
        [InlineKeyboardButton("➕ Aᴅᴅ", callback_data="p_prem_add"),
         InlineKeyboardButton("➖ Rᴇᴍᴏᴠᴇ", callback_data="p_prem_rm")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  STATS
# ═══════════════════════════════════════════════════════════════════════
async def _stats_panel(client: Client):
    users = await db.full_userbase()
    admins = await db.get_all_admins()
    banned = await db.get_ban_users()
    channels = await db.show_channels()
    fsub_stats = await db.get_fsub_stats()
    total_verify = await db.get_total_verify_count()
    uptime = get_readable_time((datetime.now() - client.uptime).seconds)

    text = f"""<b>📊 Bᴏᴛ Sᴛᴀᴛs</b>

<blockquote expandable><b>⏳ Uᴘᴛɪᴍᴇ:</b> <code>{uptime}</code>
<b>👥 Usᴇʀs:</b> <code>{len(users)}</code>
<b>👤 Aᴅᴍɪɴs:</b> <code>{len(admins)}</code>
<b>🚫 Bᴀɴɴᴇᴅ:</b> <code>{len(banned)}</code>
<b>📢 Fᴏʀᴄᴇ-Sᴜʙ:</b> <code>{len(channels)}</code> (enabled {fsub_stats['enabled']})
<b>✅ Vᴇʀɪғɪᴇᴅ Tᴏᴅᴀʏ:</b> <code>{total_verify}</code></blockquote>"""
    kb = [[InlineKeyboardButton("🔄 Rᴇғʀᴇsʜ", callback_data="p_stats"),
           InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")]]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  PENDING INPUT CONSUMER
# ═══════════════════════════════════════════════════════════════════════
async def _process_pending(client, message, entry):
    action = entry["action"]
    text = (message.text or "").strip()

    if action == "admin_add":
        uid = _try_int(text)
        if uid is None or len(str(abs(uid))) < 6:
            return False, "❌ Invalid user ID.", "p_admin"
        if await db.admin_exist(uid):
            return False, f"⚠️ <code>{uid}</code> is already an admin.", "p_admin"
        await db.add_admin(uid)
        return True, f"✅ Admin <code>{uid}</code> added.", "p_admin"

    if action == "fsub_add":
        cid = _try_int(text)
        if cid is None or not str(cid).startswith("-100"):
            return False, "❌ Invalid channel ID (must start -100).", "p_fsub"
        if await db.channel_exist(cid):
            return False, "⚠️ Already exists.", "p_fsub"
        try:
            chat = await client.get_chat(cid)
            from pyrogram.enums import ChatMemberStatus, ChatType
            if chat.type not in (ChatType.CHANNEL, ChatType.SUPERGROUP):
                return False, "❌ Not a channel/supergroup.", "p_fsub"
            bm = await client.get_chat_member(chat.id, "me")
            if bm.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER):
                return False, "❌ Bot must be admin there.", "p_fsub"
        except Exception as e:
            return False, f"❌ Cannot access: <code>{e}</code>", "p_fsub"
        await db.add_channel(cid)
        return True, f"✅ Channel <code>{cid}</code> added.", "p_fsub"

    if action == "caption_set":
        if not text:
            return False, "❌ Caption cannot be empty.", "p_caption"
        await db.set_custom_caption(text)
        return True, "✅ Caption updated.", "p_caption"

    if action == "button_set":
        if "|" not in text:
            return False, "❌ Format: <code>Text | https://t.me/link</code>", "p_button"
        label, url = [x.strip() for x in text.split("|", 1)]
        if not label or not url.startswith(("http://", "https://", "tg://")):
            return False, "❌ Invalid text or URL.", "p_button"
        await db.set_button(label, url)
        return True, "✅ Button updated.", "p_button"

    if action == "shtr_api":
        if "|" not in text:
            return False, "❌ Format: <code>API | URL</code>", "p_shortener"
        api, url = [x.strip() for x in text.split("|", 1)]
        if not url.startswith(("http://", "https://")):
            return False, "❌ URL must start http(s)://", "p_shortener"
        old = await db.get_shortener_cfg()
        tut = old["tutorial"] if old["tutorial"] != "Not Set" else None
        await db.set_shortener_cfg(api, url, tut)
        return True, "✅ Shortener API+URL saved.", "p_shortener"

    if action == "shtr_tut":
        if not text.startswith(("http://", "https://")):
            return False, "❌ Must start http(s)://", "p_shortener"
        old = await db.get_shortener_cfg()
        if old["api"] == "Not Set" or old["url"] == "Not Set":
            return False, "⚠️ Set API+URL first.", "p_shortener"
        await db.set_shortener_cfg(old["api"], old["url"], text)
        return True, "✅ Shortener tutorial saved.", "p_shortener"

    if action == "vry_api":
        if "|" not in text:
            return False, "❌ Format: <code>API | URL</code>", "p_verification"
        api, url = [x.strip() for x in text.split("|", 1)]
        if not url.startswith(("http://", "https://")):
            return False, "❌ URL must start http(s)://", "p_verification"
        old = await db.get_verification_cfg()
        tut = old["tutorial"] if old["tutorial"] != "Not Set" else None
        await db.set_verification_cfg(api, url, tut)
        return True, "✅ Verification API+URL saved.", "p_verification"

    if action == "vry_tut":
        if not text.startswith(("http://", "https://")):
            return False, "❌ Must start http(s)://", "p_verification"
        old = await db.get_verification_cfg()
        if old["api"] == "Not Set" or old["url"] == "Not Set":
            return False, "⚠️ Set API+URL first.", "p_verification"
        await db.set_verification_cfg(old["api"], old["url"], text)
        return True, "✅ Verification tutorial saved.", "p_verification"

    if action == "vry_exp":
        n = _try_int(text)
        if n is None or n <= 0:
            return False, "❌ Send a positive integer (seconds).", "p_verification"
        await db.set_verify_expire(n)
        return True, f"✅ Verify expiry: <code>{n}s</code>.", "p_verification"

    if action == "dlt_set":
        n = _try_int(text)
        if n is None or n < 0:
            return False, "❌ Send ≥ 0 seconds.", "p_autodel"
        if 0 < n < 60:
            return False, "❌ Minimum is <b>60s</b> (or 0 to disable).", "p_autodel"
        if n > 79200:
            return False, "❌ Maximum is <b>79200s</b> (22 hrs).", "p_autodel"
        await db.set_del_timer(n)
        state = "ON" if n > 0 else "OFF"
        return True, f"✅ Auto-delete {state} — <code>{n}s</code>.", "p_autodel"

    if action == "fs_set":
        n = _try_int(text)
        if n is None or n < 0:
            return False, "❌ Send ≥ 0 seconds.", "p_fsub"
        if 0 < n < 60:
            return False, "❌ Minimum is <b>60s</b> (or 0 to disable).", "p_fsub"
        if n > 79200:
            return False, "❌ Maximum is <b>79200s</b> (22 hrs).", "p_fsub"
        await db.set_fs_timer(n)
        state = f"{n}s" if n > 0 else "never expire"
        return True, f"✅ F-S link expiry: {state}.", "p_fsub"

    if action == "ban_add":
        ids = text.split()
        if not ids:
            return False, "❌ No IDs given.", "p_bans"
        added, skipped = 0, 0
        for tok in ids:
            uid = _try_int(tok)
            if uid is None or len(str(abs(uid))) < 6:
                skipped += 1
                continue
            if await db.admin_exist(uid) or uid == OWNER_ID:
                skipped += 1
                continue
            if await db.ban_user_exist(uid):
                skipped += 1
                continue
            await db.add_ban_user(uid)
            added += 1
        return True, f"✅ Banned {added}, skipped {skipped}.", "p_bans"

    if action == "unban_all":
        if text.lower() == "all":
            for uid in await db.get_ban_users():
                await db.del_ban_user(uid)
            return True, "✅ Ban list cleared.", "p_bans"
        ids = [_try_int(t) for t in text.split()]
        ids = [i for i in ids if i]
        if not ids:
            return False, "❌ Send <code>all</code> or user IDs.", "p_bans"
        removed = 0
        for uid in ids:
            if await db.ban_user_exist(uid):
                await db.del_ban_user(uid)
                removed += 1
        return True, f"✅ Unbanned {removed}.", "p_bans"

    if action == "prem_add":
        parts = text.split()
        if len(parts) != 3:
            return False, "❌ Format: <code>user_id value unit</code>", "p_premium"
        uid = _try_int(parts[0])
        val = _try_int(parts[1])
        unit = parts[2].lower()
        if uid is None or val is None or unit not in ("s", "m", "h", "d", "y"):
            return False, "❌ Invalid format. Unit: s/m/h/d/y", "p_premium"
        from database.db_premium import add_premium
        exp = await add_premium(uid, val, unit)
        return True, f"✅ <code>{uid}</code> premium until <code>{exp}</code>.", "p_premium"

    return False, "⚠️ Unknown action.", "settings"


@Bot.on_message(filters.private & filters.text & ~filters.command([
    "start", "help", "settings", "plan", "myplan", "request",
    "ban", "unban", "banlist", "broadcast", "pbroadcast", "dbroadcast",
    "batch", "genlink", "custom_batch", "gl", "gl1",
    "addpremium", "remove_premium", "premium_users",
]))
async def pending_input_handler(client: Client, message: Message):
    key = (message.chat.id, message.from_user.id)
    entry = PENDING.get(key)
    if not entry:
        return
    if not (message.from_user.id == OWNER_ID or await db.admin_exist(message.from_user.id)):
        return

    if _expired(entry):
        PENDING.pop(key, None)
        return await message.reply(
            "⌛ <b>Time expired.</b>\nThe 30-second window has passed. "
            "Start again from /settings.",
            quote=True,
        )

    ok, text, back = await _process_pending(client, message, entry)

    # consume pending + delete the user's raw input
    PENDING.pop(key, None)
    try:
        await message.delete()
    except Exception:
        pass

    msg_id = entry.get("msg_id")
    if msg_id:
        try:
            # 1) show result on the SAME panel message
            await client.edit_message_text(
                chat_id=message.chat.id,
                message_id=msg_id,
                text=text,
                reply_markup=back_kb(back, "« ʙᴀᴄᴋ ᴛᴏ ᴘᴀɴᴇʟ"),
            )
            # 2) brief pause so the user sees the ✅/❌
            await asyncio.sleep(1.2)
            # 3) re-render the parent panel on the SAME message
            text2, kb2 = await _render_panel_by_key(client, back)
            await client.edit_message_text(
                chat_id=message.chat.id,
                message_id=msg_id,
                text=text2,
                reply_markup=kb2,
                disable_web_page_preview=True,
            )
        except MessageNotModified:
            pass
        except Exception as e:
            print(f"[pending edit] {e}")
    else:
        # fallback for legacy pending entries without msg_id
        await message.reply(
            text, quote=True,
            reply_markup=back_kb(back, "« ʙᴀᴄᴋ ᴛᴏ ᴘᴀɴᴇʟ"),
        )
