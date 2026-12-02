# Changes

## How to install
1. Copy every file from this folder into your repo, keeping the folder layout
   (`config.py`, `main.py`, `bot.py`, `helper_func.py`, `requirements.txt`,
   `database/*.py`, `plugins/start.py`). `database/shortlinks.py` is new.
2. Run `python apply_patches.py` once from the repo root. It edits
   `plugins/panel.py` and `plugins/link_generator.py`, and changes nothing
   if any expected text is not found.
3. **Set your secrets as environment variables.** `config.py` no longer has any
   defaults for them, so the bot refuses to start without:
   `APP_ID`, `API_HASH`, `OWNER_ID`, `DATABASE_URL`, and per bot
   `TG_BOT_TOKEN_N` + `CHANNEL_ID_N` (`ADMIN_CHANNEL` for /fbroadcast and /request).
4. Rotate the old tokens and the MongoDB password (they were in the old file).

New optional variables: `SHORT_TOKEN_TTL` (default 1800 s), `MIN_TOKEN_SECONDS`
(default 15 s), `MAX_BOTS` (default 10; bots are read as `TG_BOT_TOKEN_1..N`).

## Requested
- Force-sub is skipped for the owner, admins and active premium users.
- Shortener and verification are both skipped for the owner, admins and premium users.
- Global ban (`/fsettings`) skips the owner, anyone who is an admin on any bot,
  and anyone with active premium on any bot. The per-bot ban skips premium users too.
- `/request` and `/profile` treat admins as premium (`/profile` shows "Plan: Admin").

## Shortener fix
- Old: static `yu3elk<code>7` wrapper, forgeable by anyone.
- New: per-user random token (`sl_<token>`) stored in Mongo, single use,
  expires after `SHORT_TOKEN_TTL`, refused if redeemed sooner than
  `MIN_TOKEN_SECONDS`, and only works for the user it was made for.
- Shared file links (`?start=<code>`) are unchanged and keep working.
- Old `yu3elk…7` links no longer deliver; the user simply gets a fresh shortener link.
- Verification uses the same rules (expiry, minimum time, token cleared after
  use) and now remembers the file link the user came for and delivers it
  right after verifying. Tokens made by the old version still work once.

## Other bugs fixed
- Brand-new users could never finish verification (their state was saved
  before the user existed in the database). Users are now registered first.
- After verification expired the user got one free pass.
- Shortener/verification enabled but not configured: user got no reply
  (or a crash). Now the shortener is skipped; verification is skipped.
- "Tutorial: Not Set" produced an invalid button URL and an error.
- File ids above ~9000 could decode wrong (float division). Now exact.
- Normal users never saw the fallback reply (settings input handler swallowed it).
- Start-screen About/Help/Back buttons failed (photo message needs edit_caption).
- Force-sub invite links could be created already expired outside UTC.
- FloodWait `.x` replaced by a helper that also supports `.value`.
- Uptime wrapped after 24 h. `/` alone no longer crashes the fallback handler.
- Premium users stayed premium until the 5-minute cleanup; expiry is now checked live.
- Premium expiry shown as "14:30 PM"; now 12-hour format.
- "Peer id invalid": `main.py` now widens `MIN_CHAT_ID` and `MIN_CHANNEL_ID` itself (no manual lines needed).
- One bot failing its DB-channel check no longer stops the other bots.
- Missing or deleted files now tell the user instead of staying silent.
- `requirements.txt`: removed the obsolete `asyncio` package and unused `schedule`.
- `.gitignore`: use `banlist_*.txt` instead of `*.txt` (which also ignored requirements.txt).

## Not changed
Broadcast auto-delete timers still live in memory, the ban list still looks up
users one by one, and there is no graceful shutdown.
