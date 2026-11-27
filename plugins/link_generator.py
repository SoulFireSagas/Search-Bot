# plugins/link_generator.py
import asyncio
from pyrogram import Client, filters
from pyrogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove,
)
from bot import Bot
from helper_func import encode, get_message_id, admin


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
