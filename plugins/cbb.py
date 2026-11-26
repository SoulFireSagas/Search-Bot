import asyncio
from pyrogram import Client 
from bot import Bot
from config import *
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from database.database import *


@Bot.on_callback_query()
async def cb_handler(client: Bot, query: CallbackQuery):
    data = query.data

    if data == "comm":
        await query.message.edit_text(
            text=CMD2_TXT,
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='comm1'),
                 InlineKeyboardButton('ᴄʟᴏꜱᴇ •', callback_data='close')]
                
            ])
        )

    elif data == "comm1":
        await query.message.edit_text(
            text=CMD_TXT,
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton('• ᴄʟᴏsᴇ', callback_data='close'),
                 InlineKeyboardButton('ɴᴇxᴛ •', callback_data='comm')]
                
            ])
        )

    elif data == "help":
        await query.message.edit_text(
            text=HELP_TXT.format(
                first=query.from_user.first_name,
                last=query.from_user.last_name,
                username=None if not query.from_user.username else '@' + query.from_user.username,
                mention=query.from_user.mention,
                id=query.from_user.id
            ),
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                    [
                    InlineKeyboardButton("• ᴏᴡɴᴇʀ", url="https://t.me/SSadminRobot"),
                    InlineKeyboardButton("ꜱᴜᴘᴘᴏʀᴛ ᴄʜᴀᴛ •", url="https://t.me/SSbotz_Support")
                ],[
                    InlineKeyboardButton('• ᴅᴇᴠᴇʟᴏᴘᴇʀ •', url='https://t.me/SS_botz')
                ],[
                    InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
                    InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data='close')]
            ])
        ) 

    elif data == "about":
        await query.message.edit_text(
            text=ABOUT_TXT.format(
                first=query.from_user.first_name,
                last=query.from_user.last_name,
                username=None if not query.from_user.username else '@' + query.from_user.username,
                mention=query.from_user.mention,
                id=query.from_user.id
            ),
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
                 InlineKeyboardButton('ᴄʟᴏꜱᴇ •', callback_data='close')]
            ])
        )

    elif data == "for_more":
        await query.message.edit_text(
            text=FM_TXT,
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
                 InlineKeyboardButton('Stats •', callback_data='bot_stats')]
            ])
        )

    elif data == "start":
        await query.message.edit_text(
            text=START_MSG.format(
                first=query.from_user.first_name,
                last=query.from_user.last_name,
                username=None if not query.from_user.username else '@' + query.from_user.username,
                mention=query.from_user.mention,
                id=query.from_user.id
            ),
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("• ꜰᴏʀ ᴍᴏʀᴇ •", callback_data='for_more')
                ],[InlineKeyboardButton("• ᴀʙᴏᴜᴛ ", callback_data='about'),
                  InlineKeyboardButton(" ʜᴇʟᴘ •", callback_data='help')]        
            ])
        )



    elif data == "premium":
        await query.message.delete()
        await client.send_photo(
            chat_id=query.message.chat.id,
            photo=SHORTENER_PIC,
            caption=PREMIUM_TXT.format(
                first=query.from_user.first_name,
                last=query.from_user.last_name,
                username=None if not query.from_user.username else '@' + query.from_user.username,
                mention=query.from_user.mention,
                id=query.from_user.id
            ),
            reply_markup=InlineKeyboardMarkup([
                    [
                        InlineKeyboardButton("• ʙᴜʏ ɴᴏᴡ •", url=(PREMIUM_URL))
                    ],[
                        InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
                        InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data="close")]
                ]
            )
        )



    elif data == "close":
        await query.message.delete()
        try:
            await query.message.reply_to_message.delete()
        except:
            pass

#==========================================================================================##

