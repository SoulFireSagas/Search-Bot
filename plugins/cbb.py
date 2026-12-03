# plugins/cbb.py
from pyrogram import Client
from pyrogram.types import (
    CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
)
from pyrogram.errors import MessageNotModified

from bot import Bot
from config import OWNER_ID, _DEFAULTS
from plugins.panel import (
    build_main_panel,
    _admins_panel_text, _fsub_panel, _caption_panel, _button_panel,
    _shortener_panel, _verification_panel, _autodel_panel,
    _bans_panel, _premium_panel, _photo_panel, _text_panel,
    _photo_detail_panel, _text_detail_panel, _stats_panel,
    _send_ban_list, BAN_SPLIT_LIMIT,
    _set_pending, PENDING_TTL, safe_edit, back_kb, _TEXT_SHORT_TO_KEY,
    _fs_main_panel, _fs_admins_panel, _fs_bans_panel, _fs_premium_panel,
)
from database.fsettings_helper import (
    global_del_admin, global_del_ban, global_remove_premium,
    global_list_admins, global_list_bans, global_list_premium,
)


async def _is_admin(client, user_id):
    return user_id == OWNER_ID or await client.db.admin_exist(user_id)


# H1 FIX: edit a photo message's caption instead of failing on edit_text
async def _safe_edit_any(query: CallbackQuery, text: str, markup=None,
                         disable_preview: bool = True):
    try:
        await query.message.edit_text(
            text=text, reply_markup=markup,
            disable_web_page_preview=disable_preview,
        )
        return
    except MessageNotModified:
        return
    except Exception:
        pass
    try:
        await query.message.edit_caption(
            caption=text, reply_markup=markup,
        )
    except MessageNotModified:
        pass
    except Exception:
        pass


