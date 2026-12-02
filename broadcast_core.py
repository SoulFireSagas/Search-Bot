# broadcast_core.py
# Shared broadcast engine: bounded concurrency, FloodWait-safe,
# and persisted auto-delete support via client.db.add_autodel.
import asyncio

from pyrogram.errors import FloodWait, UserIsBlocked, InputUserDeactivated

from helper_func import flood_wait

CONCURRENCY = 8      # parallel sends per bot (keep low on 0.1 vCPU)
SEND_DELAY  = 0.05   # pause after each send inside a worker

_tasks = set()


def spawn(coro):
    """Run a coroutine in the background and keep a reference to it."""
    t = asyncio.create_task(coro)
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)
    return t


async def run_broadcast(client, users, send, auto_delete=None):
    """
    client      : the bot that sends (used for db cleanup + persisted auto-delete)
    users       : list of chat ids
    send(chat_id): coroutine returning the sent Message (or None)
    auto_delete : optional delay in seconds (persisted to MongoDB via add_autodel)
    Returns dict: total / successful / blocked / deleted / failed
    """
    stats = {"total": 0, "successful": 0, "blocked": 0, "deleted": 0, "failed": 0}
    queue = asyncio.Queue()
    for u in users:
        queue.put_nowait(u)

    delay_sec = int(auto_delete or 0)

    async def worker():
        while True:
            try:
                chat_id = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            stats["total"] += 1
            for attempt in range(2):
                try:
                    sent = await send(chat_id)
                    stats["successful"] += 1
                    if delay_sec > 0 and sent is not None and hasattr(client, "db"):
                        try:
                            await client.db.add_autodel(chat_id, [sent.id], delay_sec)
                        except Exception:
                            pass
                    break
                except FloodWait as e:
                    await asyncio.sleep(flood_wait(e) + 1)
                    if attempt == 1:
                        stats["failed"] += 1
                except UserIsBlocked:
                    try:
                        await client.db.del_user(chat_id)
                    except Exception:
                        pass
                    stats["blocked"] += 1
                    break
                except InputUserDeactivated:
                    try:
                        await client.db.del_user(chat_id)
                    except Exception:
                        pass
                    stats["deleted"] += 1
                    break
                except Exception as e:
                    print(f"[{getattr(client, 'bot_id', 'bot')}] broadcast failed for {chat_id}: {e}")
                    stats["failed"] += 1
                    break
            await asyncio.sleep(SEND_DELAY)

    await asyncio.gather(*[worker() for _ in range(CONCURRENCY)])
    return stats
