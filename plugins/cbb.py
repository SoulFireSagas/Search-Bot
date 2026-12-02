# plugins/cbb.py
from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from bot import Bot
from config import OWNER
from plugins.start import send_media_or_text


@Bot.on_callback_query(filters.regex("^about$"))
async def about_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    about_text = await client.resolve_text("about_txt")
    await query.message.edit_text(
        text=about_text,
        disable_web_page_preview=True,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
             InlineKeyboardButton('ᴄʟᴏꜱᴇ •', callback_data='close')],
        ]),
    )


@Bot.on_callback_query(filters.regex("^start$"))
async def back_to_start_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    user = query.from_user
    start_tpl = await client.resolve_text("start_msg")
    caption = start_tpl.format(
        first=user.first_name,
        last=user.last_name,
        username=None if not user.username else '@' + user.username,
        mention=user.mention,
        id=user.id,
    )
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("• ᴀʙᴏᴜᴛ", callback_data='about'),
         InlineKeyboardButton("ʜᴇʟᴘ", callback_data='help'),
         InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data='close')],
    ])
    try:
        await query.message.delete()
    except Exception:
        pass
    await send_media_or_text(
        client,
        query.message,
        "start_pic",
        caption=caption,
        reply_markup=markup,
    )


@Bot.on_callback_query(filters.regex("^close$"))
async def close_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    try:
        await query.message.delete()
    except Exception:
        pass
    try:
        if query.message.reply_to_message:
            await query.message.reply_to_message.delete()
    except Exception:
        pass


@Bot.on_callback_query(filters.regex(r"^fsub_req_-?\d+$"))
async def fsub_req_cb(client: Bot, query: CallbackQuery):
    try:
        cid = int(query.data.rsplit("_", 1)[1])
    except Exception:
        return await query.answer("Invalid channel.", show_alert=True)
    await client.db.req_user(cid, query.from_user.id)
    await query.answer("Request recorded! Tap Try Again.", show_alert=True)


@Bot.on_callback_query(filters.regex(r"^fs_rm_ban_\d+$"))
async def fs_rm_ban_cb(client: Bot, query: CallbackQuery):
    try:
        uid = int(query.data.rsplit("_", 1)[1])
    except Exception:
        return await query.answer("Invalid user ID.", show_alert=True)
    await client.db.del_ban_user(uid)
    await query.answer(f"Unbanned {uid}", show_alert=True)
