# main.py
import signal
import asyncio
import aiohttp
from aiohttp import web
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from pyrogram.errors import FloodWait

from config import BOTS, PORT, REQUIRED_SETTINGS, LOGGER#, PING_URL
from bot import Bot
from database.mongo import get_client, close_client
from web.route import routes
from helper_func import flood_wait


_log = LOGGER("main")

# H3: a process-wide reference to every running Bot so /fbroadcast works
Bot._ALL_BOTS = []


def _listen_port() -> int:
    try:
        val = int(str(PORT).strip())
        return val if val > 0 else 8080
    except (TypeError, ValueError):
        return 8080


async def _autodel_worker(bots: list[Bot], stop_event: asyncio.Event):
    """Processes persisted auto-delete batches across active bots every 5s."""
    while not stop_event.is_set():
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=5)
            break
        except asyncio.TimeoutError:
            pass

        for b in bots:
            if stop_event.is_set():
                break
            try:
                due_batches = await b.db.pop_due_autodel(limit=50)
                for batch in due_batches:
                    chat_id = batch.get("chat_id")
                    msg_ids = batch.get("ids") or []
                    if not chat_id or not msg_ids:
                        continue
                    try:
                        await b.delete_messages(chat_id=chat_id, message_ids=msg_ids)
                    except FloodWait as e:
                        await asyncio.sleep(flood_wait(e))
                        try:
                            await b.delete_messages(chat_id=chat_id, message_ids=msg_ids)
                        except Exception:
                            # M1 FIX: re-queue a failure instead of dropping it forever
                            try:
                                delay = 60
                                await b.db.add_autodel(chat_id, msg_ids, delay)
                            except Exception:
                                pass
                    except Exception:
                        # M1 FIX: re-queue non-FloodWait failures too
                        try:
                            delay = 60
                            await b.db.add_autodel(chat_id, msg_ids, delay)
                        except Exception:
                            pass
            except Exception as e:
                _log.warning(f"[{b.bot_id}] autodel tick error: {e}")


#async def _ping_worker(stop_event: asyncio.Event):
#    """M4: keeps free hosts awake by pinging PING_URL every 4 minutes."""
#    if not PING_URL:
#        return
#    async with aiohttp.ClientSession() as session:
#        while not stop_event.is_set():
#            try:
#                async with session.get(
#                    PING_URL, timeout=aiohttp.ClientTimeout(total=15)
#                ) as resp:
#                    _log.info(f"ping {PING_URL} -> {resp.status}")
#            except Exception as e:
#                _log.warning(f"ping error: {e}")
#            try:
#                await asyncio.wait_for(stop_event.wait(), timeout=240)
#            except asyncio.TimeoutError:
#                pass


async def _premium_cleanup_worker(bots: list[Bot], stop_event: asyncio.Event):
    """M5: removes expired premium rows every 30 minutes."""
    while not stop_event.is_set():
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=1800)
            break
        except asyncio.TimeoutError:
            pass
        for b in bots:
            try:
                await b.prem.remove_expired_users()
            except Exception as e:
                _log.warning(f"[{b.bot_id}] premium cleanup error: {e}")


async def _start_one_bot(cfg: dict) -> Bot | None:
    bot_id = cfg["bot_id"]
    token = cfg.get("token", "").strip()
    channel_id = cfg.get("channel_id", 0)

    if not token or not channel_id:
        _log.warning(
            f"[{bot_id}] Skipping incomplete bot config "
            f"(token set: {bool(token)}, channel_id: {channel_id})."
        )
        return None

    client = Bot(token=token, channel_id=channel_id, bot_id=bot_id)
    try:
        await client.start()
        return client
    except Exception as e:
        _log.error(f"[{bot_id}] Failed to start: {e}")
        try:
            await client.stop()
        except Exception:
            pass
        return None


async def main():
    missing = [k for k, v in REQUIRED_SETTINGS.items() if not v]
    if missing:
        _log.error(f"Missing required environment variables: {', '.join(missing)}")
        return

    if not BOTS:
        _log.error("No bots configured (set TG_BOT_TOKEN_1 and CHANNEL_ID_1).")
        return

    # Shared Mongo client check
    get_client()

    started_bots: list[Bot] = []
    for cfg in BOTS:
        bot_inst = await _start_one_bot(cfg)
        if bot_inst is not None:
            started_bots.append(bot_inst)

    if not started_bots:
        _log.error("No bots started successfully. Exiting.")
        close_client()
        return

    # H3: publish the registry so /fbroadcast can see every running bot
    Bot._ALL_BOTS = started_bots

    # Start HTTP health server
    port = _listen_port()
    app = web.Application()
    app.add_routes(routes)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    _log.info(f"HTTP server listening on 0.0.0.0:{port}")

    # Scheduler for anything that wants it (premium cleanup also runs as a task)
    scheduler = AsyncIOScheduler()
    scheduler.start()

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    tasks = [
        asyncio.create_task(_autodel_worker(started_bots, stop_event)),
        asyncio.create_task(_premium_cleanup_worker(started_bots, stop_event)),
        #asyncio.create_task(_ping_worker(stop_event)),
    ]

    try:
        await stop_event.wait()
    finally:
        _log.info("Shutting down...")
        stop_event.set()

        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

        try:
            scheduler.shutdown(wait=False)
        except Exception:
            pass

        for b in started_bots:
            try:
                await b.stop()
            except Exception as e:
                _log.warning(f"[{b.bot_id}] stop error: {e}")

        try:
            await runner.cleanup()
        except Exception:
            pass

        Bot._ALL_BOTS = []
        close_client()
        _log.info("Shutdown complete.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
