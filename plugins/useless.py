import asyncio
import os
import random
import sys
import time
from datetime import datetime, timedelta
from pyrogram import Client, filters, __version__
from pyrogram.enums import ParseMode, ChatAction
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, ReplyKeyboardMarkup, ChatInviteLink, ChatPrivileges
from pyrogram.errors.exceptions.bad_request_400 import UserNotParticipant
from pyrogram.errors import FloodWait, UserIsBlocked, InputUserDeactivated, UserNotParticipant
from bot import Bot
from config import *
from helper_func import *
from database.database import *

#=====================================================================================##

# stats command

@Bot.on_message(filters.command('stats') & admin)
async def stats(bot: Bot, message: Message):
    now = datetime.now()
    delta = now - bot.uptime
    time = get_readable_time(delta.seconds)
    await message.delete()
    await message.reply(BOT_STATS_TEXT.format(uptime=time))
    await asyncio.sleep(180)


#=====================================================================================##

WAIT_MSG = "<b>ᴡᴏʀᴋɪɴɢ....</b>"

#=====================================================================================##

# Users Command

@Bot.on_message(filters.command('users') & filters.private & admin)
async def get_users(client: Bot, message: Message):
    msg = await client.send_message(chat_id=message.chat.id, text=WAIT_MSG)
    users = await db.full_userbase()
    await message.delete()
    await msg.edit(f"{len(users)} users are using this bot")
    await asyncio.sleep(180)

#=====================================================================================##

#AUTO-DELETE

@Bot.on_message(filters.private & filters.command('dlt_time') & admin)
async def set_delete_time(client: Bot, message: Message):
    try:
        duration = int(message.command[1])

        await db.set_del_timer(duration)

        response = (f"<b>Dᴇʟᴇᴛᴇ Tɪᴍᴇʀ ʜᴀs ʙᴇᴇɴ sᴇᴛ ᴛᴏ <blockquote>{duration} sᴇᴄᴏɴᴅs.</blockquote></b>")
        await message.reply(response)

        await asyncio.sleep(30)
        try:
            await message.delete()
            await response.delete()
        except:
            pass


    except (IndexError, ValueError):
        await message.reply("<b>Pʟᴇᴀsᴇ ᴘʀᴏᴠɪᴅᴇ ᴀ ᴠᴀʟɪᴅ ᴅᴜʀᴀᴛɪᴏɴ ɪɴ sᴇᴄᴏɴᴅs.</b> Usage: /dlt_time {duration}")

@Bot.on_message(filters.private & filters.command('check_dlt_time') & admin)
async def check_delete_time(client: Bot, message: Message):
    duration = await db.get_del_timer()

    response = (f"<b><blockquote>Cᴜʀʀᴇɴᴛ ᴅᴇʟᴇᴛᴇ ᴛɪᴍᴇʀ ɪs sᴇᴛ ᴛᴏ {duration}sᴇᴄᴏɴᴅs.</blockquote></b>")
    await message.reply(response)
    
    await asyncio.sleep(30)
    try:
        await message.delete()
        await response.delete()
    except:
        pass

#=====================================================================================##


# CUSTOM CAPTION

@Bot.on_message(filters.command("setcaption") & filters.private & admin)
async def set_caption(client: Client, message: Message):
    try:
        if not message.reply_to_message or not message.reply_to_message.text:
            return await message.reply("❌ Reply to a text message", quote=True) 
            await asyncio.sleep(60) 
        
        new_caption = message.reply_to_message.text
        await db.set_custom_caption(new_caption)
        c_caption = await db.get_custom_caption()
        preview = (
            f"✅ ᴄᴀᴘᴛɪᴏɴ ᴜᴘᴅᴀᴛᴇᴅ:\n\n{c_caption}"
            if c_caption 
            else"ℹ️ ɴᴏ ᴄᴀᴘᴛɪᴏɴ sᴇᴛ"
        ) 
        
        await message.reply(preview)
        await asyncio.sleep(30)
        try:
            await message.delete()
            await response.delete()
        except:
            pass
        
    except Exception as e:
        await message.reply(f"⚠️ Set Caption have Error: {str(e)}")
        

@Bot.on_message(filters.command("getcaption") & filters.private & admin)
async def get_caption(client: Client, message: Message):
    try:
        caption = await db.get_custom_caption()
        response = (
            f"📝 <b>ᴄᴜʀʀᴇɴᴛ ᴄᴀᴘᴛɪᴏɴ:</b>\n\n{caption}" 
            if caption 
            else "ℹ️ ɴᴏ ᴄᴀᴘᴛɪᴏɴ sᴇᴛ"
        )

        await message.reply(response)

        await asyncio.sleep(30)
        try:
            await message.delete()
            await response.delete()
        except:
            pass
        

    except Exception as e:
        await message.reply(f"❌ Error: {str(e)}")

#=====================================================================================##


