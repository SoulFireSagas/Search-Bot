# plugins/cbb.py
import re

from pyrogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from bot import Bot
from plugins.waiter import signal_done
from config import OWNER_ID, _DEFAULTS
from plugins.panel import (
    PANEL_KEYS, PANEL_PREFIXES, _render_panel_by_key, _send_ban_list,
    BAN_SPLIT_LIMIT, PENDING_TTL, _set_pending, safe_edit, back_kb,
    _TEXT_SHORT_TO_KEY,
)
from database.fsettings_helper import (
    global_del_admin, global_del_ban, global_remove_premium,
    global_list_admins, global_list_bans, global_list_premium,
)


# ═══════════════════════════════════════════════════════════════════════
#  TABLES  (add a feature = add one row, no new if-block)
# ═══════════════════════════════════════════════════════════════════════
# toggle_<field>_<on|off>  ->  (db method, panel to re-render)
_TOGGLES = {
    "protect":      ("toggle_protect_content", "settings"),
    "hidecap":      ("toggle_hide_caption",    "p_caption"),
    "button":       ("toggle_button",          "p_button"),
    "shortner":     ("toggle_shortner",        "p_shortener"),
    "verification": ("toggle_verification",    "p_verification"),
    "auto_delete":  ("toggle_auto_delete",     "p_autodel"),
    "fs_timer":     ("toggle_fs_timer",        "p_fsub"),
}

# button -> (pending action, back panel, prompt)
_PROMPTS = {
    "p_admin_add":   ("admin_add",   "p_admin",       "<b>👤 Aᴅᴅ Aᴅᴍɪɴ</b>\n\nSend user ID."),
    "p_fsub_add":    ("fsub_add",    "p_fsub",        "<b>📢 Aᴅᴅ Cʜᴀɴɴᴇʟ</b>\n\nSend channel ID (e.g. <code>-1001234567890</code>)."),
    "p_caption_set": ("caption_set", "p_caption",     "<b>✏️ Sᴇᴛ Cᴀᴘᴛɪᴏɴ</b>\n\nSend new caption (HTML allowed)."),
    "p_button_set":  ("button_set",  "p_button",      "<b>✏️ Sᴇᴛ Bᴜᴛᴛᴏɴ</b>\n\nSend: <code>Text | https://t.me/link</code>"),
    "p_shtr_api":    ("shtr_api",    "p_shortener",   "<b>✏️ Sᴇᴛ Sʜᴏʀᴛᴇɴᴇʀ API+URL</b>\n\nSend: <code>API | https://short.com/api</code>"),
    "p_shtr_tut":    ("shtr_tut",    "p_shortener",   "<b>✏️ Sᴇᴛ Tᴜᴛᴏʀɪᴀʟ</b>\n\nSend tutorial URL."),
    "p_vry_api":     ("vry_api",     "p_verification","<b>✏️ Sᴇᴛ Vᴇʀɪꜰʏ API+URL</b>\n\nSend: <code>API | https://short.com/api</code>"),
    "p_vry_tut":     ("vry_tut",     "p_verification","<b>✏️ Sᴇᴛ Tᴜᴛᴏʀɪᴀʟ</b>\n\nSend tutorial URL."),
    "p_vry_exp":     ("vry_exp",     "p_verification","<b>⏱ Sᴇᴛ Vᴇʀɪꜰʏ Exᴘɪʀʏ</b>\n\nSend seconds (e.g. <code>3600</code>)."),
    "p_fs_set":      ("fs_set",      "p_fsub",        "<b>⏱ Sᴇᴛ F-S Exᴘɪʀʏ</b>\n\nSend seconds (<code>60</code>–<code>79200</code>, <code>0</code> = off)."),
    "p_dlt_set":     ("dlt_set",     "p_autodel",     "<b>⏱ Sᴇᴛ Aᴜᴛᴏ-Dᴇʟ Tɪᴍᴇ</b>\n\nSend seconds (<code>60</code>–<code>79200</code>, <code>0</code> = off)."),
    "p_prem_url":    ("prem_url",    "p_premium",     "<b>✏️ Sᴇᴛ Bᴜʏ URL</b>\n\nSend URL (http(s):// or tg://)."),
    "p_ban_add":     ("ban_add",     "p_bans",        "<b>➕ Bᴀɴ</b>\n\nSend user ID(s), space-separated."),
    "p_prem_add":    ("prem_add",    "p_premium",     "<b>💎 Aᴅᴅ Pʀᴇᴍɪᴜᴍ</b>\n\nSend: <code>user_id value unit</code> (s/m/h/d/y)\n<b>Ex:</b> <code>123456789 30 d</code>"),
    "fs_admin_add":  ("fs_admin_add","fs_admin",      "<b>👤 Aᴅᴅ Gʟᴏʙᴀʟ Aᴅᴍɪɴ</b>\n\nSend user ID."),
    "fs_ban_add":    ("fs_ban_add",  "fs_ban",        "<b>➕ Gʟᴏʙᴀʟ Bᴀɴ</b>\n\nSend user ID(s), space-separated."),
    "fs_prem_add":   ("fs_prem_add", "fs_prem",       "<b>💎 Aᴅᴅ Gʟᴏʙᴀʟ Pʀᴇᴍɪᴜᴍ</b>\n\nSend: <code>user_id value unit</code> (s/m/h/d/y)"),
}

