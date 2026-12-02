# plugins/start.py
import asyncio
import time
import secrets
import string as ss_botz
from datetime import datetime, timedelta
from pyrogram import Client, filters
from pyrogram.enums import ParseMode, ChatAction
from pyrogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton,
)
from pyrogram.errors import FloodWait

from bot import Bot
from config import (
    OWNER_ID, OWNER, BAN_SUPPORT, ADMIN_CHANNEL,
    SHORT_TOKEN_TTL, MIN_TOKEN_SECONDS,
)
from helper_func import (
    encode, decode, get_messages, is_subscribed, get_shortlink,
    get_exp_time, is_sub, admin, flood_wait,
    is_request_flood, log_request_attempt,
)


# ═══════════════════════════════════════════════════════════════════════
#  START PARAMETER
#    <code>          normal file link (base64 of "get-...")
#    sl_<token>      one-time shortener token  (per user, expires)
#    verify_<token>  one-time verification token (per user, expires)
#    yu3elk<code>7   OLD static shortener wrapper — no longer trusted
# ═══════════════════════════════════════════════════════════════════════
SHORT_PREFIX  = "sl_"
VERIFY_PREFIX = "verify_"
LEGACY_PREFIX = "yu3elk"


def _parse_param(param):
    """Return (kind, value). kind is one of: none, verify, short, code."""
    if not param:
        return "none", None
    if param.startswith(VERIFY_PREFIX):
        return "verify", param[len(VERIFY_PREFIX):]
    if param.startswith(SHORT_PREFIX):
        return "short", param[len(SHORT_PREFIX):]
    if param.startswith(LEGACY_PREFIX):
        # Old links are never trusted: the code inside is treated like a
        # normal file link, so the user just goes through the normal flow
        # (and gets a fresh shortener link if one is needed).
        return "code", param[len(LEGACY_PREFIX):-1]
    return "code", param


def _valid_url(u) -> bool:
    return isinstance(u, str) and u.startswith(("http://", "https://", "tg://"))


def _api_ready(cfg: dict) -> bool:
    return bool(cfg.get("api")) and bool(cfg.get("url")) \
        and cfg["api"] != "Not Set" and cfg["url"] != "Not Set"


def _expire_date(seconds):
    # naive local time on purpose: Pyrogram converts it with .timestamp(),
    # which assumes local time (utcnow() made links expire instantly outside UTC)
    return datetime.now() + timedelta(seconds=seconds) if seconds else None


def _link_markup(open_label, open_url, tut_label, tutorial, prem_url):
    first = [InlineKeyboardButton(open_label, url=open_url)]
    if _valid_url(tutorial):                       # "Not Set" is not a URL
        first.append(InlineKeyboardButton(tut_label, url=tutorial))
    rows = [first]
    if _valid_url(prem_url):
        rows.append([InlineKeyboardButton("• ʙᴜʏ ᴘʀᴇᴍɪᴜᴍ •", url=prem_url)])
    return InlineKeyboardMarkup(rows)


# ═══════════════════════════════════════════════════════════════════════
#  PHOTO HELPER — upload a local image once, then reuse its file_id
# ═══════════════════════════════════════════════════════════════════════
async def send_photo_cached(client: Bot, message: Message, photo: str, **kw):
    fid = client.photo_cache.get(photo, photo)
    try:
        sent = await message.reply_photo(photo=fid, **kw)
    except Exception:
        if fid != photo:                       # stale file_id → retry once
            client.photo_cache.pop(photo, None)
            sent = await message.reply_photo(photo=photo, **kw)
        else:
            raise
    if photo not in client.photo_cache and getattr(sent, "photo", None):
        client.photo_cache[photo] = sent.photo.file_id
    return sent