# force sub
    
    elif data.startswith("rfs_ch_"):
        cid = int(data.split("_")[2])
        try:
            chat = await client.get_chat(cid)
            mode = await db.get_channel_mode(cid)
            status = "🟢 ᴏɴ" if mode == "on" else "🔴 ᴏғғ"
            new_mode = "ᴏғғ" if mode == "on" else "on"
            buttons = [
                [InlineKeyboardButton(f"ʀᴇǫ ᴍᴏᴅᴇ {'OFF' if mode == 'on' else 'ON'}", callback_data=f"rfs_toggle_{cid}_{new_mode}")],
                [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="fsub_back")]
            ]
            await query.message.edit_text(
                f"Channel: {chat.title}\nCurrent Force-Sub Mode: {status}",
                reply_markup=InlineKeyboardMarkup(buttons)
            )
        except Exception:
            await query.answer("Failed to fetch channel info", show_alert=True)

    elif data.startswith("rfs_toggle_"):
        cid, action = data.split("_")[2:]
        cid = int(cid)
        mode = "on" if action == "on" else "off"

        await db.set_channel_mode(cid, mode)
        await query.answer(f"Force-Sub set to {'ON' if mode == 'on' else 'OFF'}")

        # Refresh the same channel's mode view
        chat = await client.get_chat(cid)
        status = "ᴏɴ ✅" if mode == "on" else "ᴏғғ ❌"
        new_mode = "off" if mode == "on" else "on"
        buttons = [
            [InlineKeyboardButton(f"ʀᴇǫ ᴍᴏᴅᴇ {'OFF' if mode == 'on' else 'ON'}", callback_data=f"rfs_toggle_{cid}_{new_mode}")],
            [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="fsub_back")]
        ]
        await query.message.edit_text(
            f"Channel: {chat.title}\nCurrent Force-Sub Mode: {status}",
            reply_markup=InlineKeyboardMarkup(buttons)
        )

    elif data == "fsub_back":
        channels = await db.show_channels()
        buttons = []
        for cid in channels:
            try:
                chat = await client.get_chat(cid)
                mode = await db.get_channel_mode(cid)
                status = "✅" if mode == "on" else "❌"
                buttons.append([InlineKeyboardButton(f"{status} {chat.title}", callback_data=f"rfs_ch_{cid}")])
            except:
                continue

        await query.message.edit_text(
            "sᴇʟᴇᴄᴛ ᴀ ᴄʜᴀɴɴᴇʟ ᴛᴏ ᴛᴏɢɢʟᴇ ɪᴛs ғᴏʀᴄᴇ-sᴜʙ ᴍᴏᴅᴇ:",
            reply_markup=InlineKeyboardMarkup(buttons)
        )

