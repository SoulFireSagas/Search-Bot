import asyncio
from pyrogram import Client
from bot import Bot
from config import *
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from database.database import *
from helper_func import get_exp_time


# Reusable builder — MUST match the one in start.py
async def _settings_panel():
    total_channels   = len(await db.show_channels())
    total_admins     = len(await db.get_all_admins())
    total_banned     = len(await db.get_ban_users())
    fsub_stats       = await db.get_fsub_stats()
    auto_delete_on   = await db.get_auto_delete_status()
    auto_delete_time = await db.get_del_timer()
    protect_on       = await db.get_protect_content()
    hide_caption     = await db.get_hide_caption()
    button_on        = await db.get_button_status()
    button_data      = await db.get_button()
    shortner_on      = await db.get_shortner_status()
    verify_on        = await db.verification_status()
    verify_time      = await db.get_verify_expire()
    caption_text     = await db.get_custom_caption() or "— not set —"
    tutorial         = await db.get_tutorial()

    def mark(b): return "✅" if b else "❌"

    text = f"""<b>⚙️ Bᴏᴛ Sᴇᴛᴛɪɴɢs Pᴀɴᴇʟ</b>

<blockquote expandable><b>📊 Sᴛᴀᴛs
» Fᴏʀᴄᴇ-Sᴜʙ Cʜᴀɴɴᴇʟs : <code>{total_channels}</code>  (enabled: {fsub_stats['enabled']})
» Aᴅᴍɪɴs : <code>{total_admins}</code>
» Bᴀɴɴᴇᴅ Usᴇʀs : <code>{total_banned}</code>

🛡 Fɪʟᴇ Sᴇᴛᴛɪɴɢs
» Pʀᴏᴛᴇᴄᴛ Cᴏɴᴛᴇɴᴛ : {mark(protect_on)}
» Hɪᴅᴇ Cᴀᴘᴛɪᴏɴ : {mark(hide_caption)}
» Cʜᴀɴɴᴇʟ Bᴜᴛᴛᴏɴ : {mark(button_on)}
» Sʜᴏʀᴛᴇɴᴇʀ : {mark(shortner_on)}
» Vᴇʀɪғɪᴄᴀᴛɪᴏɴ : {mark(verify_on)}

⏱ Tɪᴍᴇʀs
» Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ : {mark(auto_delete_on)}  (<code>{auto_delete_time}s</code>)
» Vᴇʀɪғʏ Exᴘɪʀʏ : <code>{get_exp_time(verify_time)}</code>

📝 Cᴏɴᴛᴇɴᴛ
» Cᴀᴘᴛɪᴏɴ : <code>{caption_text[:60]}{'…' if len(caption_text) > 60 else ''}</code>
» Bᴜᴛᴛᴏɴ Tᴇxᴛ : <code>{button_data['text']}</code>
» Bᴜᴛᴛᴏɴ URL  : <code>{button_data['url']}</code>
» Tᴜᴛᴏʀɪᴀʟ : <code>{tutorial}</code></b></blockquote>"""

    buttons = [
        [InlineKeyboardButton(f"🛡 Pʀᴏᴛᴇᴄᴛ: {mark(protect_on)}",  callback_data=f"toggle_protect_{'off' if protect_on else 'on'}"),
         InlineKeyboardButton(f"🙈 Hɪᴅᴇ Cᴀᴘ: {mark(hide_caption)}", callback_data=f"toggle_hidecap_{'off' if hide_caption else 'on'}")],
        [InlineKeyboardButton(f"🔘 Bᴜᴛᴛᴏɴ: {mark(button_on)}",  callback_data=f"toggle_channel_button_{'off' if button_on else 'on'}"),
         InlineKeyboardButton(f"🔗 Sʜᴏʀᴛ: {mark(shortner_on)}", callback_data=f"toggle_shortner_{'off' if shortner_on else 'on'}")],
        [InlineKeyboardButton(f"✅ Vᴇʀɪғʏ: {mark(verify_on)}", callback_data=f"toggle_verification_{'off' if verify_on else 'on'}"),
         InlineKeyboardButton("📢 Fᴏʀᴄᴇ-Sᴜʙ", callback_data="fsub_back")],
        [InlineKeyboardButton(f"⏱ Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ: {mark(auto_delete_on)} ({auto_delete_time}s)",
                              callback_data=f"toggle_auto_delete_{'off' if auto_delete_on else 'on'}")],
        [InlineKeyboardButton("📝 Sᴇᴛ Cᴀᴘᴛɪᴏɴ",  callback_data="set_caption"),
         InlineKeyboardButton("🔘 Sᴇᴛ Bᴜᴛᴛᴏɴ",   callback_data="set_button")],
        [InlineKeyboardButton("🔗 Sᴇᴛ Sʜᴏʀᴛ",    callback_data="set_shtr"),
         InlineKeyboardButton("🎓 Sᴇᴛ Tᴜᴛᴏʀɪᴀʟ", callback_data="set_tut")],
        [InlineKeyboardButton("⏱ Sᴇᴛ Dᴇʟ Tɪᴍᴇ", callback_data="set_dlt_time"),
         InlineKeyboardButton("🔐 Sᴇᴛ Vᴇʀɪғʏ Tɪᴍᴇ", callback_data="set_vry")],
        [InlineKeyboardButton("🔄 Rᴇғʀᴇsʜ", callback_data="settings"),
         InlineKeyboardButton("✖ Cʟᴏsᴇ",   callback_data="close")],
    ]
    return text, InlineKeyboardMarkup(buttons)