# ═══════════════════════════════════════════════════════════════════════
#  VERIFICATION PAGE  (per-user random token, expires, minimum time)
# ═══════════════════════════════════════════════════════════════════════
async def _send_verify_page(client: Bot, message: Message, verify: dict,
                            raw_param: str, cfg: dict, vry_exp: int):
    user_id = message.from_user.id
    token = "".join(
        secrets.choice(ss_botz.ascii_letters + ss_botz.digits) for _ in range(10)
    )
    try:
        short = await get_shortlink(
            cfg["url"], cfg["api"],
            f"https://telegram.dog/{client.username}?start={VERIFY_PREFIX}{token}",
        )
    except Exception as e:
        print(f"[{client.bot_id}] verify shortlink failed: {e}")
        return await message.reply(
            "⚠️ The verification service is unavailable right now. "
            "Please try again in a few minutes.",
            quote=True,
        )

    # remember the token, when it was made, and the link the user came for
    verify.update({
        "verify_token": token,
        "token_time": time.time(),
        "verify_payload": raw_param or "",
        "is_verified": False,
        "link": "",
    })
    await client.db.db_update_verify_status(user_id, verify)

    prem_url = await client.db.get_premium_url()
    return await send_photo_cached(
        client, message, client.shortener_pic,
        caption=(
            f"<b>Your token has expired. Please refresh your token to continue.</b>\n\n"
            f"<b>Token Timeout:</b> {get_exp_time(vry_exp)}\n\n"
            f"<b>What is the token?</b>\n\n"
            f"This is an ads token. Passing one ad allows you to use the bot "
            f"for {get_exp_time(vry_exp)}."
        ),
        reply_markup=_link_markup(
            "• ᴏᴘᴇɴ ʟɪɴᴋ •", short, '• ᴛᴜᴛᴏʀɪᴀʟ •', cfg.get("tutorial"), prem_url,
        ),
        quote=True,
    )


