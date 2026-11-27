# plugins/link_generator.py
import asyncio
import time

from pyrogram import Client, filters
from pyrogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from pyrogram.errors import FloodWait

from bot import Bot
from helper_func import encode, get_message_id, admin


# ═══════════════════════════════════════════════════════════════════════
#  HELPERS
# ═══════════════════════════════════════════════════════════════════════
def _share_markup(link: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(
            "🔁 Share URL",
            url=f"https://telegram.me/share/url?url={link}",
        )
    ]])


async def _copy_to_db_and_link(client: Client, msg: Message) -> str:
    """
    Copy `msg` to the DB channel (silent), return the shareable /start link.
    Raises whatever exception copy() raises — caller decides what to do.
    """
    try:
        post = await msg.copy(
            chat_id=client.db_channel.id,
            disable_notification=True,
        )
    except FloodWait as e:
        await asyncio.sleep(e.x)
        post = await msg.copy(
            chat_id=client.db_channel.id,
            disable_notification=True,
        )

    converted_id = post.id * abs(client.db_channel.id)
    base64_string = await encode(f"get-{converted_id}")
    return f"https://t.me/{client.username}?start={base64_string}"


# ═══════════════════════════════════════════════════════════════════════
#  /batch  —  one link for a range of messages in the DB channel
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.private & admin & filters.command('batch'))
async def batch(client: Client, message: Message):
    # ── first message ────────────────────────────────────────────
    while True:
        try:
            first = await client.ask(
                text=(
                    "Forward the <b>First</b> Message from the DB Channel "
                    "(with Quotes)..\n\nor Send the DB Channel Post Link"
                ),
                chat_id=message.from_user.id,
                filters=(filters.forwarded | (filters.text & ~filters.forwarded)),
                timeout=60,
            )
        except (asyncio.TimeoutError, TimeoutError):
            return

        f_msg_id = await get_message_id(client, first)
        if f_msg_id:
            break
        await first.reply(
            "❌ Error\n\nThis forwarded post is not from my DB Channel "
            "or this link is taken from DB Channel.",
            quote=True,
        )

    # ── last message ─────────────────────────────────────────────
    while True:
        try:
            second = await client.ask(
                text=(
                    "Forward the <b>Last</b> Message from the DB Channel "
                    "(with Quotes)..\n\nor Send the DB Channel Post Link"
                ),
                chat_id=message.from_user.id,
                filters=(filters.forwarded | (filters.text & ~filters.forwarded)),
                timeout=60,
            )
        except (asyncio.TimeoutError, TimeoutError):
            return

        s_msg_id = await get_message_id(client, second)
        if s_msg_id:
            break
        await second.reply(
            "❌ Error\n\nThis forwarded post is not from my DB Channel "
            "or this link is taken from DB Channel.",
            quote=True,
        )

    string = (
        f"get-{f_msg_id * abs(client.db_channel.id)}"
        f"-{s_msg_id * abs(client.db_channel.id)}"
    )
    base64_string = await encode(string)
    link = f"https://t.me/{client.username}?start={base64_string}"

    await second.reply_text(
        f"<b>✅ Here is your link</b>\n\n<code>{link}</code>",
        quote=True,
        reply_markup=_share_markup(link),
        disable_web_page_preview=True,
    )


# ═══════════════════════════════════════════════════════════════════════
#  /genlink  —  one link for an existing message in the DB channel
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.private & admin & filters.command('genlink'))
async def link_generator(client: Client, message: Message):
    while True:
        try:
            channel_message = await client.ask(
                text=(
                    "Forward a Message from the DB Channel (with Quotes)..\n\n"
                    "or Send the DB Channel Post Link"
                ),
                chat_id=message.from_user.id,
                filters=(filters.forwarded | (filters.text & ~filters.forwarded)),
                timeout=60,
            )
        except (asyncio.TimeoutError, TimeoutError):
            return

        msg_id = await get_message_id(client, channel_message)
        if msg_id:
            break
        await channel_message.reply(
            "❌ Error\n\nThis forwarded post is not from my DB Channel "
            "or this link is not taken from DB Channel.",
            quote=True,
        )

    base64_string = await encode(f"get-{msg_id * abs(client.db_channel.id)}")
    link = f"https://t.me/{client.username}?start={base64_string}"

    await channel_message.reply_text(
        f"<b>✅ Here is your link</b>\n\n<code>{link}</code>",
        quote=True,
        reply_markup=_share_markup(link),
        disable_web_page_preview=True,
    )