# set button command       
@Bot.on_message(filters.command("setbutton") & filters.private & admin)
async def set_button_cmd(client, message):
    try:
        if len(message.command) < 3:
            return await message.reply("Format: /setbutton TEXT URL")
            
        text = ' '.join(message.command[1:-1])
        url = message.command[-1]
        
        await db.set_button(text, url)
        response = (f"✅ Button set:\nText: {text}\nURL: {url}")

        await message.reply(response)

        await asyncio.sleep(30)
        try:
            await message.delete()
            await response.delete()
        except:
            pass
        
    except Exception as e:
        await message.reply(f"Error: {str(e)}")

# View button
@Bot.on_message(filters.command("getbutton") & filters.private & admin)
async def get_button(client: Client, message: Message):
    try:
        btn = await db.get_button()
        
        # Check if button exists and has required fields
        if btn and 'text' in btn and 'url' in btn:
            response = (
                f"🔘 Current Button:\n"
                f"Text: <code>{btn['text']}</code>\n"
                f"URL: <code>{btn['url']}</code>"
            )
        else:
            response = "❌ No channel button configured"

        await message.reply(response)

        await asyncio.sleep(30)
        try:
            await message.delete()
            await response.delete()
        except:
            pass
        
    except Exception as e:
        await message.reply(f"❌ Error: {str(e)}")
        
#=====================================================================================##

# set shortner command       
@Bot.on_message(filters.command("setshortner") & filters.private & admin)
async def set_shortner_command(client: Client, message: Message):
    try:
        if len(message.command) < 3:
            return await message.reply(
                "Invalid format!\n"
                "Use: /setshortner API_KEY SHORTNER_URL\n"
                "Example: /setshortner 123456 https://example.com/api"
            )
            
        api = message.command[1]
        url = message.command[2]
        
        # Validate URL
        #if not url.startswith(('http://', 'https://')):
         #   return await message.reply("Invalid URL! Must start with http:// or https://")
            
        await db.set_shortner(api, url)

        response = (
            f"✅ Shortner settings updated!\n\n"
            f"<b>API:</b> <code>{api}</code>\n"
            f"<b>URL:</b> <code>{url}</code>"
        )
        await message.reply(response)

        await asyncio.sleep(30)
        try:
            await message.delete()
            await response.delete()
        except:
            pass
        
    except Exception as e:
        await message.reply(f"❌ Error: {str(e)}")

# Command to view shortner info
@Bot.on_message(filters.command("getshortner") & filters.private & admin)
async def get_shortner_command(client: Client, message: Message):
    try:
        shortner_info = await db.get_shortner()
        shortner_status = await db.get_shortner_status()
        
        response = (
            f"<b>📊 Shortner Information</b>\n\n"
            f"<b>API:</b> <code>{shortner_info['api']}</code>\n"
            f"<b>URL:</b> <code>{shortner_info['url']}</code>\n"
            f"<b>Status:</b> {'🟢 ENABLED' if shortner_status else '🔴 DISABLED'}"
        )
        
        await message.reply(response)

        await asyncio.sleep(30)
        try:
            await message.delete()
            await response.delete()
        except:
            pass

        
    except Exception as e:
        await message.reply(f"❌ Error: {str(e)}")

#=====================================================================================##

# Set tutorial command
@Bot.on_message(filters.command("settut") & filters.private & admin)
async def set_tutorial_command(client: Client, message: Message):
    try:
        if len(message.command) < 2:
            return await message.reply(
                "❌ Format: /settut URL\n\n"
                "Example: /settut https://t.me/example_tutorial",
                quote=True
            )
        
        # Get URL from command (skip the command itself)
        new_tutorial = message.command[1]
        
        # Basic URL validation
        if not new_tutorial.startswith(('http://', 'https://')):
            return await message.reply(
                "❌ Invalid URL! Must start with http:// or https://",
                quote=True
            )
        
        await db.set_tutorial(new_tutorial)
        tut_url = await db.get_tutorial()
        
        response = (
            f"✅ Tutorial URL Updated:\n\n"
            f"<code>{tut_url}</code>"
        )
        
        sent_msg = await message.reply(response, quote=True)
        
        # Delete messages after delay
        await asyncio.sleep(15)
        try:
            await message.delete()
            await sent_msg.delete()
        except:
            pass
        
    except Exception as e:
        await message.reply(
            f"❌ Error: {str(e)}",
            quote=True
        )

# Get tutorial command
@Bot.on_message(filters.command("gettut") & filters.private & admin)
async def get_tutorial_command(client: Client, message: Message):
    try:
        tutorial = await db.get_tutorial()
        
        response = (
            f"📚 Current Tutorial URL:\n\n"
            f"<code>{tutorial}</code>"
            if tutorial != 'https://t.me/example'
            else "ℹ️ No tutorial URL set (using default)"
        )
        
        sent_msg = await message.reply(response, quote=True)
        
        # Delete messages after delay
        await asyncio.sleep(30)
        try:
            await message.delete()
            await sent_msg.delete()
        except:
            pass
        
    except Exception as e:
        await message.reply(
            f"❌ Error: {str(e)}",
            quote=True
        )

#=====================================================================================##

#TOKEN EXPIRY TIME