# ═══════════════════════════════════════════════════════════════════════
#  START COMMAND
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.command('start') & filters.private)
async def start_command(client: Bot, message: Message):
    user_id = message.from_user.id
    is_admin = user_id == OWNER_ID or await client.db.admin_exist(user_id)
    is_premium = await client.prem.is_premium_user(user_id)
    privileged = is_admin or is_premium           # skips force-sub, shortener, verification

    # banned?  (single lookup, not the whole ban list)
    if await client.db.ban_user_exist(user_id):
        return await message.reply_text(
            "<b>⛔️ You are Bᴀɴɴᴇᴅ from using this bot.</b>\n\n"
            "<i>Contact support if this is a mistake.</i>",
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("Contact Support", url=BAN_SUPPORT)]]
            ),
        )

    # Register the user FIRST. Verification state lives on the user's
    # document, so it cannot be stored for someone who isn't saved yet.
    if not await client.db.present_user(user_id):
        try:
            await client.db.add_user(user_id)
        except Exception:
            pass

    raw = message.command[1] if len(message.command) > 1 else None
    kind, value = _parse_param(raw)

    # force-sub?  (owner, admins and premium users are skipped inside)
    if not await is_subscribed(client, user_id):
        return await not_joined(client, message)

    # ── verification (owner, admins and premium users never need it) ──
    if not privileged and await client.db.verification_status():
        cfg = await client.db.get_verification_cfg()
        if _api_ready(cfg):
            vry_exp = await client.db.get_verify_expire()
            verify = await client.db.get_verify_status(user_id)

            verified_at = float(verify.get("verified_time") or 0)
            if verify.get("is_verified") and vry_exp < time.time() - verified_at:
                await client.db.update_verify_status(user_id, is_verified=False)
                verify = await client.db.get_verify_status(user_id)   # fresh copy

            if kind == "verify":
                stored = verify.get("verify_token") or ""
                if not value or not stored or stored != value:
                    return await message.reply(
                        "❌ Your token is invalid or expired. Try again by clicking /start."
                    )
                token_time = float(verify.get("token_time") or 0)
                if token_time:      # tokens made by older versions have no timestamp
                    age = time.time() - token_time
                    if age > SHORT_TOKEN_TTL:
                        return await message.reply(
                            "⌛ This token has expired. Click /start to get a new one."
                        )
                    if age < MIN_TOKEN_SECONDS:
                        return await message.reply(
                            "⚠️ Please open the link and finish it before coming back."
                        )

                saved = verify.get("verify_payload") or ""
                verify.update({
                    "is_verified": True, "verified_time": time.time(),
                    "verify_token": "", "token_time": 0,
                    "verify_payload": "", "link": "",
                })
                await client.db.db_update_verify_status(user_id, verify)
                cur = await client.db.get_verify_count(user_id)
                await client.db.set_verify_count(user_id, cur + 1)
                await message.reply(
                    f"✅ Verified! Valid for {get_exp_time(vry_exp)}.",
                    quote=True,
                )
                if not saved:
                    return
                # carry on with the file link the user originally opened
                raw = saved
                kind, value = _parse_param(raw)

            elif not verify.get("is_verified"):
                return await _send_verify_page(
                    client, message, verify,
                    raw if kind in ("code", "short") else "", cfg, vry_exp,
                )

    # ── which file code are we delivering? ──
    code = value if kind == "code" else None
    redeemed = False

    if kind == "short":
        status, tok_code = await client.sl.consume(value, user_id, MIN_TOKEN_SECONDS)
        if status == "ok":
            code, redeemed = tok_code, True
        elif status == "too_fast":
            return await message.reply(
                "⚠️ Please open the link and finish it before coming back.",
                quote=True,
            )
        elif status == "expired" and tok_code:
            code = tok_code            # goes through the gate below → fresh link
        else:
            return await message.reply(
                "❌ This link is invalid, expired or already used.\n\n"
                "Please open the original file link again.",
                quote=True,
            )

    # ── welcome screen (plain /start) ──
    if not code:
        return await send_photo_cached(
            client, message, client.start_pic,
            caption=client.start_msg.format(
                first=message.from_user.first_name,
                last=message.from_user.last_name,
                username=None if not message.from_user.username else '@' + message.from_user.username,
                mention=message.from_user.mention,
                id=message.from_user.id,
            ),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("• ᴀʙᴏᴜᴛ", callback_data='about'),
                 InlineKeyboardButton("ʜᴇʟᴘ", callback_data='help'),
                 InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data='close')],
            ]),
            message_effect_id=5104841245755180586,
        )

    # ── shortener gate (owner, admins and premium users skip it) ──
    if not redeemed and not privileged and await client.db.get_shortner_status():
        if await short_url(client, message, code):
            return

    await _deliver_files(client, message, code)