#===========================================================================##

    elif data == "settings":
        try:
            # Fetch dynamic stats from database
            total_channels = len(await db.show_channels())  
            total_admins = len(await db.get_all_admins()) 
            total_banned = len(await db.get_ban_users())
            
            fsub_stats = await db.get_fsub_stats()
            fsub_status = (
                f"Eɴᴀʙʟᴇᴅ ({fsub_stats['enabled']}/{fsub_stats['total']})" 
                if fsub_stats['enabled'] > 0 
                else "Dɪsᴀʙʟᴇᴅ"
            )
            
            auto_delete_status = "Eɴᴀʙʟᴇᴅ" if await db.get_auto_delete_status() else "Dɪsᴀʙʟᴇᴅ"
            auto_delete_timer = await db.get_del_timer()
            
            protect_status = await db.get_protect_content()
            pc =  'ᴇɴᴀʙʟᴇᴅ' if protect_status else 'ᴅɪsᴀʙʟᴇᴅ'

            hide_caption = await db.get_hide_caption()
            hc =  'ᴇɴᴀʙʟᴇᴅ' if hide_caption else 'ᴅɪsᴀʙʟᴇᴅ'

            channel_button = await db.get_button_status()
            cb = "ᴇɴᴀʙʟᴇᴅ" if channel_button else "ᴅɪsᴀʙʟᴇᴅ"

            
            # Format the message
            stats_text = f"""<b>📊 Bᴏᴛ Sᴛᴀᴛɪsᴛɪᴄs</b>
            
<blockquote expandable><b>» ᴛᴏᴛᴀʟ ғᴏʀᴄᴇ sᴜʙ ᴄʜᴀɴɴᴇʟ:  {total_channels}
» ᴛᴏᴛᴀʟ ᴀᴅᴍɪɴs:  {total_admins}
» ᴛᴏᴛᴀʟ ʙᴀɴɴᴇᴅ ᴜsᴇʀs:  {total_banned}
» ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ ᴍᴏᴅᴇ:  {auto_delete_status} ({auto_delete_timer}s)
» ᴘʀᴏᴛᴇᴄᴛ ᴄᴏɴᴛᴇɴᴛ: {pc}
» ʜɪᴅᴇ ᴄᴀᴘᴛɪᴏɴ: {hc}
» ᴄʜᴀɴɴᴇʟ ʙᴜᴛᴛᴏɴ: {cb}
» ʀᴇǫᴜᴇsᴛ ғsᴜʙ ᴍᴏᴅᴇ: {fsub_status} is {fsub_stats['enabled']}</b></blockquote>"""

    
            # Refresh button
            buttons = [
                [
                    InlineKeyboardButton('• ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ •', callback_data='auto_dlt')
                ],[
                    InlineKeyboardButton('• sᴇᴛ ᴄᴀᴘᴛɪᴏɴ •', callback_data='caption')
                ],[
                    InlineKeyboardButton('• ᴄʜᴀɴɴᴇʟ ʙᴜᴛᴛᴏɴ •', callback_data='chl_btn')
                ],[
                    InlineKeyboardButton('• ʀᴇғʀᴇsʜ', callback_data='settings'),
                    InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data="close")]
            ]

            await query.message.edit_text(text='ʀᴇғʀᴇsʜɪɴɢ •••')
            await asyncio.sleep(0.5)
    
            await query.message.edit_text(
                text=stats_text,
                reply_markup=InlineKeyboardMarkup(buttons),
                disable_web_page_preview=True
            )
        except Exception as e:
            await query.answer(f"Error fetching stats: {str(e)}", show_alert=True)



    
    elif data == "bot_stats":
        try:
            # Fetch dynamic stats from database
            total_channels = len(await db.show_channels())  
            total_admins = len(await db.get_all_admins()) 
            total_banned = len(await db.get_ban_users())
            
            fsub_stats = await db.get_fsub_stats()
            fsub_status = (
                f"Eɴᴀʙʟᴇᴅ ({fsub_stats['enabled']}/{fsub_stats['total']})" 
                if fsub_stats['enabled'] > 0 
                else "Dɪsᴀʙʟᴇᴅ"
            )
            
            auto_delete_status = "Eɴᴀʙʟᴇᴅ" if await db.get_auto_delete_status() else "Dɪsᴀʙʟᴇᴅ"
            auto_delete_timer = await db.get_del_timer()
            
            protect_status = await db.get_protect_content()
            pc =  'ᴇɴᴀʙʟᴇᴅ' if protect_status else 'ᴅɪsᴀʙʟᴇᴅ'

            hide_caption = await db.get_hide_caption()
            hc =  'ᴇɴᴀʙʟᴇᴅ' if hide_caption else 'ᴅɪsᴀʙʟᴇᴅ'

            channel_button = await db.get_button_status() 
            cb = "ᴇɴᴀʙʟᴇᴅ" if channel_button else "ᴅɪsᴀʙʟᴇᴅ"

            

    
            # Format the message
            stats_text = f"""<b>📊 Bᴏᴛ Sᴛᴀᴛɪsᴛɪᴄs</b>
            
<blockquote expandable><b>» ᴛᴏᴛᴀʟ ғᴏʀᴄᴇ sᴜʙ ᴄʜᴀɴɴᴇʟ:  {total_channels}
» ᴛᴏᴛᴀʟ ᴀᴅᴍɪɴs:  {total_admins}
» ᴛᴏᴛᴀʟ ʙᴀɴɴᴇᴅ ᴜsᴇʀs:  {total_banned}
» ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ ᴍᴏᴅᴇ:  {auto_delete_status} ({auto_delete_timer}s)
» ᴘʀᴏᴛᴇᴄᴛ ᴄᴏɴᴛᴇɴᴛ: {pc}
» ʜɪᴅᴇ ᴄᴀᴘᴛɪᴏɴ: {hc}
» ᴄʜᴀɴɴᴇʟ ʙᴜᴛᴛᴏɴ: {cb}
» ʀᴇǫᴜᴇsᴛ ғsᴜʙ ᴍᴏᴅᴇ: {fsub_status} is {fsub_stats['enabled']}</b></blockquote>"""
    #» ᴄʜᴀɴɴᴇʟ ʙᴜᴛᴛᴏɴ:  {channel_button       """
    
            # Refresh button
            buttons = [
                [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='for_more'),
                 InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data="close")]
            ]

            # Animation sequence
            await query.message.edit_text(text='ʀᴇғʀᴇsʜɪɴɢ •••')
            await asyncio.sleep(0.5)
            await query.message.edit_text(
                text=stats_text,
                reply_markup=InlineKeyboardMarkup(buttons),
                disable_web_page_preview=True
            )
        except Exception as e:
            await query.answer(f"Error fetching stats: {str(e)}", show_alert=True)