# prefix -> (pending action, extra key, title, detail panel prefix)
_EDITS = (
    ("p_pic_edit_", "pic_edit", "key",        "<b>🖼 Sᴇɴᴅ Pʜᴏᴛᴏ</b>", "p_pic_detail_"),
    ("p_txt_edit_", "txt_edit", "short_name", "<b>📄 Sᴇɴᴅ Tᴇxᴛ</b>",  "p_txt_detail_"),
)

# tap-to-remove buttons: prefix -> (async remover, toast, panel to re-render)
# (longest / most specific prefixes first)
_REMOVERS = (
    ("fs_rm_admin_", lambda c, t: global_del_admin(t),     "Removed {}",  "fs_admin"),
    ("fs_rm_ban_",   lambda c, t: global_del_ban(t),       "Unbanned {}", "fs_ban"),
    ("fs_rm_prem_",  lambda c, t: global_remove_premium(t), "Removed {}", "fs_prem"),
    ("rm_admin_",    lambda c, t: c.db.del_admin(t),       "Removed {}",  "p_admin"),
    ("rm_fsub_",     lambda c, t: c.db.rem_channel(t),     "Removed {}",  "p_fsub"),
    ("rm_ban_",      lambda c, t: c.db.del_ban_user(t),    "Unbanned {}", "p_bans"),
    ("rm_prem_",     lambda c, t: c.prem.remove_premium(t), "Removed {}", "p_premium"),
)


# ═══════════════════════════════════════════════════════════════════════
#  SMALL HELPERS
# ═══════════════════════════════════════════════════════════════════════
async def _is_admin(client, user_id):
    return user_id == OWNER_ID or await client.db.admin_exist(user_id)


async def _show(query, client, key):
    """Render any panel by key into the message of this callback."""
    text, kb = await _render_panel_by_key(client, key)
    return await safe_edit(query, text, kb)


async def _ask(query, client, uid, action, back, prompt, extra=None):
    """Put the admin into 'send me the value' mode."""
    _set_pending(client, query.message.chat.id, uid, action,
                 extra=extra, msg_id=query.message.id)
    return await safe_edit(query, f"{prompt}\n\n⏱ <b>{PENDING_TTL}s</b>.", back_kb(back))


async def _plain(client, x):
    return str(x)


async def _chat_label(client, cid):
    try:
        chat = await client.get_chat(cid)
        return f"{(getattr(chat, 'title', None) or cid)[:20]} ({cid})"
    except Exception:
        return str(cid)


async def _picker(query, client, uid, *, title, items, prefix, back,
                  label=_plain, overflow=None, extra_rows=()):
    """One implementation of every 'tap one to remove' screen.
    overflow=(pending action, hint) -> too many items, ask for typed IDs instead."""
    if not items:
        return await safe_edit(query, f"<b>{title}</b>\n\n<i>Empty.</i>", back_kb(back))
    if overflow and len(items) > BAN_SPLIT_LIMIT:
        action, hint = overflow
        return await _ask(query, client, uid, action, back,
                          f"<b>{title}</b>\n\n<b>{len(items)}</b> entries.\n{hint}")
    rows = [[InlineKeyboardButton(f"➖ {await label(client, i)}", callback_data=f"{prefix}{i}")]
            for i in items[:BAN_SPLIT_LIMIT]]
    rows += list(extra_rows)
    rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data=back)])
    return await safe_edit(query, f"<b>{title} ({len(items)})</b>\n\nTap:", InlineKeyboardMarkup(rows))


async def _show_list(query, title, items, back, fmt="• <code>{}</code>"):
    body = "\n".join(fmt.format(i) for i in items[:100]) or "<i>— empty —</i>"
    return await safe_edit(
        query,
        f"<b>{title} ({len(items)})</b>\n\n<blockquote expandable>{body}</blockquote>",
        back_kb(back))


_START_KB = InlineKeyboardMarkup([[
    InlineKeyboardButton("• ᴀʙᴏᴜᴛ", callback_data="about"),
    InlineKeyboardButton("ʜᴇʟᴘ", callback_data="help"),
    InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data="close"),
]])
_BACK_CLOSE_KB = InlineKeyboardMarkup([[
    InlineKeyboardButton("• ʙᴀᴄᴋ", callback_data="start"),
    InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data="close"),
]])