# ═══════════════════════════════════════════════════════════════════════
#  DELIVER THE FILES
# ═══════════════════════════════════════════════════════════════════════
async def _deliver_files(client: Bot, message: Message, code: str):
    user_id = message.from_user.id
    file_auto_del = await client.db.get_del_timer()

    try:
        string = await decode(code)
        args = string.split("-")
        if args[0] != "get":
            raise ValueError("not a file link")
        mult = abs(client.db_channel.id)

        def _msg_id(x):
            # exact integer maths (the old float division lost precision on big ids)
            q, r = divmod(int(x), mult)
            if r:
                raise ValueError("bad id")
            return q

        if len(args) == 3:
            start, end = _msg_id(args[1]), _msg_id(args[2])
            ids = range(start, end + 1) if start <= end else list(range(start, end - 1, -1))
        elif len(args) == 2:
            ids = [_msg_id(args[1])]
        else:
            raise ValueError("bad link")
    except Exception as e:
        print(f"decode error: {e}")
        return await message.reply("❌ This link is invalid or broken.", quote=True)

    temp = await message.reply("<b>Please wait...</b>")
    try:
        messages = await get_messages(client, ids)
    except Exception as e:
        await message.reply_text("Something went wrong!")
        print(f"get_messages error: {e}")
        return
    finally:
        await temp.delete()

    sent_msgs = []
    custom = await client.db.get_custom_caption()
    hide = await client.db.get_hide_caption()
    btn_on = await client.db.get_button_status()
    btn = await client.db.get_button()
    protect = await client.db.get_protect_content()

    for msg in messages:
        orig = msg.caption.html if msg.caption else ""
        caption = f"{orig}\n\n{custom}" if (custom and not hide) else orig
        markup = InlineKeyboardMarkup([[InlineKeyboardButton(btn['text'], url=btn['url'])]]) if btn_on else None

        try:
            snt = await msg.copy(
                chat_id=user_id, caption=caption,
                parse_mode=ParseMode.HTML,
                reply_markup=markup,
                protect_content=protect,
            )
            await asyncio.sleep(0.5)
            sent_msgs.append(snt)
        except FloodWait as e:
            await asyncio.sleep(flood_wait(e))
            try:
                snt = await msg.copy(
                    chat_id=user_id, caption=caption,
                    parse_mode=ParseMode.HTML,
                    reply_markup=markup,
                    protect_content=protect,
                )
                sent_msgs.append(snt)
            except Exception:
                pass
        except Exception:
            pass

    if not sent_msgs:
        return await message.reply(
            "❌ The file could not be found. It may have been removed.",
            quote=True,
        )

    # Auto-delete is queued in Mongo and handled by the scheduler
    # (no sleeping inside the handler, survives restarts/sleep).
    if file_auto_del > 0:
        note = await message.reply(
            f"<b>Tʜɪs Fɪʟᴇ ᴡɪʟʟ ʙᴇ Dᴇʟᴇᴛᴇᴅ ɪɴ {get_exp_time(file_auto_del)}.</b>"
        )
        ids_to_delete = [m.id for m in sent_msgs] + [note.id]
        await client.db.add_autodel(user_id, ids_to_delete, file_auto_del)


# ═══════════════════════════════════════════════════════════════════════
#  SHORTLINK PAGE  — returns True if it replied, False if the shortener
#  is not configured (the caller then delivers the files normally)
# ═══════════════════════════════════════════════════════════════════════
async def short_url(client: Bot, message: Message, code: str) -> bool:
    cfg = await client.db.get_shortener_cfg()
    if not _api_ready(cfg):
        return False

    token = await client.sl.create(message.from_user.id, code)
    link = f"https://t.me/{client.username}?start={SHORT_PREFIX}{token}"
    try:
        short_link = await get_shortlink(cfg["url"], cfg["api"], link)
    except Exception as e:
        print(f"[{client.bot_id}] shortlink failed: {e}")
        await message.reply(
            "⚠️ The link service is unavailable right now. "
            "Please try again in a few minutes.",
            quote=True,
        )
        return True

    prem_url = await client.db.get_premium_url()
    await send_photo_cached(
        client, message, client.shortener_pic,
        caption=client.short_msg,
        reply_markup=_link_markup(
            "• ᴏᴘᴇɴ ʟɪɴᴋ", short_link, "ᴛᴜᴛᴏʀɪᴀʟ •", cfg.get("tutorial"), prem_url,
        ),
    )
    return True


