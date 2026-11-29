# plugins/fbroadcast.py
import asyncio
from pyrogram import filters
from pyrogram.types import Message
from pyrogram.errors import FloodWait, UserIsBlocked, InputUserDeactivated

from bot import Bot
from config import OWNER_ID, LOGGER
from helper_func import admin


REPLY_ERROR = "<code>Reply to a message to broadcast it to all bots.</code>"


async def _broadcast_one(client, users, broadcast_msg, auto_delete=None):
    """Broadcast to one bot's users. Returns counts (no per-user log)."""
    total = successful = blocked = deleted = failed = 0

    for chat_id in users:
        try:
            sent = await broadcast_msg.copy(chat_id)
            if auto_delete:
                await asyncio.sleep(auto_delete)
                try:
                    await sent.delete()
                except Exception:
                    pass
            successful += 1
        except FloodWait as e:
            await asyncio.sleep(e.x)
            try:
                sent = await broadcast_msg.copy(chat_id)
                if auto_delete:
                    await asyncio.sleep(auto_delete)
                    try:
                        await sent.delete()
                    except Exception:
                        pass
                successful += 1
            except Exception:
                failed += 1
        except UserIsBlocked:
            try:
                await client.db.del_user(chat_id)
            except Exception:
                pass
            blocked += 1
        except InputUserDeactivated:
            try:
                await client.db.del_user(chat_id)
            except Exception:
                pass
            deleted += 1
        except Exception:
            failed += 1
        total += 1

    return {
        "bot_id": client.bot_id,
        "total": total,
        "successful": successful,
        "blocked": blocked,
        "deleted": deleted,
        "failed": failed,
    }


def _format_summary(results, auto_delete=None):
    header = (
        "<b>🌐 Fʙʀᴏᴀᴅᴄᴀsᴛ Cᴏᴍᴘʟᴇᴛᴇᴅ</b>"
        if not auto_delete else
        f"<b>🌐 Fʙʀᴏᴀᴅᴄᴀsᴛ (Aᴜᴛᴏ-Dᴇʟ {auto_delete}s) Cᴏᴍᴘʟᴇᴛᴇᴅ</b>"
    )

    grand_total = sum(r["total"] for r in results)
    grand_ok    = sum(r["successful"] for r in results)
    grand_blk   = sum(r["blocked"] for r in results)
    grand_del   = sum(r["deleted"] for r in results)
    grand_fail  = sum(r["failed"] for r in results)

    body = f"\n\n<b>Oᴠᴇʀᴀʟʟ</b>\n"
    body += f"• Total: <code>{grand_total}</code>\n"
    body += f"• ✅ Sent: <code>{grand_ok}</code>\n"
    body += f"• 🚫 Blocked: <code>{grand_blk}</code>\n"
    body += f"• 🗑 Deleted: <code>{grand_del}</code>\n"
    body += f"• ❌ Failed: <code>{grand_fail}</code>"

    per_bot = "\n\n<b>Pᴇʀ-Bᴏᴛ</b>\n"
    for r in results:
        per_bot += (
            f"• <b>{r['bot_id']}</b>: "
            f"<code>{r['successful']}</code> ✅ / "
            f"<code>{r['blocked']}</code> 🚫 / "
            f"<code>{r['deleted']}</code> 🗑 / "
            f"<code>{r['failed']}</code> ❌\n"
        )

    return header + body + per_bot


async def _run_fbroadcast(client, message, broadcast_msg, auto_delete=None):
    """Loop over ALL running bots, broadcast, send summary."""
    all_clients = client._all_clients  # set by main.py after start

    pls_wait = await message.reply(
        f"<i>🌐 Fʙʀᴏᴀᴅᴄᴀsᴛ ᴘʀᴏᴄᴇꜱꜱɪɴɢ "
        f"({len(all_clients)} bot(s))...</i>"
    )

    results = []
    for b in all_clients:
        try:
            users = await b.db.full_userbase()
        except Exception as e:
            results.append({
                "bot_id": b.bot_id, "total": 0, "successful": 0,
                "blocked": 0, "deleted": 0, "failed": 0,
            })
            continue

        res = await _broadcast_one(b, users, broadcast_msg, auto_delete)
        results.append(res)

    # single log line per bot — no per-user spam
    for r in results:
        LOGGER(__name__).info(
            f"[fbroadcast] {r['bot_id']}: "
            f"{r['successful']} ok, {r['blocked']} blocked, "
            f"{r['deleted']} deleted, {r['failed']} failed"
        )

    await pls_wait.edit(_format_summary(results, auto_delete))


# ═══════════════════════════════════════════════════════════════════════
#  /fbroadcast  —  broadcast to ALL bots' users
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.private & filters.command('fbroadcast') & admin)
async def fbroadcast(client: Bot, message: Message):
    if message.from_user.id != OWNER_ID:
        return await message.reply("⛔ Owner only.")

    if not message.reply_to_message:
        return await message.reply(REPLY_ERROR)

    await _run_fbroadcast(client, message, message.reply_to_message)


# ═══════════════════════════════════════════════════════════════════════
#  /fdbroadcast  —  broadcast to ALL bots' users with auto-delete
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.private & filters.command('fdbroadcast') & admin)
async def fdbroadcast(client: Bot, message: Message):
    if message.from_user.id != OWNER_ID:
        return await message.reply("⛔ Owner only.")

    if not message.reply_to_message:
        return await message.reply(REPLY_ERROR)

    try:
        duration = int(message.command[1])
        if duration < 5:
            return await message.reply("❌ Minimum auto-delete is <b>5s</b>.")
    except (IndexError, ValueError):
        return await message.reply(
            "Usᴀɢᴇ: <code>/fdbroadcast 300</code> "
            "(reply to a message — 300 = seconds until auto-delete)"
        )

    await _run_fbroadcast(client, message, message.reply_to_message, auto_delete=duration)
