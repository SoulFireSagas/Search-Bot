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
#  PENDING INPUT STORE (30-second window)
# ═══════════════════════════════════════════════════════════════════════
PENDING = {}
PENDING_TTL = 30

def _set_pending(chat_id, user_id, action, extra=None):
    PENDING[(chat_id, user_id)] = {
        "action": action, "extra": extra or {},
        "deadline": time.time() + PENDING_TTL,
    }

def _expired(entry):
    return time.time() > entry["deadline"]

def _try_int(s):
    try:    return int(s.strip())
    except: return None


# ═══════════════════════════════════════════════════════════════════════
#  HELPERS
# ═══════════════════════════════════════════════════════════════════════
def mark(b): return "✅ ON" if b else "❌ OFF"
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


# ═══════════════════════════════════════════════════════════════════════
#  MAIN PANEL
# ═══════════════════════════════════════════════════════════════════════
async def build_main_panel():
    text = (
        "<b>⚙️ Bᴏᴛ Sᴇᴛᴛɪɴɢs</b>\n\n"
        "<blockquote>Pick a section below to manage.</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("👤 Aᴅᴍɪɴs",      callback_data="p_admin"),
         InlineKeyboardButton("📢 Fᴏʀᴄᴇ-Sᴜʙ",   callback_data="p_fsub")],
        [InlineKeyboardButton("📝 Cᴀᴘᴛɪᴏɴ",      callback_data="p_caption"),
         InlineKeyboardButton("🔘 Bᴜᴛᴛᴏɴ",       callback_data="p_button")],
        [InlineKeyboardButton("🔗 Sʜᴏʀᴛᴇɴᴇʀ",   callback_data="p_shortener"),
         InlineKeyboardButton("✅ Vᴇʀɪғɪᴄᴀᴛɪᴏɴ", callback_data="p_verification")],
        [InlineKeyboardButton("⏱ Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ",  callback_data="p_autodel"),
         InlineKeyboardButton("📢 F-S Exᴘɪʀʏ",   callback_data="p_fsexp")],
        [InlineKeyboardButton("🚫 Bᴀɴ Lɪsᴛ",     callback_data="p_bans"),
         InlineKeyboardButton("💎 Pʀᴇᴍɪᴜᴍ",      callback_data="p_premium")],
        [InlineKeyboardButton("📊 Sᴛᴀᴛs",        callback_data="p_stats")],
        [InlineKeyboardButton("🔄 Rᴇғʀᴇsʜ",      callback_data="settings"),
         InlineKeyboardButton("✖ Cʟᴏsᴇ",         callback_data="close")],
    ]
    return text, InlineKeyboardMarkup(kb)