@Bot.on_message(filters.private & filters.command('verify_time') & admin)
async def set_verify_time(client: Bot, message: Message):
    try:
        if len(message.command) < 2:
            return await message.reply(
                "<b>Usage:</b> <code>/verify_time [duration_in_seconds]</code>\n"
                "<b>Example:</b> <code>/verify_time 86400</code> (24 hours)"
            )

        duration = int(message.command[1])
        await db.set_verify_expire(duration)  # Make sure this method exists in your db handler

        response = await message.reply(
            f"<b>✅ Verification expiry timer set to:</b>\n"
            f"<code>{duration}</code> seconds (<code>{get_exp_time(duration)}</code>)"
        )

        await asyncio.sleep(30)
        try:
            await message.delete()
            await response.delete()
        except:
            pass

    except ValueError:
        await message.reply(
            "<b>❌ Invalid duration!</b>\n"
            "Please provide a valid number of seconds.\n"
            "<b>Example:</b> <code>/verify_time 3600</code> (1 hour)"
        )
    except Exception as e:
        await message.reply(f"<b>❌ Error:</b> <code>{str(e)}</code>")


@Bot.on_message(filters.private & filters.command('check_verify') & admin)
async def check_verify_time(client: Bot, message: Message):
    try:
        duration = await db.get_verify_expire()  # Make sure this method exists in your db handler
        
        response = await message.reply(
            f"<b>⏳ Current verification expiry timer:</b>\n"
            f"<code>{duration}</code> seconds (<code>{get_exp_time(duration)}</code>)"
        )
        
        await asyncio.sleep(30)
        try:
            await message.delete()
            await response.delete()
        except:
            pass

    except Exception as e:
        await message.reply(f"<b>❌ Error:</b> <code>{str(e)}</code>")

#=====================================================================================##

# FORCE SUB EXPIRY TIME
@Bot.on_message(filters.private & filters.command('fs_exp') & admin)
async def set_delete_time(client: Bot, message: Message):
    try:
        duration = int(message.command[1])

        await db.set_fs_timer(duration)

        response = (f"<b>Force Sub EXPire Tɪᴍᴇʀ ʜᴀs ʙᴇᴇɴ sᴇᴛ ᴛᴏ <blockquote>{duration} sᴇᴄᴏɴᴅs.</blockquote></b>")
        await message.reply(response)

        await asyncio.sleep(30)
        try:
            await message.delete()
            await response.delete()
        except:
            pass


    except (IndexError, ValueError):
        await message.reply("<b>Pʟᴇᴀsᴇ ᴘʀᴏᴠɪᴅᴇ ᴀ ᴠᴀʟɪᴅ ᴅᴜʀᴀᴛɪᴏɴ ɪɴ sᴇᴄᴏɴᴅs.</b> Usage: /fs_exp {duration}")



@Bot.on_message(filters.private & filters.command('check_fs') & admin)
async def check_delete_time(client: Bot, message: Message):
    duration = await db.get_fs_timer()

    response = (f"<b><blockquote>Cᴜʀʀᴇɴᴛ  Force sub EXPire ᴛɪᴍᴇʀ ɪs sᴇᴛ ᴛᴏ {duration}sᴇᴄᴏɴᴅs.</blockquote></b>")
    await message.reply(response)
    
    await asyncio.sleep(30)
    try:
        await message.delete()
        await response.delete()
    except:
        pass

#=====================================================================================##


@Bot.on_message(filters.private & filters.command(['spoiler', 'hidespoiler']) & admin)
async def spoiler_photo(bot: Bot, message: Message):
    # Check if user replied to a photo
    if not message.reply_to_message:
        await message.reply_text(
            "**Usage:**\n"
            "Reply to a photo with `/spoiler` to resend it as hidden content\n\n"
            "Or send /spoiler with a photo directly"
        )
        return
    
    # Handle replied photo
    if message.reply_to_message.photo:
        try:
            await message.reply_to_message.copy(
                message.chat.id,
                reply_to_message_id=message.reply_to_message.id,
                has_spoiler=True
            )
        except Exception as e:
            await message.reply_text(f"❌ Failed to send spoiler: {e}")
    
    # Handle replied document (if it's an image)
    elif message.reply_to_message.document:
        mime_type = message.reply_to_message.document.mime_type or ""
        if mime_type.startswith('image/'):
            try:
                await message.reply_to_message.copy(
                    message.chat.id,
                    reply_to_message_id=message.reply_to_message.id,
                    has_spoiler=True
                )
            except Exception as e:
                await message.reply_text(f"❌ Failed to send spoiler: {e}")
        else:
            await message.reply_text("❌ Please reply to an image file")
    else:
        await message.reply_text("❌ Please reply to a photo or image file")

# Handle when user sends /spoiler with a photo directly
@Bot.on_message(filters.private & filters.command('spoiler') & admin & filters.photo)
async def spoiler_direct_photo(bot: Bot, message: Message):
    try:
        await message.copy(
            message.chat.id,
            reply_to_message_id=message.id,
            has_spoiler=True
        )
    except Exception as e:
        await message.reply_text(f"❌ Failed to send spoiler: {e}")
