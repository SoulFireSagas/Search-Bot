# plugins/start.py
import asyncio
import time
import random
import string as ss_botz
from datetime import datetime, timedelta
from pyrogram import Client, filters
from pyrogram.enums import ParseMode, ChatAction
from pyrogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton,
)
from pyrogram.errors import FloodWait

from bot import Bot, db
from config import *
from helper_func import (
    encode, decode, get_messages, is_subscribed, get_shortlink,
    get_exp_time, is_sub, admin,
    is_request_flood, log_request_attempt,
)
from database.db_premium import is_premium_user, check_user_plan, add_premium, remove_premium, collection


# ═══════════════════════════════════════════════════════════════════════
#  START COMMAND
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.command('start') & filters.private)
async def start_command(client: Client, message: Message):
    user_id = message.from_user.id
    is_premium = await is_premium_user(user_id)

    # banned?
    if user_id in await db.get_ban_users():
        return await message.reply_text(
            "<b>⛔️ You are Bᴀɴɴᴇᴅ from using this bot.</b>\n\n"
            "<i>Contact support if this is a mistake.</i>",
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("Contact Support", url=BAN_SUPPORT)]]
            ),
        )

    # force-sub?
    if not await is_subscribed(client, user_id):
        return await not_joined(client, message)

    # verification?
    if await db.verification_status():
        cfg = await db.get_verification_cfg()
        vry_url = cfg["url"]
        vry_api = cfg["api"]
        vry_tut = cfg["tutorial"]
        vry_exp = await db.get_verify_expire()

        if user_id == OWNER_ID or user_id in await db.get_all_admins():
            verify = {"is_verified": True, "verify_token": None,
                      "verified_time": time.time(), "link": ""}
        else:
            verify = await db.get_verify_status(user_id)

            if vry_url and vry_api:
                # expired?
                if verify["is_verified"] and vry_exp < (time.time() - verify["verified_time"]):
                    await db.update_verify_status(user_id, is_verified=False)

                if "verify_" in message.text:
                    _, token = message.text.split("_", 1)
                    if verify["verify_token"] != token:
                        return await message.reply(
                            "Your token is invalid or expired. Try again by clicking /start."
                        )
                    await db.update_verify_status(
                        user_id, is_verified=True, verified_time=time.time()
                    )
                    cur = await db.get_verify_count(user_id)
                    await db.set_verify_count(user_id, cur + 1)
                    return await message.reply(
                        f"✅ Verified! Valid for {get_exp_time(vry_exp)}.",
                        quote=True,
                    )

                if not verify["is_verified"] and not is_premium:
                    token = ''.join(random.choices(ss_botz.ascii_letters + ss_botz.digits, k=10))
                    await db.update_verify_status(user_id, verify_token=token, link="")
                    short = await get_shortlink(
                        vry_url, vry_api,
                        f"https://telegram.dog/{client.username}?start=verify_{token}",
                    )
                    return await message.reply_photo(
                        photo=SHORTENER_PIC,
                        caption=(
                            f"<b>Your token has expired. Please refresh your token to continue.</b>\n\n"
                            f"<b>Token Timeout:</b> {get_exp_time(vry_exp)}\n\n"
                            f"<b>What is the token?</b>\n\n"
                            f"This is an ads token. Passing one ad allows you to use the bot "
                            f"for {get_exp_time(vry_exp)}."
                        ),
                        reply_markup=InlineKeyboardMarkup([
                            [InlineKeyboardButton("• ᴏᴘᴇɴ ʟɪɴᴋ •", url=short)],
                            [InlineKeyboardButton('• ᴛᴜᴛᴏʀɪᴀʟ •', url=vry_tut)],
                        ]),
                        quote=True,
                    )

    file_auto_del = await db.get_del_timer()

    if not await db.present_user(user_id):
        try: await db.add_user(user_id)
        except: pass

    text = message.text

    if len(text) > 7:
        try:
            basic = text.split(" ", 1)[1]
            if basic.startswith("yu3elk"):
                base64_string = basic[6:-1]
            else:
                base64_string = basic

            if await db.get_shortner_status():
                if not is_premium and user_id != OWNER_ID and not basic.startswith("yu3elk"):
                    await short_url(client, message, base64_string)
                    return

        except Exception as e:
            print(f"Error processing start payload: {e}")
            return

        try:
            string = await decode(base64_string)
            args = string.split("-")
            if len(args) == 3:
                start = int(int(args[1]) / abs(client.db_channel.id))
                end = int(int(args[2]) / abs(client.db_channel.id))
                ids = range(start, end + 1) if start <= end else list(range(start, end - 1, -1))
            elif len(args) == 2:
                ids = [int(int(args[1]) / abs(client.db_channel.id))]
            else:
                return
        except Exception as e:
            print(f"decode error: {e}")
            return

        temp = await message.reply("<b>Please wait...</b>")
        try:
            messages = await get_messages(client, ids)
        except Exception as e:
            await message.reply_text("Something went wrong!")
            print(f"get_messages error: {e}")
            return
        finally:
            await temp.delete()

        sent_msgs = []
        custom = await db.get_custom_caption()
        hide = await db.get_hide_caption()
        btn_on = await db.get_button_status()
        btn = await db.get_button()
        protect = await db.get_protect_content()

        for msg in messages:
            orig = msg.caption.html if msg.caption else ""
            caption = f"{orig}\n\n{custom}" if (custom and not hide) else orig
            markup = InlineKeyboardMarkup([[InlineKeyboardButton(btn['text'], url=btn['url'])]]) if btn_on else None

            try:
                snt = await msg.copy(
                    chat_id=user_id, caption=caption,
                    parse_mode=ParseMode.HTML,
                    reply_markup=markup,
                    protect_content=protect,
                )
                await asyncio.sleep(0.5)
                sent_msgs.append(snt)
            except FloodWait as e:
                await asyncio.sleep(e.x)
                snt = await msg.copy(
                    chat_id=user_id, caption=caption,
                    parse_mode=ParseMode.HTML,
                    reply_markup=markup,
                    protect_content=protect,
                )
                sent_msgs.append(snt)
            except: pass

        if file_auto_del > 0:
            note = await message.reply(
                f"<b>Tʜɪs Fɪʟᴇ ᴡɪʟʟ ʙᴇ Dᴇʟᴇᴛᴇᴅ ɪɴ {get_exp_time(file_auto_del)}.</b>"
            )
            await asyncio.sleep(file_auto_del)
            for m in sent_msgs:
                try: await m.delete()
                except: pass
            try: await note.delete()
            except: pass
    else:
        # welcome screen
        await message.delete()
        await message.reply_photo(
            photo=START_PIC,
            caption=START_MSG.format(
                first=message.from_user.first_name,
                last=message.from_user.last_name,
                username=None if not message.from_user.username else '@' + message.from_user.username,
                mention=message.from_user.mention,
                id=message.from_user.id,
            ),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("• ꜰᴏʀ ᴍᴏʀᴇ •", callback_data='for_more')],
                [InlineKeyboardButton("• ᴀʙᴏᴜᴛ", callback_data='about'),
                 InlineKeyboardButton("ʜᴇʟᴘ •", callback_data='help')],
            ]),
            message_effect_id=5104841245755180586,
        )