async def _is_admin(client, user_id):
    if user_id == OWNER_ID:
        return True
    return await db.admin_exist(user_id)


@Bot.on_callback_query()
async def cb_handler(client: Bot, query: CallbackQuery):
    data = query.data

    # ---------- PUBLIC NAVIGATION (no auth needed) ----------
    if data == "close":
        await query.message.delete()
        try:
            await query.message.reply_to_message.delete()
        except Exception:
            pass
        return

    if data == "start":
        await query.message.edit_text(
            text=START_MSG.format(
                first=query.from_user.first_name,
                last=query.from_user.last_name,
                username=None if not query.from_user.username else '@' + query.from_user.username,
                mention=query.from_user.mention,
                id=query.from_user.id,
            ),
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("• ꜰᴏʀ ᴍᴏʀᴇ •", callback_data='for_more')],
                [InlineKeyboardButton("• ᴀʙᴏᴜᴛ", callback_data='about'),
                 InlineKeyboardButton("ʜᴇʟᴘ •", callback_data='help')],
            ]),
        )
        return

    if data == "about":
        await query.message.edit_text(
            text=ABOUT_TXT.format(
                first=query.from_user.first_name,
                last=query.from_user.last_name,
                username=None if not query.from_user.username else '@' + query.from_user.username,
                mention=query.from_user.mention,
                id=query.from_user.id,
            ),
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
                 InlineKeyboardButton('ᴄʟᴏꜱᴇ •', callback_data='close')],
            ]),
        )
        return

    if data == "help":
        await query.message.edit_text(
            text=HELP_TXT.format(
                first=query.from_user.first_name,
                last=query.from_user.last_name,
                username=None if not query.from_user.username else '@' + query.from_user.username,
                mention=query.from_user.mention,
                id=query.from_user.id,
            ),
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("• ᴏᴡɴᴇʀ", url="https://t.me/SSadminRobot"),
                 InlineKeyboardButton("ꜱᴜᴘᴘᴏʀᴛ ᴄʜᴀᴛ •", url="https://t.me/SSbotz_Support")],
                [InlineKeyboardButton('• ᴅᴇᴠᴇʟᴏᴘᴇʀ •', url='https://t.me/SS_botz')],
                [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
                 InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data='close')],
            ]),
        )
        return

    if data == "for_more":
        await query.message.edit_text(
            text=FM_TXT,
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
                 InlineKeyboardButton('Stats •', callback_data='bot_stats')],
            ]),
        )
        return

    if data == "comm":
        await query.message.edit_text(
            text=CMD2_TXT, disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='comm1'),
                 InlineKeyboardButton('ᴄʟᴏꜱᴇ •', callback_data='close')],
            ]),
        )
        return

    if data == "comm1":
        await query.message.edit_text(
            text=CMD_TXT, disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton('• ᴄʟᴏsᴇ', callback_data='close'),
                 InlineKeyboardButton('ɴᴇxᴛ •', callback_data='comm')],
            ]),
        )
        return

    if data == "premium":
        await query.message.delete()
        await client.send_photo(
            chat_id=query.message.chat.id,
            photo=SHORTENER_PIC,
            caption=PREMIUM_TXT.format(
                first=query.from_user.first_name,
                last=query.from_user.last_name,
                username=None if not query.from_user.username else '@' + query.from_user.username,
                mention=query.from_user.mention,
                id=query.from_user.id,
            ),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("• ʙᴜʏ ɴᴏᴡ •", url=PREMIUM_URL)],
                [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
                 InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data="close")],
            ]),
        )
        return

    # ---------- EVERYTHING BELOW REQUIRES ADMIN ----------
    if not await _is_admin(client, query.from_user.id):
        return await query.answer("⛔ Admin only.", show_alert=True)

    # Unified settings panel (refresh + first open)
    if data == "settings":
        text, markup = await _settings_panel()
        await query.message.edit_text(text=text, reply_markup=markup,
                                      disable_web_page_preview=True)
        return

    # bot_stats kept for backward compat with "for_more → Stats" button
    if data == "bot_stats":
        text, markup = await _settings_panel()
        # override back button to return to for_more
        await query.message.edit_text(text=text, reply_markup=markup,
                                      disable_web_page_preview=True)
        return

    # ---------- TOGGLES (all refresh the combined panel) ----------
    if data.startswith("toggle_protect_"):
        action = data.split("_")[-1]
        await db.toggle_protect_content(action == "on")
        await query.answer(f"🛡 Protect: {action.upper()}")
        text, markup = await _settings_panel()
        return await query.message.edit_text(text=text, reply_markup=markup,
                                             disable_web_page_preview=True)

    if data.startswith("toggle_hidecap_"):
        action = data.split("_")[-1]
        await db.toggle_hide_caption(action == "on")
        await query.answer(f"🙈 Hide Caption: {action.upper()}")
        text, markup = await _settings_panel()
        return await query.message.edit_text(text=text, reply_markup=markup,
                                             disable_web_page_preview=True)

    if data.startswith("toggle_channel_button_"):
        action = data.split("_")[-1]
        await db.toggle_button(action == "on")
        await query.answer(f"🔘 Button: {action.upper()}")
        text, markup = await _settings_panel()
        return await query.message.edit_text(text=text, reply_markup=markup,
                                             disable_web_page_preview=True)

    if data.startswith("toggle_shortner_"):
        action = data.split("_")[-1]
        await db.toggle_shortner(action == "on")
        await query.answer(f"🔗 Shortener: {action.upper()}")
        text, markup = await _settings_panel()
        return await query.message.edit_text(text=text, reply_markup=markup,
                                             disable_web_page_preview=True)

    if data.startswith("toggle_verification_"):
        action = data.split("_")[-1]
        await db.toggle_verification(action == "on")
        await query.answer(f"✅ Verification: {action.upper()}")
        text, markup = await _settings_panel()
        return await query.message.edit_text(text=text, reply_markup=markup,
                                             disable_web_page_preview=True)

    if data.startswith("toggle_auto_delete_"):
        action = data.split("_")[-1]
        enable = (action == "on")
        # Preserve timer when re-enabling (fix for the wipe bug)
        if enable:
            current = await db.get_del_timer()
            if current <= 0:
                await db.set_del_timer(300)   # sensible default
            else:
                await db.toggle_auto_delete(True)
        else:
            await db.toggle_auto_delete(False)
        await query.answer(f"⏱ Auto-Delete: {action.upper()}")
        text, markup = await _settings_panel()
        return await query.message.edit_text(text=text, reply_markup=markup,
                                             disable_web_page_preview=True)

    # ---------- "SET …" instruction screens (each has Back to settings) ----------
    if data == "set_caption":
        return await query.message.edit_text(
            "<b>📝 Sᴇᴛ Cᴀᴘᴛɪᴏɴ</b>\n\n"
            "Reply to a text message with:\n"
            "<code>/setcaption</code>\n\n"
            "<i>HTML tags like <b>, <i>, <a> are allowed.</i>",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")]
            ]),
        )

    if data == "set_button":
        return await query.message.edit_text(
            "<b>🔘 Sᴇᴛ Cʜᴀɴɴᴇʟ Bᴜᴛᴛᴏɴ</b>\n\n"
            "Send:\n<code>/setbutton [Text] [URL]</code>\n\n"
            "<b>Example:</b>\n"
            "<code>/setbutton Join Now https://t.me/Adults_Arc</code>",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")]
            ]),
        )

    if data == "set_shtr":
        return await query.message.edit_text(
            "<b>🔗 Sᴇᴛ Sʜᴏʀᴛᴇɴᴇʀ</b>\n\n"
            "Send:\n<code>/setshortner [API] [URL]</code>\n\n"
            "And tutorial:\n<code>/settut [URL]</code>",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")]
            ]),
        )

    if data == "set_tut":
        return await query.message.edit_text(
            "<b>🎓 Sᴇᴛ Tᴜᴛᴏʀɪᴀʟ</b>\n\n"
            "Send:\n<code>/settut https://t.me/your_tutorial</code>",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")]
            ]),
        )

    if data == "set_dlt_time":
        return await query.message.edit_text(
            "<b>⏱ Sᴇᴛ Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ Tɪᴍᴇ</b>\n\n"
            "Send:\n<code>/dlt_time [seconds]</code>\n\n"
            "<b>Example:</b> <code>/dlt_time 300</code> (5 min)",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")]
            ]),
        )

    if data == "set_vry":
        return await query.message.edit_text(
            "<b>🔐 Sᴇᴛ Vᴇʀɪғɪᴄᴀᴛɪᴏɴ Exᴘɪʀʏ</b>\n\n"
            "Send:\n<code>/verify_time [seconds]</code>\n\n"
            "<b>Example:</b> <code>/verify_time 3600</code> (1 hour)",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")]
            ]),
        )

    # ---------- FORCE-SUB (unchanged flow) ----------
    if data == "fsub_back":
        channels = await db.show_channels()
        buttons = []
        for cid in channels:
            try:
                chat = await client.get_chat(cid)
                mode = await db.get_channel_mode(cid)
                status = "✅" if mode == "on" else "❌"
                buttons.append([InlineKeyboardButton(
                    f"{status} {chat.title}", callback_data=f"rfs_ch_{cid}")])
            except Exception:
                continue
        buttons.append([InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")])
        return await query.message.edit_text(
            "<b>📢 Sᴇʟᴇᴄᴛ ᴀ ғᴏʀᴄᴇ-sᴜʙ ᴄʜᴀɴɴᴇʟ ᴛᴏ ᴛᴏɢɢʟᴇ ɪᴛs ᴍᴏᴅᴇ:</b>",
            reply_markup=InlineKeyboardMarkup(buttons),
        )

    if data.startswith("rfs_ch_"):
        cid = int(data.split("_")[2])
        try:
            chat = await client.get_chat(cid)
            mode = await db.get_channel_mode(cid)
            status = "🟢 ᴏɴ" if mode == "on" else "🔴 ᴏғғ"
            new_mode = "off" if mode == "on" else "on"
            buttons = [
                [InlineKeyboardButton(
                    f"ʀᴇǫ ᴍᴏᴅᴇ {'OFF' if mode == 'on' else 'ON'}",
                    callback_data=f"rfs_toggle_{cid}_{new_mode}")],
                [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="fsub_back")],
            ]
            return await query.message.edit_text(
                f"<b>Channel:</b> {chat.title}\n"
                f"<b>Current Force-Sub Mode:</b> {status}",
                reply_markup=InlineKeyboardMarkup(buttons),
            )
        except Exception:
            return await query.answer("Failed to fetch channel info", show_alert=True)

    if data.startswith("rfs_toggle_"):
        cid, action = data.split("_")[2:]
        cid = int(cid)
        mode = "on" if action == "on" else "off"
        await db.set_channel_mode(cid, mode)
        await query.answer(f"Force-Sub: {mode.upper()}")
        chat = await client.get_chat(cid)
        status = "ᴏɴ ✅" if mode == "on" else "ᴏғғ ❌"
        new_mode = "off" if mode == "on" else "on"
        buttons = [
            [InlineKeyboardButton(
                f"ʀᴇǫ ᴍᴏᴅᴇ {'OFF' if mode == 'on' else 'ON'}",
                callback_data=f"rfs_toggle_{cid}_{new_mode}")],
            [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="fsub_back")],
        ]
        return await query.message.edit_text(
            f"<b>Channel:</b> {chat.title}\n"
            f"<b>Current Force-Sub Mode:</b> {status}",
            reply_markup=InlineKeyboardMarkup(buttons),
        )

    # Unknown callback — silently ignore
    return await query.answer()
