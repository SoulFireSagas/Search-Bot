# plugins/panel.py
import asyncio
import time
import os
from datetime import datetime
import aiohttp
from pyrogram import Client, filters
from pyrogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
)
from pyrogram.errors import MessageNotModified

from bot import Bot
from config import OWNER_ID, IMGBB_API_KEY, _DEFAULTS
from helper_func import get_exp_time, get_readable_time, admin
from database.fsettings_helper import (
    global_add_admin, global_del_admin, global_list_admins,
    global_add_ban, global_del_ban, global_list_bans,
    global_add_premium, global_remove_premium, global_list_premium,
)


PENDING_TTL = 30

_PHOTO_TARGETS = [
    ("start_pic", "start"),
    ("force_pic", "fsub"),
    ("shortener_pic", "shortner"),
]

_TEXT_TARGETS = [
    ("start_msg", "start"),
    ("force_msg", "fsub"),
    ("short_msg", "short"),
    ("non_short_msg", "non_short"),
    ("fallback_msg", "fallback"),
    ("about_txt", "about"),
    ("help_txt", "help"),
]
_TEXT_SHORT_TO_KEY = {short: key for key, short in _TEXT_TARGETS}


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
    except MessageNotModified:
        pass


async def _upload_to_imgbb(client: Bot, msg: Message) -> str:
    tg_file_id = msg.photo.file_id if getattr(msg, "photo", None) else ""
    if not IMGBB_API_KEY:
        return tg_file_id
    tmp_path = None
    try:
        tmp_path = await client.download_media(msg)
        if not tmp_path or not os.path.exists(tmp_path):
            return tg_file_id
        async with aiohttp.ClientSession() as session:
            with open(tmp_path, "rb") as f:
                data = aiohttp.FormData()
                data.add_field("key", IMGBB_API_KEY)
                data.add_field("image", f, filename=os.path.basename(tmp_path))
                async with session.post(
                    "https://api.imgbb.com/1/upload",
                    data=data,
                    timeout=aiohttp.ClientTimeout(total=30),
                ) as resp:
                    payload = await resp.json(content_type=None)
                    if resp.status == 200 and payload.get("success"):
                        info = payload.get("data") or {}
                        return info.get("url") or info.get("display_url") or tg_file_id
    except Exception:
        pass
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass
    return tg_file_id


async def _render_panel_by_key(client, key):
    if key == "settings":
        return await build_main_panel(client)
    if key == "p_admin":
        return await _admins_panel_text(client)
    if key == "p_fsub":
        return await _fsub_panel(client)
    if key == "p_caption":
        return await _caption_panel(client)
    if key == "p_button":
        return await _button_panel(client)
    if key == "p_shortener":
        return await _shortener_panel(client)
    if key == "p_verification":
        return await _verification_panel(client)
    if key == "p_autodel":
        return await _autodel_panel(client)
    if key == "p_bans":
        return await _bans_panel(client)
    if key == "p_premium":
        return await _premium_panel(client)
    if key == "p_photo":
        return await _photo_panel(client)
    if key == "p_text":
        return await _text_panel(client)
    if key.startswith("p_pic_detail_"):
        return await _photo_detail_panel(client, key.replace("p_pic_detail_", "", 1))
    if key.startswith("p_txt_detail_"):
        return await _text_detail_panel(client, key.replace("p_txt_detail_", "", 1))
    if key == "p_stats":
        return await _stats_panel(client)
    if key == "fs_main":
        return await _fs_main_panel(client)
    if key == "fs_admin":
        return await _fs_admins_panel(client)
    if key == "fs_ban":
        return await _fs_bans_panel(client)
    if key == "fs_prem":
        return await _fs_premium_panel(client)
    return await build_main_panel(client)