#==========================================================================================##
     
    # auto delete timer
    
    elif data == "auto_dlt":
        try:
            is_enabled = await db.get_auto_delete_status()
            current_timer = await db.get_del_timer()
            
            buttons = [
                [
                    InlineKeyboardButton(
                    f"{'• ᴅɪsᴀʙʟᴇ ❌' if is_enabled else '• ᴇɴᴀʙʟᴇ ✅'} ",
                    callback_data=f"toggle_auto_delete_{'off' if is_enabled else 'on'}"),
                    InlineKeyboardButton(" sᴇᴛ ᴛɪᴍᴇʀ •", callback_data="set_dlt_time")
                ],[
                    InlineKeyboardButton("• ʙᴀᴄᴋ", callback_data="bot_stats"), 
                    InlineKeyboardButton("ʀᴇғʀᴇsʜ •", callback_data="auto_dlt")
                ]
            ]
            
            status = "ᴇɴᴀʙʟᴇ ✅" if is_enabled else "ᴅɪsᴀʙʟᴇ ❌"
            await query.message.edit_text(
                f"""<b>» ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ sᴇᴛᴛɪɴɢs</b>
                
<blockquote>» ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ ᴍᴏᴅᴇ:{status}
» ᴅᴇʟᴇᴛᴇ ᴛɪᴍᴇʀ: {current_timer} sᴇᴄᴏɴᴅs.</blockquote>

ᴄʟɪᴄᴋ ʙᴇʟᴏᴡ ʙᴜᴛᴛᴏɴs ᴛᴏ ᴄʜᴀɴɢᴇ sᴇᴛᴛɪɴɢs""",
                reply_markup=InlineKeyboardMarkup(buttons)
            )
        except Exception as e:
            await message.reply(f"Error: {str(e)}")
            logger.error(f"Timer Error: {e}")
        
    elif data.startswith("toggle_auto_delete_"):
        action = data.split("_")[-1]
        await db.toggle_auto_delete(action == "on")
        await query.answer(f"Auto-delete {action.upper()}", show_alert=True)
        await client.answer_callback_query(query.id)  # Remove loading indicator
        #await show_auto_delete_menu(client, query)  # Refresh menu
        
    elif data == "set_dlt_time":
        await query.message.edit_text(
            "<b>Set auto-delete duration in seconds\nby /dlt_time seconds</b>\n\n"
            "<b>Example: <code>/dlt_time 300</code> for 5 minutes</b>",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« Back", callback_data="auto_dlt")]
            ])
        )

#==========================================================================================## 
    
    # Protect Content Toggle
    elif data.startswith("toggle_protect_"):
        action = data.split("_")[-1]
        await db.toggle_protect_content(action == "on")
        await query.answer(f"Protect content {action.upper()}", show_alert=True) 
        await client.answer_callback_query(query.id)
        #await fsettings_refresh(client, query.message)  # Refresh entire menu

   
    
 
