import asyncio
import os
import random
import sys
import re
import string
import string as ss_botz
import time
from datetime import datetime, timedelta
from pyrogram import Client, filters, __version__
from pyrogram.enums import ParseMode, ChatAction
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, ReplyKeyboardMarkup, ChatInviteLink, ChatPrivileges
from pyrogram.errors.exceptions.bad_request_400 import UserNotParticipant
from pyrogram.errors import FloodWait, UserIsBlocked, InputUserDeactivated, UserNotParticipant
from bot import Bot, db
from config import *
from helper_func import *
from database.database import *
from database.db_premium import *



BAN_SUPPORT = f"{BAN_SUPPORT}"

async def short_url(client: Client, message: Message, base64_string: str) -> None:
    prem_link = f"https://t.me/{client.username}?start=yu3elk{base64_string}7"

    config = await db.get_shortner()
    if not all(key in config for key in ('api', 'url')):
        raise ValueError("Invalid shortener config")
                
    short_link = await get_shortlink(config['url'], config['api'], prem_link)
    tutorial = await db.get_tutorial()
                
    buttons = [
        [
            InlineKeyboardButton("• ᴏᴘᴇɴ ʟɪɴᴋ", url=short_link),
            InlineKeyboardButton("ᴛᴜᴛᴏʀɪᴀʟ •", url=tutorial)
        ],
        [
            InlineKeyboardButton("• ʙᴜʏ ᴘʀᴇᴍɪᴜᴍ •", callback_data="premium")
        ]
    ]
                
    await message.reply_photo(
        photo=SHORTENER_PIC,
        caption=SHORT_MSG.format(),
        reply_markup=InlineKeyboardMarkup(buttons)
    )
        
        
