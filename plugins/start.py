# plugins/start.py
import asyncio
import time
from pyrogram import filters
from pyrogram.enums import ChatAction
from pyrogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton,
)

from bot import Bot
from config import (
    OWNER_ID, BAN_SUPPORT, START_PIC, FORCE_PIC,
    START_MSG, FORCE_MSG, FALLBACK_MSG,
)
from helper_func import (
    is_subscribed, is_sub, admin, get_exp_time,
)
from plugins.panel import (
    back_kb, _render_panel_by_key, _expired, _process_pending,
)


def _expire_date(seconds):
    from datetime import datetime, timedelta
    return datetime.now() + timedelta(seconds=seconds) if seconds else None


async def _send_pic_or_text(client: Bot, message: Message, pic: str, caption: str,
                            reply_markup=None, quote=True):
    if pic:
        try:
            return await message.reply_photo(photo=pic, caption=caption,
                                             reply_markup=reply_markup, quote=quote)
        except Exception:
            pass
    return await message.reply_text(caption, reply_markup=reply_markup,
                                     quote=quote, disable_web_page_preview=True)


@Bot.on_message(filters.command('start') & filters.private)
async def start_command(client: Bot, message: Message):
    user_id = message.from_user.id
    if await client.db.ban_user_exist(user_id):
        return await message.reply_text(
            "<b>⛔ ʏᴏᴜ ᴀʀᴇ ʙᴀɴɴᴇᴅ.</b>",
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("Contact Support", url=BAN_SUPPORT)]]),
        )
    if not await client.db.present_user(user_id):
        try:
            await client.db.add_user(user_id)
        except Exception:
            pass
    if not await is_subscribed(client, user_id):
        return await not_joined(client, message)

    await _send_pic_or_text(
        client, message, START_PIC,
        caption=START_MSG.format(
            first=message.from_user.first_name,
            last=message.from_user.last_name,
            username=('@' + message.from_user.username) if message.from_user.username else None,
            mention=message.from_user.mention,
            id=message.from_user.id,
        ),
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("• ᴀʙᴏᴜᴛ", callback_data='about'),
             InlineKeyboardButton("ʜᴇʟᴘ", callback_data='help'),
             InlineKeyboardButton("ᴄʟᴏsᴇ •", callback_data='close')],
        ]),
    )


async def not_joined(client: Bot, message: Message):
    from datetime import datetime, timedelta
    temp = await message.reply("<b><i>Checking Subscription...</i></b>")
    user_id = message.from_user.id
    buttons = []
    status_lines = []
    count = 0
    fs_timer = await client.db.get_fs_timer()
    expire_date = datetime.now() + timedelta(seconds=fs_timer) if fs_timer > 0 else None

    try:
        all_channels = await client.db.show_channels()
        for idx, chat_id in enumerate(all_channels, 1):
            mode = await client.db.get_channel_mode(chat_id)
            await message.reply_chat_action(ChatAction.TYPING)
            if chat_id in client.chat_data_cache:
                data = client.chat_data_cache[chat_id]
            else:
                data = await client.get_chat(chat_id)
                client.chat_data_cache[chat_id] = data
            name = data.title
            joined = await is_sub(client, user_id, chat_id)
            if joined:
                status_lines.append(f"{idx}. {name} — ✅")
                continue
            status_lines.append(f"{idx}. {name} — ❌")
            try:
                if mode == "on" and not data.username:
                    invite = await client.create_chat_invite_link(
                        chat_id=chat_id, creates_join_request=True,
                        expire_date=expire_date)
                    link = invite.invite_link
                else:
                    if data.username:
                        link = f"https://t.me/{data.username}"
                    else:
                        invite = await client.create_chat_invite_link(
                            chat_id=chat_id, expire_date=expire_date)
                        link = invite.invite_link
                buttons.append([InlineKeyboardButton(text=name, url=link)])
                count += 1
                await temp.edit(f"<b>{'! ' * count}</b>")
            except Exception as e:
                return await temp.edit(f"<b>! Error: {e}</b>")

        buttons.append([InlineKeyboardButton(
            text='♻️ ᴛʀʏ ᴀɢᴀɪɴ',
            url=f"https://t.me/{client.username}?start={message.command[1] if len(message.command) > 1 else ''}",
        )])
        base = FORCE_MSG.format(
            first=message.from_user.first_name,
            last=message.from_user.last_name,
            username=('@' + message.from_user.username) if message.from_user.username else None,
            mention=message.from_user.mention,
            id=message.from_user.id,
        )
        checklist = "\n".join(status_lines)
        full = f"{base}\n\n<blockquote>{checklist}</blockquote>" if checklist else base
        await _send_pic_or_text(client, message, FORCE_PIC, full,
                                reply_markup=InlineKeyboardMarkup(buttons), quote=False)
        try:
            await temp.delete()
        except Exception:
            pass
    except Exception as e:
        await temp.edit(f"<b>! Error: {e}</b>")


