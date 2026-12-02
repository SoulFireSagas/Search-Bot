# plugins/spoiler_img.py
import os
import aiohttp
from pyrogram import Client, filters
from pyrogram.types import Message

from bot import Bot
from config import IMGBB_API_KEY
from helper_func import admin


async def _upload_media_to_imgbb(bot: Bot, target_msg: Message) -> str | None:
    if not IMGBB_API_KEY:
        return None

    tmp_path = None
    try:
        tmp_path = await bot.download_media(target_msg)
        if not tmp_path or not os.path.exists(tmp_path):
            return None

        async with aiohttp.ClientSession() as session:
            with open(tmp_path, "rb") as f:
                data = aiohttp.FormData()
                data.add_field("key", IMGBB_API_KEY)
                data.add_field("image", f, filename=os.path.basename(tmp_path))
                async with session.post(
                    "https://api.imgbb.com/1/upload",
                    data=data,
                    timeout=aiohttp.ClientTimeout(total=30),
                ) as resp:
                    payload = await resp.json(content_type=None)
                    if resp.status == 200 and payload.get("success"):
                        info = payload.get("data") or {}
                        return info.get("url") or info.get("display_url")
    except Exception as e:
        print(f"[{getattr(bot, 'bot_id', 'bot')}] /img upload error: {e}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass

    return None


def _is_image_message(msg: Message | None) -> bool:
    if not msg:
        return False
    if msg.photo:
        return True
    if msg.document and (msg.document.mime_type or "").startswith("image/"):
        return True
    return False


@Bot.on_message(filters.private & admin & filters.command("img"))
async def img_to_link_cmd(bot: Bot, message: Message):
    if not IMGBB_API_KEY:
        return await message.reply_text(
            "❌ <code>IMGBB_API_KEY</code> is not set in the environment.",
            quote=True,
        )

    target = message if _is_image_message(message) else message.reply_to_message
    if not _is_image_message(target):
        return await message.reply_text(
            "<b>Usage:</b>\n"
            "Reply to a photo or image file with <code>/img</code>, or send a photo with <code>/img</code> as caption.",
            quote=True,
        )

    status = await message.reply_text("<b>⏳ Uploading to ImgBB...</b>", quote=True)
    url = await _upload_media_to_imgbb(bot, target)
    if not url:
        return await status.edit_text("❌ Failed to upload image to ImgBB.")

    await status.edit_text(
        f"<b>✅ Uploaded to ImgBB</b>\n\n<code>{url}</code>",
        disable_web_page_preview=True,
    )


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