# ═══════════════════════════════════════════════════════════════════════
#  NOT-JOINED (force-sub prompt)
# ═══════════════════════════════════════════════════════════════════════
async def not_joined(client: Bot, message: Message):
    temp = await message.reply("<b><i>Checking Subscription...</i></b>")
    user_id = message.from_user.id
    buttons = []
    count = 0

    try:
        all_channels = await client.db.show_channels()
        fs_exp = await client.db.get_fs_timer()
        for chat_id in all_channels:
            mode = await client.db.get_channel_mode(chat_id)
            await message.reply_chat_action(ChatAction.TYPING)

            if not await is_sub(client, user_id, chat_id):
                try:
                    if chat_id in client.chat_data_cache:
                        data = client.chat_data_cache[chat_id]
                    else:
                        data = await client.get_chat(chat_id)
                        client.chat_data_cache[chat_id] = data

                    name = data.title
                    if mode == "on" and not data.username:
                        invite = await client.create_chat_invite_link(
                            chat_id=chat_id, creates_join_request=True,
                            expire_date=_expire_date(fs_exp),
                        )
                        link = invite.invite_link
                    else:
                        if data.username:
                            link = f"https://t.me/{data.username}"
                        else:
                            invite = await client.create_chat_invite_link(
                                chat_id=chat_id,
                                expire_date=_expire_date(fs_exp),
                            )
                            link = invite.invite_link

                    buttons.append([InlineKeyboardButton(text=name, url=link)])
                    count += 1
                    await temp.edit(f"<b>{'! ' * count}</b>")

                except Exception as e:
                    print(f"Error with chat {chat_id}: {e}")
                    return await temp.edit(
                        f"<b>! Error, Contact developer: @{OWNER}</b>\n"
                        f"<blockquote>{e}</blockquote>"
                    )

        try:
            buttons.append([InlineKeyboardButton(
                text='♻️ Tʀʏ Aɢᴀɪɴ',
                url=f"https://t.me/{client.username}?start={message.command[1]}",
            )])
        except IndexError:
            pass

        await send_photo_cached(
            client, message, client.force_pic,
            caption=client.force_msg.format(
                first=message.from_user.first_name,
                last=message.from_user.last_name,
                username=None if not message.from_user.username else '@' + message.from_user.username,
                mention=message.from_user.mention,
                id=message.from_user.id,
            ),
            reply_markup=InlineKeyboardMarkup(buttons),
        )
    except Exception as e:
        print(f"Final Error: {e}")
        await temp.edit(
            f"<b>! Error, Contact developer: @{OWNER}</b>\n"
            f"<blockquote>{e}</blockquote>"
        )


# ═══════════════════════════════════════════════════════════════════════
#  /profile
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.command('profile') & filters.private)
async def profile_cmd(client: Bot, message: Message):
    user = message.from_user
    is_admin = user.id == OWNER_ID or await client.db.admin_exist(user.id)
    premium = await client.prem.is_premium_user(user.id)

    if is_admin or premium:
        plan_line = "🔸 Plan: Admin" if is_admin else "🔸 Plan: Premium"
        details_line = ""
        if premium:
            details_line = f"🔸 Details: {await client.prem.check_user_plan(user.id)}"
        ads_line = "🔸 Ads: Disabled"
        req_line = "🔸 Requests: Enabled"
        footer = ""
    else:
        plan_line = "🔸 Plan: Free"
        details_line = ""
        ads_line = "🔸 Ads: Enabled"
        req_line = "🔸 Requests: Disabled"
        footer = f"\n\n🔓 Unlock Premium to get more benefits Contact: @{OWNER}"

    body = f"👤 Your Profile:\n\n{plan_line}\n"
    if details_line:
        body += f"{details_line}\n"
    body += f"{ads_line}\n{req_line}{footer}"

    await message.reply(f"<b>{body}</b>")


# ═══════════════════════════════════════════════════════════════════════
#  /help
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.command('help') & filters.private)
async def help_cmd(client: Bot, message: Message):
    await message.reply_text(
        text=client.help_txt,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
             InlineKeyboardButton("ᴄʟᴏꜱᴇ •", callback_data="close")],
        ]),
        disable_web_page_preview=True,
    )


