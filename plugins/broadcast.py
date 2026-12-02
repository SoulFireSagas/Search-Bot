# plugins/broadcast.py
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.errors import FloodWait, InputUserDeactivated, UserIsBlocked

from bot import Bot
from helper_func import admin, parse_duration, get_exp_time, flood_wait


def _parse_delay_arg(message: Message) -> int | None:
    if len(message.command) < 2:
        return None
    sec = parse_duration(message.command[1])
    if sec is None or sec <= 0:
        return None
    return int(sec)


async def _run_single_bot_broadcast(
    client: Bot,
    admin_message: Message,
    reply_msg: Message,
    auto_delete_sec: int = 0,
    pin_msg: bool = False,
):
    users = await client.db.full_userbase()
    protect = await client.db.get_protect_content()

    total = len(users)
    successful = 0
    blocked = 0
    deleted = 0
    unsuccessful = 0

    status = await admin_message.reply_text(
        f"<b>📣 Broadcasting ({client.bot_id})...</b>\n"
        f"Total users: <code>{total}</code>",
        quote=True,
    )

    for idx, uid in enumerate(users, 1):
        try:
            copied = await reply_msg.copy(
                chat_id=uid,
                protect_content=protect,
            )
            if pin_msg and copied:
                try:
                    await client.pin_chat_message(
                        chat_id=uid,
                        message_id=copied.id,
                        both_sides=True,
                    )
                except Exception:
                    try:
                        await client.pin_chat_message(
                            chat_id=uid,
                            message_id=copied.id,
                        )
                    except Exception:
                        pass

            if auto_delete_sec > 0 and copied:
                await client.db.add_autodel(uid, [copied.id], auto_delete_sec)

            successful += 1
        except FloodWait as e:
            await asyncio.sleep(flood_wait(e))
            try:
                copied = await reply_msg.copy(
                    chat_id=uid,
                    protect_content=protect,
                )
                if auto_delete_sec > 0 and copied:
                    await client.db.add_autodel(uid, [copied.id], auto_delete_sec)
                successful += 1
            except UserIsBlocked:
                await client.db.del_user(uid)
                blocked += 1
            except InputUserDeactivated:
                await client.db.del_user(uid)
                deleted += 1
            except Exception:
                unsuccessful += 1
        except UserIsBlocked:
            await client.db.del_user(uid)
            blocked += 1
        except InputUserDeactivated:
            await client.db.del_user(uid)
            deleted += 1
        except Exception:
            unsuccessful += 1

        if idx % 25 == 0 or idx == total:
            try:
                await status.edit_text(
                    f"<b>📣 Broadcasting ({client.bot_id})...</b>\n\n"
                    f"• Progress: <code>{idx}/{total}</code>\n"
                    f"• Sent: <code>{successful}</code>\n"
                    f"• Blocked: <code>{blocked}</code>\n"
                    f"• Deleted: <code>{deleted}</code>\n"
                    f"• Failed: <code>{unsuccessful}</code>"
                )
            except Exception:
                pass

        await asyncio.sleep(0.05)

    ad_line = (
        f"\n• Auto-Delete: <code>{get_exp_time(auto_delete_sec)}</code> (persisted)"
        if auto_delete_sec > 0 else ""
    )
    pin_line = "\n• Pinned: <code>Yes</code>" if pin_msg else ""

    await status.edit_text(
        f"<b>✅ Broadcast Completed ({client.bot_id})</b>\n\n"
        f"• Total Users: <code>{total}</code>\n"
        f"• Successful: <code>{successful}</code>\n"
        f"• Blocked Users Removed: <code>{blocked}</code>\n"
        f"• Deleted Accounts Removed: <code>{deleted}</code>\n"
        f"• Unsuccessful: <code>{unsuccessful}</code>"
        f"{ad_line}{pin_line}"
    )


@Bot.on_message(filters.command("broadcast") & filters.private & admin)
async def broadcast_cmd(client: Bot, message: Message):
    if not message.reply_to_message:
        return await message.reply_text(
            "<b>❌ Reply to a message to broadcast it.</b>",
            quote=True,
        )
    await _run_single_bot_broadcast(
        client, message, message.reply_to_message,
        auto_delete_sec=0, pin_msg=False,
    )


@Bot.on_message(filters.command("dbroadcast") & filters.private & admin)
async def dbroadcast_cmd(client: Bot, message: Message):
    if not message.reply_to_message:
        return await message.reply_text(
            "<b>❌ Reply to a message and pass seconds/duration.</b>\n"
            "Example: <code>/dbroadcast 60</code> or <code>/dbroadcast 10m</code>",
            quote=True,
        )
    delay = _parse_delay_arg(message)
    if delay is None:
        return await message.reply_text(
            "<b>❌ Invalid duration.</b> Use a positive number of seconds (e.g. <code>/dbroadcast 120</code>).",
            quote=True,
        )
    await _run_single_bot_broadcast(
        client, message, message.reply_to_message,
        auto_delete_sec=delay, pin_msg=False,
    )


@Bot.on_message(filters.command("pbroadcast") & filters.private & admin)
async def pbroadcast_cmd(client: Bot, message: Message):
    if not message.reply_to_message:
        return await message.reply_text(
            "<b>❌ Reply to a message to broadcast and pin it.</b>",
            quote=True,
        )
    await _run_single_bot_broadcast(
        client, message, message.reply_to_message,
        auto_delete_sec=0, pin_msg=True,
    )