# ═══════════════════════════════════════════════════════════════════════
#  SHORTLINK WRAPPER
# ═══════════════════════════════════════════════════════════════════════
async def short_url(client: Client, message: Message, base64_string: str):
    cfg = await db.get_shortener_cfg()
    if cfg["api"] == "Not Set" or cfg["url"] == "Not Set":
        return

    prem_link = f"https://t.me/{client.username}?start=yu3elk{base64_string}7"
    short_link = await get_shortlink(cfg["url"], cfg["api"], prem_link)
    tutorial = cfg["tutorial"]

    await message.reply_photo(
        photo=SHORTENER_PIC,
        caption=SHORT_MSG,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("• ᴏᴘᴇɴ ʟɪɴᴋ", url=short_link),
             InlineKeyboardButton("ᴛᴜᴛᴏʀɪᴀʟ •", url=tutorial)],
            [InlineKeyboardButton("• ʙᴜʏ ᴘʀᴇᴍɪᴜᴍ •", callback_data="premium")],
        ]),
    )


# ═══════════════════════════════════════════════════════════════════════
#  NOT-JOINED (force-sub prompt)
# ═══════════════════════════════════════════════════════════════════════
chat_data_cache = {}

async def not_joined(client: Client, message: Message):
    temp = await message.reply("<b><i>Checking Subscription...</i></b>")
    user_id = message.from_user.id
    buttons = []
    count = 0

    try:
        all_channels = await db.show_channels()
        fs_exp = await db.get_fs_timer()
        for chat_id in all_channels:
            mode = await db.get_channel_mode(chat_id)
            await message.reply_chat_action(ChatAction.TYPING)

            if not await is_sub(client, user_id, chat_id):
                try:
                    if chat_id in chat_data_cache:
                        data = chat_data_cache[chat_id]
                    else:
                        data = await client.get_chat(chat_id)
                        chat_data_cache[chat_id] = data

                    name = data.title
                    if mode == "on" and not data.username:
                        invite = await client.create_chat_invite_link(
                            chat_id=chat_id, creates_join_request=True,
                            expire_date=datetime.utcnow() + timedelta(seconds=fs_exp) if fs_exp else None,
                        )
                        link = invite.invite_link
                    else:
                        if data.username:
                            link = f"https://t.me/{data.username}"
                        else:
                            invite = await client.create_chat_invite_link(
                                chat_id=chat_id,
                                expire_date=datetime.utcnow() + timedelta(seconds=fs_exp) if fs_exp else None,
                            )
                            link = invite.invite_link

                    buttons.append([InlineKeyboardButton(text=name, url=link)])
                    count += 1
                    await temp.edit(f"<b>{'! ' * count}</b>")

                except Exception as e:
                    print(f"Error with chat {chat_id}: {e}")
                    return await temp.edit(
                        f"<b>! Error, Contact developer: @SSadminRobot</b>\n"
                        f"<blockquote>{e}</blockquote>"
                    )

        try:
            buttons.append([InlineKeyboardButton(
                text='♻️ Tʀʏ Aɢᴀɪɴ',
                url=f"https://t.me/{client.username}?start={message.command[1]}",
            )])
        except IndexError:
            pass

        await message.reply_photo(
            photo=FORCE_PIC,
            caption=FORCE_MSG.format(
                first=message.from_user.first_name,
                last=message.from_user.last_name,
                username=None if not message.from_user.username else '@' + message.from_user.username,
                mention=message.from_user.mention,
                id=message.from_user.id,
            ),
            reply_markup=InlineKeyboardMarkup(buttons),
        )
    except Exception as e:
        print(f"Final Error: {e}")
        await temp.edit(
            f"<b>! Error, Contact developer: @SSadminRobot</b>\n"
            f"<blockquote>{e}</blockquote>"
        )