@Bot.on_message(filters.command('start') & filters.private)
async def start_command(client: Client, message: Message):
    user_id = message.from_user.id
    id = message.from_user.id
    is_premium = await is_premium_user(id)

    # Check if user is banned
    banned_users = await db.get_ban_users()
    if user_id in banned_users:
        return await message.reply_text(
            "<b>⛔️ You are Bᴀɴɴᴇᴅ from using this bot.</b>\n\n"
            "<i>Contact support if you think this is a mistake.</i>",
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("Contact Support", url=BAN_SUPPORT)]]
            )
        )

    # ✅ Check Force Subscription
    if not await is_subscribed(client, user_id):
        return await not_joined(client, message)

    if await db.verification_status():
        try:      
            config = await db.get_shortner()
            SHORTLINK_URL = config['url']
            SHORTLINK_API = config['api']       
            TUT_VID = await db.get_tutorial()
            VERIFY_EXPIRE = await db.get_verify_expire()
                    
            if user_id in await db.get_all_admins():
                verify_status = {
                    'is_verified': True,
                    'verify_token': None, 
                    'verified_time': time.time(),
                    'link': ""
                }
            else:
                verify_status = await db.get_verify_status(user_id)
                                            
                if SHORTLINK_URL or SHORTLINK_API:
                    if verify_status['is_verified'] and VERIFY_EXPIRE < (time.time() - verify_status['verified_time']):
                        await db.update_verify_status(user_id, is_verified=False)
                
                    if "verify_" in message.text:
                        _, token = message.text.split("_", 1)
                        if verify_status['verify_token'] != token:
                            return await message.reply("Your token is invalid or expired. Try again by clicking /start.")
                        await db.update_verify_status(id, is_verified=True, verified_time=time.time())
                                
                        current = await db.get_verify_count(id)
                        await db.set_verify_count(id, current + 1)
                        if verify_status["link"] == "":
                            reply_markup = None
                        return await message.reply(
                            f"Your token has been successfully verified and is valid for {get_exp_time(VERIFY_EXPIRE)}",
                            reply_markup=reply_markup,
                            quote=True
                        )
                
                    if not verify_status['is_verified'] and not is_premium:
                        token = ''.join(random.choices(ss_botz.ascii_letters + ss_botz.digits, k=10))
                        await db.update_verify_status(id, verify_token=token, link="")
                        link = await get_shortlink(SHORTLINK_URL, SHORTLINK_API, f'https://telegram.dog/{client.username}?start=verify_{token}')
                        btn = [
                            [InlineKeyboardButton("• ᴏᴘᴇɴ ʟɪɴᴋ •", url=link)], 
                            [InlineKeyboardButton('• ᴛᴜᴛᴏʀɪᴀʟ •', url=TUT_VID)]
                        ]
                        return await message.reply_photo(
                            photo=SHORTENER_PIC,
                            caption=f"𝗬𝗼𝘂𝗿 𝘁𝗼𝗸𝗲𝗻 𝗵𝗮𝘀 𝗲𝘅𝗽𝗶𝗿𝗲𝗱. 𝗣𝗹𝗲𝗮𝘀𝗲 𝗿𝗲𝗳𝗿𝗲𝘀𝗵 𝘆𝗼𝘂𝗿 𝘁𝗼𝗸𝗲𝗻 𝘁𝗼 𝗰𝗼𝗻𝘁𝗶𝗻𝘂𝗲..\n\n<b>Tᴏᴋᴇɴ Tɪᴍᴇᴏᴜᴛ:</b> {get_exp_time(VERIFY_EXPIRE)}\n\n<b>ᴡʜᴀᴛ ɪs ᴛʜᴇ ᴛᴏᴋᴇɴ??</b>\n\nᴛʜɪs ɪs ᴀɴ ᴀᴅs ᴛᴏᴋᴇɴ. ᴘᴀssɪɴɢ ᴏɴᴇ ᴀᴅ ᴀʟʟᴏᴡs ʏᴏᴜ ᴛᴏ ᴜsᴇ ᴛʜᴇ ʙᴏᴛ ғᴏʀ {get_exp_time(VERIFY_EXPIRE)}</b>",
                            reply_markup=InlineKeyboardMarkup(btn),
                            quote=True
                        )                        
        except:
            pass

    # File auto-delete time in seconds
    FILE_AUTO_DELETE = await db.get_del_timer()

    # Add user if not already present
    if not await db.present_user(user_id):
        try:
            await db.add_user(user_id)
        except:
            pass

    # Handle normal message flow
    text = message.text

    if len(text) > 7:
        try:
            basic = text.split(" ", 1)[1]
            if basic.startswith("yu3elk"):
                base64_string = basic[6:-1]
            else:
                base64_string = basic

            if await db.get_shortner_status():
                try:
                    if not is_premium and user_id != OWNER_ID and not basic.startswith("yu3elk"):
                        await short_url(client, message, base64_string)
                        return
                except:
                    pass

        except Exception as e:
            print(f"Error processing start payload: {e}")

        string = await decode(base64_string)
        argument = string.split("-")

        ids = []
        if len(argument) == 3:
            try:
                start = int(int(argument[1]) / abs(client.db_channel.id))
                end = int(int(argument[2]) / abs(client.db_channel.id))
                ids = range(start, end + 1) if start <= end else list(range(start, end - 1, -1))
            except Exception as e:
                print(f"Error decoding IDs: {e}")
                return

        elif len(argument) == 2:
            try:
                ids = [int(int(argument[1]) / abs(client.db_channel.id))]
            except Exception as e:
                print(f"Error decoding ID: {e}")
                return

        temp_msg = await message.reply("<b>Please wait...</b>")
        try:
            messages = await get_messages(client, ids)
        except Exception as e:
            await message.reply_text("Something went wrong!")
            print(f"Error getting messages: {e}")
            return
        finally:
            await temp_msg.delete()

        codeflix_msgs = []

        for msg in messages:
            raw_caption = await db.get_custom_caption()
            CUSTOM_CAPTION = raw_caption if not await db.get_hide_caption() else None# None if await db.get_hide_caption() else (await db.get_custom_caption() or default_caption)
            original_caption = msg.caption.html if msg.caption else ""
            caption = f"{original_caption}\n\n{CUSTOM_CAPTION}" if CUSTOM_CAPTION else original_caption
            button = await db.get_button_status()
            btn = await db.get_button()
            reply_markup = InlineKeyboardMarkup([[InlineKeyboardButton(btn['text'], url=btn['url'])]]) if button else None
            
            try:
                PROTECT_CONTENT = await db.get_protect_content()
                snt_msg = await msg.copy(
                    chat_id=message.from_user.id,
                    caption=caption,
                    parse_mode=ParseMode.HTML,
                    reply_markup=reply_markup,
                    protect_content=PROTECT_CONTENT
                )
                await asyncio.sleep(0.5)
                codeflix_msgs.append(snt_msg)
            except FloodWait as e:
                PROTECT_CONTENT = await db.get_protect_content()
                await asyncio.sleep(e.x)
                copied_msg = await msg.copy(
                    chat_id=message.from_user.id,
                    caption=caption,
                    parse_mode=ParseMode.HTML,
                    reply_markup=reply_markup,
                    protect_content=PROTECT_CONTENT
                )
                codeflix_msgs.append(copied_msg)
            except:
                pass

        if FILE_AUTO_DELETE > 0:
            notification_msg = await message.reply(
                f"<b>Tʜɪs Fɪʟᴇ ᴡɪʟʟ ʙᴇ Dᴇʟᴇᴛᴇᴅ ɪɴ  {get_exp_time(FILE_AUTO_DELETE)}. Pʟᴇᴀsᴇ sᴀᴠᴇ ᴏʀ ғᴏʀᴡᴀʀᴅ ɪᴛ ᴛᴏ ʏᴏᴜʀ sᴀᴠᴇᴅ ᴍᴇssᴀɢᴇs ʙᴇғᴏʀᴇ ɪᴛ ɢᴇᴛs Dᴇʟᴇᴛᴇᴅ.</b>"
            )

            await asyncio.sleep(FILE_AUTO_DELETE)

            for snt_msg in codeflix_msgs:    
                if snt_msg:
                    try:    
                        await snt_msg.delete()  
                    except Exception as e:
                        print(f"Error deleting message {snt_msg.id}: {e}")

            #try:
                #reload_url = (
                    #f"https://t.me/{client.username}?start={message.command[1]}"
                    #if message.command and len(message.command) > 1
                    #else None
                #)
                #keyboard = InlineKeyboardMarkup(
                    #[[InlineKeyboardButton("ɢᴇᴛ ғɪʟᴇ ᴀɢᴀɪɴ!", url=reload_url)]]
                #) if reload_url else None

                #await notification_msg.edit(
                    #"<b>ʏᴏᴜʀ ᴠɪᴅᴇᴏ / ꜰɪʟᴇ ɪꜱ ꜱᴜᴄᴄᴇꜱꜱꜰᴜʟʟʏ ᴅᴇʟᴇᴛᴇᴅ !!\n\nᴄʟɪᴄᴋ ʙᴇʟᴏᴡ ʙᴜᴛᴛᴏɴ ᴛᴏ ɢᴇᴛ ʏᴏᴜʀ ᴅᴇʟᴇᴛᴇᴅ ᴠɪᴅᴇᴏ / ꜰɪʟᴇ 👇</b>",
                    #reply_markup=keyboard
                #)
            #except Exception as e:
                #print(f"Error updating notification with 'Get File Again' button: {e}")
    else:
        reply_markup = InlineKeyboardMarkup(
            [
                    [InlineKeyboardButton("• ꜰᴏʀ ᴍᴏʀᴇ •", callback_data='for_more')],

    [
                    InlineKeyboardButton("• ᴀʙᴏᴜᴛ", callback_data = "about"),
                    InlineKeyboardButton('ʜᴇʟᴘ •', callback_data = "help")

    ]
            ]
        )
        await message.delete()
        await message.reply_photo(
            photo=START_PIC,
            caption=START_MSG.format(
                first=message.from_user.first_name,
                last=message.from_user.last_name,
                username=None if not message.from_user.username else '@' + message.from_user.username,
                mention=message.from_user.mention,
                id=message.from_user.id
            ),
            reply_markup=reply_markup,
            message_effect_id=5104841245755180586)  # 🔥
        
        return



