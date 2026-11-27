# plugins/cbb.py
import asyncio
from pyrogram import Client
from pyrogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
)
from bot import Bot, db
from config import *
from helper_func import get_exp_time, admin
from plugins.panel import (
    build_main_panel,
    _admins_panel_text, _fsub_panel, _caption_panel, _button_panel,
    _shortener_panel, _verification_panel, _autodel_panel,
    _bans_panel, _premium_panel, _stats_panel,
    _send_ban_list, BAN_SPLIT_LIMIT,
    _set_pending, PENDING, PENDING_TTL, safe_edit, back_kb, mark,
)


async def _is_admin(user_id):
    return user_id == OWNER_ID or await db.admin_exist(user_id)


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
        return await safe_edit(query, START_MSG.format(
            first=query.from_user.first_name, last=query.from_user.last_name,
            username=None if not query.from_user.username else '@' + query.from_user.username,
            mention=query.from_user.mention, id=query.from_user.id,
        ), InlineKeyboardMarkup([
            [InlineKeyboardButton("• ꜰᴏʀ ᴍᴏʀᴇ •", callback_data='for_more')],
            [InlineKeyboardButton("• ᴀʙᴏᴜᴛ", callback_data='about'),
             InlineKeyboardButton("ʜᴇʟᴘ •", callback_data='help')],
        ]))

    if data == "about":
        return await safe_edit(query, ABOUT_TXT.format(
            first=query.from_user.first_name, last=query.from_user.last_name,
            username=None if not query.from_user.username else '@' + query.from_user.username,
            mention=query.from_user.mention, id=query.from_user.id,
        ), InlineKeyboardMarkup([
            [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
             InlineKeyboardButton('ᴄʟᴏꜱᴇ •', callback_data='close')],
        ]))

    if data == "help":
        return await safe_edit(query, HELP_TXT.format(
            first=query.from_user.first_name, last=query.from_user.last_name,
            username=None if not query.from_user.username else '@' + query.from_user.username,
            mention=query.from_user.mention, id=query.from_user.id,
        ), InlineKeyboardMarkup([
            [InlineKeyboardButton("• ᴏᴡɴᴇʀ", url="https://t.me/SSadminRobot"),
             InlineKeyboardButton("ꜱᴜᴘᴘᴏʀᴛ ᴄʜᴀᴛ •", url="https://t.me/SSbotz_Support")],
            [InlineKeyboardButton('• ᴅᴇᴠᴇʟᴏᴘᴇʀ •', url='https://t.me/SS_botz')],
            [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
             InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data='close')],
        ]))

    if data == "for_more":
        return await safe_edit(query, FM_TXT, InlineKeyboardMarkup([
            [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
             InlineKeyboardButton('Stats •', callback_data='p_stats')],
        ]))

    if data == "comm":
        return await safe_edit(query, CMD2_TXT, InlineKeyboardMarkup([
            [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='comm1'),
             InlineKeyboardButton('ᴄʟᴏꜱᴇ •', callback_data='close')],
        ]))

    if data == "comm1":
        return await safe_edit(query, CMD_TXT, InlineKeyboardMarkup([
            [InlineKeyboardButton('• ᴄʟᴏsᴇ', callback_data='close'),
             InlineKeyboardButton('ɴᴇxᴛ •', callback_data='comm')],
        ]))

    if data == "premium":
        await query.message.delete()
        return await client.send_photo(
            chat_id=query.message.chat.id, photo=SHORTENER_PIC,
            caption=PREMIUM_TXT.format(
                first=query.from_user.first_name, last=query.from_user.last_name,
                username=None if not query.from_user.username else '@' + query.from_user.username,
                mention=query.from_user.mention, id=query.from_user.id,
            ),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("• ʙᴜʏ ɴᴏᴡ •", url=PREMIUM_URL)],
                [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
                 InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data="close")],
            ]),
        )

    # ─── ADMIN ONLY ────────────────────────────────────────────
    if not await _is_admin(uid):
        return await query.answer("⛔ Admin only.", show_alert=True)

    if data == "settings":
        t, k = await build_main_panel()
        return await safe_edit(query, t, k)

    # Section panels
    if data == "p_admin":
        t, k = await _admins_panel_text()
        return await safe_edit(query, t, k)
    if data == "p_fsub":
        t, k = await _fsub_panel(client)
        return await safe_edit(query, t, k)
    if data == "p_caption":
        t, k = await _caption_panel()
        return await safe_edit(query, t, k)
    if data == "p_button":
        t, k = await _button_panel()
        return await safe_edit(query, t, k)
    if data == "p_shortener":
        t, k = await _shortener_panel()
        return await safe_edit(query, t, k)
    if data == "p_verification":
        t, k = await _verification_panel()
        return await safe_edit(query, t, k)
    if data == "p_autodel":
        t, k = await _autodel_panel()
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

    # Toggles
    if data.startswith("toggle_"):
        parts = data.split("_")
        action = parts[-1]
        field = "_".join(parts[1:-1])
        state = (action == "on")

        if field == "protect":
            await db.toggle_protect_content(state)
        elif field == "hidecap":
            await db.toggle_hide_caption(state)
        elif field == "button":
            await db.toggle_button(state)
        elif field == "shortner":
            await db.toggle_shortner(state)
        elif field == "verification":
            await db.toggle_verification(state)
        elif field == "auto_delete":
            await db.toggle_auto_delete(state)
        elif field == "fs_timer":
            await db.toggle_fs_timer(state)

        await query.answer(f"✅ {field.replace('_', ' ').title()}: {action.upper()}")

        # refresh the parent panel
        if field == "protect":
            t, k = await build_main_panel()
        elif field == "hidecap":
            t, k = await _caption_panel()
        elif field == "button":
            t, k = await _button_panel()
        elif field == "shortner":
            t, k = await _shortener_panel()
        elif field == "verification":
            t, k = await _verification_panel()
        elif field == "auto_delete":
            t, k = await _autodel_panel()
        elif field == "fs_timer":
            t, k = await _fsub_panel(client)
        else:
            t, k = await build_main_panel()
        return await safe_edit(query, t, k)

    # Admin add / remove
    if data == "p_admin_add":
        _set_pending(query.message.chat.id, uid, "admin_add", msg_id=query.message.id)
        return await safe_edit(query,
            "<b>👤 Aᴅᴅ Aᴅᴍɪɴ</b>\n\n"
            f"Send the user ID to add.\n⏱ You have <b>{PENDING_TTL}s</b>.",
            back_kb("p_admin"))

    if data == "p_admin_rm":
        admins = await db.get_all_admins()
        if not admins:
            return await safe_edit(query, "<b>👤 Rᴇᴍᴏᴠᴇ</b>\n\n<i>No admins.</i>",
                                   back_kb("p_admin"))
        rows = [[InlineKeyboardButton(f"➖ {a}", callback_data=f"rm_admin_{a}")] for a in admins]
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_admin")])
        return await safe_edit(query, "<b>👤 Rᴇᴍᴏᴠᴇ Aᴅᴍɪɴ</b>\n\nTap:", InlineKeyboardMarkup(rows))

    if data.startswith("rm_admin_"):
        target = int(data.split("_")[-1])
        await db.del_admin(target)
        await query.answer(f"Removed {target}")
        t, k = await _admins_panel_text()
        return await safe_edit(query, t, k)

    # Fsub
    if data == "p_fsub_add":
        _set_pending(query.message.chat.id, uid, "fsub_add", msg_id=query.message.id)
        return await safe_edit(query,
            "<b>📢 Aᴅᴅ Cʜᴀɴɴᴇʟ</b>\n\n"
            f"Send the channel ID (e.g. <code>-1001234567890</code>).\n"
            f"Bot must be admin there.\n⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_fsub"))

    if data == "p_fsub_rm":
        channels = await db.show_channels()
        if not channels:
            return await safe_edit(query, "<b>📢 Rᴇᴍᴏᴠᴇ</b>\n\n<i>No channels.</i>",
                                   back_kb("p_fsub"))
        rows = [[InlineKeyboardButton(f"➖ {c}", callback_data=f"rm_fsub_{c}")] for c in channels]
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_fsub")])
        return await safe_edit(query, "<b>📢 Rᴇᴍᴏᴠᴇ</b>\n\nTap:", InlineKeyboardMarkup(rows))

    if data.startswith("rm_fsub_"):
        cid = int(data.split("_")[-1])
        await db.rem_channel(cid)
        await query.answer(f"Removed {cid}")
        t, k = await _fsub_panel(client)
        return await safe_edit(query, t, k)

    if data == "p_fsub_mode":
        channels = await db.show_channels()
        rows = []
        for cid in channels:
            try:
                chat = await client.get_chat(cid)
                mode = await db.get_channel_mode(cid)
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
            mode = await db.get_channel_mode(cid)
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
        await db.set_channel_mode(cid, mode)
        await query.answer(f"Mode: {mode.upper()}")
        t, k = await _fsub_panel(client)
        return await safe_edit(query, t, k)

    # Pending setters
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
    }
    if data in _pending_map:
        action, back, prompt = _pending_map[data]
        _set_pending(query.message.chat.id, uid, action, msg_id=query.message.id)
        return await safe_edit(query, f"{prompt}\n\n⏱ <b>{PENDING_TTL}s</b>.",
                               back_kb(back))

    # Bans
    if data == "p_ban_list":
        return await _send_ban_list(client, query.message.chat.id,
                                    reply_to=query.message.id)

    if data == "p_ban_add":
        _set_pending(query.message.chat.id, uid, "ban_add", msg_id=query.message.id)
        return await safe_edit(query,
            "<b>➕ Bᴀɴ</b>\n\n"
            f"Send user ID(s), space-separated.\n⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_bans"))

    if data == "p_ban_rm":
        banned = await db.get_ban_users()
        if not banned:
            return await safe_edit(query, "<b>➖ Uɴʙᴀɴ</b>\n\n<i>Empty.</i>",
                                   back_kb("p_bans"))
        if len(banned) > BAN_SPLIT_LIMIT:
            _set_pending(query.message.chat.id, uid, "unban_all", msg_id=query.message.id)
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
        for u in await db.get_ban_users():
            await db.del_ban_user(u)
        await query.answer("Cleared all")
        t, k = await _bans_panel(client)
        return await safe_edit(query, t, k)

    if data.startswith("rm_ban_"):
        target = int(data.split("_")[-1])
        await db.del_ban_user(target)
        await query.answer(f"Unbanned {target}")
        t, k = await _bans_panel(client)
        return await safe_edit(query, t, k)

    # Premium
    if data == "p_prem_list":
        from database.db_premium import list_premium_users
        active = await list_premium_users()
        body = "\n".join(f"• {x}" for x in active) if active else "<i>— none —</i>"
        return await query.message.reply(
            f"<b>💎 Aᴄᴛɪᴠᴇ ({len(active)})</b>\n\n<blockquote expandable>{body}</blockquote>",
            reply_to_message_id=query.message.id,
        )

    if data == "p_prem_add":
        _set_pending(query.message.chat.id, uid, "prem_add", msg_id=query.message.id)
        return await safe_edit(query,
            "<b>💎 Aᴅᴅ Pʀᴇᴍɪᴜᴍ</b>\n\n"
            f"Send: <code>user_id value unit</code>\n"
            f"Unit: <code>s</code>/<code>m</code>/<code>h</code>/<code>d</code>/<code>y</code>\n\n"
            f"<b>Example:</b> <code>123456789 30 d</code>\n\n"
            f"⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_premium"))

    if data == "p_prem_rm":
        from database.db_premium import collection
        ids = []
        async for doc in collection.find({}):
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
        from database.db_premium import remove_premium
        await remove_premium(target)
        await query.answer(f"Removed {target}")
        t, k = await _premium_panel(client)
        return await safe_edit(query, t, k)

    return await query.answer()

