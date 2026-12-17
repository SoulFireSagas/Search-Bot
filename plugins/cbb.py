# plugins/cbb.py
import re
from pyrogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from bot import Bot
from config import OWNER_ID
from plugins.panel import (
    PANEL_KEYS, PANEL_PREFIXES, _render_panel_by_key, _send_ban_list,
    BAN_SPLIT_LIMIT, PENDING_TTL, _set_pending, safe_edit, back_kb,
)
from database.fsettings_helper import (
    global_del_admin, global_del_ban,
    global_list_admins, global_list_bans,
)


_PROMPTS = {
    "p_admin_add":    ("admin_add",    "p_admin",  "<b>👤 Aᴅᴅ Aᴅᴍɪɴ</b>\n\nSend user ID."),
    "p_fsub_add":     ("fsub_add",     "p_fsub",   "<b>📢 Aᴅᴅ Cʜᴀɴɴᴇʟ</b>\n\nSend channel ID (e.g. <code>-1001234567890</code>)."),
    "p_ban_add":      ("ban_add",      "p_bans",   "<b>➕ Bᴀɴ</b>\n\nSend user ID(s), space-separated."),
    "fs_admin_add":   ("fs_admin_add", "fs_admin", "<b>👤 Aᴅᴅ Gʟᴏʙᴀʟ Aᴅᴍɪɴ</b>\n\nSend user ID."),
    "fs_ban_add":     ("fs_ban_add",   "fs_ban",    "<b>➕ Gʟᴏʙᴀʟ Bᴀɴ</b>\n\nSend user ID(s), space-separated."),
    "p_max_btn":      ("max_btn",      "p_search", "<b>✏️ Mᴀx Bᴛɴs</b>\n\nSend a number (1–50)."),
    "p_fsub_bot_add": ("fsub_bot_add", "p_search", "<b>➕ Aᴅᴅ FSub Bot</b>\n\nSend bot username (e.g. <code>@MyFsubBot</code>)."),
    "p_del_time":     ("del_time",     "p_search", "<b>⏱ Dᴇʟᴇᴛᴇ Tɪᴍᴇ</b>\n\nSend seconds (<code>0</code>–<code>79200</code>). 0 = off."),
    "p_fs_timer": ("fs_timer", "p_fsub", "<b>⏱ Iɴᴠɪᴛᴇ Tɪᴍᴇʀ</b>\n\nSend seconds (0–79200). 0 = never expires."),
}

_REMOVERS = (
    ("fs_rm_admin_", lambda c, t: global_del_admin(t),    "Removed {}",   "fs_admin"),
    ("fs_rm_ban_",   lambda c, t: global_del_ban(t),      "Unbanned {}",  "fs_ban"),
    ("rm_admin_",    lambda c, t: c.db.del_admin(t),      "Removed {}",   "p_admin"),
    ("rm_fsub_",     lambda c, t: c.db.rem_channel(t),    "Removed {}",   "p_fsub"),
    ("rm_fsubbot_",  lambda c, t: c.db.remove_fsub_bot(t),"Removed @{}",  "p_search"),
    ("rm_ban_",      lambda c, t: c.db.del_ban_user(t),   "Unbanned {}",  "p_bans"),
)


async def _is_admin(client, user_id):
    return user_id == OWNER_ID or await client.db.admin_exist(user_id)


async def _show(query, client, key):
    text, kb = await _render_panel_by_key(client, key)
    return await safe_edit(query, text, kb)


async def _ask(query, client, uid, action, back, prompt, extra=None):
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
    return await safe_edit(query, f"<b>{title} ({len(items)})</b>\n\nTap:",
                           InlineKeyboardMarkup(rows))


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


