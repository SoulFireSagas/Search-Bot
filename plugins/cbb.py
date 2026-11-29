# plugins/cbb.py
import asyncio
from pyrogram import Client
from pyrogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
)
from bot import Bot
from config import OWNER_ID
from helper_func import get_exp_time, admin
from plugins.panel import (
    build_main_panel,
    _admins_panel_text, _fsub_panel, _caption_panel, _button_panel,
    _shortener_panel, _verification_panel, _autodel_panel,
    _bans_panel, _premium_panel, _stats_panel,
    _send_ban_list, BAN_SPLIT_LIMIT,
    _set_pending, PENDING_TTL, safe_edit, back_kb, mark,
    _fs_main_panel, _fs_admins_panel, _fs_bans_panel, _fs_premium_panel,
)
from database.fsettings_helper import (
    global_del_admin, global_del_ban, global_remove_premium,
    global_list_bans, global_list_premium,
)


async def _is_admin(client, user_id):
    return user_id == OWNER_ID or await client.db.admin_exist(user_id)


@Bot.on_callback_query()
async def cb_handler(client: Bot, query: CallbackQuery):
    data = query.data
    uid = query.from_user.id

    # ─── PUBLIC NAV ────────────────────────────────────────────
    if data == "close":
        await query.message.delete()
        try:
            await query.message.reply_to_message.delete()
        except Exception:
            pass
        return

    if data == "start":
        return await safe_edit(query, client.start_msg.format(
            first=query.from_user.first_name, last=query.from_user.last_name,
            username=None if not query.from_user.username else '@' + query.from_user.username,
            mention=query.from_user.mention, id=query.from_user.id,
        ), InlineKeyboardMarkup([
            [InlineKeyboardButton("• ᴀʙᴏᴜᴛ", callback_data='about'),
             InlineKeyboardButton("ʜᴇʟᴘ •", callback_data='help'),
             InlineKeyboardButton("✖ ᴄʟᴏꜱᴇ", callback_data='close')],
        ]))

    if data == "about":
        return await safe_edit(query, client.about_txt, InlineKeyboardMarkup([
            [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
             InlineKeyboardButton('ᴄʟᴏꜱᴇ •', callback_data='close')],
        ]))

    if data == "help":
        return await safe_edit(query, client.help_txt, InlineKeyboardMarkup([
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
        return await safe_edit(query, t, k)

    if data == "p_admin":
        t, k = await _admins_panel_text(client)
        return await safe_edit(query, t, k)
    if data == "p_fsub":
        t, k = await _fsub_panel(client)
        return await safe_edit(query, t, k)
    if data == "p_caption":
        t, k = await _caption_panel(client)
        return await safe_edit(query, t, k)
    if data == "p_button":
        t, k = await _button_panel(client)
        return await safe_edit(query, t, k)
    if data == "p_shortener":
        t, k = await _shortener_panel(client)
        return await safe_edit(query, t, k)
    if data == "p_verification":
        t, k = await _verification_panel(client)
        return await safe_edit(query, t, k)
    if data == "p_autodel":
        t, k = await _autodel_panel(client)
        return await safe_edit(query, t, k)
    if data == "p_bans":
        t, k = await _bans_panel(client)
        return await safe_edit(query, t, k)
    if data == "p_premium":
        t, k = await _premium_panel(client)
        return await safe_edit(query, t, k)
    if data == "p_stats":
        t, k = await _stats_panel(client)
        return await safe_edit(query, t, k)

    # ─── toggles (per-bot) ─────────────────────────────────────
    if data.startswith("toggle_"):
        parts = data.split("_")
        action = parts[-1]
        field = "_".join(parts[1:-1])
        state = (action == "on")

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
        return await safe_edit(query, t, k)

    # ─── admins (per-bot) ──────────────────────────────────────
    if data == "p_admin_add":
        _set_pending(client, query.message.chat.id, uid, "admin_add", msg_id=query.message.id)
        return await safe_edit(query,
            "<b>👤 Aᴅᴅ Aᴅᴍɪɴ</b>\n\n"
            f"Send the user ID to add.\n⏱ You have <b>{PENDING_TTL}s</b>.\n\n"
            f"<i>This admin will only manage <b>{client.bot_id}</b>.</i>",
            back_kb("p_admin"))

    if data == "p_admin_rm":
        admins = await client.db.get_all_admins()
        if not admins:
            return await safe_edit(query, "<b>👤 Rᴇᴍᴏᴠᴇ</b>\n\n<i>No admins.</i>",
                                   back_kb("p_admin"))
        rows = [[InlineKeyboardButton(f"➖ {a}", callback_data=f"rm_admin_{a}")] for a in admins]
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_admin")])
        return await safe_edit(query, "<b>👤 Rᴇᴍᴏᴠᴇ Aᴅᴍɪɴ</b>\n\nTap:", InlineKeyboardMarkup(rows))

    if data.startswith("rm_admin_"):
        target = int(data.split("_")[-1])
        await client.db.del_admin(target)
        await query.answer(f"Removed {target}")
        t, k = await _admins_panel_text(client)
        return await safe_edit(query, t, k)

    # ─── fsub (per-bot) ────────────────────────────────────────
    if data == "p_fsub_add":
        _set_pending(client, query.message.chat.id, uid, "fsub_add", msg_id=query.message.id)
        return await safe_edit(query,
            "<b>📢 Aᴅᴅ Cʜᴀɴɴᴇʟ</b>\n\n"
            f"Send the channel ID (e.g. <code>-1001234567890</code>).\n"
            f"Bot must be admin there.\n⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_fsub"))

    if data == "p_fsub_rm":
        channels = await client.db.show_channels()
        if not channels:
            return await safe_edit(query, "<b>📢 Rᴇᴍᴏᴠᴇ</b>\n\n<i>No channels.</i>",
                                   back_kb("p_fsub"))
        rows = [[InlineKeyboardButton(f"➖ {c}", callback_data=f"rm_fsub_{c}")] for c in channels]
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_fsub")])
        return await safe_edit(query, "<b>📢 Rᴇᴍᴏᴠᴇ</b>\n\nTap:", InlineKeyboardMarkup(rows))

    if data.startswith("rm_fsub_"):
        cid = int(data.split("_")[-1])
        await client.db.rem_channel(cid)
        await query.answer(f"Removed {cid}")
        t, k = await _fsub_panel(client)
        return await safe_edit(query, t, k)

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
        return await safe_edit(query,
            "<b>📢 Tᴏɢɢʟᴇ Mᴏᴅᴇ</b>\n\n"
            "🟢 = Request mode ON (join-request counts)\n"
            "🔴 = Request mode OFF (must join)",
            InlineKeyboardMarkup(rows))

    if data.startswith("rfs_ch_"):
        cid = int(data.split("_")[2])
        try:
            chat = await client.get_chat(cid)
            mode = await client.db.get_channel_mode(cid)
            new_mode = "off" if mode == "on" else "on"
            return await safe_edit(query,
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
        cid, action = data.split("_")[2:]
        cid = int(cid)
        mode = "on" if action == "on" else "off"
        await client.db.set_channel_mode(cid, mode)
        await query.answer(f"Mode: {mode.upper()}")
        t, k = await _fsub_panel(client)
        return await safe_edit(query, t, k)

    # ─── pending setters (per-bot) ─────────────────────────────
    _pending_map = {
        "p_caption_set": ("caption_set", "p_caption",
            "<b>✏️ Sᴇᴛ Cᴀᴘᴛɪᴏɴ</b>\n\nSend the new caption (HTML allowed)."),
        "p_button_set":  ("button_set",  "p_button",
            "<b>✏️ Sᴇᴛ Bᴜᴛᴛᴏɴ</b>\n\nSend: <code>Text | https://t.me/link</code>"),
        "p_shtr_api":    ("shtr_api",    "p_shortener",
            "<b>✏️ Sᴇᴛ Sʜᴏʀᴛᴇɴᴇʀ API+URL</b>\n\nSend: <code>API | https://short.com/api</code>"),
        "p_shtr_tut":    ("shtr_tut",    "p_shortener",
            "<b>✏️ Sᴇᴛ Tᴜᴛᴏʀɪᴀʟ</b>\n\nSend the tutorial URL."),
        "p_vry_api":     ("vry_api",     "p_verification",
            "<b>✏️ Sᴇᴛ Vᴇʀɪғʏ API+URL</b>\n\nSend: <code>API | https://short.com/api</code>"),
        "p_vry_tut":     ("vry_tut",     "p_verification",
            "<b>✏️ Sᴇᴛ Tᴜᴛᴏʀɪᴀʟ</b>\n\nSend the tutorial URL."),
        "p_vry_exp":     ("vry_exp",     "p_verification",
            "<b>⏱ Sᴇᴛ Vᴇʀɪғʏ Exᴘɪʀʏ</b>\n\nSend seconds (e.g. <code>3600</code>)."),
        "p_fs_set":      ("fs_set",      "p_fsub",
            "<b>⏱ Sᴇᴛ F-S Lɪɴᴋ Exᴘɪʀʏ</b>\n\n"
            "Send seconds (<code>60</code> to <code>79200</code>).\n"
            "<i>0 = never expire.</i>"),
        "p_dlt_set":     ("dlt_set",     "p_autodel",
            "<b>⏱ Sᴇᴛ Aᴜᴛᴏ-Dᴇʟ Tɪᴍᴇ</b>\n\n"
            "Send seconds (<code>60</code> to <code>79200</code>).\n"
            "<i>0 = disable.</i>"),
        "p_prem_url":    ("prem_url",    "p_premium",
            "<b>✏️ Sᴇᴛ Pʀᴇᴍɪᴜᴍ URL</b>\n\n"
            "Send the buy-now URL (http(s):// or tg://)."),
    }
    if data in _pending_map:
        action, back, prompt = _pending_map[data]
        _set_pending(client, query.message.chat.id, uid, action, msg_id=query.message.id)
        return await safe_edit(query, f"{prompt}\n\n⏱ <b>{PENDING_TTL}s</b>.",
                               back_kb(back))

    # ─── bans (per-bot) ────────────────────────────────────────
    if data == "p_ban_list":
        return await _send_ban_list(client, query.message.chat.id,
                                    reply_to=query.message.id)

    if data == "p_ban_add":
        _set_pending(client, query.message.chat.id, uid, "ban_add", msg_id=query.message.id)
        return await safe_edit(query,
            "<b>➕ Bᴀɴ</b>\n\n"
            f"Send user ID(s), space-separated.\n⏱ <b>{PENDING_TTL}s</b>.\n\n"
            f"<i>Bans only <b>{client.bot_id}</b>. Use /fsettings for global.</i>",
            back_kb("p_bans"))

    if data == "p_ban_rm":
        banned = await client.db.get_ban_users()
        if not banned:
            return await safe_edit(query, "<b>➖ Uɴʙᴀɴ</b>\n\n<i>Empty.</i>",
                                   back_kb("p_bans"))
        if len(banned) > BAN_SPLIT_LIMIT:
            _set_pending(client, query.message.chat.id, uid, "unban_all", msg_id=query.message.id)
            return await safe_edit(query,
                f"<b>➖ Uɴʙᴀɴ</b>\n\nBan list has <b>{len(banned)}</b> (> {BAN_SPLIT_LIMIT}).\n\n"
                f"Send:\n• <code>all</code> — clear all\n"
                f"• space-separated IDs — remove specific\n\n"
                f"⏱ <b>{PENDING_TTL}s</b>.",
                back_kb("p_bans"))
        rows = [[InlineKeyboardButton(f"➖ {u}", callback_data=f"rm_ban_{u}")]
                for u in banned[:BAN_SPLIT_LIMIT]]
        rows.append([InlineKeyboardButton("🗑 Cʟᴇᴀʀ Aʟʟ", callback_data="rm_ban_all")])
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_bans")])
        return await safe_edit(query,
            f"<b>➖ Uɴʙᴀɴ ({len(banned)})</b>\n\nTap one or Clear All:",
            InlineKeyboardMarkup(rows))

    if data == "rm_ban_all":
        for u in await client.db.get_ban_users():
            await client.db.del_ban_user(u)
        await query.answer("Cleared all")
        t, k = await _bans_panel(client)
        return await safe_edit(query, t, k)

    if data.startswith("rm_ban_"):
        target = int(data.split("_")[-1])
        await client.db.del_ban_user(target)
        await query.answer(f"Unbanned {target}")
        t, k = await _bans_panel(client)
        return await safe_edit(query, t, k)

    # ─── premium (per-bot) ─────────────────────────────────────
    if data == "p_prem_list":
        active = await client.prem.list_premium_users()
        body = "\n".join(f"• {x}" for x in active) if active else "<i>— none —</i>"
        return await query.message.reply(
            f"<b>💎 Aᴄᴛɪᴠᴇ ({len(active)})</b> <code>({client.bot_id})</code>\n\n"
            f"<blockquote expandable>{body}</blockquote>",
            reply_to_message_id=query.message.id,
        )

    if data == "p_prem_add":
        _set_pending(client, query.message.chat.id, uid, "prem_add", msg_id=query.message.id)
        return await safe_edit(query,
            "<b>💎 Aᴅᴅ Pʀᴇᴍɪᴜᴍ</b>\n\n"
            f"Send: <code>user_id value unit</code>\n"
            f"Unit: <code>s</code>/<code>m</code>/<code>h</code>/<code>d</code>/<code>y</code>\n\n"
            f"<b>Example:</b> <code>123456789 30 d</code>\n\n"
            f"<i>Premium only on <b>{client.bot_id}</b>. "
            f"Use /fsettings for global.</i>\n\n"
            f"⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_premium"))

    if data == "p_prem_rm":
        # read user ids from this bot's premium collection
        ids = []
        async for doc in client.prem.collection.find({}):
            ids.append(doc["user_id"])
        if not ids:
            return await safe_edit(query, "<b>💎 Rᴇᴍᴏᴠᴇ</b>\n\n<i>Empty.</i>",
                                   back_kb("p_premium"))
        rows = [[InlineKeyboardButton(f"➖ {u}", callback_data=f"rm_prem_{u}")] for u in ids[:50]]
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_premium")])
        return await safe_edit(query,
            f"<b>💎 Rᴇᴍᴏᴠᴇ ({len(ids)})</b>\n\nTap:",
            InlineKeyboardMarkup(rows))

    if data.startswith("rm_prem_"):
        target = int(data.split("_")[-1])
        await client.prem.remove_premium(target)
        await query.answer(f"Removed {target}")
        t, k = await _premium_panel(client)
        return await safe_edit(query, t, k)

    # ═══ /fsettings (global, owner only) ═══════════════════════
    if data.startswith("fs_") or data in {"fs_main", "fs_admin", "fs_ban", "fs_prem"}:
        if not is_owner:
            return await query.answer("⛔ Owner only.", show_alert=True)

    if data == "fs_main":
        t, k = await _fs_main_panel(client)
        return await safe_edit(query, t, k)

    if data == "fs_admin":
        t, k = await _fs_admins_panel(client)
        return await safe_edit(query, t, k)

    if data == "fs_admin_add":
        _set_pending(client, query.message.chat.id, uid, "fs_admin_add", msg_id=query.message.id)
        return await safe_edit(query,
            "<b>👤 Aᴅᴅ Gʟᴏʙᴀʟ Aᴅᴍɪɴ</b>\n\n"
            f"Send the user ID.\n⏱ <b>{PENDING_TTL}s</b>.\n\n"
            f"<i>Writes to <b>all bots</b>.</i>",
            back_kb("fs_admin"))

    if data == "fs_admin_rm":
        from database.fsettings_helper import global_list_admins
        admins = await global_list_admins()
        if not admins:
            return await safe_edit(query, "<b>👤 Rᴇᴍᴏᴠᴇ</b>\n\n<i>No global admins.</i>",
                                   back_kb("fs_admin"))
        rows = [[InlineKeyboardButton(f"➖ {a}", callback_data=f"fs_rm_admin_{a}")] for a in admins]
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="fs_admin")])
        return await safe_edit(query, "<b>👤 Rᴇᴍᴏᴠᴇ Gʟᴏʙᴀʟ Aᴅᴍɪɴ</b>\n\nTap:",
                               InlineKeyboardMarkup(rows))

    if data.startswith("fs_rm_admin_"):
        target = int(data.split("_")[-1])
        await global_del_admin(target)
        await query.answer(f"Removed {target} from all bots")
        t, k = await _fs_admins_panel(client)
        return await safe_edit(query, t, k)

    if data == "fs_ban":
        t, k = await _fs_bans_panel(client)
        return await safe_edit(query, t, k)

    if data == "fs_ban_list":
        bans = await global_list_bans()
        if not bans:
            return await query.message.reply(
                "<b>🚫 Gʟᴏʙᴀʟ Bᴀɴs</b>\n\n<i>— empty —</i>",
                reply_to_message_id=query.message.id,
            )
        body = "\n".join(f"• <code>{u}</code>" for u in bans[:100])
        return await query.message.reply(
            f"<b>🚫 Gʟᴏʙᴀʟ Bᴀɴs ({len(bans)})</b>\n\n"
            f"<blockquote expandable>{body}</blockquote>",
            reply_to_message_id=query.message.id,
        )

    if data == "fs_ban_add":
        _set_pending(client, query.message.chat.id, uid, "fs_ban_add", msg_id=query.message.id)
        return await safe_edit(query,
            "<b>➕ Gʟᴏʙᴀʟ Bᴀɴ</b>\n\n"
            f"Send user ID(s), space-separated.\n⏱ <b>{PENDING_TTL}s</b>.\n\n"
            f"<i>Bans on <b>all bots</b>.</i>",
            back_kb("fs_ban"))

    if data == "fs_ban_rm":
        bans = await global_list_bans()
        if not bans:
            return await safe_edit(query, "<b>➖ Uɴʙᴀɴ</b>\n\n<i>Empty.</i>",
                                   back_kb("fs_ban"))
        if len(bans) > BAN_SPLIT_LIMIT:
            _set_pending(client, query.message.chat.id, uid, "fs_ban_rm",
                         msg_id=query.message.id)
            return await safe_edit(query,
                f"<b>➖ Gʟᴏʙᴀʟ Uɴʙᴀɴ</b>\n\n"
                f"<b>{len(bans)}</b> banned across bots.\n\n"
                f"Send:\n• <code>all</code> — clear all\n"
                f"• space-separated IDs — remove specific\n\n"
                f"⏱ <b>{PENDING_TTL}s</b>.",
                back_kb("fs_ban"))
        rows = [[InlineKeyboardButton(f"➖ {u}", callback_data=f"fs_rm_ban_{u}")]
                for u in bans[:BAN_SPLIT_LIMIT]]
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="fs_ban")])
        return await safe_edit(query,
            f"<b>➖ Gʟᴏʙᴀʟ Uɴʙᴀɴ ({len(bans)})</b>\n\nTap:",
            InlineKeyboardMarkup(rows))

    if data.startswith("fs_rm_ban_"):
        target = int(data.split("_")[-1])
        await global_del_ban(target)
        await query.answer(f"Unbanned {target} on all bots")
        t, k = await _fs_bans_panel(client)
        return await safe_edit(query, t, k)

    if data == "fs_prem":
        t, k = await _fs_premium_panel(client)
        return await safe_edit(query, t, k)

    if data == "fs_prem_list":
        prem = await global_list_premium()
        if not prem:
            return await query.message.reply(
                "<b>💎 Gʟᴏʙᴀʟ Pʀᴇᴍɪᴜᴍ</b>\n\n<i>— empty —</i>",
                reply_to_message_id=query.message.id,
            )
        body = "\n".join(f"• <code>{u}</code>" for u in prem[:100])
        return await query.message.reply(
            f"<b>💎 Gʟᴏʙᴀʟ Pʀᴇᴍɪᴜᴍ ({len(prem)})</b>\n\n"
            f"<blockquote expandable>{body}</blockquote>",
            reply_to_message_id=query.message.id,
        )

    if data == "fs_prem_add":
        _set_pending(client, query.message.chat.id, uid, "fs_prem_add",
                     msg_id=query.message.id)
        return await safe_edit(query,
            "<b>💎 Aᴅᴅ Gʟᴏʙᴀʟ Pʀᴇᴍɪᴜᴍ</b>\n\n"
            f"Send: <code>user_id value unit</code>\n"
            f"Unit: <code>s</code>/<code>m</code>/<code>h</code>/<code>d</code>/<code>y</code>\n\n"
            f"<b>Example:</b> <code>123456789 30 d</code>\n\n"
            f"<i>Applies to <b>all bots</b>.</i>\n\n"
            f"⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("fs_prem"))

    if data == "fs_prem_rm":
        prem = await global_list_premium()
        if not prem:
            return await safe_edit(query, "<b>💎 Rᴇᴍᴏᴠᴇ</b>\n\n<i>Empty.</i>",
                                   back_kb("fs_prem"))
        _set_pending(client, query.message.chat.id, uid, "fs_prem_rm",
                     msg_id=query.message.id)
        return await safe_edit(query,
            f"<b>💎 Rᴇᴍᴏᴠᴇ Gʟᴏʙᴀʟ Pʀᴇᴍɪᴜᴍ</b>\n\n"
            f"Send user ID(s), space-separated.\n"
            f"All will be removed from all bots.\n\n"
            f"⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("fs_prem"))

    if data.startswith("fs_rm_prem_"):
        target = int(data.split("_")[-1])
        await global_remove_premium(target)
        await query.answer(f"Removed premium for {target} on all bots")
        t, k = await _fs_premium_panel(client)
        return await safe_edit(query, t, k)

    return await query.answer()