# ═══════════════════════════════════════════════════════════════════════
#  MAIN /settings PANEL  (3 buttons per row, short labels, Photo & Text)
# ═══════════════════════════════════════════════════════════════════════
async def build_main_panel(client):
    protect_on = await client.db.get_protect_content()
    text = (
        f"<b>⚙️ Bᴏᴛ Sᴇᴛᴛɪɴɢs</b> <code>({client.bot_id})</code>\n\n"
        "<blockquote>Tᴀᴘ sᴇᴄᴛɪᴏɴ ᴛᴏ ᴍᴀɴᴀɢᴇ.</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("👤 Aᴅᴍ",  callback_data="p_admin"),
         InlineKeyboardButton("📢 Fsᴜʙ", callback_data="p_fsub"),
         InlineKeyboardButton("📝 Cᴀᴘ",  callback_data="p_caption")],
        [InlineKeyboardButton("🔘 Bᴛɴ",   callback_data="p_button"),
         InlineKeyboardButton("🔗 Sʜʀ",   callback_data="p_shortener"),
         InlineKeyboardButton("✅ Vᴇʀ",   callback_data="p_verification")],
        [InlineKeyboardButton("⏱ Dᴇʟ",   callback_data="p_autodel"),
         InlineKeyboardButton("🚫 Bᴀɴ",   callback_data="p_bans"),
         InlineKeyboardButton("💎 Pʀᴇᴍ",  callback_data="p_premium")],
        [InlineKeyboardButton("🖼 Pʜᴏ",   callback_data="p_photo"),
         InlineKeyboardButton("📄 Txᴛ",   callback_data="p_text"),
         InlineKeyboardButton("📊 Sᴛᴀᴛs", callback_data="p_stats")],
        [InlineKeyboardButton(
            f"🛡 Pʀᴏᴛ: {mark(protect_on)}",
            callback_data=f"toggle_protect_{'off' if protect_on else 'on'}"),
         InlineKeyboardButton("✖ Cʟᴏsᴇ", callback_data="close")],
    ]
    return text, InlineKeyboardMarkup(kb)


@Bot.on_message(filters.command("settings") & filters.private & admin)
async def settings_cmd(client: Bot, message: Message):
    text, kb = await build_main_panel(client)
    await message.reply(text=text, reply_markup=kb, disable_web_page_preview=True)