#=====================================================================================##


# Create a global dictionary to store chat data
chat_data_cache = {}

async def not_joined(client: Client, message: Message):
    temp = await message.reply("<b><i>Checking Subscription...</i></b>")

    user_id = message.from_user.id
    buttons = []
    count = 0

    try:
        all_channels = await db.show_channels()  # Should return list of (chat_id, mode) tuples
        FSUB_LINK_EXPIRY = await db.get_fs_timer()
        for total, chat_id in enumerate(all_channels, start=1):
            mode = await db.get_channel_mode(chat_id)  # fetch mode 

            await message.reply_chat_action(ChatAction.TYPING)

            if not await is_sub(client, user_id, chat_id):
                try:
                    # Cache chat info
                    if chat_id in chat_data_cache:
                        data = chat_data_cache[chat_id]
                    else:
                        data = await client.get_chat(chat_id)
                        chat_data_cache[chat_id] = data

                    name = data.title

                    # Generate proper invite link based on the mode
                    if mode == "on" and not data.username:
                        invite = await client.create_chat_invite_link(
                            chat_id=chat_id,
                            creates_join_request=True,
                            expire_date=datetime.utcnow() + timedelta(seconds=FSUB_LINK_EXPIRY) if FSUB_LINK_EXPIRY else None
                            )
                        link = invite.invite_link

                    else:
                        if data.username:
                            link = f"https://t.me/{data.username}"
                        else:
                            invite = await client.create_chat_invite_link(
                                chat_id=chat_id,
                                expire_date=datetime.utcnow() + timedelta(seconds=FSUB_LINK_EXPIRY) if FSUB_LINK_EXPIRY else None)
                            link = invite.invite_link

                    buttons.append([InlineKeyboardButton(text=name, url=link)])
                    count += 1
                    await temp.edit(f"<b>{'! ' * count}</b>")

                except Exception as e:
                    print(f"Error with chat {chat_id}: {e}")
                    return await temp.edit(
                        f"<b>! Eʀʀᴏʀ, Cᴏɴᴛᴀᴄᴛ ᴅᴇᴠᴇʟᴏᴘᴇʀ ᴛᴏ sᴏʟᴠᴇ ᴛʜᴇ ɪssᴜᴇs @SSadminRobot</b>\n"
                        f"<blockquote expandable><b>Rᴇᴀsᴏɴ:</b> {e}</blockquote>"
                    )

        # Retry Button
        try:
            buttons.append([
                InlineKeyboardButton(
                    text='♻️ Tʀʏ Aɢᴀɪɴ',
                    url=f"https://t.me/{client.username}?start={message.command[1]}"
                )
            ])
        except IndexError:
            pass

        await message.reply_photo(
            photo=FORCE_PIC,
            caption=FORCE_MSG.format(
                first=message.from_user.first_name,
                last=message.from_user.last_name,
                username=None if not message.from_user.username else '@' + message.from_user.username,
                mention=message.from_user.mention,
                id=message.from_user.id
            ),
            reply_markup=InlineKeyboardMarkup(buttons),
        )

    
    except Exception as e:
        print(f"Final Error: {e}")
        await temp.edit(
            f"<b>! Eʀʀᴏʀ, Cᴏɴᴛᴀᴄᴛ ᴅᴇᴠᴇʟᴏᴘᴇʀ ᴛᴏ sᴏʟᴠᴇ ᴛʜᴇ ɪssᴜᴇs @SSadminRobot</b>\n"
            f"<blockquote expandable><b>Rᴇᴀsᴏɴ:</b> {e}</blockquote>"
        )

