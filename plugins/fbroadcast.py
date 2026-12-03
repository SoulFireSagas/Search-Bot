# plugins/fbroadcast.py
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.errors import FloodWait, InputUserDeactivated, UserIsBlocked

from bot import Bot
from database.database import get_db
from helper_func import admin, parse_duration, get_exp_time, flood_wait


def _active_bots(client: Bot) -> list[Bot]:
    """
    H3 FIX: use the live bots registry populated by main.py instead of
    Client.clients (which is not part of the public pyrofork API).
    Falls back to [client] if the registry is empty (e.g. standalone run).
    """
    registry = getattr(Bot, "_ALL_BOTS", None) or []
    if not registry:
        return [client]
    found: list[Bot] = []
    seen = set()
    for b in registry:
        bid = getattr(b, "bot_id", None)
        if bid and bid not in seen:
            seen.add(bid)
            found.append(b)
    if getattr(client, "bot_id", None) not in seen:
        found.insert(0, client)
    return found


async def _broadcast_on_bot(
    target_bot: Bot,
    reply_msg: Message,
    auto_delete_sec: int = 0,
) -> dict:
    db = get_db(target_bot.bot_id)
    users = await db.full_userbase()
    protect = await db.get_protect_content()

    sent_ok = 0
    blocked = 0
    deleted = 0
    failed = 0

    for uid in users:
        try:
            copied = await reply_msg.copy(
                chat_id=uid,
                protect_content=protect,
            )
            if auto_delete_sec > 0 and copied:
                await db.add_autodel(uid, [copied.id], auto_delete_sec)
            sent_ok += 1
        except FloodWait as e:
            await asyncio.sleep(flood_wait(e))
            try:
                copied = await reply_msg.copy(
                    chat_id=uid,
                    protect_content=protect,
                )
                if auto_delete_sec > 0 and copied:
                    await db.add_autodel(uid, [copied.id], auto_delete_sec)
                sent_ok += 1
            except UserIsBlocked:
                await db.del_user(uid)
                blocked += 1
            except InputUserDeactivated:
                await db.del_user(uid)
                deleted += 1
            except Exception:
                failed += 1
        except UserIsBlocked:
            await db.del_user(uid)
            blocked += 1
        except InputUserDeactivated:
            await db.del_user(uid)
            deleted += 1
        except Exception:
            failed += 1

        await asyncio.sleep(0.05)

    return {
        "bot_id": target_bot.bot_id,
        "username": getattr(target_bot, "username", target_bot.bot_id),
        "total": len(users),
        "sent": sent_ok,
        "blocked": blocked,
        "deleted": deleted,
        "failed": failed,
    }


async def _run_fleet_broadcast(
    client: Bot,
    message: Message,
    reply_msg: Message,
    auto_delete_sec: int = 0,
):
    bots = _active_bots(client)
    if not bots:
        return await message.reply_text(
            "<b>❌ No active bots found.</b>", quote=True,
        )

    status = await message.reply_text(
        f"<b>🌐 Fleet Broadcast Started</b>\n"
        f"Active bots: <code>{len(bots)}</code>",
        quote=True,
    )

    summaries = []
    for b in bots:
        try:
            res = await _broadcast_on_bot(b, reply_msg, auto_delete_sec=auto_delete_sec)
            summaries.append(
                f"• <b>@{res['username']}</b> (<code>{res['bot_id']}</code>): "
                f"<code>{res['sent']}/{res['total']}</code> sent "
                f"(blk: {res['blocked']}, del: {res['deleted']}, err: {res['failed']})"
            )
        except Exception as e:
            summaries.append(
                f"• <code>{b.bot_id}</code>: error <code>{e}</code>"
            )

        try:
            await status.edit_text(
                f"<b>🌐 Fleet Broadcast Progress</b>\n\n" + "\n".join(summaries)
            )
        except Exception:
            pass

    ad_line = (
        f"\n\n<b>Auto-Delete:</b> <code>{get_exp_time(auto_delete_sec)}</code> (persisted)"
        if auto_delete_sec > 0 else ""
    )
    await status.edit_text(
        f"<b>✅ Fleet Broadcast Complete</b>\n\n"
        + "\n".join(summaries)
        + ad_line
    )


@Bot.on_message(filters.command("fbroadcast") & filters.private & admin)
async def fbroadcast_cmd(client: Bot, message: Message):
    if not message.reply_to_message:
        return await message.reply_text(
            "<b>❌ Reply to a message to broadcast across all bots.</b>",
            quote=True,
        )
    await _run_fleet_broadcast(
        client, message, message.reply_to_message, auto_delete_sec=0,
    )


@Bot.on_message(filters.command("fdbroadcast") & filters.private & admin)
async def fdbroadcast_cmd(client: Bot, message: Message):
    if not message.reply_to_message:
        return await message.reply_text(
            "<b>❌ Reply to a message and pass seconds/duration.</b>\n"
            "Example: <code>/fdbroadcast 300</code>",
            quote=True,
        )
    sec = parse_duration(message.command[1]) if len(message.command) > 1 else None
    if sec is None or sec <= 0:
        return await message.reply_text(
            "<b>❌ Invalid duration.</b> Use a positive number of seconds.",
            quote=True,
        )
    await _run_fleet_broadcast(
        client, message, message.reply_to_message, auto_delete_sec=int(sec),
    )
