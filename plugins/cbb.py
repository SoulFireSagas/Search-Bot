# plugins/cbb.py
import asyncio
import time
from pyrogram import Client
from pyrogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
)
from bot import Bot, db
from config import *
from database.database import *
from helper_func import get_exp_time, admin
from plugins.panel import (
    build_main_panel,
    _admins_panel_text, _fsub_panel, _caption_panel, _button_panel,
    _short_panel, _timer_panel, _stats_panel, _ban_panel,
    _set_pending, PENDING, PENDING_TTL, safe_edit, back_kb, mark,
)


async def _is_admin(user_id):
    return user_id == OWNER_ID or await db.admin_exist(user_id)


@Bot.on_callback_query()
async def cb_handler(client: Bot, query: CallbackQuery):
    data = query.data
    uid = query.from_user.id

    # ── PUBLIC navigation (no auth) ─────────────────────────────────────
    if data == "close":
        await query.message.delete()
        try:
            await query.message.reply_to_message.delete()
        except Exception:
            pass
        return

    if data == "start":
        return await safe_edit(query, START_MSG.format(
            first=query.from_user.first_name,
            last=query.from_user.last_name,
            username=None if not query.from_user.username else '@' + query.from_user.username,
            mention=query.from_user.mention, id=query.from_user.id,
        ), InlineKeyboardMarkup([
            [InlineKeyboardButton("• ꜰᴏʀ ᴍᴏʀᴇ •", callback_data='for_more')],
            [InlineKeyboardButton("• ᴀʙᴏᴜᴛ", callback_data='about'),
             InlineKeyboardButton("ʜᴇʟᴘ •", callback_data='help')],
        ]))

    if data == "about":
        return await safe_edit(query, ABOUT_TXT.format(
            first=query.from_user.first_name,
            last=query.from_user.last_name,
            username=None if not query.from_user.username else '@' + query.from_user.username,
            mention=query.from_user.mention, id=query.from_user.id,
        ), InlineKeyboardMarkup([
            [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
             InlineKeyboardButton('ᴄʟᴏꜱᴇ •', callback_data='close')],
        ]))

    if data == "help":
        return await safe_edit(query, HELP_TXT.format(
            first=query.from_user.first_name,
            last=query.from_user.last_name,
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
             InlineKeyboardButton('Stats •', callback_data='bot_stats')],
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
                first=query.from_user.first_name,
                last=query.from_user.last_name,
                username=None if not query.from_user.username else '@' + query.from_user.username,
                mention=query.from_user.mention, id=query.from_user.id,
            ),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("• ʙᴜʏ ɴᴏᴡ •", url=PREMIUM_URL)],
                [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
                 InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data="close")],
            ]),
        )

    # ── EVERYTHING BELOW REQUIRES ADMIN ────────────────────────────────
    if not await _is_admin(uid):
        return await query.answer("⛔ Admin only.", show_alert=True)

    # Main panel
    if data == "settings":
        text, kb = await build_main_panel()
        return await safe_edit(query, text, kb)

    # ── SECTION PANELS ──────────────────────────────────────────────────
    if data == "p_admin":
        text, kb = await _admins_panel_text()
        return await safe_edit(query, text, kb)

    if data == "p_fsub":
        text, kb = await _fsub_panel(client)
        return await safe_edit(query, text, kb)

    if data == "p_caption":
        text, kb = await _caption_panel()
        return await safe_edit(query, text, kb)

    if data == "p_button":
        text, kb = await _button_panel()
        return await safe_edit(query, text, kb)

    if data == "p_short":
        text, kb = await _short_panel()
        return await safe_edit(query, text, kb)

    if data == "p_timer":
        text, kb = await _timer_panel()
        return await safe_edit(query, text, kb)

    if data == "p_stats":
        text, kb = await _stats_panel(client)
        return await safe_edit(query, text, kb)

    if data == "p_bans":
        text, kb = await _ban_panel(client)
        return await safe_edit(query, text, kb)

    # ── TOGGLES (all return to main panel) ─────────────────────────────
    if data.startswith("toggle_"):
        # parse: toggle_<field>_<on|off>
        parts = data.split("_")
        action = parts[-1]           # on / off
        field = "_".join(parts[1:-1])
        state = (action == "on")

        if field == "protect":
            await db.toggle_protect_content(state)
        elif field == "hidecap":
            await db.toggle_hide_caption(state)
        elif field == "channel_button":
            await db.toggle_button(state)
        elif field == "shortner":
            await db.toggle_shortner(state)
        elif field == "verification":
            await db.toggle_verification(state)
        elif field == "auto_delete":
            if state:
                cur = await db.get_del_timer()
                if cur <= 0:
                    await db.set_del_timer(300)
                else:
                    await db.toggle_auto_delete(True)
            else:
                await db.toggle_auto_delete(False)
        await query.answer(f"✅ {field.replace('_',' ').title()}: {action.upper()}")

        # Refresh the appropriate panel
        if field in ("protect", "hidecap", "channel_button",
                     "shortner", "verification", "auto_delete"):
            text, kb = await build_main_panel()
            return await safe_edit(query, text, kb)
        return

    # ── PENDING-INPUT ACTIONS ──────────────────────────────────────────
    # Each "add/remove/set" button registers a pending action then asks
    # the user to send the value. Reply handler consumes it (see below).

    if data == "p_admin_add":
        _set_pending(query.message.chat.id, uid, "admin_add")
        return await safe_edit(
            query,
            "<b>👤 Aᴅᴅ Aᴅᴍɪɴ</b>\n\n"
            f"Send the <b>user ID</b> to add.\n\n"
            f"⏱ You have <b>{PENDING_TTL}s</b>.",
            back_kb("p_admin"),
        )

    if data == "p_admin_rm":
        # If there's at least one admin, show the list as remove buttons
        admins = await db.get_all_admins()
        if not admins:
            return await safe_edit(
                query,
                "<b>👤 Rᴇᴍᴏᴠᴇ Aᴅᴍɪɴ</b>\n\n<i>No admins to remove.</i>",
                back_kb("p_admin"),
            )
        rows = []
        for a in admins:
            rows.append([InlineKeyboardButton(f"➖ {a}", callback_data=f"rm_admin_{a}")])
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_admin")])
        return await safe_edit(
            query,
            "<b>👤 Rᴇᴍᴏᴠᴇ Aᴅᴍɪɴ</b>\n\nTap a user ID to remove:",
            InlineKeyboardMarkup(rows),
        )

    if data.startswith("rm_admin_"):
        target = int(data.split("_")[-1])
        await db.del_admin(target)
        await query.answer(f"Removed {target}")
        text, kb = await _admins_panel_text()
        return await safe_edit(query, text, kb)

    if data == "p_fsub_add":
        _set_pending(query.message.chat.id, uid, "fsub_add")
        return await safe_edit(
            query,
            "<b>📢 Aᴅᴅ Fᴏʀᴄᴇ-Sᴜʙ Cʜᴀɴɴᴇʟ</b>\n\n"
            f"Send the <b>channel ID</b> (e.g. <code>-1001234567890</code>).\n"
            f"Bot must be admin there.\n\n⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_fsub"),
        )

    if data == "p_fsub_rm":
        channels = await db.show_channels()
        if not channels:
            return await safe_edit(
                query,
                "<b>📢 Rᴇᴍᴏᴠᴇ Cʜᴀɴɴᴇʟ</b>\n\n<i>No channels to remove.</i>",
                back_kb("p_fsub"),
            )
        rows = [[InlineKeyboardButton(f"➖ {c}", callback_data=f"rm_fsub_{c}")] for c in channels]
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_fsub")])
        return await safe_edit(
            query,
            "<b>📢 Rᴇᴍᴏᴠᴇ Fᴏʀᴄᴇ-Sᴜʙ Cʜᴀɴɴᴇʟ</b>\n\nTap a channel ID to remove:",
            InlineKeyboardMarkup(rows),
        )

    if data.startswith("rm_fsub_"):
        cid = int(data.split("_")[-1])
        await db.rem_channel(cid)
        await query.answer(f"Removed {cid}")
        text, kb = await _fsub_panel(client)
        return await safe_edit(query, text, kb)

    if data == "p_fsub_mode":
        channels = await db.show_channels()
        rows = []
        for cid in channels:
            try:
                chat = await client.get_chat(cid)
                mode = await db.get_channel_mode(cid)
                rows.append([InlineKeyboardButton(
                    f"{'🟢' if mode == 'on' else '🔴'} {chat.title}",
                    callback_data=f"rfs_ch_{cid}",
                )])
            except Exception:
                rows.append([InlineKeyboardButton(f"⚠️ {cid}", callback_data=f"rfs_ch_{cid}")])
        rows.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_fsub")])
        return await safe_edit(
            query,
            "<b>📢 Tᴏɢɢʟᴇ Fᴏʀᴄᴇ-Sᴜʙ Mᴏᴅᴇ</b>\n\nTap a channel:",
            InlineKeyboardMarkup(rows),
        )

    if data.startswith("rfs_ch_"):
        cid = int(data.split("_")[2])
        try:
            chat = await client.get_chat(cid)
            mode = await db.get_channel_mode(cid)
            new_mode = "off" if mode == "on" else "on"
            status = "🟢 ᴏɴ" if mode == "on" else "🔴 ᴏғғ"
            return await safe_edit(
                query,
                f"<b>Channel:</b> {chat.title}\n"
                f"<b>Current Mode:</b> {status}",
                InlineKeyboardMarkup([
                    [InlineKeyboardButton(
                        f"ʀᴇǫ ᴍᴏᴅᴇ {'OFF' if mode == 'on' else 'ON'}",
                        callback_data=f"rfs_toggle_{cid}_{new_mode}")],
                    [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="p_fsub_mode")],
                ]),
            )
        except Exception:
            return await query.answer("Failed to fetch channel", show_alert=True)

    if data.startswith("rfs_toggle_"):
        cid, action = data.split("_")[2:]
        cid = int(cid)
        mode = "on" if action == "on" else "off"
        await db.set_channel_mode(cid, mode)
        await query.answer(f"Force-Sub: {mode.upper()}")
        text, kb = await _fsub_panel(client)
        return await safe_edit(query, text, kb)

    # ── PENDING SETTERS ────────────────────────────────────────────────
    if data == "p_caption_set":
        _set_pending(query.message.chat.id, uid, "caption_set")
        return await safe_edit(
            query,
            "<b>✏️ Sᴇᴛ Cᴀᴘᴛɪᴏɴ</b>\n\n"
            f"Send the new caption text (HTML allowed).\n\n"
            f"⏱ You have <b>{PENDING_TTL}s</b>.",
            back_kb("p_caption"),
        )

    if data == "p_button_set":
        _set_pending(query.message.chat.id, uid, "button_set")
        return await safe_edit(
            query,
            "<b>✏️ Sᴇᴛ Cʜᴀɴɴᴇʟ Bᴜᴛᴛᴏɴ</b>\n\n"
            "Send in format:\n<code>Text | https://t.me/link</code>\n\n"
            f"⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_button"),
        )

    if data == "p_short_set":
        _set_pending(query.message.chat.id, uid, "short_set")
        return await safe_edit(
            query,
            "<b>✏️ Sᴇᴛ Sʜᴏʀᴛᴇɴᴇʀ</b>\n\n"
            "Send in format:\n<code>API_KEY | https://shorturl.com/api</code>\n\n"
            f"⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_short"),
        )

    if data == "p_tut_set":
        _set_pending(query.message.chat.id, uid, "tut_set")
        return await safe_edit(
            query,
            "<b>✏️ Sᴇᴛ Tᴜᴛᴏʀɪᴀʟ</b>\n\n"
            "Send the tutorial URL.\n\n"
            f"⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_short"),
        )

    if data == "p_vry_set":
        _set_pending(query.message.chat.id, uid, "vry_set")
        return await safe_edit(
            query,
            "<b>✏️ Sᴇᴛ Vᴇʀɪғʏ Exᴘɪʀʏ</b>\n\n"
            "Send the duration in <b>seconds</b> (e.g. <code>3600</code> = 1h).\n\n"
            f"⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_short"),
        )

    if data == "p_dlt_set":
        _set_pending(query.message.chat.id, uid, "dlt_set")
        return await safe_edit(
            query,
            "<b>✏️ Sᴇᴛ Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ Tɪᴍᴇ</b>\n\n"
            "Send the duration in <b>seconds</b> (e.g. <code>300</code> = 5 min).\n\n"
            f"⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_timer"),
        )

    if data == "p_fs_set":
        _set_pending(query.message.chat.id, uid, "fs_set")
        return await safe_edit(
            query,
            "<b>✏️ Sᴇᴛ Fᴏʀᴄᴇ-Sᴜʙ Lɪɴᴋ Exᴘɪʀʏ</b>\n\n"
            "Send the duration in <b>seconds</b>.\n\n"
            f"⏱ <b>{PENDING_TTL}s</b>.",
            back_kb("p_timer"),
        )

    return await query.answer()