@Bot.on_callback_query()
async def cb_handler(client: Bot, query: CallbackQuery):
    data = query.data
    uid = query.from_user.id

    # ─── PUBLIC NAV ────────────────────────────────────────────
    if data == "close":
        # L3 FIX: only delete the panel itself; never touch an unrelated reply
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    if data == "start":
        # L4 FIX: use the DB-customised start text
        start_tpl = await client.resolve_text("start_msg")
        return await _safe_edit_any(query, start_tpl.format(
            first=query.from_user.first_name, last=query.from_user.last_name,
            username=None if not query.from_user.username else '@' + query.from_user.username,
            mention=query.from_user.mention, id=query.from_user.id,
        ), InlineKeyboardMarkup([
            [InlineKeyboardButton("• ᴀʙᴏᴜᴛ", callback_data='about'),
             InlineKeyboardButton("ʜᴇʟᴘ", callback_data='help'),
             InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data='close')],
        ]))

    if data == "about":
        # L4 FIX: use the DB-customised about text
        about_txt = await client.resolve_text("about_txt")
        return await _safe_edit_any(query, about_txt, InlineKeyboardMarkup([
            [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
             InlineKeyboardButton('ᴄʟᴏꜱᴇ •', callback_data='close')],
        ]))

    if data == "help":
        # L4 FIX: use the DB-customised help text
        help_txt = await client.resolve_text("help_txt")
        return await _safe_edit_any(query, help_txt, InlineKeyboardMarkup([
            [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
             InlineKeyboardButton('ᴄʟᴏꜱᴇ •', callback_data='close')],
        ]))

    # ─── ADMIN ONLY (everything below) ─────────────────────────
    is_owner = (uid == OWNER_ID)
    if not await _is_admin(client, uid):
        return await query.answer("⛔ Admin only.", show_alert=True)

    # ═══ /settings (per-bot) ═══════════════════════════════════
    if data == "settings":
        t, k = await build_main_panel(client)
        return await _safe_edit_any(query, t, k)

    if data == "p_admin":
        t, k = await _admins_panel_text(client)
        return await _safe_edit_any(query, t, k)
    if data == "p_fsub":
        t, k = await _fsub_panel(client)
        return await _safe_edit_any(query, t, k)
    if data == "p_caption":
        t, k = await _caption_panel(client)
        return await _safe_edit_any(query, t, k)
    if data == "p_button":
        t, k = await _button_panel(client)
        return await _safe_edit_any(query, t, k)
    if data == "p_shortener":
        t, k = await _shortener_panel(client)
        return await _safe_edit_any(query, t, k)
    if data == "p_verification":
        t, k = await _verification_panel(client)
        return await _safe_edit_any(query, t, k)
    if data == "p_autodel":
        t, k = await _autodel_panel(client)
        return await _safe_edit_any(query, t, k)
    if data == "p_bans":
        t, k = await _bans_panel(client)
        return await _safe_edit_any(query, t, k)
    if data == "p_premium":
        t, k = await _premium_panel(client)
        return await _safe_edit_any(query, t, k)
    if data == "p_photo":
        t, k = await _photo_panel(client)
        return await _safe_edit_any(query, t, k)
    if data == "p_text":
        t, k = await _text_panel(client)
        return await _safe_edit_any(query, t, k)
    if data == "p_stats":
        t, k = await _stats_panel(client)
        return await _safe_edit_any(query, t, k)

    # ─── photo & text actions ──────────────────────────────────
    if data.startswith("p_pic_detail_"):
        key = data.replace("p_pic_detail_", "", 1)
        t, k = await _photo_detail_panel(client, key)
        return await _safe_edit_any(query, t, k)

    if data.startswith("p_pic_edit_"):
        key = data.replace("p_pic_edit_", "", 1)
        _set_pending(client, query.message.chat.id, uid, "pic_edit", extra={"key": key}, msg_id=query.message.id)
        return await _safe_edit_any(query,
            f"<b>🖼 Sᴇɴᴅ Pʜᴏᴛᴏ</b> (<code>{key}</code>)\n\n⏱ <b>{PENDING_TTL}s</b>.",
            back_kb(f"p_pic_detail_{key}"))

    if data.startswith("p_pic_def_"):
        key = data.replace("p_pic_def_", "", 1)
        default_val = client._cfg.get(key) or _DEFAULTS.get(key, "")
        client.photo_cache.pop(default_val, None)
        await client.db.set_media_default(key, default_val)
        await query.answer("Restored default")
        t, k = await _photo_detail_panel(client, key)
        return await _safe_edit_any(query, t, k)

    if data.startswith("p_pic_none_"):
        key = data.replace("p_pic_none_", "", 1)
        await client.db.set_media_none(key)
        await query.answer("Set to None")
        t, k = await _photo_detail_panel(client, key)
        return await _safe_edit_any(query, t, k)

    if data.startswith("p_txt_detail_"):
        short_name = data.replace("p_txt_detail_", "", 1)
        t, k = await _text_detail_panel(client, short_name)
        return await _safe_edit_any(query, t, k)

    if data.startswith("p_txt_edit_"):
        short_name = data.replace("p_txt_edit_", "", 1)
        _set_pending(client, query.message.chat.id, uid, "txt_edit", extra={"short_name": short_name}, msg_id=query.message.id)
        return await _safe_edit_any(query,
            f"<b>📄 Sᴇɴᴅ Tᴇxᴛ</b> (<code>{short_name}</code>)\n\n⏱ <b>{PENDING_TTL}s</b>.",
            back_kb(f"p_txt_detail_{short_name}"))

    if data.startswith("p_txt_def_"):
        short_name = data.replace("p_txt_def_", "", 1)
        key = _TEXT_SHORT_TO_KEY.get(short_name, short_name)
        await client.db.set_text_default(key)
        await query.answer("Restored default")
        t, k = await _text_detail_panel(client, short_name)
        return await _safe_edit_any(query, t, k)

    # ─── caption clear ─────────────────────────────────────────
    if data == "p_caption_clear":
        await client.db.set_custom_caption("")
        await query.answer("Caption cleared")
        t, k = await _caption_panel(client)
        return await _safe_edit_any(query, t, k)

    # ─── toggles (per-bot) ─────────────────────────────────────
    # L6 FIX: match longest known field first, so a field name containing
    # underscores cannot be split incorrectly.
    if data.startswith("toggle_"):
        action = "on" if data.endswith("_on") else "off" if data.endswith("_off") else None
        if action is None:
            return await query.answer()
        state = (action == "on")
        field = data[len("toggle_"):-len(action) - 1]

        _TOGGLE_FIELDS = {
            "protect", "hidecap", "button", "shortner",
            "verification", "auto_delete", "fs_timer",
        }
        if field not in _TOGGLE_FIELDS:
            return await query.answer()

        if field == "protect":
            await client.db.toggle_protect_content(state)
        elif field == "hidecap":
            await client.db.toggle_hide_caption(state)
        elif field == "button":
            await client.db.toggle_button(state)
        elif field == "shortner":
            await client.db.toggle_shortner(state)
        elif field == "verification":
            await client.db.toggle_verification(state)
        elif field == "auto_delete":
            await client.db.toggle_auto_delete(state)
        elif field == "fs_timer":
            await client.db.toggle_fs_timer(state)

        await query.answer(f"✅ {field.replace('_', ' ').title()}: {action.upper()}")

        if field == "protect":
            t, k = await build_main_panel(client)
        elif field == "hidecap":
            t, k = await _caption_panel(client)
        elif field == "button":
            t, k = await _button_panel(client)
        elif field == "shortner":
            t, k = await _shortener_panel(client)
        elif field == "verification":
            t, k = await _verification_panel(client)
        elif field == "auto_delete":
            t, k = await _autodel_panel(client)
        elif field == "fs_timer":
            t, k = await _fsub_panel(client)
        else:
            t, k = await build_main_panel(client)
        return await _safe_edit_any(query, t, k)

    # ─── admins (per-bot) ──────────────────────────────────────
    if data == "p_admin_add":
        _set_pending(client, query.message.chat.id, uid, "admin_add", msg_id=query.message.id)
        return await _safe_edit_any(query,
            "<b>👤 Aᴅᴅ Aᴅᴍɪɴ</b>\n\n"
            f"Send user ID.\n⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_admin"))

    if data == "p_admin_rm":
        admins = await client.db.get_all_admins()
        if not admins:
            return await _safe_edit_any(query, "<b>👤 Rᴇᴍᴏᴠᴇ</b>\n\n<i>No admins.</i>",
                                        back_kb("p_admin"))
        rows = [[InlineKeyboardButton(f"➖ {a}", callback_data=f"rm_admin_{a}")] for a in admins]
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_admin")])
        return await _safe_edit_any(query, "<b>👤 Rᴇᴍᴏᴠᴇ Aᴅᴍɪɴ</b>\n\nTap:", InlineKeyboardMarkup(rows))

    if data.startswith("rm_admin_"):
        try:
            target = int(data.split("_")[-1])
        except ValueError:
            return await query.answer()
        await client.db.del_admin(target)
        await query.answer(f"Removed {target}")
        t, k = await _admins_panel_text(client)
        return await _safe_edit_any(query, t, k)

    # ─── fsub (per-bot) ────────────────────────────────────────
    if data == "p_fsub_add":
        _set_pending(client, query.message.chat.id, uid, "fsub_add", msg_id=query.message.id)
        return await _safe_edit_any(query,
            "<b>📢 Aᴅᴅ Cʜᴀɴɴᴇʟ</b>\n\n"
            f"Send channel ID (e.g. <code>-1001234567890</code>).\n"
            f"⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_fsub"))

    if data == "p_fsub_rm":
        channels = await client.db.show_channels()
        if not channels:
            return await _safe_edit_any(query, "<b>📢 Rᴇᴍᴏᴠᴇ</b>\n\n<i>No channels.</i>",
                                        back_kb("p_fsub"))
        rows = []
        for cid in channels:
            try:
                chat = await client.get_chat(cid)
                title = (getattr(chat, "title", None) or str(cid))[:20]
                label = f"➖ {title} ({cid})"
            except Exception:
                label = f"➖ {cid}"
            rows.append([InlineKeyboardButton(label, callback_data=f"rm_fsub_{cid}")])
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_fsub")])
        return await _safe_edit_any(query, "<b>📢 Rᴇᴍᴏᴠᴇ</b>\n\nTap:", InlineKeyboardMarkup(rows))

    if data.startswith("rm_fsub_"):
        try:
            cid = int(data.split("_")[-1])
        except ValueError:
            return await query.answer()
        await client.db.rem_channel(cid)
        await query.answer(f"Removed {cid}")
        t, k = await _fsub_panel(client)
        return await _safe_edit_any(query, t, k)

    if data == "p_fsub_mode":
        channels = await client.db.show_channels()
        rows = []
        for cid in channels:
            try:
                chat = await client.get_chat(cid)
                mode = await client.db.get_channel_mode(cid)
                rows.append([InlineKeyboardButton(
                    f"{'🟢 ON' if mode == 'on' else '🔴 OFF'} · {chat.title}",
                    callback_data=f"rfs_ch_{cid}")])
            except Exception:
                rows.append([InlineKeyboardButton(f"⚠️ {cid}", callback_data=f"rfs_ch_{cid}")])
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_fsub")])
        return await _safe_edit_any(query,
            "<b>📢 Tᴏɢɢʟᴇ Mᴏᴅᴇ</b>\n\n"
            "🟢 = Request ON · 🔴 = Request OFF",
            InlineKeyboardMarkup(rows))

    if data.startswith("rfs_ch_"):
        try:
            cid = int(data.split("_")[2])
        except (IndexError, ValueError):
            return await query.answer()
        try:
            chat = await client.get_chat(cid)
            mode = await client.db.get_channel_mode(cid)
            new_mode = "off" if mode == "on" else "on"
            return await _safe_edit_any(query,
                f"<b>Channel:</b> {chat.title}\n"
                f"<b>Current:</b> {'🟢 ON' if mode == 'on' else '🔴 OFF'}",
                InlineKeyboardMarkup([
                    [InlineKeyboardButton(
                        f"Sᴡɪᴛᴄʜ ᴛᴏ {'OFF' if mode == 'on' else 'ON'}",
                        callback_data=f"rfs_toggle_{cid}_{new_mode}")],
                    [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_fsub_mode")],
                ]))
        except Exception:
            return await query.answer("Failed to fetch channel", show_alert=True)

    if data.startswith("rfs_toggle_"):
        parts = data.split("_")
        if len(parts) < 4:
            return await query.answer()
        try:
            cid = int(parts[2])
        except ValueError:
            return await query.answer()
        action = parts[3]
        mode = "on" if action == "on" else "off"
        await client.db.set_channel_mode(cid, mode)
        await query.answer(f"Mode: {mode.upper()}")
        t, k = await _fsub_panel(client)
        return await _safe_edit_any(query, t, k)

    # ─── pending setters (per-bot) ─────────────────────────────
    _pending_map = {
        "p_caption_set": ("caption_set", "p_caption",
            "<b>✏️ Sᴇᴛ Cᴀᴘᴛɪᴏɴ</b>\n\nSend new caption (HTML allowed)."),
        "p_button_set":  ("button_set",  "p_button",
            "<b>✏️ Sᴇᴛ Bᴜᴛᴛᴏɴ</b>\n\nSend: <code>Text | https://t.me/link</code>"),
        "p_shtr_api":    ("shtr_api",    "p_shortener",
            "<b>✏️ Sᴇᴛ Sʜᴏʀᴛᴇɴᴇʀ API+URL</b>\n\nSend: <code>API | https://short.com/api</code>"),
        "p_shtr_tut":    ("shtr_tut",    "p_shortener",
            "<b>✏️ Sᴇᴛ Tᴜᴛᴏʀɪᴀʟ</b>\n\nSend tutorial URL."),
        "p_vry_api":     ("vry_api",     "p_verification",
            "<b>✏️ Sᴇᴛ Vᴇʀɪꜰʏ API+URL</b>\n\nSend: <code>API | https://short.com/api</code>"),
        "p_vry_tut":     ("vry_tut",     "p_verification",
            "<b>✏️ Sᴇᴛ Tᴜᴛᴏʀɪᴀʟ</b>\n\nSend tutorial URL."),
        "p_vry_exp":     ("vry_exp",     "p_verification",
            "<b>⏱ Sᴇᴛ Vᴇʀɪꜰʏ Exᴘɪʀʏ</b>\n\nSend seconds (e.g. <code>3600</code>)."),
        "p_fs_set":      ("fs_set",      "p_fsub",
            "<b>⏱ Sᴇᴛ F-S Exᴘɪʀʏ</b>\n\nSend seconds (<code>60</code>–<code>79200</code>, <code>0</code> = off)."),
        "p_dlt_set":     ("dlt_set",     "p_autodel",
            "<b>⏱ Sᴇᴛ Aᴜᴛᴏ-Dᴇʟ Tɪᴍᴇ</b>\n\nSend seconds (<code>60</code>–<code>79200</code>, <code>0</code> = off)."),
        "p_prem_url":    ("prem_url",    "p_premium",
            "<b>✏️ Sᴇᴛ Bᴜʏ URL</b>\n\nSend URL (http(s):// or tg://)."),
    }
    if data in _pending_map:
        action, back, prompt = _pending_map[data]
        _set_pending(client, query.message.chat.id, uid, action, msg_id=query.message.id)
        return await _safe_edit_any(query, f"{prompt}\n\n⏱ <b>{PENDING_TTL}s</b>.",
                                    back_kb(back))

    # ─── bans (per-bot) ────────────────────────────────────────
    if data == "p_ban_list":
        return await _send_ban_list(client, query.message.chat.id,
                                    reply_to=query.message.id)

    if data == "p_ban_add":
        _set_pending(client, query.message.chat.id, uid, "ban_add", msg_id=query.message.id)
        return await _safe_edit_any(query,
            "<b>➕ Bᴀɴ</b>\n\n"
            f"Send user ID(s), space-separated.\n⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_bans"))

    if data == "p_ban_rm":
        banned = await client.db.get_ban_users()
        if not banned:
            return await _safe_edit_any(query, "<b>➖ Uɴʙᴀɴ</b>\n\n<i>Empty.</i>",
                                        back_kb("p_bans"))
        if len(banned) > BAN_SPLIT_LIMIT:
            _set_pending(client, query.message.chat.id, uid, "unban_all", msg_id=query.message.id)
            return await _safe_edit_any(query,
                f"<b>➖ Uɴʙᴀɴ</b>\n\n<b>{len(banned)}</b> banned.\n"
                f"Send <code>all</code> or IDs.\n⏱ <b>{PENDING_TTL}s</b>.",
                back_kb("p_bans"))
        rows = [[InlineKeyboardButton(f"➖ {u}", callback_data=f"rm_ban_{u}")]
                for u in banned[:BAN_SPLIT_LIMIT]]
        rows.append([InlineKeyboardButton("🗑 Cʟᴇᴀʀ Aʟʟ", callback_data="rm_ban_all")])
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_bans")])
        return await _safe_edit_any(query,
            f"<b>➖ Uɴʙᴀɴ ({len(banned)})</b>\n\nTap one or Clear All:",
            InlineKeyboardMarkup(rows))

    if data == "rm_ban_all":
        for u in await client.db.get_ban_users():
            await client.db.del_ban_user(u)
        await query.answer("Cleared all")
        t, k = await _bans_panel(client)
        return await _safe_edit_any(query, t, k)

    if data.startswith("rm_ban_"):
        try:
            target = int(data.split("_")[-1])
        except ValueError:
            return await query.answer()
        await client.db.del_ban_user(target)
        await query.answer(f"Unbanned {target}")
        t, k = await _bans_panel(client)
        return await _safe_edit_any(query, t, k)

    # ─── premium (per-bot) ─────────────────────────────────────
    if data == "p_prem_list":
        active = await client.prem.list_premium_users()
        body = "\n".join(f"• {x}" for x in active) if active else "<i>— none —</i>"
        return await _safe_edit_any(query,
            f"<b>💎 Aᴄᴛɪᴠᴇ ({len(active)})</b> <code>({client.bot_id})</code>\n\n"
            f"<blockquote expandable>{body}</blockquote>",
            back_kb("p_premium"))

    if data == "p_prem_add":
        _set_pending(client, query.message.chat.id, uid, "prem_add", msg_id=query.message.id)
        return await _safe_edit_any(query,
            "<b>💎 Aᴅᴅ Pʀᴇᴍɪᴜᴍ</b>\n\n"
            f"Send: <code>user_id value unit</code> (s/m/h/d/y)\n"
            f"<b>Ex:</b> <code>123456789 30 d</code>\n⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_premium"))

    if data == "p_prem_rm":
        # M10 FIX: use the public list API, and if there are too many, fall
        # back to a text-input prompt so every user is reachable.
        ids = await client.prem.list_premium_ids()
        if not ids:
            return await _safe_edit_any(query, "<b>💎 Rᴇᴍᴏᴠᴇ</b>\n\n<i>Empty.</i>",
                                        back_kb("p_premium"))
        if len(ids) > BAN_SPLIT_LIMIT:
            _set_pending(client, query.message.chat.id, uid, "prem_rm",
                         msg_id=query.message.id)
            return await _safe_edit_any(query,
                f"<b>💎 Rᴇᴍᴏᴠᴇ Pʀᴇᴍɪᴜᴍ</b>\n\n<b>{len(ids)}</b> active.\n"
                f"Send user ID(s), space-separated.\n⏱ <b>{PENDING_TTL}s</b>.",
                back_kb("p_premium"))
        rows = [[InlineKeyboardButton(f"➖ {u}", callback_data=f"rm_prem_{u}")] for u in ids[:BAN_SPLIT_LIMIT]]
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_premium")])
        return await _safe_edit_any(query,
            f"<b>💎 Rᴇᴍᴏᴠᴇ ({len(ids)})</b>\n\nTap:",
            InlineKeyboardMarkup(rows))

    if data.startswith("rm_prem_"):
        try:
            target = int(data.split("_")[-1])
        except ValueError:
            return await query.answer()
        await client.prem.remove_premium(target)
        await query.answer(f"Removed {target}")
        t, k = await _premium_panel(client)
        return await _safe_edit_any(query, t, k)

    # ═══ /fsettings (global, owner only) ═══════════════════════
    if data.startswith("fs_") or data in {"fs_main", "fs_admin", "fs_ban", "fs_prem"}:
        if not is_owner:
            return await query.answer("⛔ Owner only.", show_alert=True)

    if data == "fs_main":
        t, k = await _fs_main_panel(client)
        return await _safe_edit_any(query, t, k)

    if data == "fs_admin":
        t, k = await _fs_admins_panel(client)
        return await _safe_edit_any(query, t, k)

    if data == "fs_admin_add":
        _set_pending(client, query.message.chat.id, uid, "fs_admin_add", msg_id=query.message.id)
        return await _safe_edit_any(query,
            "<b>👤 Aᴅᴅ Gʟᴏʙᴀʟ Aᴅᴍɪɴ</b>\n\n"
            f"Send user ID.\n⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("fs_admin"))

    if data == "fs_admin_rm":
        admins = await global_list_admins()
        if not admins:
            return await _safe_edit_any(query, "<b>👤 Rᴇᴍᴏᴠᴇ</b>\n\n<i>No global admins.</i>",
                                        back_kb("fs_admin"))
        rows = [[InlineKeyboardButton(f"➖ {a}", callback_data=f"fs_rm_admin_{a}")] for a in admins]
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="fs_admin")])
        return await _safe_edit_any(query, "<b>👤 Rᴇᴍᴏᴠᴇ Gʟᴏʙᴀʟ Aᴅᴍɪɴ</b>\n\nTap:",
                                    InlineKeyboardMarkup(rows))

    if data.startswith("fs_rm_admin_"):
        try:
            target = int(data.split("_")[-1])
        except ValueError:
            return await query.answer()
        await global_del_admin(target)
        await query.answer(f"Removed {target}")
        t, k = await _fs_admins_panel(client)
        return await _safe_edit_any(query, t, k)

    if data == "fs_ban":
        t, k = await _fs_bans_panel(client)
        return await _safe_edit_any(query, t, k)

    if data == "fs_ban_list":
        bans = await global_list_bans()
        body = "\n".join(f"• <code>{u}</code>" for u in bans[:100]) if bans else "<i>— empty —</i>"
        return await _safe_edit_any(query,
            f"<b>🚫 Gʟᴏʙᴀʟ Bᴀɴs ({len(bans)})</b>\n\n"
            f"<blockquote expandable>{body}</blockquote>",
            back_kb("fs_ban"))

    if data == "fs_ban_add":
        _set_pending(client, query.message.chat.id, uid, "fs_ban_add", msg_id=query.message.id)
        return await _safe_edit_any(query,
            "<b>➕ Gʟᴏʙᴀʟ Bᴀɴ</b>\n\n"
            f"Send user ID(s), space-separated.\n⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("fs_ban"))

    if data == "fs_ban_rm":
        bans = await global_list_bans()
        if not bans:
            return await _safe_edit_any(query, "<b>➖ Uɴʙᴀɴ</b>\n\n<i>Empty.</i>",
                                        back_kb("fs_ban"))
        if len(bans) > BAN_SPLIT_LIMIT:
            _set_pending(client, query.message.chat.id, uid, "fs_ban_rm",
                         msg_id=query.message.id)
            return await _safe_edit_any(query,
                f"<b>➖ Gʟᴏʙᴀʟ Uɴʙᴀɴ</b>\n\n<b>{len(bans)}</b> banned.\n"
                f"Send <code>all</code> or IDs.\n⏱ <b>{PENDING_TTL}s</b>.",
                back_kb("fs_ban"))
        rows = [[InlineKeyboardButton(f"➖ {u}", callback_data=f"fs_rm_ban_{u}")]
                for u in bans[:BAN_SPLIT_LIMIT]]
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="fs_ban")])
        return await _safe_edit_any(query,
            f"<b>➖ Gʟᴏʙᴀʟ Uɴʙᴀɴ ({len(bans)})</b>\n\nTap:",
            InlineKeyboardMarkup(rows))

    if data.startswith("fs_rm_ban_"):
        try:
            target = int(data.split("_")[-1])
        except ValueError:
            return await query.answer()
        await global_del_ban(target)
        await query.answer(f"Unbanned {target}")
        t, k = await _fs_bans_panel(client)
        return await _safe_edit_any(query, t, k)

    if data == "fs_prem":
        t, k = await _fs_premium_panel(client)
        return await _safe_edit_any(query, t, k)

    if data == "fs_prem_list":
        prem = await global_list_premium()
        body = "\n".join(f"• <code>{u}</code>" for u in prem[:100]) if prem else "<i>— empty —</i>"
        return await _safe_edit_any(query,
            f"<b>💎 Gʟᴏʙᴀʟ Pʀᴇᴍɪᴜᴍ ({len(prem)})</b>\n\n"
            f"<blockquote expandable>{body}</blockquote>",
            back_kb("fs_prem"))

    if data == "fs_prem_add":
        _set_pending(client, query.message.chat.id, uid, "fs_prem_add",
                     msg_id=query.message.id)
        return await _safe_edit_any(query,
            "<b>💎 Aᴅᴅ Gʟᴏʙᴀʟ Pʀᴇᴍɪᴜᴍ</b>\n\n"
            f"Send: <code>user_id value unit</code> (s/m/h/d/y)\n⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("fs_prem"))

    if data == "fs_prem_rm":
        prem = await global_list_premium()
        if not prem:
            return await _safe_edit_any(query, "<b>💎 Rᴇᴍᴏᴠᴇ</b>\n\n<i>Empty.</i>",
                                        back_kb("fs_prem"))
        _set_pending(client, query.message.chat.id, uid, "fs_prem_rm",
                     msg_id=query.message.id)
        return await _safe_edit_any(query,
            f"<b>💎 Rᴇᴍᴏᴠᴇ Gʟᴏʙᴀʟ Pʀᴇᴍɪᴜᴍ</b>\n\n"
            f"Send user ID(s), space-separated.\n⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("fs_prem"))

    if data.startswith("fs_rm_prem_"):
        try:
            target = int(data.split("_")[-1])
        except ValueError:
            return await query.answer()
        await global_remove_premium(target)
        await query.answer(f"Removed {target}")
        t, k = await _fs_premium_panel(client)
        return await _safe_edit_any(query, t, k)

    return await query.answer()