#==========================================================================================## 

    elif data == "caption":
        try:
            caption = await db.get_custom_caption()
            hide_caption = await db.get_hide_caption()
            
            buttons = [
                [
                    InlineKeyboardButton(
                            f" •ʜᴠ: {'❌' if hide_caption else '✅'} ",
                            callback_data=f"toggle_hidecap_{'off' if hide_caption else 'on'}"
                    ),
                    InlineKeyboardButton(" sᴇᴛ ᴛɪᴍᴇʀ •", callback_data="set_caption")
                ],[
                    InlineKeyboardButton("• ʙᴀᴄᴋ", callback_data="settings"), 
                    InlineKeyboardButton("ʀᴇғʀᴇsʜ •", callback_data="caption")
                ]
            ]
            
            status = "ᴇɴᴀʙʟᴇ ✅" if hide_caption else "ᴅɪsᴀʙʟᴇ ❌"
            await query.message.edit_text(
                f"""<b>» ᴄᴀᴘᴛɪᴏɴ sᴇᴛᴛɪɴɢs
                
<blockquote>» ʜɪᴅᴇ ᴄᴀᴘᴛɪᴏɴ ᴍᴏᴅᴇ:

{status}</blockquote>

<blockquote>» ᴄᴜʀʀᴇɴᴛ ᴄᴀᴘᴛɪᴏɴ: 

{caption}</blockquote>

ᴄʟɪᴄᴋ ʙᴇʟᴏᴡ ʙᴜᴛᴛᴏɴs ᴛᴏ ᴄʜᴀɴɢᴇ sᴇᴛᴛɪɴɢs</b>""",
                reply_markup=InlineKeyboardMarkup(buttons)
            )
        except Exception as e:
            await query.answer(f"Error: {str(e)}",show_alert=True)
        
        
    
    # Hide Caption Toggle
    elif data.startswith("toggle_hidecap_"):
        action = data.split("_")[-1]
        await db.toggle_hide_caption(action == "on")
        await query.answer(f"Caption hiding {action.upper()}", show_alert=True)
        await client.answer_callback_query(query.id)
        #await fsettings_refresh(client, query.message)  # Refresh entire menu

    elif data == "set_caption":
        await query.message.edit_text(
            f"""<b>Send the Reply Message by /setcaption to set caption</b>
            
            <b>Example: <code>/setcaption join now</code>
            
            <blockquote>Note : Use Html tags like <b></b>, to style the caption</blockquote></b>""",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« Back", callback_data="caption")]
            ])
        )

    elif data == "chl_btn":
        try:
            btn_enabled = await db.get_button()            
            btn_status = await db.get_button_status()
            
            buttons = [
                [
                    InlineKeyboardButton(  # Update channel button row
                        f"ChannelBtn: {'❌' if btn_status else '✅'}",
                        callback_data=f"toggle_channel_button_{'off' if btn_status else 'on'}"
                    ),
                    
                    InlineKeyboardButton(" sᴇᴛ button •", callback_data="set_button")
                ],[
                    InlineKeyboardButton("• ʙᴀᴄᴋ", callback_data="settings"), 
                    InlineKeyboardButton("ʀᴇғʀᴇsʜ •", callback_data="chl_btn")
                ]
            ]
            
            status = 'ᴇɴᴀʙʟᴇᴅ ✅' if btn_status else 'ᴅɪsᴀʙʟᴇᴅ ❌'
            
            await query.message.edit_text(
                f"🔘 <b>Button Status:</b>\n\n"
            f"Text: <code>{btn_enabled['text']}</code>\n"
            f"URL: <code>{btn_enabled['url']}</code>\n"
            f"Status: {status}",
            reply_markup=InlineKeyboardMarkup(buttons)
            )
            
        except Exception as e:
            await query.answer(f"Error: {str(e)}",show_alert=True)
        
        
    
    
    elif data.startswith("toggle_channel_button_"):
        action = data.split("_")[-1]  # "on" or "off"
        await db.toggle_button(action == "on")
        await query.answer(f"Button {action.upper()}", show_alert=True)
        await client.answer_callback_query(query.id)  # Remove loading indicator
        #await refresh_settings(client, query.message)  # Your existing refresh function

    elif data == "set_button":
        await query.message.edit_text(
            f"""<b>Send the Message in this Format
            `/setbutton [Text] [URL]`"</b>
            
            <b>Example: <code>`/setbutton Join Now https://t.me/Adults_Arc</code>""",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« Back", callback_data="chl_btn")]
            ])
        )

#==========================================================================================## 
    
    elif data == "shtr":
        try:
            shtr_enabled = await db.get_shortner()            
            shtr_status = await db.get_shortner_status()
            vry_status = await db.verification_status()
            
            buttons = [
                [
                    InlineKeyboardButton(  # Update channel button row
                        f" sb: {'❌' if shtr_status else '✅'}",
                        callback_data=f"toggle_shortner_{'off' if shtr_status else 'on'}"
                    ),
                    
                    InlineKeyboardButton(" sᴇᴛ Shortner •", callback_data="set_shtr")
                ],[
                    InlineKeyboardButton(  # Update channel button row
                        f" TV: {'❌' if vry_status else '✅'}",
                        callback_data=f"toggle_verification_{'off' if vry_status else 'on'}"
                    ),
                    
                    InlineKeyboardButton(" sᴇᴛ verify •", callback_data="set_vry")
                ],[
                    InlineKeyboardButton("• ʙᴀᴄᴋ", callback_data="fsettings_refresh"), 
                    InlineKeyboardButton("ʀᴇғʀᴇsʜ •", callback_data="shtr")
                ]
            ]
            
            status = 'ᴇɴᴀʙʟᴇᴅ ✅' if shtr_status else 'ᴅɪsᴀʙʟᴇᴅ ❌'
            v_status = 'ᴇɴᴀʙʟᴇᴅ ✅' if vry_status else 'ᴅɪsᴀʙʟᴇᴅ ❌'
            
            await query.message.edit_text(
                f"<b>Shortner Status:</b>\n\n"
            f"Text: {shtr_enabled['api']}\n"
            f"URL:  {shtr_enabled['url']}\n"
            f"Shortner Status: {status}"
            f"\nVerification Status: {v_status}",
            reply_markup=InlineKeyboardMarkup(buttons)
            )
            
        except Exception as e:
            await query.answer(f"Error: {str(e)}",show_alert=True)
        
        
    
    
    elif data.startswith("toggle_shortner_"):
        action = data.split("_")[-1]  # "on" or "off"
        await db.toggle_shortner(action == "on")
        await query.answer(f"Shortner {action.upper()}", show_alert=True)
        await client.answer_callback_query(query.id)  # Remove loading indicator
        #await refresh_settings(client, query.message)  # Your existing refresh function

    elif data.startswith("toggle_verification_"):
        action = data.split("_")[-1]  # "on" or "off"
        await db.toggle_verification(action == "on")
        await query.answer(f"verification {action.upper()}", show_alert=True)
        await client.answer_callback_query(query.id)  # Remove loading indicator
        #await refresh_settings(client, query.message)  # Your existing refresh function

    elif data == "set_shtr":
        await query.message.edit_text(
            f"""<b>Send the Message in this Format
            /setshortner API URL
            
            Set Tutorial by /settut url</b>""",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« Back", callback_data="shtr")]
            ])
        )

    elif data == "set_vry":
        await query.message.edit_text(
            f"<bset the expire verifcation time by"
            f"\n\n<blockquote>/verify_time" 
            f"example: /verify_time 300" 
            f"(300 is a seconds [300 sec = 5 min])</blockquote></b>",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« Back", callback_data="shtr")]
            ])
        )