# ═══════════════════════════════════════════════════════════════════════
#  /custom_batch  —  collect multiple messages → one range link
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.private & admin & filters.command("custom_batch"))
async def custom_batch(client: Client, message: Message):
    collected = []
    STOP_KEYBOARD = ReplyKeyboardMarkup([["STOP"]], resize_keyboard=True)

    await message.reply(
        "Send all messages you want to include in this batch.\n\n"
        "Press <b>STOP</b> when you're done.",
        reply_markup=STOP_KEYBOARD,
    )

    while True:
        try:
            user_msg = await client.ask(
                chat_id=message.chat.id,
                text="Waiting for files/messages...\nPress STOP to finish.",
                timeout=60,
            )
        except (asyncio.TimeoutError, TimeoutError):
            break

        if user_msg.text and user_msg.text.strip().upper() == "STOP":
            break

        try:
            sent = await user_msg.copy(
                client.db_channel.id,
                disable_notification=True,
            )
            collected.append(sent.id)
        except FloodWait as e:
            await asyncio.sleep(e.x)
            sent = await user_msg.copy(
                client.db_channel.id,
                disable_notification=True,
            )
            collected.append(sent.id)
        except Exception as e:
            await message.reply(f"❌ Failed to store a message:\n<code>{e}</code>")
            continue

    await message.reply("✅ Batch collection complete.", reply_markup=ReplyKeyboardRemove())

    if not collected:
        await message.reply("❌ No messages were added to batch.")
        return

    start_id = collected[0] * abs(client.db_channel.id)
    end_id = collected[-1] * abs(client.db_channel.id)
    string = f"get-{start_id}-{end_id}"
    base64_string = await encode(string)
    link = f"https://t.me/{client.username}?start={base64_string}"

    await message.reply(
        f"<b>✅ Custom batch link</b>\n\n<code>{link}</code>",
        reply_markup=_share_markup(link),
        disable_web_page_preview=True,
    )


# ═══════════════════════════════════════════════════════════════════════
#  /gl  —  auto-upload + auto-link  (60-second multi-file window)
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.private & admin & filters.command('gl'))
async def gl_command(client: Client, message: Message):
    """
    /gl
      • Sends files within 60s → each file is auto-copied to the DB channel
      • Replies with a link per file as soon as it's uploaded
      • Send /done to finish early, or wait for the 60s timeout
    """
    await message.reply(
        "<b>📤 Sᴇɴᴅ Fɪʟᴇs Nᴏᴡ</b>\n\n"
        "Send one or more files. Each one gets its own link.\n"
        "⏱ You have <b>60 seconds</b>.\n\n"
        "Send <code>/done</code> when finished.",
        quote=True,
    )

    uploaded = 0
    failed = 0
    deadline = time.time() + 60

    while True:
        remaining = deadline - time.time()
        if remaining <= 0:
            break

        # ── wait for next incoming message, bounded by remaining time ──
        try:
            msg = await asyncio.wait_for(
                client.listen(
                    chat_id=message.chat.id,
                    filters=filters.incoming,
                    timeout=remaining,
                ),
                timeout=remaining,
            )
        except (asyncio.TimeoutError, TimeoutError):
            break
        except Exception as e:
            print(f"[gl] listen error: {e}")
            break

        if msg is None:
            break

        # ── /done shortcut ────────────────────────────────────────
        if msg.text and msg.text.strip().lower() == "/done":
            try:
                await msg.delete()
            except Exception:
                pass
            break

        # ── ignore other commands (keep listening) ────────────────
        if msg.text and msg.text.startswith("/"):
            continue

        # ── ignore plain text (no media, no caption) ──────────────
        if msg.text and not msg.media:
            await msg.reply(
                "⚠️ Text ignored — send a file, or /done to finish.",
                quote=True,
            )
            continue

        # ── upload + link ─────────────────────────────────────────
        try:
            link = await _copy_to_db_and_link(client, msg)
        except Exception as e:
            failed += 1
            await msg.reply(f"❌ Failed: <code>{e}</code>", quote=True)
            continue

        await msg.reply(
            f"<b>✅ Uᴘʟᴏᴀᴅᴇᴅ</b>\n\n<code>{link}</code>",
            quote=True,
            reply_markup=_share_markup(link),
            disable_web_page_preview=True,
        )
        uploaded += 1

    # ── summary ───────────────────────────────────────────────────
    summary = "<b>✅ Dᴏɴᴇ</b>\n\n"
    if uploaded:
        summary += f"📤 Uploaded: <b>{uploaded}</b> file(s)\n"
    if failed:
        summary += f"❌ Failed: <b>{failed}</b>\n"
    if not uploaded and not failed:
        summary += "<i>No files received.</i>"

    await message.reply(summary, quote=True)


# ═══════════════════════════════════════════════════════════════════════
#  /gl1  —  auto-upload + auto-link  (exactly one file)
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.private & admin & filters.command('gl1'))
async def gl1_command(client: Client, message: Message):
    """
    /gl1
      • Waits for exactly one file within 60s
      • Auto-copies to DB channel → returns the share link
    """
    await message.reply(
        "<b>📤 Sᴇɴᴅ Oɴᴇ Fɪʟᴇ</b>\n\n⏱ You have <b>60 seconds</b>.",
        quote=True,
    )

    try:
        msg = await client.ask(
            chat_id=message.chat.id,
            text="Waiting...",
            filters=~filters.text,     # only media messages
            timeout=60,
        )
    except (asyncio.TimeoutError, TimeoutError):
        return await message.reply("⌛ Time expired.", quote=True)

    if not msg:
        return await message.reply("⌛ No file received.", quote=True)

    try:
        link = await _copy_to_db_and_link(client, msg)
    except Exception as e:
        return await msg.reply(f"❌ Failed: <code>{e}</code>", quote=True)

    await msg.reply(
        f"<b>✅ Lɪɴᴋ Rᴇᴀᴅʏ</b>\n\n<code>{link}</code>",
        quote=True,
        reply_markup=_share_markup(link),
        disable_web_page_preview=True,
    )