#=====================================================================================##

@Bot.on_message(filters.command('myplan') & filters.private)
async def check_plan(client: Client, message: Message):
    user_id = message.from_user.id  # Get user ID from the message

    # Get the premium status of the user
    status_message = await check_user_plan(user_id)

    # Send the response message to the user
    await message.delete()
    await message.reply(status_message)
    await asyncio.sleep(500)

#=====================================================================================##
# Command to add premium user
@Bot.on_message(filters.command('addpremium') & filters.private & admin)
async def add_premium_user_command(client, msg):
    if len(msg.command) != 4:
        await msg.reply_text(
            "Usage: /addpremium <user_id> <time_value> <time_unit>\n\n"
            "Time Units:\n"
            "s - seconds\n"
            "m - minutes\n"
            "h - hours\n"
            "d - days\n"
            "y - years\n\n"
            "Examples:\n"
            "/addpremium 123456789 30 m → 30 minutes\n"
            "/addpremium 123456789 2 h → 2 hours\n"
            "/addpremium 123456789 1 d → 1 day\n"
            "/addpremium 123456789 1 y → 1 year"
        )
        return

    try:
        user_id = int(msg.command[1])
        time_value = int(msg.command[2])
        time_unit = msg.command[3].lower()  # supports: s, m, h, d, y

        # Call add_premium function
        expiration_time = await add_premium(user_id, time_value, time_unit)

        # Notify the admin
        await msg.reply_text(
            f"✅ User `{user_id}` added as a premium user for {time_value} {time_unit}.\n"
            f"Expiration Time: `{expiration_time}`"
        )

        # Notify the user
        await client.send_message(
            chat_id=user_id,
            text=(
                f"🎉 Premium Activated!\n\n"
                f"You have received premium access for `{time_value} {time_unit}`.\n"
                f"Expires on: `{expiration_time}`"
            ),
        )

    except ValueError:
        await msg.reply_text("❌ Invalid input. Please ensure user ID and time value are numbers.")
    except Exception as e:
        await msg.reply_text(f"⚠️ An error occurred: `{str(e)}`")