# ═══════════════════════════════════════════════════════════════════════
#  /cc  — full command list (owner + admins)
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.command('cc') & filters.private & admin)
async def cc_cmd(client: Bot, message: Message):
    text = (
        "<b>📋 Aʟʟ Cᴏᴍᴍᴀɴᴅs</b>\n\n"
        "<blockquote expandable><b>— Usᴇʀ —</b>\n"
        "/start — start the bot\n"
        "/profile — your premium status and plan\n"
        "/request &lt;name&gt; — request content (premium and admins)\n"
        "/help — help list\n\n"
        "<b>— Aᴅᴍɪɴ —</b>\n"
        "/settings — open settings panel\n"
        "/fsettings — global settings (owner only)\n"
        "/cc — this list\n"
        "/broadcast — normal broadcast\n"
        "/dbroadcast &lt;secs&gt; — broadcast with auto-delete\n"
        "/pbroadcast — broadcast and pin\n"
        "/batch — create batch link\n"
        "/genlink — create link for one post\n"
        "/custom_batch — custom batch\n"
        "/gl — auto-upload multiple files\n"
        "/gl1 — auto-upload one file\n"
        "/spoiler — reply to photo, resend as spoiler\n"
        "/hidespoiler — alias of /spoiler\n"
        "/fbroadcast — broadcast to all bots\n"
        "/fdbroadcast &lt;secs&gt; — broadcast all bots with auto-delete\n</blockquote>"
    )
    await message.reply(text)


# ═══════════════════════════════════════════════════════════════════════
#  /request  (premium users and admins, max 3 per hour, per-bot)
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.command("request") & filters.private)
async def request_command(client: Bot, message: Message):
    user = message.from_user
    is_admin = user.id == OWNER_ID or await client.db.admin_exist(user.id)

    if not is_admin and not await client.prem.is_premium_user(user.id):
        prem_url = await client.db.get_premium_url()
        return await message.reply(
            "❌ Only premium users can make requests.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("💎 Get Premium", url=prem_url)]
            ])
        )

    if await is_request_flood(client, user.id):
        return await message.reply(
            "⚠️ Too many requests! Please wait 1 hour.",
            quote=True
        )

    if len(message.text.split()) < 2:
        return await message.reply(
            "📝 Please include your request.\n"
            "Example: <code>/request The Batman 2022 4K</code>",
            quote=True
        )

    request_text = message.text.split(maxsplit=1)[1]

    try:
        await client.send_message(
            ADMIN_CHANNEL,
            f"🎯 <b>New Premium Request</b>\n\n"
            f"🤖 Bot: @{client.username}\n"
            f"👤 User: {user.mention}\n"
            f"🆔 ID: <code>{user.id}</code>\n"
            f"📝 Request: <code>{request_text}</code>\n\n"
            f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("👤 Profile", url=f"tg://user?id={user.id}")]
            ])
        )

        await log_request_attempt(client, user.id)

        await message.reply(
            "✅ Your request has been sent to our team!\n"
            "We'll notify you when it's available.",
            quote=True
        )

    except Exception as e:
        print(f"🚨 Request Error: {e}")
        await message.reply(
            "❌ Failed to send your request. Please try again later.",
            quote=True
        )


# ═══════════════════════════════════════════════════════════════════════
#  Fallback — unwanted messages (normal users only)
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.private & filters.text)
async def fallback_text_handler(client: Bot, message: Message):
    uid = message.from_user.id
    if uid == OWNER_ID or await client.db.admin_exist(uid):
        return
    if (message.chat.id, uid) in client.pending:
        return
    text = (message.text or "").strip()
    if text.startswith("/") and (text[1:].split() or [""])[0].split("@")[0].lower() in {
        "start", "help", "request", "profile"
    }:
        return
    await message.reply(client.fallback_msg, quote=True)


@Bot.on_message(filters.private & ~filters.text & ~filters.service)
async def fallback_media_handler(client: Bot, message: Message):
    uid = message.from_user.id
    if uid == OWNER_ID or await client.db.admin_exist(uid):
        return
    if (message.chat.id, uid) in client.pending:
        return
    await message.reply(client.fallback_msg, quote=True)
