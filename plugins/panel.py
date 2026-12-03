# plugins/panel.py
import asyncio
import time
import os
import tempfile
import base64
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
    """Edit a message as text, falling back to caption for photo messages."""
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
        await query.message.edit_caption(
            caption=text, reply_markup=markup
        )
    except MessageNotModified:
        pass
    except Exception:
        pass


async def _upload_to_imgbb(client, msg) -> str:
    """Upload to ImgBB; fall back to the Telegram file_id (and log why)."""
    log = client.LOGGER(__name__)
    tg_file_id = msg.photo.file_id if getattr(msg, "photo", None) else ""
    if not IMGBB_API_KEY:
        log.warning("IMGBB_API_KEY is empty -> using Telegram file_id instead")
        return tg_file_id

    path = None
    try:
        path = await client.download_media(msg)
        if not path or not os.path.exists(path):
            log.warning("imgbb: download_media returned nothing")
            return tg_file_id
        with open(path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()

        async with aiohttp.ClientSession() as s:
            async with s.post(
                "https://api.imgbb.com/1/upload",
                params={"key": IMGBB_API_KEY},
                data={"image": b64},
                timeout=aiohttp.ClientTimeout(total=60),
            ) as r:
                payload = await r.json(content_type=None)

        if payload.get("success"):
            d = payload.get("data") or {}
            return d.get("url") or d.get("display_url") or tg_file_id
        log.warning(f"imgbb rejected upload: {payload.get('error') or payload}")
    except Exception as e:
        log.warning(f"imgbb upload failed: {e!r}")
    finally:
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass
    return tg_file_id


# ═══════════════════════════════════════════════════════════════════════
#  MAIN /settings PANEL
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


# ═══════════════════════════════════════════════════════════════════════
#  ADMINS (per-bot)
# ═══════════════════════════════════════════════════════════════════════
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
        f"<blockquote>Oɴʟʏ <b>{client.bot_id}</b>. Usᴇ /fstgs ꜰᴏʀ ɢʟᴏʙᴀʟ.</blockquote>"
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

    # M9 FIX: write the file into the system temp dir instead of CWD
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", suffix=".txt",
        prefix=f"banlist_{client.bot_id}_", delete=False,
    ) as f:
        f.write(f"Ban list — {client.bot_id} — {len(banned)} users\n")
        f.write(f"Generated: {datetime.now().isoformat()}\n\n")
        f.write("\n".join(lines))
        fname = f.name
    try:
        await client.send_document(
            chat_id, fname,
            caption=f"<b>🚫 Bᴀɴ Lɪsᴛ ({len(banned)} users)</b>",
            reply_to_message_id=reply_to,
        )
    finally:
        try:
            os.remove(fname)
        except Exception:
            pass