# Command to remove premium user
@Bot.on_message(filters.command('remove_premium') & filters.private & admin)
async def pre_remove_user(client: Client, msg: Message):
    if len(msg.command) != 2:
        await msg.reply_text("useage: /remove_premium user_id ")
        return
    try:
        user_id = int(msg.command[1])
        await remove_premium(user_id)
        await msg.reply_text(f"User {user_id} has been removed.")
    except ValueError:
        await msg.reply_text("user_id must be an integer or not available in database.")


# Command to list active premium users
@Bot.on_message(filters.command('premium_users') & filters.private & admin)
async def list_premium_users_command(client, message):
    # Define IST timezone
    ist = timezone("Asia/Kolkata")

    # Retrieve all users from the collection
    premium_users_cursor = collection.find({})
    premium_user_list = ['Active Premium Users in database:']
    current_time = datetime.now(ist)  # Get current time in IST

    # Use async for to iterate over the async cursor
    async for user in premium_users_cursor:
        user_id = user["user_id"]
        expiration_timestamp = user["expiration_timestamp"]

        try:
            # Convert expiration_timestamp to a timezone-aware datetime object in IST
            expiration_time = datetime.fromisoformat(expiration_timestamp).astimezone(ist)

            # Calculate remaining time
            remaining_time = expiration_time - current_time

            if remaining_time.total_seconds() <= 0:
                # Remove expired users from the database
                await collection.delete_one({"user_id": user_id})
                continue  # Skip to the next user if this one is expired

            # If not expired, retrieve user info
            user_info = await client.get_users(user_id)
            username = user_info.username if user_info.username else "No Username"
            first_name = user_info.first_name
            mention=user_info.mention

            # Calculate days, hours, minutes, seconds left
            days, hours, minutes, seconds = (
                remaining_time.days,
                remaining_time.seconds // 3600,
                (remaining_time.seconds // 60) % 60,
                remaining_time.seconds % 60,
            )
            expiry_info = f"{days}d {hours}h {minutes}m {seconds}s left"

            # Add user details to the list
            premium_user_list.append(
                f"UserID: <code>{user_id}</code>\n"
                f"User: @{username}\n"
                f"Name: {mention}\n"
                f"Expiry: {expiry_info}"
            )
        except Exception as e:
            premium_user_list.append(
                f"UserID: <code>{user_id}</code>\n"
                f"Error: Unable to fetch user details ({str(e)})"
            )

    if len(premium_user_list) == 1:  # No active users found
        await message.reply_text("I found 0 active premium users in my DB")
    else:
        await message.reply_text("\n\n".join(premium_user_list), parse_mode=None)


#=====================================================================================##

@Bot.on_message(filters.command("count") & filters.private & admin)
async def total_verify_count_cmd(client, message: Message):
    total = await db.get_total_verify_count()
    await message.delete()
    await message.reply_text(f"Tᴏᴛᴀʟ ᴠᴇʀɪғɪᴇᴅ ᴛᴏᴋᴇɴs ᴛᴏᴅᴀʏ: <b>{total}</b>")
    await asyncio.sleep(600)


#=====================================================================================##

@Bot.on_message(filters.command('cc') & filters.private & admin)
async def bcmd(bot: Bot, message: Message):        
    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("• ᴄʟᴏsᴇ ", callback_data="close"),
            InlineKeyboardButton("ɴᴇxᴛ •", callback_data = "comm")]])
    await message.delete()
    await message.reply(text=CMD_TXT, reply_markup = reply_markup, quote= True)
    await asyncio.sleep(600)