@Bot.on_message(filters.command("settings") & filters.private & admin)
async def settings_cmd(client: Client, message: Message):
    text, kb = await build_main_panel()
    await message.reply(text=text, reply_markup=kb, disable_web_page_preview=True)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: ADMINS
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
#  SECTION: FORCE-SUB
# ═══════════════════════════════════════════════════════════════════════
async def _fsub_panel(client: Client):
    channels = await db.show_channels()
    if not channels:
        body = "<i>— no channels —</i>"
    else:
        lines = []
        for cid in channels:
            try:
                chat = await client.get_chat(cid)
                mode = await db.get_channel_mode(cid)
                tag = "🟢 Request ON " if mode == "on" else "🔴 Request OFF"
                lines.append(f"{tag} · <b>{chat.title}</b> · <code>{cid}</code>")
            except Exception:
                lines.append(f"⚠️ <code>{cid}</code> (unavailable)")
        body = "\n".join(lines)

    text = (
        f"<b>📢 Fᴏʀᴄᴇ-Sᴜʙ Cʜᴀɴɴᴇʟs ({len(channels)})</b>\n\n"
        f"<blockquote expandable>{body}</blockquote>\n\n"
        f"<b>Wʜᴀᴛ ᴛʜᴇ ᴄᴏʟᴏʀs ᴍᴇᴀɴ:</b>\n"
        f"🟢 <b>Request ON</b> — users can request to join; request counts as subscribed.\n"
        f"🔴 <b>Request OFF</b> — user must actually join the channel."
    )
    kb = [
        [InlineKeyboardButton("➕ Aᴅᴅ Cʜᴀɴɴᴇʟ", callback_data="p_fsub_add"),
         InlineKeyboardButton("➖ Rᴇᴍᴏᴠᴇ", callback_data="p_fsub_rm")],
        [InlineKeyboardButton("🔀 Tᴏɢɢʟᴇ Pᴇʀ-Cʜᴀɴɴᴇʟ Mᴏᴅᴇ", callback_data="p_fsub_mode")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: CAPTION
# ═══════════════════════════════════════════════════════════════════════
async def _caption_panel():
    cap = await db.get_custom_caption()
    hide = await db.get_hide_caption()
    preview = short(cap, 120) if cap else "<i>— not set —</i>"
    text = (
        f"<b>📝 Cᴀᴘᴛɪᴏɴ Sᴇᴛᴛɪɴɢs</b>\n\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(not hide)}\n"
        f"<b>Cᴜʀʀᴇɴᴛ ᴄᴀᴘᴛɪᴏɴ:</b>\n<code>{preview}</code></blockquote>\n\n"
        f"<b>Wʜᴀᴛ ᴛʜᴇ ᴛᴏɢɢʟᴇ ᴅᴏᴇs:</b>\n"
        f"✅ ON → custom caption is appended to every file.\n"
        f"❌ OFF → files send with their original caption only."
    )
    kb = [
        [InlineKeyboardButton(f"🙈 Hɪᴅᴇ Cᴀᴘᴛɪᴏɴ: {mark(hide)}",
                              callback_data=f"toggle_hidecap_{'off' if hide else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ Cᴀᴘᴛɪᴏɴ", callback_data="p_caption_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: CHANNEL BUTTON
# ═══════════════════════════════════════════════════════════════════════
async def _button_panel():
    data = await db.get_button()
    on = data["enabled"]
    text = (
        f"<b>🔘 Cʜᴀɴɴᴇʟ Bᴜᴛᴛᴏɴ</b>\n\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(on)}\n"
        f"<b>Tᴇxᴛ:</b> <code>{data['text']}</code>\n"
        f"<b>URL:</b> <code>{data['url']}</code></blockquote>\n\n"
        f"<b>Wʜᴀᴛ ɪᴛ ᴅᴏᴇs:</b> an inline button added under every delivered file."
    )
    kb = [
        [InlineKeyboardButton(f"🔘 Tᴏɢɢʟᴇ: {mark(on)}",
                              callback_data=f"toggle_button_{'off' if on else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ Bᴜᴛᴛᴏɴ", callback_data="p_button_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: SHORTENER (no timer)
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
        f"<b>Wʜᴀᴛ ɪᴛ ᴅᴏᴇs:</b> when ON, file links are wrapped through your shortener before delivery."
    )
    kb = [
        [InlineKeyboardButton(f"🔗 Sʜᴏʀᴛᴇɴᴇʀ: {mark(on)}",
                              callback_data=f"toggle_shortner_{'off' if on else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ API+URL", callback_data="p_shtr_api"),
         InlineKeyboardButton("🎓 Sᴇᴛ Tᴜᴛᴏʀɪᴀʟ", callback_data="p_shtr_tut")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: VERIFICATION (own API/URL/tutorial + timer)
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
        f"<b>Wʜᴀᴛ ɪᴛ ᴅᴏᴇs:</b> when ON, non-premium users must pass one shortlink before receiving files."
    )
    kb = [
        [InlineKeyboardButton(f"✅ Vᴇʀɪғʏ: {mark(on)}",
                              callback_data=f"toggle_verification_{'off' if on else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ API+URL", callback_data="p_vry_api"),
         InlineKeyboardButton("🎓 Sᴇᴛ Tᴜᴛᴏʀɪᴀʟ", callback_data="p_vry_tut")],
        [InlineKeyboardButton("⏱ Sᴇᴛ Exᴘɪʀʏ", callback_data="p_vry_exp")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: AUTO-DELETE (files only)
# ═══════════════════════════════════════════════════════════════════════
async def _autodel_panel():
    on = await db.get_auto_delete_status()
    t = await db.get_del_timer()
    detail = (
        f"✅ ON — every delivered file is deleted after <b>{t}s</b>."
        if on else
        "❌ OFF — delivered files are never auto-deleted.\n"
        "   <i>(0 seconds = OFF)</i>"
    )
    text = (
        f"<b>⏱ Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ Fɪʟᴇs</b>\n\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(on)}\n"
        f"<b>Tɪᴍᴇʀ:</b> <code>{t}s</code> "
        f"(<code>{get_exp_time(t)}</code>)</blockquote>\n\n"
        f"<b>Wʜᴀᴛ ɪᴛ ᴅᴏᴇs:</b>\n{detail}\n\n"
        f"<b>Nᴏᴛᴇ:</b> this is only for files/messages. Force-sub link expiry has its own section."
    )
    kb = [
        [InlineKeyboardButton(f"⏱ Aᴜᴛᴏ-Dᴇʟ: {mark(on)}",
                              callback_data=f"toggle_auto_delete_{'off' if on else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ Tɪᴍᴇ", callback_data="p_dlt_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: FORCE-SUB LINK EXPIRY (no toggle)
# ═══════════════════════════════════════════════════════════════════════
async def _fsexp_panel():
    t = await db.get_fs_timer()
    detail = (
        f"Invite links expire after <b>{t}s</b> ({get_exp_time(t)})."
        if t > 0 else
        "Invite links <b>never expire</b>."
    )
    text = (
        f"<b>📢 Fᴏʀᴄᴇ-Sᴜʙ Lɪɴᴋ Exᴘɪʀʏ</b>\n\n"
        f"<blockquote><b>Tɪᴍᴇʀ:</b> <code>{t}s</code></blockquote>\n\n"
        f"<b>Wʜᴀᴛ ɪᴛ ᴅᴏᴇs:</b>\n{detail}\n\n"
        f"<b>Nᴏᴛᴇ:</b> this is only for the <i>join links</i> shown to unsubscribed users."
    )
    kb = [
        [InlineKeyboardButton("✏️ Sᴇᴛ Tɪᴍᴇ", callback_data="p_fs_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: BANS
# ═══════════════════════════════════════════════════════════════════════
async def _bans_panel(client: Client):
    banned = await db.get_ban_users()
    text = (
        f"<b>🚫 Bᴀɴ Lɪsᴛ ({len(banned)})</b>\n\n"
        f"<blockquote>Banned users cannot use the bot at all.</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("📄 Vɪᴇᴡ Lɪsᴛ", callback_data="p_ban_list")],
        [InlineKeyboardButton("➕ Bᴀɴ Usᴇʀ", callback_data="p_ban_add"),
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
        f.write(f"Ban list — {len(banned)} users\n"
                f"Generated: {datetime.now().isoformat()}\n\n")
        f.write("\n".join(lines))
    await client.send_document(
        chat_id, fname,
        caption=f"<b>🚫 Bᴀɴ Lɪsᴛ ({len(banned)} users)</b>\n"
                f"Too long to show inline — attached as .txt.",
        reply_to_message_id=reply_to,
    )
    try: os.remove(fname)
    except: pass


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: PREMIUM
# ═══════════════════════════════════════════════════════════════════════
async def _premium_panel(client: Client):
    from database.db_premium import collection, list_premium_users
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
#  SECTION: STATS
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
<b>✅ Vᴇʀɪғɪᴇᴅ Tᴏᴅᴀʏ:</b> <code>{total_verify}</code></b></blockquote>"""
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
            return False, f"⚠️ Already exists.", "p_fsub"
        try:
            chat = await client.get_chat(cid)
            from pyrogram.enums import ChatMemberStatus, ChatType
            if chat.type not in (ChatType.CHANNEL, ChatType.SUP
