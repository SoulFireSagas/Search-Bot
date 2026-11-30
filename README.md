# Multi-Bot File Store

A Telegram file-sharing bot that runs **several bots from one process**. Each bot has its own database channel, users, settings, branding and premium list, but they all share one deployment, one web server and one MongoDB connection. It is built with Pyrogram (pyrofork), MongoDB (motor) and aiohttp.

> **Never commit real tokens or passwords.** All secrets go in environment variables (see [Configuration](#configuration)).

---

## Features

**For users**
- Open shared files from a link: `/start <code>`
- Force-subscribe to one or more channels, with an optional join-request mode
- Optional shortener or token verification for non-premium users
- Premium plan: skips ads and verification, can use `/request`
- Delivered files can be auto-deleted after a timer

**For admins**
- `/settings` panel per bot: admins, force-sub, caption, channel button, shortener, verification, auto-delete, bans, premium, stats, protect content
- `/fsettings` global panel (owner only): admins, bans and premium applied to every bot at once
- Link generation for single files, ranges and custom batches
- Broadcasts: normal, auto-delete, pinned, and across all bots
- Bot stats and per-bot branding (start picture, messages, about, help)

**Built for small hosts**
- One shared MongoDB client for all bots
- Settings, admin and force-sub data cached in memory for 30 seconds (cleared on every write)
- Start, force-sub and shortener pictures upload once, then reuse the Telegram `file_id`
- Auto-delete timers stored in MongoDB, so they survive restarts and sleeping
- Broadcasts run in the background with a few parallel senders and FloodWait handling

---

## Commands

**Users**
| Command | What it does |
|---|---|
| `/start` | Start the bot, or open a file link |
| `/help` | Help text |
| `/profile` | Premium status and plan |
| `/request <name>` | Request content (premium only, 3 per hour) |

**Admins** (owner and admins of that bot)
| Command | What it does |
|---|---|
| `/settings` | Per-bot settings panel |
| `/cc` | Full command list |
| `/batch` | One link for a range of DB-channel posts |
| `/genlink` | One link for a single DB-channel post |
| `/custom_batch` | Collect several messages, then press STOP for one link |
| `/gl` | Upload several files for 60 seconds, one link each, `/done` to finish |
| `/gl1` | Upload one file, get its link |
| `/broadcast` | Send a replied message to all users of this bot |
| `/dbroadcast <secs>` | Same, with auto-delete after the given seconds |
| `/pbroadcast` | Broadcast and pin |
| `/spoiler`, `/hidespoiler` | Resend a replied photo as a spoiler |

**Owner only**
| Command | What it does |
|---|---|
| `/fsettings` | Global admins, bans and premium for all bots |
| `/fbroadcast` | Broadcast to the users of every bot |
| `/fdbroadcast <secs>` | Same, with auto-delete |

---

## Project layout

```
main.py                 entry point: starts all bots, scheduler, web server
bot.py                  Bot class (per-bot DB, branding, state)
config.py               BOTS list and shared settings (reads environment variables)
helper_func.py          filters, encode/decode, force-sub checks, flood control
broadcast_core.py       shared broadcast engine
plugins/
  start.py              /start, /help, /profile, /request, /cc, fallbacks
  panel.py              /settings and /fsettings panels
  cbb.py                callback buttons for the panels
  link_generator.py     /batch /genlink /custom_batch /gl /gl1
  broadcast.py          /broadcast /dbroadcast /pbroadcast
  fbroadcast.py         /fbroadcast /fdbroadcast
  request_fsub.py       join-request tracking for force-sub
  spoiler_img.py        /spoiler
database/
  mongo.py              shared MongoDB client
  database.py           per-bot data, settings cache, auto-delete queue
  db_premium.py         premium users
  fsettings_helper.py   global (all-bots) helpers
web/                    small aiohttp server for health checks
img/                    default pictures
Procfile  Dockerfile  requirements.txt
```

---

## Requirements

1. **Telegram:** `APP_ID` and `API_HASH` from <https://my.telegram.org>
2. **One bot token per bot** from [@BotFather](https://t.me/BotFather)
3. **One private channel per bot** (the DB channel). Add the bot as admin with permission to post and delete.
4. **An admin channel** used for premium requests and for `/fbroadcast`. **Every bot must be a member or admin there.**
5. **MongoDB:** a free MongoDB Atlas cluster works. In Atlas, open Network Access and allow `0.0.0.0/0`, because free hosts change IP addresses.
6. **Python 3.10+** if you run it yourself.

---

## Configuration

Everything is read from environment variables in `config.py`.

**Shared (all bots)**

| Variable | Meaning |
|---|---|
| `APP_ID`, `API_HASH` | Telegram API credentials |
| `OWNER_ID` | Your Telegram user ID |
| `OWNER` | Owner username without `@` (shown in some messages) |
| `ADMIN_CHANNEL` | Channel ID for requests and `/fbroadcast` staging |
| `DATABASE_URL` | MongoDB connection string |
| `DATABASE_NAME` | Database name |
| `BAN_SUPPORT` | Support link shown to banned users |
| `TG_BOT_WORKERS` | Concurrent handlers **per bot**. Use 32-48 for 2 bots, about 32 for 5 bots |
| `PORT` | Web server port (set by Render automatically; set it to match Koyeb's exposed port) |
| `PING_URL` | Optional. Your public app URL. The app pings it every 4 minutes to avoid scale-to-zero |

**Per bot** (replace `N` with 1, 2, 3...)

| Variable | Meaning |
|---|---|
| `TG_BOT_TOKEN_N` | Bot token |
| `CHANNEL_ID_N` | DB channel ID (starts with `-100`) |
| `START_PIC_N`, `FORCE_PIC_N`, `SHORTENER_PIC_N` | Pictures (path in `img/` or a URL) |
| `START_MSG_N`, `FORCE_MSG_N`, `FALLBACK_MSG_N` | Messages (HTML allowed) |
| `SHORT_MSG_N`, `NON_SHORT_MSG_N` | Shortener messages |
| `ABOUT_TXT_N`, `HELP_TXT_N` | About and help texts |

`START_MSG_N` and `FORCE_MSG_N` accept `{first}`, `{last}`, `{username}`, `{mention}`, `{id}`.

**Adding another bot:** copy one block in the `BOTS` list in `config.py`, change `bot_id` to `bot3` and the environment variable suffix to `_3`, then set `TG_BOT_TOKEN_3` and `CHANNEL_ID_3`. A bot without a token or channel ID is skipped.

**Local `.env` (optional, never commit it)**
```
APP_ID=...
API_HASH=...
OWNER_ID=...
ADMIN_CHANNEL=-100...
DATABASE_URL=mongodb+srv://...
DATABASE_NAME=mybots
TG_BOT_TOKEN_1=...
CHANNEL_ID_1=-100...
TG_BOT_TOKEN_2=...
CHANNEL_ID_2=-100...
```

Add this to `.gitignore`:
```
.env
*.session
*.session-journal
*.txt
```

---

## Deployment

All three options run `python3 main.py`. The app also starts a small web server on `PORT` so that hosts can run health checks.

### Option 1: Koyeb (free web service)

Koyeb's free instance has about 512 MB RAM and 0.1 vCPU, and it scales to zero after an hour without web traffic. Check the current free-plan terms on Koyeb's site.

1. Push this repo to GitHub (without secrets).
2. In Koyeb, create a **Web Service** from the GitHub repo and choose the **Dockerfile** builder.
3. Add the environment variables above. Use the **Secret** type for tokens, the API hash and the database URL.
4. Expose the port that matches your `PORT` variable (Koyeb's default is 8000, so set `PORT=8000`).
5. Deploy. After a minute the logs should show `✅ N bot(s) running`.
6. Keep the service awake: set `PING_URL` to your public Koyeb URL, and also add a free [UptimeRobot](https://uptimerobot.com) HTTP monitor on that URL every 5 minutes.

### Option 2: Render (free web service)

Render's free web service has 512 MB RAM and a small CPU share, and it suspends after about 15 minutes without web traffic.

1. Push this repo to GitHub (without secrets).
2. In Render, choose **New, then Web Service**, select the repo, **Language: Docker**, **Instance type: Free**.
3. Add the environment variables above. Render sets `PORT` itself, so don't add it.
4. Deploy and check the logs.
5. Add an UptimeRobot monitor on your `onrender.com` URL (every 5 minutes), and set `PING_URL` to the same URL. Without this the bots stop responding when the service sleeps.

Note: on both free hosts the disk is temporary. The bots keep all data in MongoDB, so nothing important is lost on restart.

### Option 3: VPS (Ubuntu or Debian)

A VPS has no sleep problem, so no pinger is needed.

**Docker**
```bash
sudo apt update && sudo apt install -y docker.io git
git clone <your-repo-url> filestore && cd filestore
nano .env        # fill in your variables (see Configuration)
sudo docker build -t filestore .
sudo docker run -d --name filestore --restart unless-stopped --env-file .env -p 8080:8080 filestore
sudo docker logs -f filestore
```

**Without Docker (systemd)**
```bash
sudo apt update && sudo apt install -y python3 python3-venv git
git clone <your-repo-url> filestore && cd filestore
python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
```
Create `/etc/systemd/system/filestore.service`:
```
[Unit]
Description=Multi-Bot File Store
After=network-online.target

[Service]
WorkingDirectory=/home/YOUR_USER/filestore
EnvironmentFile=/home/YOUR_USER/filestore/.env
ExecStart=/home/YOUR_USER/filestore/venv/bin/python main.py
Restart=always
User=YOUR_USER

[Install]
WantedBy=multi-user.target
```
Then:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now filestore
sudo journalctl -u filestore -f
```

---

## Using it

1. Send `/start` to each bot to check it responds.
2. Send `/settings` to set the caption, force-sub channels, auto-delete and so on.
3. Upload files to the DB channel, then use `/genlink` or `/batch` for share links. Or use `/gl` to upload and get links in one step.
4. Share the link. Users open it, join the required channels, and receive the files.

**Tips**
- Test `/broadcast` with a short text first. For `/fbroadcast`, make sure every bot can access `ADMIN_CHANNEL`.
- Don't run two broadcasts on the same bot at the same time.
- After a redeploy on a free host, give the old instance a few minutes to stop. Two instances with the same token split the updates.

---

## Troubleshooting

| Problem | Likely cause |
|---|---|
| A bot is skipped at startup | Missing `TG_BOT_TOKEN_N` or `CHANNEL_ID_N` |
| "Make sure bot is admin in DB channel" and exit | The bot isn't an admin in the DB channel, or the channel ID is wrong |
| Bots stop answering after some time on a free host | The service scaled to zero. Set up the keep-alive ping |
| Commands ignored right after a redeploy | The old instance is still running. Wait a few minutes |
| Database errors or timeouts | Atlas Network Access doesn't allow the host, or the cluster is paused |
| `/fbroadcast` says it can't stage the message | A bot isn't a member or admin of `ADMIN_CHANNEL` |
| Slow replies | Atlas cluster far from the host region, too few or too many workers |

---

## Security

- Keep every token, hash and database URL in environment variables only.
- If a secret was ever committed, revoke it: `/revoke` in BotFather for tokens, and change the Atlas database user password.
- Use a database user with access to this database only.

---

## Credits

Based on the open-source CodeFlix file-store bot, extended into a multi-bot setup.