#=====================================================================================##

@Bot.on_message(filters.command('plan') & filters.private)
async def premium_plan(client: Client, message: Message):
    await message.reply_photo(
            photo=SHORTENER_PIC,
            caption=PREMIUM_TXT.format(
                first=message.from_user.first_name,
                last=message.from_user.last_name,
                username=None if not message.from_user.username else '@' + message.from_user.username,
                mention=message.from_user.mention,
                id=message.from_user.id
            ),
            reply_markup=InlineKeyboardMarkup([
                    [
                        InlineKeyboardButton("• ʙᴜʏ ɴᴏᴡ •", url=(PREMIUM_URL))
                    ],[
                        InlineKeyboardButton('• ʙᴀᴄᴋ •', callback_data='start'),
                        InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data="close")]
                ]
            ),
            message_effect_id=5104841245755180586 # 🔥
        )
    await asyncio.sleep(300)

@Bot.on_message(filters.command('help') & filters.private)
async def help_cmd(client: Client, message: Message):
    await message.delete()
    await message.reply_photo(
        photo = HELP_PIC, 
        caption = f'testing only'.format(
            first=message.from_user.first_name,
            last=message.from_user.last_name,
            username=None if not message.from_user.username else '@' + message.from_user.username,
            mention=message.from_user.mention,
            id=message.from_user.id
        ), 
        reply_markup = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("• ꜱᴜᴘᴘᴏʀᴛ ᴄʜᴀᴛ •", url="https://t.me/SSbotz_Support")
            ],[
                InlineKeyboardButton("• ᴏᴡɴᴇʀ •", url="https://t.me/SSadminRobot"),
                InlineKeyboardButton("• ᴅᴇᴠᴇʟᴏᴘᴇʀ •", url="https://t.me/SS_botz")
            ],[
                InlineKeyboardButton("• ᴄʟᴏsᴇ •", callback_data = "close")
            ]
        ]), 
        message_effect_id=5104841245755180586 # 🔥
    )
    await asyncio.sleep(600)