# ═══════════════════════════════════════════════════════════════════════
#  HANDLER
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_callback_query()
async def cb_handler(client: Bot, query: CallbackQuery):
    data = query.data
    uid = query.from_user.id
    chat_id = query.message.chat.id

    # ── public navigation ──────────────────────────────────────
    if data == "close":
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    if data == "start":
        u = query.from_user
        tpl = await client.resolve_text("start_msg")
        return await safe_edit(query, tpl.format(
            first=u.first_name, last=u.last_name,
            username=f"@{u.username}" if u.username else None,
            mention=u.mention, id=u.id), _START_KB)

    if data in ("about", "help"):
        text = await client.resolve_text("about_txt" if data == "about" else "help_txt")
        return await safe_edit(query, text, _BACK_CLOSE_KB)

    # ── everything below: admins only (fs_* owner only) ────────
    if not await _is_admin(client, uid):
        return await query.answer("⛔ Admin only.", show_alert=True)
    if data.startswith("fs_") and uid != OWNER_ID:
        return await query.answer("⛔ Owner only.", show_alert=True)

    # ── "Done" button of /custom_batch and /gl ─────────────────
    if data == "batch_done":
        if signal_done(client, chat_id, uid):
            return await query.answer("✅ Done")
        return await query.answer("⏳ Still saving the last file — tap Done again.")

    # ── 1. plain panels (settings, p_*, fs_main, detail pages…) ─
    if data in PANEL_KEYS or data.startswith(PANEL_PREFIXES):
        return await _show(query, client, data)

    # ── 2. toggles ─────────────────────────────────────────────
    m = re.fullmatch(r"toggle_(\w+?)_(on|off)", data)
    if m:
        field, action = m.groups()
        if field not in _TOGGLES:
            return await query.answer()
        method, panel = _TOGGLES[field]
        await getattr(client.db, method)(action == "on")
        await query.answer(f"✅ {field.replace('_', ' ').title()}: {action.upper()}")
        return await _show(query, client, panel)

    # ── 3. "send me a value" prompts ───────────────────────────
    if data in _PROMPTS:
        action, back, prompt = _PROMPTS[data]
        return await _ask(query, client, uid, action, back, prompt)

    for prefix, action, extra_key, title, detail in _EDITS:
        if data.startswith(prefix):
            name = data[len(prefix):]
            return await _ask(query, client, uid, action, f"{detail}{name}",
                              f"{title} (<code>{name}</code>)", extra={extra_key: name})

    # ── 4. tap-to-remove buttons ───────────────────────────────
    if data == "rm_ban_all":
        for u in await client.db.get_ban_users():
            await client.db.del_ban_user(u)
        await query.answer("Cleared all")
        return await _show(query, client, "p_bans")

    for prefix, remover, toast, panel in _REMOVERS:
        if data.startswith(prefix):
            try:
                target = int(data[len(prefix):])
            except ValueError:
                return await query.answer()
            await remover(client, target)
            await query.answer(toast.format(target))
            return await _show(query, client, panel)

    # ── 5. remove pickers ──────────────────────────────────────
    if data == "p_admin_rm":
        return await _picker(query, client, uid, title="👤 Rᴇᴍᴏᴠᴇ Aᴅᴍɪɴ",
                             items=await client.db.get_all_admins(),
                             prefix="rm_admin_", back="p_admin")

    if data == "p_fsub_rm":
        return await _picker(query, client, uid, title="📢 Rᴇᴍᴏᴠᴇ",
                             items=await client.db.show_channels(),
                             prefix="rm_fsub_", back="p_fsub", label=_chat_label)

    if data == "p_ban_rm":
        return await _picker(
            query, client, uid, title="➖ Uɴʙᴀɴ",
            items=await client.db.get_ban_users(), prefix="rm_ban_", back="p_bans",
            overflow=("unban_all", "Send <code>all</code> or IDs."),
            extra_rows=[[InlineKeyboardButton("🗑 Cʟᴇᴀʀ Aʟʟ", callback_data="rm_ban_all")]])

    if data == "p_prem_rm":
        return await _picker(query, client, uid, title="💎 Rᴇᴍᴏᴠᴇ Pʀᴇᴍɪᴜᴍ",
                             items=await client.prem.list_premium_ids(),
                             prefix="rm_prem_", back="p_premium",
                             overflow=("prem_rm", "Send user ID(s), space-separated."))

    if data == "fs_admin_rm":
        return await _picker(query, client, uid, title="👤 Rᴇᴍᴏᴠᴇ Gʟᴏʙᴀʟ Aᴅᴍɪɴ",
                             items=await global_list_admins(),
                             prefix="fs_rm_admin_", back="fs_admin")

    if data == "fs_ban_rm":
        return await _picker(query, client, uid, title="➖ Gʟᴏʙᴀʟ Uɴʙᴀɴ",
                             items=await global_list_bans(),
                             prefix="fs_rm_ban_", back="fs_ban",
                             overflow=("fs_ban_rm", "Send <code>all</code> or IDs."))

    if data == "fs_prem_rm":
        return await _picker(query, client, uid, title="💎 Rᴇᴍᴏᴠᴇ Gʟᴏʙᴀʟ Pʀᴇᴍɪᴜᴍ",
                             items=await global_list_premium(),
                             prefix="fs_rm_prem_", back="fs_prem",
                             overflow=("fs_prem_rm", "Send user ID(s), space-separated."))

    # ── 6. list views ──────────────────────────────────────────
    if data == "p_ban_list":
        return await _send_ban_list(client, chat_id, reply_to=query.message.id)

    if data == "p_prem_list":
        active = await client.prem.list_premium_users()
        return await _show_list(query, f"💎 Aᴄᴛɪᴠᴇ</b> <code>({client.bot_id})</code><b>",
                                active, "p_premium", fmt="• {}")

    if data == "fs_ban_list":
        return await _show_list(query, "🚫 Gʟᴏʙᴀʟ Bᴀɴs", await global_list_bans(), "fs_ban")

    if data == "fs_prem_list":
        return await _show_list(query, "💎 Gʟᴏʙᴀʟ Pʀᴇᴍɪᴜᴍ", await global_list_premium(), "fs_prem")

    # ── 7. photo / text / caption resets ───────────────────────
    if data.startswith("p_pic_def_"):
        key = data[len("p_pic_def_"):]
        default_val = client._cfg.get(key) or _DEFAULTS.get(key, "")
        client.photo_cache.pop(default_val, None)
        await client.db.set_media_default(key, default_val)
        await query.answer("Restored default")
        return await _show(query, client, f"p_pic_detail_{key}")

    if data.startswith("p_pic_none_"):
        key = data[len("p_pic_none_"):]
        await client.db.set_media_none(key)
        await query.answer("Set to None")
        return await _show(query, client, f"p_pic_detail_{key}")

    if data.startswith("p_txt_def_"):
        short_name = data[len("p_txt_def_"):]
        await client.db.set_text_default(_TEXT_SHORT_TO_KEY.get(short_name, short_name))
        await query.answer("Restored default")
        return await _show(query, client, f"p_txt_detail_{short_name}")

    if data == "p_caption_clear":
        await client.db.set_custom_caption("")
        await query.answer("Caption cleared")
        return await _show(query, client, "p_caption")

    # ── 8. force-sub per-channel mode ──────────────────────────
    if data == "p_fsub_mode":
        rows = []
        for cid in await client.db.show_channels():
            try:
                chat = await client.get_chat(cid)
                on = await client.db.get_channel_mode(cid) == "on"
                label = f"{'🟢 ON' if on else '🔴 OFF'} · {chat.title}"
            except Exception:
                label = f"⚠️ {cid}"
            rows.append([InlineKeyboardButton(label, callback_data=f"rfs_ch_{cid}")])
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_fsub")])
        return await safe_edit(query, "<b>📢 Tᴏɢɢʟᴇ Mᴏᴅᴇ</b>\n\n🟢 = Request ON · 🔴 = Request OFF",
                               InlineKeyboardMarkup(rows))

    if data.startswith("rfs_ch_"):
        try:
            cid = int(data[len("rfs_ch_"):])
            chat = await client.get_chat(cid)
            mode = await client.db.get_channel_mode(cid)
        except Exception:
            return await query.answer("Failed to fetch channel", show_alert=True)
        new = "off" if mode == "on" else "on"
        return await safe_edit(
            query,
            f"<b>Channel:</b> {chat.title}\n<b>Current:</b> {'🟢 ON' if mode == 'on' else '🔴 OFF'}",
            InlineKeyboardMarkup([
                [InlineKeyboardButton(f"Sᴡɪᴛᴄʜ ᴛᴏ {new.upper()}", callback_data=f"rfs_toggle_{cid}_{new}")],
                [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_fsub_mode")],
            ]))

    if data.startswith("rfs_toggle_"):
        try:
            cid_s, mode = data[len("rfs_toggle_"):].rsplit("_", 1)
            cid = int(cid_s)
        except ValueError:
            return await query.answer()
        mode = "on" if mode == "on" else "off"
        await client.db.set_channel_mode(cid, mode)
        await query.answer(f"Mode: {mode.upper()}")
        return await _show(query, client, "p_fsub")

    return await query.answer()
