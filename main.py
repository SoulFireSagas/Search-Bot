# main.py
import signal
import asyncio
from aiohttp import web
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from pyrogram.errors import FloodWait

from config import BOTS, PORT, REQUIRED_SETTINGS, LOGGER
from bot import Bot
from database.mongo import get_client, close_client
from web.route import routes
from helper_func import flood_wait


_log = LOGGER("main")
Bot._ALL_BOTS = []


def _listen_port() -> int:
    try:
        val = int(str(PORT).strip())
        return val if val > 0 else 8080
    except (TypeError, ValueError):
        return 8080


async def _autodel_worker(bots: list[Bot], stop_event: asyncio.Event):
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
                            try:
                                await b.db.add_autodel(chat_id, msg_ids, 60)
                            except Exception:
                                pass
                    except Exception:
                        try:
                            await b.db.add_autodel(chat_id, msg_ids, 60)
                        except Exception:
                            pass
            except Exception as e:
                _log.warning(f"[{b.bot_id}] autodel tick error: {e}")


async def _start_one_bot(cfg: dict):
    bot_id = cfg["bot_id"]
    token = cfg.get("token", "").strip()
    if not token:
        _log.warning(f"[{bot_id}] Skipping: no token.")
        return None
    client = Bot(token=token, channel_id=cfg.get("channel_id", 0), bot_id=bot_id)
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
        _log.error(f"Missing required env: {', '.join(missing)}")
        return
    if not BOTS:
        _log.error("No bots configured (TG_BOT_TOKEN_1).")
        return
    get_client()

    started_bots = []
    for cfg in BOTS:
        b = await _start_one_bot(cfg)
        if b is not None:
            started_bots.append(b)
    if not started_bots:
        _log.error("No bots started. Exiting.")
        close_client()
        return
    Bot._ALL_BOTS = started_bots

    port = _listen_port()
    app = web.Application()
    app.add_routes(routes)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    _log.info(f"HTTP on 0.0.0.0:{port}")

    scheduler = AsyncIOScheduler()
    scheduler.start()

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    tasks = [asyncio.create_task(_autodel_worker(started_bots, stop_event))]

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