@Bot.on_message(filters.command('settings') & filters.private)
async def botsettings_cmd(client: Client, message: Message):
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
        hide_caption = await db.get_hide_caption()
        pc =  'ᴇɴᴀʙʟᴇᴅ' if protect_status else 'ᴅɪsᴀʙʟᴇᴅ'
        hc =  'ᴇɴᴀʙʟᴇᴅ' if hide_caption else 'ᴅɪsᴀʙʟᴇᴅ'


        channel_button = await db.get_button_status()
        cb = 'ᴇɴᴀʙʟᴇᴅ' if channel_button else 'ᴅɪsᴀʙʟᴇᴅ'   
        #channel_button = "🟢 Eɴᴀʙʟᴇᴅ" if await db.get_setting("channel_button") else "🔴 Dɪsᴀʙʟᴇᴅ"
    
        # Format the message
        stats_text = f"""<b>📊 Bᴏᴛ Sᴛᴀᴛɪsᴛɪᴄs</b>
            
<blockquote expandable><b>────────────────────────────
» ᴛᴏᴛᴀʟ ғᴏʀᴄᴇ sᴜʙ ᴄʜᴀɴɴᴇʟ:  {total_channels}
» ᴛᴏᴛᴀʟ ᴀᴅᴍɪɴs:  {total_admins}
» ᴛᴏᴛᴀʟ ʙᴀɴɴᴇᴅ ᴜsᴇʀs:  {total_banned}
» ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ ᴍᴏᴅᴇ:  {auto_delete_status} ({auto_delete_timer}s)
» ᴘʀᴏᴛᴇᴄᴛ ᴄᴏɴᴛᴇɴᴛ: {pc}
» ʜɪᴅᴇ ᴄᴀᴘᴛɪᴏɴ: {hc}
» ᴄʜᴀɴɴᴇʟ ʙᴜᴛᴛᴏɴ: {cb}
» ʀᴇǫᴜᴇsᴛ ғsᴜʙ ᴍᴏᴅᴇ: {fsub_status} is {fsub_stats['enabled']}
────────────────────────────</b></blockquote>"""
        

        await message.reply_photo(
            photo = START_PIC, 
            caption = stats_text, 
            reply_markup = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("• sᴇᴛᴛɪɴɢs •", callback_data="settings")
                ],[
                    InlineKeyboardButton("• ʙᴀᴄᴋ", callback_data="start"),
                    InlineKeyboardButton("• ᴄʟᴏsᴇ •", callback_data = "close")
                ]
            ]), 
            message_effect_id=5104841245755180586 # 🔥
        )
        await asyncio.sleep(600)

    except Exception as e:
            await message.reply(f"Error fetching stats: {str(e)}")



#==================================================================================##

@Bot.on_message(filters.command('fsub_t') & filters.private & admin)
async def toggle_fsub_global(client: Client, message: Message):
    # Get action from command
    if len(message.command) < 2:
        return await message.reply("Usage: /fsub_t [on/off]")
    
    action = message.command[1].lower()
    if action not in ['on', 'off']:
        return await message.reply("❌ Invalid mode. Use 'on' or 'off'")

    # Get all channels
    channels = await db.show_channels()
    if not channels:
        return await message.reply("❌ No force-sub channels configured")

    # Update all channels
    for channel_id in channels:
        await db.set_channel_mode(channel_id, action)  # Using your existing method

    # Confirm update
    await message.delete()
    await message.reply(
        f"✅ Force-sub mode set to **{action.upper()}** for all {len(channels)} channels",
        quote=True
    )
    await asyncio.sleep(500)
#===================================================================================##

@Bot.on_message(filters.private & filters.text & filters.reply & admin)
async def handle_dlt_time_input(client: Bot, message: Message):
        # Only process if replying to timer-set message
    if "auto-delete duration" not in message.reply_to_message.text:
        return
    try:
        duration = int(message.text)
        if duration <= 0:
            raise ValueError

        await db.set_del_timer(duration)  # Your existing DB method
        
        #logger.info(f"Admin {message.from_user.id} set auto-delete timer to {duration}s")
            
        await message.reply_to_message.edit_text(
            f"Dᴇʟᴇᴛᴇ Tɪᴍᴇʀ ʜᴀs ʙᴇᴇɴ sᴇᴛ ᴛᴏ\n<blockquote> {duration} sᴇᴄᴏɴᴅs.</blockquote>",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("• ʙᴀᴄᴋ •", callback_data="auto_dlt")]
            ])
        )
        
        await asyncio.sleep(600)
        #else:
         #   await message.reply("Please send a valid number (in seconds)")
    except ValueError:
        await message.reply("❌ Please send a positive number (e.g., 60)", quote=True)
        await asyncio.sleep(180)

#==========================================================================================##

