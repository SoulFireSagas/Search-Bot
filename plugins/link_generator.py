# plugins/link_generator.py
import asyncio
import time

from pyrogram import filters
from pyrogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton,
)
from pyrogram.errors import FloodWait

from bot import Bot
from helper_func import encode, get_message_id, admin, flood_wait
from plugins.waiter import wait_for, NOT_COMMAND, DONE

# a valid answer = a forwarded post, or plain text that is not a command (a link)
_ANSWER = filters.forwarded | (filters.text & NOT_COMMAND)

_BAD_POST = (
    "❌ Error\n\nThis forwarded post is not from my DB Channel "
    "or this link is not taken from DB Channel."
)


# ═══════════════════════════════════════════════════════════════════════
#  SHARED HELPERS
# ═══════════════════════════════════════════════════════════════════════
def _done_kb() -> InlineKeyboardMarkup:
    """The one 'Done' button used by /custom_batch and /gl (handled in cbb.py)."""
    return InlineKeyboardMarkup([[InlineKeyboardButton("✅ Done", callback_data="batch_done")]])


async def _close_prompt(prompt: Message):
    """Remove the Done button once the flow is over."""
    try:
        await prompt.edit_reply_markup(None)
    except Exception:
        pass


def _share_markup(link: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🔁 Share URL", url=f"https://telegram.me/share/url?url={link}")
    ]])


async def _make_link(client, *msg_ids: int) -> str:
    """1 id -> single link, 2 ids -> range link."""
    mult = abs(client.db_channel.id)
    payload = "get-" + "-".join(str(i * mult) for i in msg_ids)
    return f"https://t.me/{client.username}?start={await encode(payload)}"


async def _send_link(target: Message, link: str, title="✅ Here is your link", **kw):
    return await target.reply_text(
        f"<b>{title}</b>\n\n<code>{link}</code>",
        reply_markup=_share_markup(link),
        disable_web_page_preview=True,
        **kw,
    )


async def _copy_to_db(client, msg: Message) -> Message:
    """Silent copy into the DB channel, retrying once on FloodWait."""
    for attempt in (1, 2):
        try:
            return await msg.copy(chat_id=client.db_channel.id, disable_notification=True)
        except FloodWait as e:
            if attempt == 2:
                raise
            await asyncio.sleep(flood_wait(e))


async def _ask_db_post(client, message: Message, prompt: str):
    """Ask until the admin sends a valid DB-channel post. -> (answer_msg, msg_id) or (None, None)."""
    uid, cid = message.from_user.id, message.chat.id
    while True:
        ans = await wait_for(client, cid, uid, _ANSWER, timeout=60, prompt=prompt)
        if ans is None:
            return None, None
        msg_id = await get_message_id(client, ans)
        if msg_id:
            return ans, msg_id
        await ans.reply(_BAD_POST, quote=True)
        prompt = None  # don't resend the prompt, just wait again


# ═══════════════════════════════════════════════════════════════════════
#  /batch  /genlink
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.private & admin & filters.command("batch"))
async def batch(client, message: Message):
    _, first = await _ask_db_post(
        client, message,
        "Forward the <b>First</b> Message from the DB Channel (with Quotes)..\n\n"
        "or Send the DB Channel Post Link")
    if not first:
        return
    last_msg, last = await _ask_db_post(
        client, message,
        "Forward the <b>Last</b> Message from the DB Channel (with Quotes)..\n\n"
        "or Send the DB Channel Post Link")
    if not last:
        return
    await _send_link(last_msg, await _make_link(client, first, last), quote=True)


@Bot.on_message(filters.private & admin & filters.command("genlink"))
async def link_generator(client, message: Message):
    ans, msg_id = await _ask_db_post(
        client, message,
        "Forward a Message from the DB Channel (with Quotes)..\n\n"
        "or Send the DB Channel Post Link")
    if not msg_id:
        return
    await _send_link(ans, await _make_link(client, msg_id), quote=True)


# ═══════════════════════════════════════════════════════════════════════
#  /custom_batch
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.private & admin & filters.command("custom_batch"))
async def custom_batch(client, message: Message):
    uid, cid = message.from_user.id, message.chat.id
    prompt = await message.reply(
        "Send all messages you want to include in this batch.\n\n"
        "Tap <b>Done</b> when you're finished.",
        reply_markup=_done_kb(),
    )

    collected = []
    while True:
        msg = await wait_for(client, cid, uid, NOT_COMMAND, timeout=60, allow_done=True)
        if msg is None or msg is DONE:
            break
        try:
            collected.append((await _copy_to_db(client, msg)).id)
        except Exception as e:
            await message.reply(f"❌ Failed to store a message:\n<code>{e}</code>")

    await _close_prompt(prompt)
    await message.reply("✅ Batch collection complete.")
    if not collected:
        return await message.reply("❌ No messages were added to batch.")

    link = await _make_link(client, collected[0], collected[-1])
    await _send_link(message, link, "✅ Custom batch link")


# ═══════════════════════════════════════════════════════════════════════
#  /gl (many files, 60 s window)   /gl1 (exactly one file)
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.private & admin & filters.command("gl"))
async def gl_command(client, message: Message):
    uid, cid = message.from_user.id, message.chat.id
    prompt = await message.reply(
        "<b>📤 Sᴇɴᴅ Fɪʟᴇs Nᴏᴡ</b>\n\n"
        "Send one or more files. Each one gets its own link.\n"
        "⏱ You have <b>60 seconds</b>.\n\nTap <b>Done</b> when finished.",
        quote=True,
        reply_markup=_done_kb(),
    )

    uploaded = failed = 0
    deadline = time.time() + 60
    while (remaining := deadline - time.time()) > 0:
        msg = await wait_for(client, cid, uid, filters.incoming,
                             timeout=remaining, allow_done=True)
        if msg is None or msg is DONE:
            break
        if msg.text and msg.text.startswith("/"):
            continue
        if msg.text and not msg.media:
            await msg.reply("⚠️ Text ignored — send a file, or tap Done to finish.", quote=True)
            continue
        try:
            post = await _copy_to_db(client, msg)
            await _send_link(msg, await _make_link(client, post.id), "✅ Uᴘʟᴏᴀᴅᴇᴅ", quote=True)
            uploaded += 1
        except Exception as e:
            failed += 1
            await msg.reply(f"❌ Failed: <code>{e}</code>", quote=True)

    await _close_prompt(prompt)
    summary = "<b>✅ Dᴏɴᴇ</b>\n\n"
    if uploaded:
        summary += f"📤 Uploaded: <b>{uploaded}</b> file(s)\n"
    if failed:
        summary += f"❌ Failed: <b>{failed}</b>\n"
    if not (uploaded or failed):
        summary += "<i>No files received.</i>"
    await message.reply(summary, quote=True)


@Bot.on_message(filters.private & admin & filters.command("gl1"))
async def gl1_command(client, message: Message):
    await message.reply("<b>📤 Sᴇɴᴅ Oɴᴇ Fɪʟᴇ</b>\n\n⏱ You have <b>60 seconds</b>.", quote=True)

    msg = await wait_for(client, message.chat.id, message.from_user.id,
                         filters.incoming & ~filters.text, timeout=60)
    if msg is None:
        return await message.reply("⌛ Time expired.", quote=True)

    try:
        post = await _copy_to_db(client, msg)
    except Exception as e:
        return await msg.reply(f"❌ Failed: <code>{e}</code>", quote=True)
    await _send_link(msg, await _make_link(client, post.id), "✅ Lɪɴᴋ Rᴇᴀᴅʏ", quote=True)
