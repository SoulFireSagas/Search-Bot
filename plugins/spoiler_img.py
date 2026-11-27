# plugins/spoiler_img.py
from pyrogram import Client, filters
from pyrogram.types import Message

from bot import Bot
from helper_func import admin


@Bot.on_message(filters.private & filters.command(['spoiler', 'hidespoiler']) & admin)
async def spoiler_photo(bot: Bot, message: Message):
    if not message.reply_to_message:
        return await message.reply_text(
            "<b>Usage:</b>\n"
            "Reply to a photo with <code>/spoiler</code> to resend it as hidden content."
        )

    rm = message.reply_to_message

    if rm.photo:
        try:
            await rm.copy(
                message.chat.id,
                reply_to_message_id=rm.id,
                has_spoiler=True,
            )
        except Exception as e:
            await message.reply_text(f"❌ Failed: {e}")

    elif rm.document:
        mime = rm.document.mime_type or ""
        if mime.startswith("image/"):
            try:
                await rm.copy(
                    message.chat.id,
                    reply_to_message_id=rm.id,
                    has_spoiler=True,
                )
            except Exception as e:
                await message.reply_text(f"❌ Failed: {e}")
        else:
            await message.reply_text("❌ Please reply to an image file.")
    else:
        await message.reply_text("❌ Please reply to a photo or image file.")


@Bot.on_message(filters.private & admin & filters.command('spoiler') & filters.photo)
async def spoiler_direct_photo(bot: Bot, message: Message):
    try:
        await message.copy(
            message.chat.id,
            reply_to_message_id=message.id,
            has_spoiler=True,
        )
    except Exception as e:
        await message.reply_text(f"❌ Failed: {e}")