@Bot.on_message(filters.command("fsettings") & filters.private & admin)
async def fsettings_command(client: Client, message: Message):
    try:
        # Get current status
        protect_status = await db.get_protect_content()
        hide_caption = await db.get_hide_caption()
        btn_status = await db.get_button_status()
        channel_button = await db.get_button()
        
        # Create toggle buttons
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
                InlineKeyboardButton(  # NEW BUTTON
                    f" •ᴅʙ: {'❌' if btn_status else '✅'}",
                    callback_data=f"toggle_channel_button_{'off' if btn_status else 'on'}"
                ),
                InlineKeyboardButton('sb', callback_data ='shtr')
            ],
            [
                InlineKeyboardButton("• ʙᴀᴄᴋ", callback_data="start"), 
                InlineKeyboardButton("ʀᴇғʀᴇsʜ •", callback_data="fsettings_refresh")
            ]
        ]
    
        pc =  'ᴇɴᴀʙʟᴇᴅ ✅' if protect_status else 'ᴅɪsᴀʙʟᴇᴅ ❌'
        hc =  'ᴇɴᴀʙʟᴇᴅ ✅' if hide_caption else 'ᴅɪsᴀʙʟᴇᴅ ❌'
        cb =  'ᴇɴᴀʙʟᴇᴅ ✅' if btn_status else 'ᴅɪsᴀʙʟᴇᴅ ❌'
        # Build status message
        text = f"""<b>ғɪʟᴇs ʀᴇʟᴀᴛᴇᴅ sᴇᴛᴛɪɴɢs:
    
<blockquote expandable>» ᴘʀᴏᴛᴇᴄᴛ ᴄᴏɴᴛᴇɴᴛ: {pc}
» ʜɪᴅᴇ ᴄᴀᴘᴛɪᴏɴ: {hc}
» ᴄʜᴀɴɴᴇʟ ʙᴜᴛᴛᴏɴ: {cb}"""

        # Only show button text/url if button exists
        if channel_button and 'text' in channel_button:
            text += f"\n» Button Text: <code>{channel_button['text']}</code>"
        if channel_button and 'url' in channel_button:
            text += f"\n» Button URL: <code>{channel_button['url']}</code>"

        text += "</blockquote>\n\nᴄʟɪᴄᴋ ʙᴇʟᴏᴡ ʙᴜᴛᴛᴏɴs ᴛᴏ ᴄʜᴀɴɢᴇ sᴇᴛᴛɪɴɢs</b>"
        
        await message.reply_photo(
            photo=FS_PIC,
            caption=text,
            reply_markup=InlineKeyboardMarkup(buttons),
            message_effect_id=5104841245755180586 # 🔥
        )
        await asyncio.sleep(600)

    except Exception as e:
        await message.reply(f"Error on fsettings: {str(e)}")
        
 
#==========================================================================================##



@Client.on_message(filters.command("request") & filters.private)
async def request_command(client: Client, message: Message):
    user = message.from_user
    ADMIN_CHANNEL = -1002393231735  # Replace with your admin channel ID
    user_id = message.from_user.id
    id = message.from_user.id
    is_premium = await is_premium_user(id)
    
    # Premium check
    if not is_premium:
        return await message.reply(
            "⛔ Premium feature!\n\n"
            "Upgrade to Premium to submit requests:",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("💎 Get Premium", callback_data="premium")]
            ])
        )

    if await is_request_flood(user.id):
        return await message.reply(
            "⚠️ Too many requests! Please wait 1 hour.",
            quote=True
        )
    
    # Validate request content
    if len(message.text.split()) < 2:
        return await message.reply(
            "📝 Please include your request.\n"
            "Example: `/request The Batman 2022 4K`",
            quote=True
        )
    
    request_text = message.text.split(maxsplit=1)[1]
    
    
    try:
        # Log the attempt - ADD THIS LINE
        await log_request_attempt(user.id)
        
        # Rest of your existing code...
        request_text = message.text.split(maxsplit=1)[1]
        # Send to admin channel
        await client.send_message(
            ADMIN_CHANNEL,
            f"🎯 **New Premium Request**\n\n"
            f"👤 User: {user.mention}\n"
            f"🆔 ID: `{user.id}`\n"
            f"📝 Request: `{request_text}`\n\n"
            f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("📋 View Requests", url="t.me/your_request_bot"),
                    InlineKeyboardButton("👤 Profile", url=f"tg://user?id={user.id}")
                ]
            ])
        )
        
        # Confirm to user
        await message.reply(
            "✅ Your request has been sent to our team!\n"
            "We'll notify you when it's available.",
            quote=True
        )
    
    except Exception as e:
        print(f"🚨 Request Error: {e}")
        await message.reply(
            "❌ Failed to send your request. Please try again later.",
            quote=True
        )

#==========================================================================================##