@Bot.on_callback_query()
async def cb_handler(client: Bot, query: CallbackQuery):
    data = query.data
    uid = query.from_user.id
    chat_id = query.message.chat.id

    if data == "close":
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    if data == "start":
        from config import START_MSG
        u = query.from_user
        return await safe_edit(query, START_MSG.format(
            first=u.first_name, last=u.last_name,
            username=f"@{u.username}" if u.username else None,
            mention=u.mention, id=u.id), _START_KB)

    if data in ("about", "help"):
        from config import ABOUT_TXT, HELP_TXT
        return await safe_edit(query, ABOUT_TXT if data == "about" else HELP_TXT, _BACK_CLOSE_KB)

    if not await _is_admin(client, uid):
        return await query.answer("⛔ Admin only.", show_alert=True)
    if data.startswith("fs_") and uid != OWNER_ID:
        return await query.answer("⛔ Owner only.", show_alert=True)

    if data in PANEL_KEYS or data.startswith(PANEL_PREFIXES):
        return await _show(query, client, data)

    if data in _PROMPTS:
        action, back, prompt = _PROMPTS[data]
        return await _ask(query, client, uid, action, back, prompt)

    if data == "rm_ban_all":
        for u in await client.db.get_ban_users():
            await client.db.del_ban_user(u)
        await query.answer("Cleared all")
        return await _show(query, client, "p_bans")

    for prefix, remover, toast, panel in _REMOVERS:
        if data.startswith(prefix):
            target = data[len(prefix):]
            try:
                target = int(target)
            except ValueError:
                pass  # string username for rm_fsubbot_
            try:
                await remover(client, target)
            except Exception:
                return await query.answer()
            await query.answer(toast.format(target))
            return await _show(query, client, panel)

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

    if data == "fs_admin_rm":
        return await _picker(query, client, uid, title="👤 Rᴇᴍᴏᴠᴇ Gʟᴏʙᴀʟ Aᴅᴍɪɴ",
                             items=await global_list_admins(),
                             prefix="fs_rm_admin_", back="fs_admin")

    if data == "fs_ban_rm":
        return await _picker(query, client, uid, title="➖ Gʟᴏʙᴀʟ Uɴʙᴀɴ",
                             items=await global_list_bans(),
                             prefix="fs_rm_ban_", back="fs_ban",
                             overflow=("fs_ban_rm", "Send <code>all</code> or IDs."))

    if data == "p_ban_list":
        return await _send_ban_list(client, chat_id, reply_to=query.message.id)

    if data == "fs_ban_list":
        return await _show_list(query, "🚫 Gʟᴏʙᴀʟ Bᴀɴs", await global_list_bans(), "fs_ban")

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

    if data == "tog_search_mode":
        cur = await client.db.get_search_mode()
        new = "link" if cur == "button" else "button"
        await client.db.set_search_mode(new)
        await query.answer(f"Mode: {new.upper()}")
        return await _show(query, client, "p_search")

    if data == "tog_filter_mode":
        cur = await client.db.get_filter_mode()
        order = ["no_filter", "filter", "multi_filter"]
        nxt = order[(order.index(cur) + 1) % len(order)]
        await client.db.set_filter_mode(nxt)
        await query.answer(f"Filter: {nxt.upper()}")
        return await _show(query, client, "p_search")

    if data == "p_fsub_bot_rm":
        items = [f"@{x}" for x in await client.db.get_fsub_bots()]
        if not items:
            return await safe_edit(query, "<b>FSub Bots</b>\n\n<i>Empty.</i>",
                                   back_kb("p_search"))
        rows = []
        for x in items:
            uname = x.lstrip("@")
            rows.append([InlineKeyboardButton(f"➖ {x}",
                                              callback_data=f"rm_fsubbot_{uname}")])
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_search")])
        return await safe_edit(query,
                               f"<b>FSub Bots ({len(items)})</b>\n\nTap:",
                               InlineKeyboardMarkup(rows))

    if data == "tog_fs_enabled":
        new = await client.db.toggle_fs_enabled()
        await query.answer(f"Force-Sub: {'ON' if new else 'OFF'}")
        return await _show(query, client, "p_fsub")

    return await query.answer()