#==========================================================================================## 
    
    elif data == "fsettings_refresh":
        try:
            protect_status = await db.get_protect_content()
            hide_caption = await db.get_hide_caption()
            btn_status = await db.get_button_status()
        
            buttons = [
                [
                    InlineKeyboardButton(
                        f" •ᴘᴄ: {'❌' if protect_status else '✅'} ",
                        callback_data=f"toggle_protect_{'off' if protect_status else 'on'}"
                    ),
                    InlineKeyboardButton(
                        f" •ʜᴄ: {'❌' if hide_caption else '✅'} ",
                        callback_data=f"toggle_hidecap_{'off' if hide_caption else 'on'}"
                    )
                ],
                [
                    InlineKeyboardButton(
                        f" cb: {'❌' if btn_status else '✅'}",
                        callback_data=f"toggle_channel_button_{'off' if btn_status else 'on'}"
                    ),
                    InlineKeyboardButton('sb', callback_data ='shtr')
                ],
                [
                    InlineKeyboardButton("• ʙᴀᴄᴋ", callback_data="start"),
                    InlineKeyboardButton("ʀᴇғʀᴇsʜ •", callback_data="fsettings_refresh")
                ]
            ]
        
            pc = 'ᴇɴᴀʙʟᴇᴅ ✅' if protect_status else 'ᴅɪsᴀʙʟᴇᴅ ❌'
            hc = 'ᴇɴᴀʙʟᴇᴅ ✅' if hide_caption else 'ᴅɪsᴀʙʟᴇᴅ ❌'
            cb = 'ᴇɴᴀʙʟᴇᴅ ✅' if btn_status else 'ᴅɪsᴀʙʟᴇᴅ ❌'
    
            caption_text = f"""<b>ғɪʟᴇs ʀᴇʟᴀᴛᴇᴅ sᴇᴛᴛɪɴɢs:
        
<blockquote expandable>
» ᴘʀᴏᴛᴇᴄᴛ ᴄᴏɴᴛᴇɴᴛ: {pc}
» ʜɪᴅᴇ ᴄᴀᴘᴛɪᴏɴ: {hc}
» ᴄʜᴀɴɴᴇʟ ʙᴜᴛᴛᴏɴ: {cb}

» Button Text: {btn_enabled['text']}
» Button URL: {btn_enabled['url']}</blockquote>

ᴄʟɪᴄᴋ ʙᴇʟᴏᴡ ʙᴜᴛᴛᴏɴs ᴛᴏ ᴄʜᴀɴɢᴇ sᴇᴛᴛɪɴɢs</b>"""

            
            
            await query.message.edit_text(text='ʀᴇғʀᴇsʜɪɴɢ •••')
            await asyncio.sleep(0.5)  # Add slight delay between animations
            # Final edit with actual content
            await query.message.edit_text(
                text=caption_text,
                reply_markup=InlineKeyboardMarkup(buttons),
                disable_web_page_preview=True
            )
        
        except Exception as e:
            error_msg = str(e)[:64]  # Truncate to prevent MessageTooLong
            await query.answer(f"⚠️ Refresh failed: {error_msg}", show_alert=True)

#==========================================================================================## 