@Bot.on_message(filters.command('help') & filters.private)
async def help_cmd(client: Bot, message: Message):
    from config import HELP_TXT
    await message.reply_text(
        text=HELP_TXT,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
             InlineKeyboardButton("ᴄʟᴏsᴇ •", callback_data="close")],
        ]),
        disable_web_page_preview=True,
    )


async def _send_fallback(client, message):
    u = message.from_user
    if not u or u.is_bot or message.outgoing:
        return
    uid = u.id
    if uid == OWNER_ID or await client.db.admin_exist(uid):
        return
    if (message.chat.id, uid) in client.pending:
        return
    now = time.time()
    if now - client.fallback_log.get(uid, 0) < 30:
        return
    client.fallback_log[uid] = now
    await message.reply(FALLBACK_MSG, quote=True)


@Bot.on_message(filters.private & filters.incoming & ~filters.bot & filters.text, group=5)
async def fallback_text_handler(client, message):
    text = (message.text or "").strip()
    if text.startswith("/") and (text[1:].split() or [""])[0].split("@")[0].lower() in {
        "start", "help", "search", "request"
    }:
        return
    await _send_fallback(client, message)


@Bot.on_message(filters.private & filters.incoming & ~filters.bot
                & ~filters.text & ~filters.service, group=5)
async def fallback_media_handler(client, message):
    await _send_fallback(client, message)


@Bot.on_message(filters.command("settings") & filters.private & admin)
async def settings_cmd(client: Bot, message: Message):
    from plugins.panel import build_main_panel
    text, kb = await build_main_panel(client)
    await message.reply(text=text, reply_markup=kb, disable_web_page_preview=True)


@Bot.on_message(filters.command("fstgs") & filters.private)
async def fsettings_cmd(client: Bot, message: Message):
    if message.from_user.id != OWNER_ID:
        return await message.reply("⛔ Owner only.")
    from plugins.panel import _fs_main_panel
    text, kb = await _fs_main_panel(client)
    await message.reply(text=text, reply_markup=kb, disable_web_page_preview=True)


@Bot.on_message(filters.private & (filters.text | filters.photo) & ~filters.command([
    "start", "help", "settings", "fstgs", "search", "request",
    "broadcast", "pbroadcast", "dbroadcast", "fbroadcast", "fdbroadcast",
]))
async def pending_input_handler(client: Bot, message: Message):
    key = (message.chat.id, message.from_user.id)
    entry = client.pending.get(key)
    if not entry:
        return
    uid = message.from_user.id
    if not (uid == OWNER_ID or await client.db.admin_exist(uid)):
        return
    action = entry["action"]
    if action.startswith("fs_") and uid != OWNER_ID:
        client.pending.pop(key, None)
        return await message.reply("⛔ Owner only.", quote=True)
    if _expired(entry):
        client.pending.pop(key, None)
        return await message.reply("⌛ <b>Time expired.</b>", quote=True)
    ok, text, back = await _process_pending(client, message, entry)
    client.pending.pop(key, None)
    try:
        await message.delete()
    except Exception:
        pass
    msg_id = entry.get("msg_id")
    if msg_id:
        try:
            await client.edit_message_text(
                chat_id=message.chat.id, message_id=msg_id, text=text,
                reply_markup=back_kb(back, "« ʙᴀᴄᴋ ᴛᴏ ᴘᴀɴᴇʟ"),
            )
            await asyncio.sleep(1.0)
            text2, kb2 = await _render_panel_by_key(client, back)
            await client.edit_message_text(
                chat_id=message.chat.id, message_id=msg_id, text=text2,
                reply_markup=kb2, disable_web_page_preview=True,
            )
        except Exception as e:
            print(f"[{client.bot_id}] pending panel re-render failed: {e}")
