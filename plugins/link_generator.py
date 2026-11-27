# plugins/link_generator.py
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
from bot import Bot
from helper_func import encode, get_message_id, admin
import time
from pyrogram.errors import FloodWait




# ═══════════════════════════════════════════════════════════════════════
#  /gl  —  Auto-upload + auto-link (60-second window)
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.private & admin & filters.command('gl'))
async def gl_command(client: Client, message: Message):
    """
    /gl  — Admin sends files within 60s; each file is auto-copied
    to the DB channel and a share link is returned immediately.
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

    while time.time() < deadline:
        remaining = deadline - time.time()
        if remaining <= 0:
            break

        try:
            # Wait for next message, but not past the 60s deadline
            msg = await asyncio.wait_for(client.listen(chat_id=message.chat.id, filters=filters.incoming, timeout=remaining),timeout=remaining)
        except asyncio.TimeoutError:
            break
        except Exception as e:
            print(f"[gl] listen error: {e}")
            break

        if msg is None:
            break

        # ── /done shortcut ─────────────────────────────────────
        if msg.text and msg.text.strip().lower() == "/done":
            try: await msg.delete()
            except: pass
            break

        # ── Ignore other commands (keep listening) ─────────────
        if msg.text and msg.text.startswith("/"):
            continue

        # ── Anything else = a file to upload ───────────────────
        try:
            post = await msg.copy(chat_id=client.db_channel.id, disable_notification=True,)
        except FloodWait as e:
            await asyncio.sleep(e.x)
            try:
                post = await msg.copy(chat_id=client.db_channel.id, disable_notification=True,)
            except Exception as e2:
                failed += 1
                await msg.reply(f"❌ Failed: <code>{e2}</code>", quote=True)
                continue
        except Exception as e:
            failed += 1
            await msg.reply(f"❌ Failed: <code>{e}</code>", quote=True)
            continue

        # ── Build link ─────────────────────────────────────────
        converted_id = post.id * abs(client.db_channel.id)
        base64_string = await encode(f"get-{converted_id}")
        link = f"https://t.me/{client.username}?start={base64_string}"

        await msg.reply(f"<b>✅ Uᴘʟᴏᴀᴅᴇᴅ</b>\n\n<code>{link}</code>",quote=True,reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔁 Share URL", url=f"https://telegram.me/share/url?url={link}")]]),disable_web_page_preview=True,)
        uploaded += 1

    # ── Final summary ──────────────────────────────────────────
    summary = f"<b>✅ Dᴏɴᴇ</b>\n\n"
    if uploaded:
        summary += f"📤 Uploaded: <b>{uploaded}</b> file(s)\n"
    if failed:
        summary += f"❌ Failed: <b>{failed}</b>\n"
    if not uploaded and not failed:
        summary += "<i>No files received.</i>"

    await message.reply(summary, quote=True)
    

@Bot.on_message(filters.private & admin & filters.command('batch'))
async def batch(client: Client, message: Message):
    while True:
        try:
            first = await client.ask(
                text="Forward the First Message from DB Channel (with Quotes)..\n\nor Send the DB Channel Post Link",
                chat_id=message.from_user.id,
                filters=(filters.forwarded | (filters.text & ~filters.forwarded)),
                timeout=60,
            )
        except: return
        f = await get_message_id(client, first)
        if f: break
        await first.reply("❌ Error — not from DB Channel.", quote=True)

    while True:
        try:
            second = await client.ask(
                text="Forward the Last Message from DB Channel (with Quotes)..\nor Send the DB Channel Post link",
                chat_id=message.from_user.id,
                filters=(filters.forwarded | (filters.text & ~filters.forwarded)),
                timeout=60,
            )
        except: return
        s = await get_message_id(client, second)
        if s: break
        await second.reply("❌ Error — not from DB Channel.", quote=True)

    string = f"get-{f * abs(client.db_channel.id)}-{s * abs(client.db_channel.id)}"
    b64 = await encode(string)
    link = f"https://t.me/{client.username}?start={b64}"
    markup = InlineKeyboardMarkup([[InlineKeyboardButton("🔁 Share URL",
        url=f"https://telegram.me/share/url?url={link}")]])
    await second.reply_text(f"<b>Here is your link</b>\n\n{link}",
                            quote=True, reply_markup=markup)


@Bot.on_message(filters.private & admin & filters.command('genlink'))
async def link_generator(client: Client, message: Message):
    while True:
        try:
            m = await client.ask(
                text="Forward Message from DB Channel (with Quotes)..\nor Send the DB Channel Post link",
                chat_id=message.from_user.id,
                filters=(filters.forwarded | (filters.text & ~filters.forwarded)),
                timeout=60,
            )
        except: return
        mid = await get_message_id(client, m)
        if mid: break
        await m.reply("❌ Error — not from DB Channel.", quote=True)

    b64 = await encode(f"get-{mid * abs(client.db_channel.id)}")
    link = f"https://t.me/{client.username}?start={b64}"
    markup = InlineKeyboardMarkup([[InlineKeyboardButton("🔁 Share URL",
        url=f"https://telegram.me/share/url?url={link}")]])
    await m.reply_text(f"<b>Here is your link</b>\n\n{link}",
                       quote=True, reply_markup=markup)


@Bot.on_message(filters.private & admin & filters.command("custom_batch"))
async def custom_batch(client: Client, message: Message):
    collected = []
    STOP = ReplyKeyboardMarkup([["STOP"]], resize_keyboard=True)
    await message.reply(
        "Send all messages you want in this batch.\n\nPress STOP when done.",
        reply_markup=STOP,
    )

    while True:
        try:
            um = await client.ask(
                chat_id=message.chat.id,
                text="Waiting for files/messages...\nPress STOP to finish.",
                timeout=60,
            )
        except asyncio.TimeoutError:
            break
        if um.text and um.text.strip().upper() == "STOP":
            break
        try:
            sent = await um.copy(client.db_channel.id, disable_notification=True)
            collected.append(sent.id)
        except Exception as e:
            await message.reply(f"❌ Failed to store:\n<code>{e}</code>")
            continue

    await message.reply("✅ Collection complete.", reply_markup=ReplyKeyboardRemove())

    if not collected:
        await message.reply("❌ Nothing collected.")
        return

    start_id = collected[0] * abs(client.db_channel.id)
    end_id = collected[-1] * abs(client.db_channel.id)
    b64 = await encode(f"get-{start_id}-{end_id}")
    link = f"https://t.me/{client.username}?start={b64}"
    markup = InlineKeyboardMarkup([[InlineKeyboardButton("🔁 Share URL",
        url=f"https://telegram.me/share/url?url={link}")]])
    await message.reply(f"<b>Custom batch link:</b>\n\n{link}", reply_markup=markup)
