# plugins/request.py
import logging
from pyrogram import filters
from pyrogram.types import Message

from bot import Bot

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


@Bot.on_message(filters.command("request") & filters.private)
async def request_cmd(client: Bot, message: Message):
    u = message.from_user
    if not u:
        return

    parts = (message.text or "").strip().split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        return await message.reply_text(
            "📝 <b>Usage:</b> <code>/request &lt;content&gt;</code>\n\n"
            "<b>Example:</b> <code>/request Vrushakarma tamil</code>",
            quote=True,
        )

    content = parts[1].strip()
    uname = f"@{u.username}" if u.username else (u.first_name or "Unknown")
    try:
        await client.send_message(
            client.channel_id,
            f"#MovieRequest\n\n"
            f"👤 User: {u.first_name or 'Unknown'}\n"
            f"🆔 User ID: {u.id}\n"
            f"🎬 Content: {content}"
        )
    except Exception as e:
        logger.warning(f"request log failed: {e}")
        return await message.reply_text(
            "❌ Could not send your request. Please try again later.",
            quote=True,
        )

    await message.reply_text(
        "✅ <b>Your request has been sent to the admin.</b>",
        quote=True,
    )
