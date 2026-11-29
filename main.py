# main.py
import asyncio
import pyrogram.utils
from aiohttp import web
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import BOTS, PORT, LOGGER
from bot import Bot
from web import web_server


# ═══════════════════════════════════════════════════════════════════════
#  Compute MIN_CHANNEL_ID from the most-negative channel across all bots
#  Must be set BEFORE any Client is instantiated.
# ═══════════════════════════════════════════════════════════════════════
_min_channel = min(
    (cfg["channel_id"] for cfg in BOTS if cfg.get("channel_id")),
    default=0,
)
if _min_channel < 0:
    pyrogram.utils.MIN_CHANNEL_ID = _min_channel - 1


# ═══════════════════════════════════════════════════════════════════════
#  Scheduler tasks (loop over all clients)
# ═══════════════════════════════════════════════════════════════════════
async def daily_reset_task(clients):
    """Reset verify counts for every bot at 00:00 IST."""
    for bot in clients:
        try:
            await bot.db.reset_all_verify_counts()
        except Exception as e:
            LOGGER(__name__).warning(f"[{bot.bot_id}] reset verify: {e}")


async def premium_cleanup_task(clients):
    """Delete expired premium users for every bot."""
    for bot in clients:
        try:
            await bot.prem.remove_expired_users()
        except Exception as e:
            LOGGER(__name__).warning(f"[{bot.bot_id}] premium cleanup: {e}")


# ═══════════════════════════════════════════════════════════════════════
#  Main entry
# ═══════════════════════════════════════════════════════════════════════
async def main():
    # ── 1) Build clients (not started yet) ────────────────────────
    clients = []
    for cfg in BOTS:
        if not cfg.get("token") or not cfg.get("channel_id"):
            LOGGER(__name__).warning(
                f"Skipping {cfg.get('bot_id')} — missing token or channel_id"
            )
            continue
        clients.append(Bot(
            token=cfg["token"],
            channel_id=cfg["channel_id"],
            bot_id=cfg["bot_id"],
        ))

    if not clients:
        LOGGER(__name__).error("No bot tokens configured. Exiting.")
        return

    # ── 2) Start each bot ─────────────────────────────────────────
    for bot in clients:
        await bot.start()

    # ── 3) Attach cross-bot reference (for /fbroadcast) ───────────
    for bot in clients:
        bot._all_clients = clients

    # ── 4) Scheduler (one per deployment, jobs loop over clients) ─
    scheduler = AsyncIOScheduler(timezone="Asia/Kolkata")

    scheduler.add_job(
        premium_cleanup_task, "interval", seconds=300,
        args=[clients],
        misfire_grace_time=60, coalesce=True, max_instances=1,
    )
    scheduler.add_job(
        daily_reset_task, "cron", hour=0, minute=0,
        args=[clients],
    )
    scheduler.start()

    # ── 5) Web server (one per deployment) ────────────────────────
    app = web.AppRunner(await web_server())
    await app.setup()
    await web.TCPSite(app, "0.0.0.0", PORT).start()

    LOGGER(__name__).info(
        f"✅ {len(clients)} bot(s) running: "
        f"{', '.join(b.bot_id for b in clients)}"
    )

    # ── 6) Block forever ──────────────────────────────────────────
    await asyncio.Event().wait()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        LOGGER(__name__).info("Shutting down...")