# ═══════════════════════════════════════════════════════════════════════
#  PREMIUM (per-bot)
# ═══════════════════════════════════════════════════════════════════════
async def _premium_panel(client):
    count = await client.prem.count_premium_users()
    url = await client.db.get_premium_url()
    text = (
        f"<b>💎 Pʀᴇᴍɪᴜᴍ ({count})</b> <code>({client.bot_id})</code>\n\n"
        f"<blockquote>Oɴʟʏ <b>{client.bot_id}</b>. Usᴇ /fstgs ꜰᴏʀ ɢʟᴏʙᴀʟ.</blockquote>\n\n"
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
    text = (
        f"<b>📄 Tᴇxᴛs</b> <code>({client.bot_id})</code>\n\n"
        "<blockquote>"
        "<b>Vᴀʀɪᴀʙʟᴇs:</b>\n"
        "• <code>{mention}</code> — ᴜsᴇʀ ᴍᴇɴᴛɪᴏɴ\n"
        "• <code>{username}</code> — <code>@username</code> ᴏʀ <code>None</code>\n"
        "• <code>{first}</code> — ꜰɪʀsᴛ ɴᴀᴍᴇ\n"
        "• <code>{last}</code> — ʟᴀsᴛ ɴᴀᴍᴇ\n"
        "• <code>{id}</code> — ᴜsᴇʀ ID"
        "</blockquote>"
    )
    kb = [
        [InlineKeyboardButton("Sᴛᴀʀᴛ", callback_data="p_txt_detail_start"),
         InlineKeyboardButton("Fsᴜʙ", callback_data="p_txt_detail_fsub")],
        [InlineKeyboardButton("Sʜʀ", callback_data="p_txt_detail_short"),
         InlineKeyboardButton("Nᴏɴ-Sʜʀ", callback_data="p_txt_detail_non_short")],
        [InlineKeyboardButton("Fᴀʟʟʙᴀᴄᴋ", callback_data="p_txt_detail_fallback"),
         InlineKeyboardButton("Aʙᴏᴜᴛ", callback_data="p_txt_detail_about")],
        [InlineKeyboardButton("Hᴇʟᴘ", callback_data="p_txt_detail_help")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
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
    # M2 FIX: total_seconds() so uptime doesn't wrap at 24h
    uptime = get_readable_time(int((datetime.now() - client.uptime).total_seconds()))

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
#  /fstgs  — GLOBAL PANEL (owner only)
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


# ═══════════════════════════════════════════════════════════════════════
#  HELPERS for global-ban skip logic (M6)
# ═══════════════════════════════════════════════════════════════════════
async def _is_privileged_anywhere(user_id: int) -> bool:
    """True if the user is the owner, an admin on ANY bot, or premium on ANY bot."""
    if user_id == OWNER_ID:
        return True
    if user_id in (await global_list_admins()):
        return True
    if user_id in (await global_list_premium()):
        return True
    return False


# ═══════════════════════════════════════════════════════════════════════
#  PENDING INPUT CONSUMER
# ═══════════════════════════════════════════════════════════════════════
def _valid_uid(s):
    n = _try_int(s)
    return n if n is not None and len(str(abs(n))) >= 6 else None


def _ids(text):
    return [i for i in (_try_int(t) for t in text.split()) if i]


def _parse_prem(text):
    parts = text.split()
    if len(parts) != 3:
        return None
    uid, val, unit = _try_int(parts[0]), _try_int(parts[1]), parts[2].lower()
    return (uid, val, unit) if None not in (uid, val) and unit in "smhdy" and len(unit) == 1 else None


_BAD_PREM = "❌ Format: <code>user_id value unit</code> (unit: s/m/h/d/y)"


# ---- factories for the handlers that were copy-pasted -------------------
def _timer(setter, back, ok):
    async def h(client, message, text, extra):
        n = _try_int(text)
        if n is None or n < 0:
            return False, "❌ Send ≥ 0 seconds.", back
        if 0 < n < 60:
            return False, "❌ Minimum is <b>60s</b> (or 0 to disable).", back
        if n > 79200:
            return False, "❌ Maximum is <b>79200s</b> (22 hrs).", back
        await getattr(client.db, setter)(n)
        return True, ok(n), back
    return h


def _api_url(getter, setter, back, name):
    async def h(client, message, text, extra):
        if "|" not in text:
            return False, "❌ Format: <code>API | URL</code>", back
        api, url = [x.strip() for x in text.split("|", 1)]
        if not url.startswith(("http://", "https://")):
            return False, "❌ URL must start http(s)://", back
        old = await getattr(client.db, getter)()
        tut = old["tutorial"] if old["tutorial"] != "Not Set" else None
        await getattr(client.db, setter)(api, url, tut)
        return True, f"✅ {name} API+URL saved.", back
    return h


def _tutorial(getter, setter, back, name):
    async def h(client, message, text, extra):
        if not text.startswith(("http://", "https://")):
            return False, "❌ Must start http(s)://", back
        old = await getattr(client.db, getter)()
        if "Not Set" in (old["api"], old["url"]):
            return False, "⚠️ Set API+URL first.", back
        await getattr(client.db, setter)(old["api"], old["url"], text)
        return True, f"✅ {name} tutorial saved.", back
    return h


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


def _prem_remove(is_prem, remove, back, label):
    async def h(client, message, text, extra):
        ids = _ids(text)
        if not ids:
            return False, "❌ Send user ID(s).", back
        n = 0
        for uid in ids:
            if is_prem is None or await is_prem(client, uid):
                await remove(client, uid)
                n += 1
        return True, f"✅ {label} premium removed for {n} user(s).", back
    return h


# ---- bespoke handlers ---------------------------------------------------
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


async def _h_caption(client, message, text, extra):
    if not text:
        return False, "❌ Caption cannot be empty.", "p_caption"
    await client.db.set_custom_caption(text)
    return True, "✅ Caption updated.", "p_caption"


async def _h_button(client, message, text, extra):
    if "|" not in text:
        return False, "❌ Format: <code>Text | https://t.me/link</code>", "p_button"
    label, url = [x.strip() for x in text.split("|", 1)]
    if not label or not url.startswith(("http://", "https://", "tg://")):
        return False, "❌ Invalid text or URL.", "p_button"
    await client.db.set_button(label, url)
    return True, "✅ Button updated.", "p_button"


async def _h_vry_exp(client, message, text, extra):
    n = _try_int(text)
    if n is None or n <= 0:
        return False, "❌ Send a positive integer (seconds).", "p_verification"
    await client.db.set_verify_expire(n)
    return True, f"✅ Verify expiry: <code>{n}s</code>.", "p_verification"


async def _h_prem_url(client, message, text, extra):
    if not text.startswith(("http://", "https://", "tg://")):
        return False, "❌ Must start http(s):// or tg://", "p_premium"
    await client.db.set_premium_url(text)
    return True, "✅ Buy URL updated.", "p_premium"


async def _h_prem_add(client, message, text, extra):
    p = _parse_prem(text)
    if not p:
        return False, _BAD_PREM, "p_premium"
    exp = await client.prem.add_premium(*p)
    return True, f"✅ <code>{p[0]}</code> premium until <code>{exp}</code>.", "p_premium"


async def _h_fs_prem_add(client, message, text, extra):
    p = _parse_prem(text)
    if not p:
        return False, _BAD_PREM, "fs_prem"
    results = await global_add_premium(*p)
    return True, f"✅ <code>{p[0]}</code> premium globally on: {', '.join(b for b, _ in results)}.", "fs_prem"


async def _h_fs_admin_add(client, message, text, extra):
    uid = _valid_uid(text)
    if uid is None:
        return False, "❌ Invalid user ID.", "fs_admin"
    await global_add_admin(uid)
    return True, f"✅ Global admin <code>{uid}</code> added.", "fs_admin"


async def _h_pic_edit(client, message, text, extra):
    key = extra.get("key")
    back = f"p_pic_detail_{key}"
    if not getattr(message, "photo", None):
        return False, "❌ Send a photo.", back
    saved = await _upload_to_imgbb(client, message)
    if not saved:
        return False, "❌ Failed to save photo.", back
    client.photo_cache.pop(saved, None)
    await client.db.set_media_custom(key, saved)
    note = "" if saved.startswith("http") else "\n<i>ImgBB upload failed — saved Telegram file_id (see logs).</i>"
    return True, f"✅ Photo updated for <code>{key}</code>.{note}", back


async def _h_txt_edit(client, message, text, extra):
    short_name = extra.get("short_name", "start")
    key = _TEXT_SHORT_TO_KEY.get(short_name, short_name)
    back = f"p_txt_detail_{short_name}"
    if not text:
        return False, "❌ Text cannot be empty.", back
    await client.db.set_text_custom(key, text)
    return True, f"✅ Text updated for <code>{key}</code>.", back


# ---- ONE table instead of a 200-line if-chain ---------------------------
async def _is_protected(client, uid):                       # per-bot ban skip rule
    return (uid == OWNER_ID or await client.db.admin_exist(uid)
            or await client.db.ban_user_exist(uid))


_PENDING = {
    "admin_add":   _h_admin_add,
    "fsub_add":    _h_fsub_add,
    "caption_set": _h_caption,
    "button_set":  _h_button,
    "shtr_api":    _api_url("get_shortener_cfg", "set_shortener_cfg", "p_shortener", "Shortener"),
    "shtr_tut":    _tutorial("get_shortener_cfg", "set_shortener_cfg", "p_shortener", "Shortener"),
    "vry_api":     _api_url("get_verification_cfg", "set_verification_cfg", "p_verification", "Verification"),
    "vry_tut":     _tutorial("get_verification_cfg", "set_verification_cfg", "p_verification", "Verification"),
    "vry_exp":     _h_vry_exp,
    "dlt_set":     _timer("set_del_timer", "p_autodel",
                          lambda n: f"✅ Auto-delete {'ON' if n else 'OFF'} — <code>{n}s</code>."),
    "fs_set":      _timer("set_fs_timer", "p_fsub",
                          lambda n: "✅ F-S link expiry: " + (f"{n}s" if n else "never expire") + "."),
    "prem_url":    _h_prem_url,
    "prem_add":    _h_prem_add,
    "pic_edit":    _h_pic_edit,
    "txt_edit":    _h_txt_edit,
    "fs_admin_add": _h_fs_admin_add,
    "fs_prem_add": _h_fs_prem_add,

    "ban_add": _ban_add(_is_protected,
                        lambda c, u: c.db.add_ban_user(u), "p_bans", "Banned"),
    "fs_ban_add": _ban_add(lambda c, u: _is_privileged_anywhere(u),
                           lambda c, u: global_add_ban(u), "fs_ban", "Globally banned"),

    "unban_all": _unban(lambda c: c.db.get_ban_users(), lambda c, u: c.db.del_ban_user(u),
                        "p_bans", "Ban", exists=lambda c, u: c.db.ban_user_exist(u)),
    "fs_ban_rm": _unban(lambda c: global_list_bans(), lambda c, u: global_del_ban(u),
                        "fs_ban", "Global ban"),

    "prem_rm":    _prem_remove(lambda c, u: c.prem.is_premium_user(u),
                               lambda c, u: c.prem.remove_premium(u), "p_premium", "Premium"),
    "fs_prem_rm": _prem_remove(None, lambda c, u: global_remove_premium(u), "fs_prem", "Global"),
}


async def _process_pending(client, message, entry):
    handler = _PENDING.get(entry["action"])
    if not handler:
        return False, "⚠️ Unknown action.", "settings"
    text = (message.text or "").strip()
    return await handler(client, message, text, entry.get("extra") or {})


# ═══════════════════════════════════════════════════════════════════════
#  PANEL ROUTER  (must stay at the bottom: references every panel above)
# ═══════════════════════════════════════════════════════════════════════
_PANELS = {
    "settings":       build_main_panel,
    "p_admin":        _admins_panel_text,
    "p_fsub":         _fsub_panel,
    "p_caption":      _caption_panel,
    "p_button":       _button_panel,
    "p_shortener":    _shortener_panel,
    "p_verification": _verification_panel,
    "p_autodel":      _autodel_panel,
    "p_bans":         _bans_panel,
    "p_premium":      _premium_panel,
    "p_photo":        _photo_panel,
    "p_text":         _text_panel,
    "p_stats":        _stats_panel,
    "fs_main":        _fs_main_panel,
    "fs_admin":       _fs_admins_panel,
    "fs_ban":         _fs_bans_panel,
    "fs_prem":        _fs_premium_panel,
}
_PANEL_PREFIXES = {                      # prefix -> panel(client, suffix)
    "p_pic_detail_": _photo_detail_panel,
    "p_txt_detail_": _text_detail_panel,
}
PANEL_KEYS = frozenset(_PANELS)
PANEL_PREFIXES = tuple(_PANEL_PREFIXES)


async def _render_panel_by_key(client, key):
    fn = _PANELS.get(key)
    if fn:
        return await fn(client)
    for prefix, fn in _PANEL_PREFIXES.items():
        if key.startswith(prefix):
            return await fn(client, key[len(prefix):])
    return await build_main_panel(client)