# ═══════════════════════════════════════════════════════════════════════
#  /myplan
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.command('myplan') & filters.private)
async def check_plan(client: Client, message: Message):
    status = await check_user_plan(message.from_user.id)
    await message.delete()
    await message.reply(status)


# ═══════════════════════════════════════════════════════════════════════
#  /plan
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.command('plan') & filters.private)
async def premium_plan(client: Client, message: Message):
    await message.reply_photo(
        photo=SHORTENER_PIC,
        caption=PREMIUM_TXT.format(
            first=message.from_user.first_name,
            last=message.from_user.last_name,
            username=None if not message.from_user.username else '@' + message.from_user.username,
            mention=message.from_user.mention,
            id=message.from_user.id,
        ),
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("• ʙᴜʏ ɴᴏᴡ •", url=PREMIUM_URL)],
            [InlineKeyboardButton('• ʙᴀᴄᴋ •', callback_data='start'),
             InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data="close")],
        ]),
        message_effect_id=5104841245755180586,
    )


# ═══════════════════════════════════════════════════════════════════════
#  /help
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.command('help') & filters.private)
async def help_cmd(client: Client, message: Message):
    await message.delete()
    await message.reply_photo(
        photo=HELP_PIC,
        caption=HELP_TXT.format(
            first=message.from_user.first_name,
            last=message.from_user.last_name,
            username=None if not message.from_user.username else '@' + message.from_user.username,
            mention=message.from_user.mention,
            id=message.from_user.id,
        ),
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("• ꜱᴜᴘᴘᴏʀᴛ ᴄʜᴀᴛ •", url="https://t.me/SSbotz_Support")],
            [InlineKeyboardButton("• ᴏᴡɴᴇʀ •", url="https://t.me/SSadminRobot"),
             InlineKeyboardButton("• ᴅᴇᴠᴇʟᴏᴘᴇʀ •", url="https://t.me/SS_botz")],
            [InlineKeyboardButton("• ᴄʟᴏꜱᴇ •", callback_data="close")],
        ]),
        message_effect_id=5104841245755180586,
    )


# ═══════════════════════════════════════════════════════════════════════
#  /request  (premium only, max 3 per hour — see helper_func.py)
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.command("request") & filters.private)
async def request_command(client: Client, message: Message):
    user = message.from_user
    ADMIN_CHANNEL = -1002393231735  # Replace with your admin channel ID

    # Premium check
    if not await is_premium_user(user.id):
        return await message.reply(
            "⛔ Premium feature!\n\n"
            "Upgrade to Premium to submit requests:",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("💎 Get Premium", callback_data="premium")]
            ])
        )

    # Flood check
    if await is_request_flood(user.id):
        return await message.reply(
            "⚠️ Too many requests! Please wait 1 hour.",
            quote=True
        )

    # Validate request content
    if len(message.text.split()) < 2:
        return await message.reply(
            "📝 Please include your request.\n"
            "Example: <code>/request The Batman 2022 4K</code>",
            quote=True
        )

    request_text = message.text.split(maxsplit=1)[1]

    try:
        # Send to admin channel
        await client.send_message(
            ADMIN_CHANNEL,
            f"🎯 <b>New Premium Request</b>\n\n"
            f"👤 User: {user.mention}\n"
            f"🆔 ID: <code>{user.id}</code>\n"
            f"📝 Request: <code>{request_text}</code>\n\n"
            f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("👤 Profile", url=f"tg://user?id={user.id}")]
            ])
        )

        # Count it only after it was sent successfully
        await log_request_attempt(user.id)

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