# ═══════════════════════════════════════════════════════════════════════
#  ADMINS (per-bot)
# ═══════════════════════════════════════════════════════════════════════
async def _admins_panel_text(client):
    admins = await client.db.get_all_admins()
    body = "\n".join(f"• <code>{a}</code>" for a in admins) or "<i>— none —</i>"
    text = (
        f"<b>👤 Aᴅᴍɪɴs ({len(admins)})</b> <code>({client.bot_id})</code>\n\n"
        f"<blockquote>{body}</blockquote>\n\n"
        f"<i>Oɴʟʏ <b>{client.bot_id}</b>. Usᴇ /fsettings ꜰᴏʀ ɢʟᴏʙᴀʟ.</i>"
    )
    kb = [
        [InlineKeyboardButton("➕ Aᴅᴅ", callback_data="p_admin_add"),
         InlineKeyboardButton("➖ Rᴇᴍ", callback_data="p_admin_rm")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  FORCE-SUB
# ═══════════════════════════════════════════════════════════════════════
async def _fsub_panel(client):
    channels = await client.db.show_channels()
    fs_t = await client.db.get_fs_timer()
    fs_on = fs_t > 0
    fs_saved = await client.db.get_fs_timer_saved()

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

    fs_detail = (
        f"✅ ON — expires in <b>{fs_t}s</b> ({get_exp_time(fs_t)})."
        if fs_on else
        f"❌ OFF — never expires.\n   <i>Saved: {fs_saved}s ({get_exp_time(fs_saved)})</i>"
    )

    text = (
        f"<b>📢 Fᴏʀᴄᴇ-Sᴜʙ ({len(channels)})</b>\n\n"
        f"<blockquote expandable>{body}</blockquote>\n\n"
        f"🟢 Rᴇǫᴜᴇsᴛ ON · 🔴 Rᴇǫᴜᴇsᴛ OFF\n\n"
        f"<b>⏳ Exᴘɪʀʏ</b>\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(fs_on)}\n"
        f"<b>Tɪᴍᴇʀ:</b> <code>{fs_t}s</code> (<code>{get_exp_time(fs_t)}</code>)\n\n"
        f"{fs_detail}\n"
        f"<b>Rᴀɴɢᴇ:</b> <code>60s</code>–<code>79200s</code></blockquote>"
    )

    kb = [
        [InlineKeyboardButton("➕ Aᴅᴅ", callback_data="p_fsub_add"),
         InlineKeyboardButton("➖ Rᴇᴍ", callback_data="p_fsub_rm"),
         InlineKeyboardButton("🔀 Mᴏᴅᴇ", callback_data="p_fsub_mode")],
        [InlineKeyboardButton(
            "❌ Oꜰꜰ" if fs_on else "✅ Oɴ",
            callback_data=f"toggle_fs_timer_{'off' if fs_on else 'on'}"),
         InlineKeyboardButton("✏️ Tɪᴍᴇ", callback_data="p_fs_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  CAPTION
# ═══════════════════════════════════════════════════════════════════════
async def _caption_panel(client):
    cap = await client.db.get_custom_caption()
    hide = await client.db.get_hide_caption()
    preview = short(cap, 120) if cap else "<i>— not set —</i>"
    text = (
        f"<b>📝 Cᴀᴘᴛɪᴏɴ</b>\n\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(not hide)}\n"
        f"<b>Cᴜʀʀᴇɴᴛ:</b>\n<code>{preview}</code></blockquote>\n\n"
        f"✅ ON → custom caption appended.\n"
        f"❌ OFF → original caption only."
    )
    kb = [
        [InlineKeyboardButton(f"🙈 Hɪᴅᴇ: {mark(hide)}",
                              callback_data=f"toggle_hidecap_{'off' if hide else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ", callback_data="p_caption_set"),
         InlineKeyboardButton("🗑 Cʟᴇᴀʀ", callback_data="p_caption_clear")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  CHANNEL BUTTON
# ═══════════════════════════════════════════════════════════════════════
async def _button_panel(client):
    data = await client.db.get_button()
    on = data["enabled"]
    text = (
        f"<b>🔘 Bᴜᴛᴛᴏɴ</b>\n\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(on)}\n"
        f"<b>Tᴇxᴛ:</b> <code>{data['text']}</code>\n"
        f"<b>URL:</b> <code>{data['url']}</code></blockquote>"
    )
    kb = [
        [InlineKeyboardButton(f"🔘 {mark(on)}",
                              callback_data=f"toggle_button_{'off' if on else 'on'}"),
         InlineKeyboardButton("✏️ Sᴇᴛ", callback_data="p_button_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SHORTENER
# ═══════════════════════════════════════════════════════════════════════
async def _shortener_panel(client):
    cfg = await client.db.get_shortener_cfg()
    on = await client.db.get_shortner_status()
    text = (
        f"<b>🔗 Sʜᴏʀᴛᴇɴᴇʀ</b>\n\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(on)}\n"
        f"<b>API:</b> <code>{cfg['api']}</code>\n"
        f"<b>URL:</b> <code>{cfg['url']}</code>\n"
        f"<b>Tᴜᴛ:</b> <code>{cfg['tutorial']}</code></blockquote>"
    )
    kb = [
        [InlineKeyboardButton(f"🔗 {mark(on)}",
                              callback_data=f"toggle_shortner_{'off' if on else 'on'}"),
         InlineKeyboardButton("✏️ API+URL", callback_data="p_shtr_api"),
         InlineKeyboardButton("🎓 Tᴜᴛ", callback_data="p_shtr_tut")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  VERIFICATION
# ═══════════════════════════════════════════════════════════════════════
async def _verification_panel(client):
    cfg = await client.db.get_verification_cfg()
    on = await client.db.verification_status()
    expiry = await client.db.get_verify_expire()
    text = (
        f"<b>✅ Vᴇʀɪꜰɪᴄᴀᴛɪᴏɴ</b>\n\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(on)}\n"
        f"<b>API:</b> <code>{cfg['api']}</code>\n"
        f"<b>URL:</b> <code>{cfg['url']}</code>\n"
        f"<b>Tᴜᴛ:</b> <code>{cfg['tutorial']}</code>\n"
        f"<b>Exᴘɪʀʏ:</b> <code>{get_exp_time(expiry)}</code> (<code>{expiry}s</code>)</blockquote>"
    )
    kb = [
        [InlineKeyboardButton(f"✅ {mark(on)}",
                              callback_data=f"toggle_verification_{'off' if on else 'on'}"),
         InlineKeyboardButton("✏️ API+URL", callback_data="p_vry_api"),
         InlineKeyboardButton("🎓 Tᴜᴛ", callback_data="p_vry_tut")],
        [InlineKeyboardButton("⏱ Exᴘɪʀʏ", callback_data="p_vry_exp"),
         InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  AUTO-DELETE
# ═══════════════════════════════════════════════════════════════════════
async def _autodel_panel(client):
    on = await client.db.get_auto_delete_status()
    t = await client.db.get_del_timer()
    saved = await client.db.get_del_timer_saved()
    detail = (
        f"✅ ON — deleted after <b>{t}s</b> ({get_exp_time(t)})."
        if on else
        f"❌ OFF — never deleted.\n   <i>Saved: {saved}s ({get_exp_time(saved)})</i>"
    )
    text = (
        f"<b>⏱ Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ</b>\n\n"
        f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(on)}\n"
        f"<b>Tɪᴍᴇʀ:</b> <code>{t}s</code> (<code>{get_exp_time(t)}</code>)</blockquote>\n\n"
        f"{detail}\n<b>Rᴀɴɢᴇ:</b> <code>60s</code>–<code>79200s</code>"
    )
    kb = [
        [InlineKeyboardButton(
            "❌ Oꜰꜰ" if on else "✅ Oɴ",
            callback_data=f"toggle_auto_delete_{'off' if on else 'on'}"),
         InlineKeyboardButton("✏️ Tɪᴍᴇ", callback_data="p_dlt_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  BANS (per-bot)
# ═══════════════════════════════════════════════════════════════════════
async def _bans_panel(client):
    banned = await client.db.get_ban_users()
    text = (
        f"<b>🚫 Bᴀɴ Lɪsᴛ ({len(banned)})</b> <code>({client.bot_id})</code>\n\n"
        f"<blockquote>Oɴʟʏ <b>{client.bot_id}</b>. Usᴇ /fsettings ꜰᴏʀ ɢʟᴏʙᴀʟ.</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("📄 Lɪsᴛ", callback_data="p_ban_list"),
         InlineKeyboardButton("➕ Bᴀɴ", callback_data="p_ban_add"),
         InlineKeyboardButton("➖ Uɴʙᴀɴ", callback_data="p_ban_rm")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


BAN_SPLIT_LIMIT = 50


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
        caption=f"<b>🚫 Bᴀɴ Lɪsᴛ ({len(banned)} users)</b>",
        reply_to_message_id=reply_to,
    )
    try:
        os.remove(fname)
    except Exception:
        pass


# ═══════════════════════════════════════════════════════════════════════
#  PREMIUM (per-bot — List / Add / Remove / Buy URL)
# ═══════════════════════════════════════════════════════════════════════
async def _premium_panel(client):
    count = await client.prem.count_premium_users()
    url = await client.db.get_premium_url()
    text = (
        f"<b>💎 Pʀᴇᴍɪᴜᴍ ({count})</b> <code>({client.bot_id})</code>\n\n"
        f"<blockquote>Oɴʟʏ <b>{client.bot_id}</b>. Usᴇ /fsettings ꜰᴏʀ ɢʟᴏʙᴀʟ.</blockquote>\n\n"
        f"<b>🔗 Bᴜʏ URL:</b>\n<code>{url}</code>"
    )
    kb = [
        [InlineKeyboardButton("📄 Lɪsᴛ", callback_data="p_prem_list"),
         InlineKeyboardButton("➕ Aᴅᴅ", callback_data="p_prem_add"),
         InlineKeyboardButton("➖ Rᴇᴍ", callback_data="p_prem_rm")],
        [InlineKeyboardButton("✏️ Bᴜʏ URL", callback_data="p_prem_url"),
         InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  PHOTO & TEXT MENUS (per-bot)
# ═══════════════════════════════════════════════════════════════════════
async def _photo_panel(client):
    lines = []
    for key, label in _PHOTO_TARGETS:
        mode, val = await client.resolve_media(key)
        lines.append(f"• <b>{label}:</b> <code>{mode}</code> ({short(val, 28)})")
    text = (
        f"<b>🖼 Pʜᴏᴛᴏs</b> <code>({client.bot_id})</code>\n\n"
        f"<blockquote>" + "\n".join(lines) + "</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("Sᴛᴀʀᴛ", callback_data="p_pic_detail_start_pic"),
         InlineKeyboardButton("Fsᴜʙ", callback_data="p_pic_detail_force_pic"),
         InlineKeyboardButton("Sʜʀ", callback_data="p_pic_detail_shortener_pic")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


async def _photo_detail_panel(client, key):
    mode, val = await client.resolve_media(key)
    default_val = client._cfg.get(key) or _DEFAULTS.get(key, "Not Set")
    text = (
        f"<b>🖼 Pʜᴏᴛᴏ: <code>{key}</code></b>\n\n"
        f"<blockquote><b>Mᴏᴅᴇ:</b> <code>{mode}</code>\n"
        f"<b>Cᴜʀʀᴇɴᴛ:</b> <code>{short(val, 60)}</code>\n"
        f"<b>Dᴇꜰᴀᴜʟᴛ:</b> <code>{short(default_val, 60)}</code></blockquote>"
    )
    kb = [
        [InlineKeyboardButton("✏️ Eᴅɪᴛ", callback_data=f"p_pic_edit_{key}"),
         InlineKeyboardButton("♻️ Dᴇꜰ", callback_data=f"p_pic_def_{key}"),
         InlineKeyboardButton("🚫 Nᴏɴᴇ", callback_data=f"p_pic_none_{key}")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_photo")],
    ]
    return text, InlineKeyboardMarkup(kb)


async def _text_panel(client):
    lines = []
    for key, label in _TEXT_TARGETS:
        active_txt = await client.resolve_text(key)
        lines.append(f"• <b>{label}:</b> <i>{short(active_txt, 32)}</i>")
    text = (
        f"<b>📄 Tᴇxᴛs</b> <code>({client.bot_id})</code>\n\n"
        f"<blockquote>" + "\n".join(lines) + "</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("Sᴛᴀʀᴛ", callback_data="p_txt_detail_start"),
         InlineKeyboardButton("Fsᴜʙ", callback_data="p_txt_detail_fsub"),
         InlineKeyboardButton("Sʜʀ", callback_data="p_txt_detail_short")],
        [InlineKeyboardButton("Nᴏɴ-Sʜʀ", callback_data="p_txt_detail_non_short"),
         InlineKeyboardButton("Fᴀʟʟʙᴀᴄᴋ", callback_data="p_txt_detail_fallback")],
        [InlineKeyboardButton("Aʙᴏᴜᴛ", callback_data="p_txt_detail_about"),
         InlineKeyboardButton("Hᴇʟᴘ", callback_data="p_txt_detail_help"),
         InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


async def _text_detail_panel(client, short_name):
    key = _TEXT_SHORT_TO_KEY.get(short_name, short_name)
    active_txt = await client.resolve_text(key)
    default_txt = client._cfg.get(key) or _DEFAULTS.get(key, "")
    text = (
        f"<b>📄 Tᴇxᴛ: <code>{key}</code></b>\n\n"
        f"<b>Aᴄᴛɪᴠᴇ:</b>\n<blockquote>{short(active_txt, 250)}</blockquote>\n\n"
        f"<b>Dᴇꜰᴀᴜʟᴛ:</b>\n<blockquote>{short(default_txt, 200)}</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("✏️ Eᴅɪᴛ", callback_data=f"p_txt_edit_{short_name}"),
         InlineKeyboardButton("♻️ Dᴇꜰᴀᴜʟᴛ", callback_data=f"p_txt_def_{short_name}")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_text")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  STATS
# ═══════════════════════════════════════════════════════════════════════
async def _stats_panel(client):
    users = await client.db.full_userbase()
    admins = await client.db.get_all_admins()
    banned = await client.db.get_ban_users()
    channels = await client.db.show_channels()
    fsub_stats = await client.db.get_fsub_stats()
    total_verify = await client.db.get_total_verify_count()
    uptime = get_readable_time((datetime.now() - client.uptime).seconds)

    text = f"""<b>📊 Bᴏᴛ Sᴛᴀᴛs</b> <code>({client.bot_id})</code>

<blockquote expandable><b>⏳ Uᴘᴛɪᴍᴇ:</b> <code>{uptime}</code>
<b>👥 Usᴇʀs:</b> <code>{len(users)}</code>
<b>👤 Aᴅᴍɪɴs:</b> <code>{len(admins)}</code>
<b>🚫 Bᴀɴɴᴇᴅ:</b> <code>{len(banned)}</code>
<b>📢 Fᴏʀᴄᴇ-Sᴜʙ:</b> <code>{len(channels)}</code> (enabled {fsub_stats['enabled']})
<b>✅ Vᴇʀɪғɪᴇᴅ Tᴏᴅᴀʏ:</b> <code>{total_verify}</code></blockquote>"""
    kb = [[InlineKeyboardButton("🔄 Rᴇꜰʀᴇsʜ", callback_data="p_stats"),
           InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")]]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  /fsettings  — GLOBAL PANEL (owner only)
# ═══════════════════════════════════════════════════════════════════════
async def _fs_main_panel(client):
    text = (
        "<b>🌐 Gʟᴏʙᴀʟ Sᴇᴛᴛɪɴɢs</b>\n\n"
        "<blockquote>Wʀɪᴛᴇs ᴛᴏ <b>ALL ʙᴏᴛs</b>. Oᴡɴᴇʀ ᴏɴʟʏ.</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("👤 Aᴅᴍɪɴs", callback_data="fs_admin"),
         InlineKeyboardButton("🚫 Bᴀɴs",   callback_data="fs_ban"),
         InlineKeyboardButton("💎 Pʀᴇᴍ",   callback_data="fs_prem")],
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


async def _fs_premium_panel(client):
    prem = await global_list_premium()
    text = (
        f"<b>💎 Gʟᴏʙᴀʟ Pʀᴇᴍɪᴜᴍ ({len(prem)})</b>\n\n"
        f"<blockquote>Pʀᴇᴍɪᴜᴍ ᴏɴ <b>ALL ʙᴏᴛs</b>.</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("📄 Lɪsᴛ", callback_data="fs_prem_list"),
         InlineKeyboardButton("➕ Aᴅᴅ", callback_data="fs_prem_add"),
         InlineKeyboardButton("➖ Rᴇᴍ", callback_data="fs_prem_rm")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="fs_main")],
    ]
    return text, InlineKeyboardMarkup(kb)


@Bot.on_message(filters.command("fsettings") & filters.private)
async def fsettings_cmd(client: Bot, message: Message):
    if message.from_user.id != OWNER_ID:
        return await message.reply("⛔ Owner only.")
    text, kb = await _fs_main_panel(client)
    await message.reply(text=text, reply_markup=kb, disable_web_page_preview=True)


# ═══════════════════════════════════════════════════════════════════════
#  PENDING INPUT CONSUMER
# ═══════════════════════════════════════════════════════════════════════
async def _process_pending(client, message, entry):
    action = entry["action"]
    extra = entry.get("extra") or {}
    text = (message.text or "").strip()

    if action == "admin_add":
        uid = _try_int(text)
        if uid is None or len(str(abs(uid))) < 6:
            return False, "❌ Invalid user ID.", "p_admin"
        if await client.db.admin_exist(uid):
            return False, f"⚠️ <code>{uid}</code> already admin.", "p_admin"
        await client.db.add_admin(uid)
        return True, f"✅ Admin <code>{uid}</code> added.", "p_admin"

    if action == "fsub_add":
        cid = _try_int(text)
        if cid is None or not str(cid).startswith("-100"):
            return False, "❌ Invalid channel ID (must start -100).", "p_fsub"
        if await client.db.channel_exist(cid):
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
        await client.db.add_channel(cid)
        return True, f"✅ Channel <code>{cid}</code> added.", "p_fsub"

    if action == "caption_set":
        if not text:
            return False, "❌ Caption cannot be empty.", "p_caption"
        await client.db.set_custom_caption(text)
        return True, "✅ Caption updated.", "p_caption"

    if action == "button_set":
        if "|" not in text:
            return False, "❌ Format: <code>Text | https://t.me/link</code>", "p_button"
        label, url = [x.strip() for x in text.split("|", 1)]
        if not label or not url.startswith(("http://", "https://", "tg://")):
            return False, "❌ Invalid text or URL.", "p_button"
        await client.db.set_button(label, url)
        return True, "✅ Button updated.", "p_button"

    if action == "shtr_api":
        if "|" not in text:
            return False, "❌ Format: <code>API | URL</code>", "p_shortener"
        api, url = [x.strip() for x in text.split("|", 1)]
        if not url.startswith(("http://", "https://")):
            return False, "❌ URL must start http(s)://", "p_shortener"
        old = await client.db.get_shortener_cfg()
        tut = old["tutorial"] if old["tutorial"] != "Not Set" else None
        await client.db.set_shortener_cfg(api, url, tut)
        return True, "✅ Shortener API+URL saved.", "p_shortener"

    if action == "shtr_tut":
        if not text.startswith(("http://", "https://")):
            return False, "❌ Must start http(s)://", "p_shortener"
        old = await client.db.get_shortener_cfg()
        if old["api"] == "Not Set" or old["url"] == "Not Set":
            return False, "⚠️ Set API+URL first.", "p_shortener"
        await client.db.set_shortener_cfg(old["api"], old["url"], text)
        return True, "✅ Shortener tutorial saved.", "p_shortener"

    if action == "vry_api":
        if "|" not in text:
            return False, "❌ Format: <code>API | URL</code>", "p_verification"
        api, url = [x.strip() for x in text.split("|", 1)]
        if not url.startswith(("http://", "https://")):
            return False, "❌ URL must start http(s)://", "p_verification"
        old = await client.db.get_verification_cfg()
        tut = old["tutorial"] if old["tutorial"] != "Not Set" else None
        await client.db.set_verification_cfg(api, url, tut)
        return True, "✅ Verification API+URL saved.", "p_verification"

    if action == "vry_tut":
        if not text.startswith(("http://", "https://")):
            return False, "❌ Must start http(s)://", "p_verification"
        old = await client.db.get_verification_cfg()
        if old["api"] == "Not Set" or old["url"] == "Not Set":
            return False, "⚠️ Set API+URL first.", "p_verification"
        await client.db.set_verification_cfg(old["api"], old["url"], text)
        return True, "✅ Verification tutorial saved.", "p_verification"

    if action == "vry_exp":
        n = _try_int(text)
        if n is None or n <= 0:
            return False, "❌ Send a positive integer (seconds).", "p_verification"
        await client.db.set_verify_expire(n)
        return True, f"✅ Verify expiry: <code>{n}s</code>.", "p_verification"

    if action == "dlt_set":
        n = _try_int(text)
        if n is None or n < 0:
            return False, "❌ Send ≥ 0 seconds.", "p_autodel"
        if 0 < n < 60:
            return False, "❌ Minimum is <b>60s</b> (or 0 to disable).", "p_autodel"
        if n > 79200:
            return False, "❌ Maximum is <b>79200s</b> (22 hrs).", "p_autodel"
        await client.db.set_del_timer(n)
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
        await client.db.set_fs_timer(n)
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
            if await client.db.admin_exist(uid) or uid == OWNER_ID:
                skipped += 1
                continue
            if await client.db.ban_user_exist(uid):
                skipped += 1
                continue
            await client.db.add_ban_user(uid)
            added += 1
        return True, f"✅ Banned {added}, skipped {skipped}.", "p_bans"

    if action == "unban_all":
        if text.lower() == "all":
            for uid in await client.db.get_ban_users():
                await client.db.del_ban_user(uid)
            return True, "✅ Ban list cleared.", "p_bans"
        ids = [_try_int(t) for t in text.split()]
        ids = [i for i in ids if i]
        if not ids:
            return False, "❌ Send <code>all</code> or user IDs.", "p_bans"
        removed = 0
        for uid in ids:
            if await client.db.ban_user_exist(uid):
                await client.db.del_ban_user(uid)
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
        exp = await client.prem.add_premium(uid, val, unit)
        return True, f"✅ <code>{uid}</code> premium until <code>{exp}</code>.", "p_premium"

    if action == "prem_url":
        if not text.startswith(("http://", "https://", "tg://")):
            return False, "❌ Must start http(s):// or tg://", "p_premium"
        await client.db.set_premium_url(text)
        return True, "✅ Buy URL updated.", "p_premium"

    if action == "pic_edit":
        key = extra.get("key")
        if not getattr(message, "photo", None):
            return False, "❌ Send a photo.", f"p_pic_detail_{key}"
        saved = await _upload_to_imgbb(client, message)
        if not saved:
            return False, "❌ Failed to save photo.", f"p_pic_detail_{key}"
        client.photo_cache.pop(saved, None)
        await client.db.set_media_custom(key, saved)
        return True, f"✅ Photo updated for <code>{key}</code>.", f"p_pic_detail_{key}"

    if action == "txt_edit":
        short_name = extra.get("short_name", "start")
        key = _TEXT_SHORT_TO_KEY.get(short_name, short_name)
        if not text:
            return False, "❌ Text cannot be empty.", f"p_txt_detail_{short_name}"
        await client.db.set_text_custom(key, text)
        return True, f"✅ Text updated for <code>{key}</code>.", f"p_txt_detail_{short_name}"

    if action == "fs_admin_add":
        uid = _try_int(text)
        if uid is None or len(str(abs(uid))) < 6:
            return False, "❌ Invalid user ID.", "fs_admin"
        await global_add_admin(uid)
        return True, f"✅ Global admin <code>{uid}</code> added.", "fs_admin"

    if action == "fs_ban_add":
        ids = text.split()
        if not ids:
            return False, "❌ No IDs given.", "fs_ban"
        added, skipped = 0, 0
        for tok in ids:
            uid = _try_int(tok)
            if uid is None or len(str(abs(uid))) < 6 or uid == OWNER_ID:
                skipped += 1
                continue
            await global_add_ban(uid)
            added += 1
        return True, f"✅ Globally banned {added}, skipped {skipped}.", "fs_ban"

    if action == "fs_ban_rm":
        if text.lower() == "all":
            for uid in await global_list_bans():
                await global_del_ban(uid)
            return True, "✅ Global ban list cleared.", "fs_ban"
        ids = [_try_int(t) for t in text.split()]
        ids = [i for i in ids if i]
        if not ids:
            return False, "❌ Send <code>all</code> or user IDs.", "fs_ban"
        removed = 0
        for uid in ids:
            await global_del_ban(uid)
            removed += 1
        return True, f"✅ Globally unbanned {removed}.", "fs_ban"

    if action == "fs_prem_add":
        parts = text.split()
        if len(parts) != 3:
            return False, "❌ Format: <code>user_id value unit</code>", "fs_prem"
        uid = _try_int(parts[0])
        val = _try_int(parts[1])
        unit = parts[2].lower()
        if uid is None or val is None or unit not in ("s", "m", "h", "d", "y"):
            return False, "❌ Invalid format. Unit: s/m/h/d/y", "fs_prem"
        results = await global_add_premium(uid, val, unit)
        bots = ", ".join(f"{b}" for b, _ in results)
        return True, f"✅ <code>{uid}</code> premium globally on: {bots}.", "fs_prem"

    if action == "fs_prem_rm":
        ids = [_try_int(t) for t in text.split()]
        ids = [i for i in ids if i]
        if not ids:
            return False, "❌ Send user IDs.", "fs_prem"
        removed = 0
        for uid in ids:
            await global_remove_premium(uid)
            removed += 1
        return True, f"✅ Globally removed premium for {removed} user(s).", "fs_prem"

    return False, "⚠️ Unknown action.", "settings"


@Bot.on_message(filters.private & (filters.text | filters.photo) & ~filters.command([
    "start", "help", "settings", "fsettings", "request", "profile", "cc",
    "broadcast", "pbroadcast", "dbroadcast", "fbroadcast", "fdbroadcast",
    "batch", "genlink", "custom_batch", "gl", "gl1", "spoiler", "hidespoiler",
]))
async def pending_input_handler(client: Bot, message: Message):
    key = (message.chat.id, message.from_user.id)
    entry = client.pending.get(key)
    if not entry:
        return
    uid = message.from_user.id
    if not (uid == OWNER_ID or await client.db.admin_exist(uid)):
        return

    action = entry["action"]
    if action.startswith("fs_") and uid != OWNER_ID:
        client.pending.pop(key, None)
        return await message.reply("⛔ Owner only.", quote=True)

    if _expired(entry):
        client.pending.pop(key, None)
        return await message.reply(
            "⌛ <b>Time expired.</b>\nThe 30-second window has passed.",
            quote=True,
        )

    ok, text, back = await _process_pending(client, message, entry)

    client.pending.pop(key, None)
    try:
        await message.delete()
    except Exception:
        pass

    msg_id = entry.get("msg_id")
    if msg_id:
        try:
            await client.edit_message_text(
                chat_id=message.chat.id,
                message_id=msg_id,
                text=text,
                reply_markup=back_kb(back, "« ʙᴀᴄᴋ ᴛᴏ ᴘᴀɴᴇʟ"),
            )
            await asyncio.sleep(1.2)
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
        await message.reply(
            text, quote=True,
            reply_markup=back_kb(back, "« ʙᴀᴄᴋ ᴛᴏ ᴘᴀɴᴇʟ"),
        )
