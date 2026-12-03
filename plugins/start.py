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
)
from helper_func import (
    encode, decode, get_messages, is_subscribed, get_shortlink,
    get_exp_time, is_sub, admin, flood_wait,
    is_request_flood, log_request_attempt,
)

# ── C1 FIX: import the panel helpers that pending_input_handler needs ──
from plugins.panel import (
    back_kb, _render_panel_by_key, _expired, _process_pending,
)


SHORT_PREFIX  = "sl_"
VERIFY_PREFIX = "verify_"
LEGACY_PREFIX = "yu3elk"

BYPASS_MSG = (
    "<b><blockquote>🚨 ʙʏᴘᴀss ᴅᴇᴛᴇᴄᴛᴇᴅ 🚨</blockquote>\n\n"
    "<blockquote>ʏᴏᴜʀ ʟɪɴᴋs ᴜsᴇ ᴛɪᴍᴇʀ ʏᴏᴜ ᴀʀᴇ ᴛʀʏɪɴɢ ᴛᴏ ʙʏᴘᴀss ʏᴏᴜʀ ᴏᴡɴ ʟɪɴᴋs ᴛᴏ ᴏᴘᴇɴ ᴏᴜʀ ᴡᴇʙsɪᴛᴇ 🥸🕵️\n\n"
    "ᴏᴘᴇɴ ʏᴏᴜʀ ɢᴏᴏᴅ ᴏɴ ᴀɴᴅ sᴏʟᴠᴇ ɪᴛ ᴀɴᴀʏ, ᴀɴᴅ ᴛʀɪᴛ ʏᴏᴜ ʟᴀsᴛ sᴏʟᴠᴇ ɪᴛ ᴀɴᴀʏ !! 🌡💳</blockquote></b>"
)
INVALID_TOKEN_MSG = (
    "<b>❌ ɪɴᴠᴀʟɪᴅ ᴏʀ ᴀʟʀᴇᴀᴅʏ ᴜsᴇᴅ ʟɪɴᴋ</b>\n\n"
    "<i>ᴘʟᴇᴀsᴇ ᴏᴘᴇɴ ᴛʜᴇ ʟɪɴᴋ ᴀɢᴀɪɴ ɪғ ʟɪɴᴋ ᴀɴ ᴀᴅs ᴏɴ ᴀʟʟ ᴄᴏᴍᴘʟᴇᴛᴇ ᴛʜᴇ sᴛᴇᴘ ᴜsᴇ ᴍᴀɴᴜᴀʟʟʏ.</i>"
)
EXPIRED_TOKEN_MSG = (
    "<b>⌛ ʟɪɴᴋ ᴇxᴘɪʀᴇᴅ</b>\n\n"
    "<i>ᴛʜᴏᴜɢʜ ʟɪɴᴋ ᴇxᴘɪʀᴇᴅ. ᴘʟᴇᴀsᴇ /start ᴛᴏ ɢᴇᴛ ᴀ ғʀᴇsʜ ʟɪɴᴋ.</i>"
)


def _parse_param(param):
    """Return (kind, value). kind is one of: none, verify, short, code.

    H4/L5 FIX: legacy yu3elk…7 is decoded but flagged as 'legacy' so we can
    re-gate instead of delivering. Trailing character is only stripped if it
    is actually the old '7' wrapper.
    """
    if not param:
        return "none", None
    if param.startswith(VERIFY_PREFIX):
        return "verify", param[len(VERIFY_PREFIX):]
    if param.startswith(SHORT_PREFIX):
        return "short", param[len(SHORT_PREFIX):]
    if param.startswith(LEGACY_PREFIX):
        body = param[len(LEGACY_PREFIX):]
        if body.endswith("7"):
            body = body[:-1]
        return "legacy", body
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
    if _valid_url(tutorial):
        first.append(InlineKeyboardButton(tut_label, url=tutorial))
    rows = [first]
    if _valid_url(prem_url):
        rows.append([InlineKeyboardButton("• ᴏᴜʀ ᴘʀᴇᴍɪᴜᴍ •", url=prem_url)])
    return InlineKeyboardMarkup(rows)


async def send_media_or_text(
    client: Bot,
    message: Message,
    media_key: str,
    caption: str = "",
    reply_markup=None,
    quote: bool = False,
    message_effect_id: int = None,
):
    mode, photo = await client.resolve_media(media_key)
    has_photo = (mode != "none") and bool(photo)

    if has_photo:
        fid = client.photo_cache.get(photo, photo)
        kw = {
            "caption": caption,
            "reply_markup": reply_markup,
            "quote": quote,
        }
        if message_effect_id:
            kw["message_effect_id"] = message_effect_id
        try:
            sent = await message.reply_photo(photo=fid, **kw)
        except Exception:
            if fid != photo:
                client.photo_cache.pop(photo, None)
                sent = await message.reply_photo(photo=photo, **kw)
            else:
                return await message.reply_text(
                    text=caption or " ",
                    reply_markup=reply_markup,
                    quote=quote,
                    disable_web_page_preview=True,
                )
        if photo not in client.photo_cache and getattr(sent, "photo", None):
            client.photo_cache[photo] = sent.photo.file_id
        return sent
    else:
        return await message.reply_text(
            text=caption or " ",
            reply_markup=reply_markup,
            quote=quote,
            disable_web_page_preview=True,
        )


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
            "<b>⚠️ ᴛᴇᴍᴘᴏʀᴀʀʏ sᴇʀᴠᴇʀ ɪs ᴜɴᴀᴠᴀɪʟᴀʙʟᴇ ʀɪɢʜᴛ ɴᴏᴡ.</b>\n"
            "<i>ᴘʟᴇᴀsᴇ ᴛʀʏ ᴀɢᴀɪɴ ɪɴ ᴀ ғᴇᴡ ᴍɪɴᴜᴛᴇs.</i>",
            quote=True,
        )

    verify.update({
        "verify_token": token,
        "token_time": time.time(),
        "verify_payload": raw_param or "",
        "is_verified": False,
        "link": "",
    })
    await client.db.db_update_verify_status(user_id, verify)

    prem_url = await client.db.get_premium_url()
    return await send_media_or_text(
        client, message, "shortener_pic",
        caption=(
            f"<b>ᴛʜᴏᴜɢʜ ʟɪɴᴋ ʜᴀs ᴇxᴘɪʀᴇᴅ. ᴘʟᴇᴀsᴇ ʀᴇғʀᴇsʜ ʏᴏᴜʀ ʟɪɴᴋ ᴛᴏ ᴄᴏɴᴛɪɴᴜᴇ.</b>\n\n"
            f"<b>ʟɪɴᴋ ᴛɪᴍᴇʀ:</b> {get_exp_time(vry_exp)}\n\n"
            f"<b>ᴡʜᴀᴛ ɪs ᴛʜᴇ ʟɪɴᴋ?</b>\n\n"
            f"<i>ᴛʜɪs ɪs ᴀɴ ᴀᴅs ʟɪɴᴋ. ᴘᴀssɪɴɢ ᴏɴᴇ ᴀᴅs ɢɪᴠᴇs ʏᴏᴜ ᴛʜᴇ ʙᴏᴛ "
            f"ғᴏʀ {get_exp_time(vry_exp)}.</i>"
        ),
        reply_markup=_link_markup(
            "• ᴏᴘᴇɴ ʟɪɴᴋ •", short, '• ᴛᴜᴛᴏʀɪᴀʟ •', cfg.get("tutorial"), prem_url,
        ),
        quote=True,
    )


@Bot.on_message(filters.command('start') & filters.private)
async def start_command(client: Bot, message: Message):
    user_id = message.from_user.id
    is_admin = user_id == OWNER_ID or await client.db.admin_exist(user_id)
    is_premium = await client.prem.is_premium_user(user_id)
    privileged = is_admin or is_premium

    if await client.db.ban_user_exist(user_id):
        return await message.reply_text(
            "<b>⛔ ʏᴏᴜ ᴀʀᴇ ʙᴀɴɴᴇᴅ ғʀᴏᴍ ᴜsɪɴɢ ᴛʜɪs ʙᴏᴛ.</b>\n\n"
            "<i>ᴄᴏɴᴛᴀᴄᴛ sᴜᴘᴘᴏʀᴛ ɪғ ᴛʜɪs ɪs ᴀ ᴍɪsᴛᴀᴋᴇ.</i>",
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("Contact Support", url=BAN_SUPPORT)]]
            ),
        )

    if not await client.db.present_user(user_id):
        try:
            await client.db.add_user(user_id)
        except Exception:
            pass

    raw = message.command[1] if len(message.command) > 1 else None
    kind, value = _parse_param(raw)

    if not await is_subscribed(client, user_id):
        return await not_joined(client, message)

    bypass_cfg = await client.get_bypass_cfg()
    token_ttl = int(bypass_cfg["token_ttl"])
    min_seconds = int(bypass_cfg["min_seconds"])

    # ── H4 FIX: legacy yu3elk links are re-gated, never delivered ──
    if kind == "legacy":
        kind, value = "code", value

    # ── verification (owner, admins and premium users never need it) ──
    if not privileged and await client.db.verification_status():
        cfg = await client.db.get_verification_cfg()
        if _api_ready(cfg):
            vry_exp = await client.db.get_verify_expire()
            verify = await client.db.get_verify_status(user_id)

            verified_at = float(verify.get("verified_time") or 0)
            if verify.get("is_verified") and vry_exp < time.time() - verified_at:
                await client.db.update_verify_status(user_id, is_verified=False)
                verify = await client.db.get_verify_status(user_id)

            if kind == "verify":
                stored = verify.get("verify_token") or ""
                if not value or not stored or stored != value:
                    return await message.reply(INVALID_TOKEN_MSG, quote=True)
                token_time = float(verify.get("token_time") or 0)
                if token_time:
                    age = time.time() - token_time
                    if age > token_ttl:
                        return await message.reply(EXPIRED_TOKEN_MSG, quote=True)
                    if age < min_seconds:
                        return await message.reply(BYPASS_MSG, quote=True)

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
                    f"<b>✅ ᴠᴇʀɪғɪᴇᴅ! ᴠᴀʟɪᴅ ғᴏʀ {get_exp_time(vry_exp)}.</b>",
                    quote=True,
                )
                if not saved:
                    return
                raw = saved
                kind, value = _parse_param(raw)
                # H2 FIX: verification already passed — do not re-gate by shortener
                return await _deliver_from_param(
                    client, message, kind, value,
                    token_ttl, min_seconds, privileged, redeemed=True,
                )

            elif not verify.get("is_verified"):
                return await _send_verify_page(
                    client, message, verify,
                    raw if kind in ("code", "short") else "", cfg, vry_exp,
                )

    return await _deliver_from_param(
        client, message, kind, value,
        token_ttl, min_seconds, privileged, redeemed=False,
    )


async def _deliver_from_param(client, message, kind, value,
                              token_ttl, min_seconds, privileged, redeemed):
    code = value if kind == "code" else None

    if kind == "short":
        status, tok_code = await client.sl.consume(
            value, message.from_user.id, min_seconds, ttl=token_ttl,
        )
        if status == "ok":
            code, redeemed = tok_code, True
        elif status == "too_fast":
            return await message.reply(BYPASS_MSG, quote=True)
        elif status == "expired":
            return await message.reply(EXPIRED_TOKEN_MSG, quote=True)
        else:
            return await message.reply(INVALID_TOKEN_MSG, quote=True)

    if not code:
        start_tpl = await client.resolve_text("start_msg")
        return await send_media_or_text(
            client, message, "start_pic",
            caption=start_tpl.format(
                first=message.from_user.first_name,
                last=message.from_user.last_name,
                username=None if not message.from_user.username else '@' + message.from_user.username,
                mention=message.from_user.mention,
                id=message.from_user.id,
            ),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("• ᴀʙᴏᴜᴛ", callback_data='about'),
                 InlineKeyboardButton("ʜᴇʟᴘ", callback_data='help'),
                 InlineKeyboardButton("ᴄʟᴏsᴇ •", callback_data='close')],
            ]),
            message_effect_id=5104841245755180586,
        )

    if not redeemed and not privileged and await client.db.get_shortner_status():
        if await short_url(client, message, code):
            return

    await _deliver_files(client, message, code)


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
        return await message.reply("<b>❌ ᴛʜɪs ʟɪɴᴋ ɪs ɪɴᴠᴀʟɪᴅ ᴏʀ ʙʀᴏᴋᴇɴ.</b>", quote=True)

    temp = await message.reply("<b>ᴘʟᴇᴀsᴇ ᴡᴀɪᴛ...</b>")
    try:
        messages = await get_messages(client, ids)
    except Exception as e:
        await message.reply_text("<b>sᴏᴍᴇᴛʜɪɴɢ ᴡᴇɴᴛ ᴡʀᴏɴɢ!</b>")
        print(f"get_messages error: {e}")
        return
    finally:
        await temp.delete()

    sent_msgs = []
    failed = 0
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
            except Exception as e:
                failed += 1
                print(f"[{client.bot_id}] copy retry failed for {msg.id}: {e}")
        except Exception as e:
            failed += 1
            print(f"[{client.bot_id}] copy failed for {msg.id}: {e}")

    if not sent_msgs:
        return await message.reply(
            "<b>❌ ᴛʜᴇ ғɪʟᴇ ʟᴏᴄᴋ ᴏʀ ɪᴛ ᴍᴀʏ ʙᴇ ʀᴇᴍᴏᴠᴇᴅ.</b>",
            quote=True,
        )

    # L2 FIX: tell the user when some files were missing
    if failed:
        await message.reply(
            f"<b>⚠️ {failed} ғɪʟᴇ(s) ᴄᴏᴜʟᴅ ɴᴏᴛ ʙᴇ ᴅᴇʟɪᴠᴇʀᴇᴅ (ʀᴇᴍᴏᴠᴇᴅ ᴏʀ ʟᴏᴄᴋᴇᴅ).</b>",
            quote=True,
        )

    if file_auto_del > 0:
        note = await message.reply(
            f"<b>ᴛʜɪs ғɪʟᴇ ᴡɪʟʟ ʙᴇ ᴅᴇʟᴇᴛᴇᴅ ɪɴ {get_exp_time(file_auto_del)}.</b>"
        )
        ids_to_delete = [m.id for m in sent_msgs] + [note.id]
        await client.db.add_autodel(user_id, ids_to_delete, file_auto_del)


async def short_url(client: Bot, message: Message, code: str) -> bool:
    cfg = await client.db.get_shortener_cfg()
    if not _api_ready(cfg):
        return False

    bypass_cfg = await client.get_bypass_cfg()
    token = await client.sl.create(message.from_user.id, code, ttl=int(bypass_cfg["token_ttl"]))
    link = f"https://t.me/{client.username}?start={SHORT_PREFIX}{token}"
    try:
        short_link = await get_shortlink(cfg["url"], cfg["api"], link)
    except Exception as e:
        print(f"[{client.bot_id}] shortlink failed: {e}")
        await message.reply(
            "<b>⚠️ ᴛʜᴇ ʟɪɴᴋ sᴇʀᴠᴇʀ ɪs ᴜɴᴀᴠᴀɪʟᴀʙʟᴇ ʀɪɢʜᴛ ɴᴏᴡ.</b>\n"
            "<i>ᴘʟᴇᴀsᴇ ᴛʀʏ ᴀɢᴀɪɴ ɪɴ ᴀ ғᴇᴡ ᴍɪɴᴜᴛᴇs.</i>",
            quote=True,
        )
        return True

    prem_url = await client.db.get_premium_url()
    short_caption = await client.resolve_text("short_msg")
    await send_media_or_text(
        client, message, "shortener_pic",
        caption=short_caption,
        reply_markup=_link_markup(
            "• ᴏᴘᴇɴ ʟɪɴᴋ", short_link, "ᴛᴜᴛᴏʀɪᴀʟ •", cfg.get("tutorial"), prem_url,
        ),
    )
    return True


async def not_joined(client: Bot, message: Message):
    temp = await message.reply("<b><i>Checking Subscription...</i></b>")
    user_id = message.from_user.id
    buttons = []
    status_lines = []
    count = 0

    try:
        all_channels = await client.db.show_channels()
        fs_exp = await client.db.get_fs_timer()
        for idx, chat_id in enumerate(all_channels, 1):
            mode = await client.db.get_channel_mode(chat_id)
            await message.reply_chat_action(ChatAction.TYPING)

            if chat_id in client.chat_data_cache:
                data = client.chat_data_cache[chat_id]
            else:
                data = await client.get_chat(chat_id)
                client.chat_data_cache[chat_id] = data

            name = data.title
            joined = await is_sub(client, user_id, chat_id)

            if joined:
                status_lines.append(f"{idx}. {name} — ✅")
                continue

            status_lines.append(f"{idx}. {name} — ❌")
            try:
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
                text='♻️ ᴛʀʏ ᴀɢᴀɪɴ',
                url=f"https://t.me/{client.username}?start={message.command[1]}",
            )])
        except IndexError:
            pass

        force_tpl = await client.resolve_text("force_msg")
        base_caption = force_tpl.format(
            first=message.from_user.first_name,
            last=message.from_user.last_name,
            username=None if not message.from_user.username else '@' + message.from_user.username,
            mention=message.from_user.mention,
            id=message.from_user.id,
        )
        checklist_block = "\n".join(status_lines)
        full_caption = f"{base_caption}\n\n<blockquote>{checklist_block}</blockquote>" if checklist_block else base_caption

        await send_media_or_text(
            client, message, "force_pic",
            caption=full_caption,
            reply_markup=InlineKeyboardMarkup(buttons),
        )
        try:
            await temp.delete()
        except Exception:
            pass
    except Exception as e:
        print(f"Final Error: {e}")
        await temp.edit(
            f"<b>! Error, Contact developer: @{OWNER}</b>\n"
            f"<blockquote>{e}</blockquote>"
        )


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
        footer = f"\n\n🔔 Unlock Premium to get more benefits Contact: @{OWNER}"

    body = f"👤 Your Profile:\n\n{plan_line}\n"
    if details_line:
        body += f"{details_line}\n"
    body += f"{ads_line}\n{req_line}{footer}"

    await message.reply(f"<b>{body}</b>")


@Bot.on_message(filters.command('help') & filters.private)
async def help_cmd(client: Bot, message: Message):
    help_text = await client.resolve_text("help_txt")
    await message.reply_text(
        text=help_text,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton('• ʙᴀᴄᴋ', callback_data='start'),
             InlineKeyboardButton("ᴄʟᴏsᴇ •", callback_data="close")],
        ]),
        disable_web_page_preview=True,
    )


@Bot.on_message(filters.command('cc') & filters.private & admin)
async def cc_cmd(client: Bot, message: Message):
    text = (
        "<b>📋 All Commands</b>\n\n"
        "<blockquote expandable><b>— User —</b>\n"
        "/start — start the bot\n"
        "/profile — your premium status and plan\n"
        "/request &lt;name&gt; — request content (premium and admins)\n"
        "/help — help list\n\n"
        "<b>— Admin —</b>\n"
        "/settings — open settings panel\n"
        "/fstgs — global settings (owner only)\n"
        "/cc — this list\n"
        "/img — upload photo/image to ImgBB link\n"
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
            f"🎬 <b>New Premium Request</b>\n\n"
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
#  FALLBACK HANDLERS  (group=5; bot-safe; rate-limited)
# ═══════════════════════════════════════════════════════════════════════
async def _send_fallback(client, message):
    u = message.from_user
    if not u or u.is_bot or message.outgoing:          # never answer ourselves / other bots
        return
    uid = u.id
    if uid == OWNER_ID or await client.db.admin_exist(uid):
        return
    if (message.chat.id, uid) in client.pending:
        return
    now = time.time()
    if now - client.fallback_log.get(uid, 0) < 30:     # max 1 fallback / 30 s / user
        return
    client.fallback_log[uid] = now
    client.LOGGER(__name__).info(
        f"[{client.bot_id}] fallback -> uid={uid} date={message.date} "
        f"text={(message.text or '')[:30]!r}")
    await message.reply(await client.resolve_text("fallback_msg"), quote=True)


@Bot.on_message(filters.private & filters.incoming & ~filters.bot & filters.text, group=5)
async def fallback_text_handler(client, message):
    text = (message.text or "").strip()
    if text.startswith("/") and (text[1:].split() or [""])[0].split("@")[0].lower() in {
        "start", "help", "request", "profile"
    }:
        return
    await _send_fallback(client, message)


@Bot.on_message(filters.private & filters.incoming & ~filters.bot
                & ~filters.text & ~filters.service, group=5)
async def fallback_media_handler(client, message):
    await _send_fallback(client, message)


@Bot.on_message(filters.command("settings") & filters.private & admin)
async def settings_cmd(client: Bot, message: Message):
    from plugins.panel import build_main_panel
    text, kb = await build_main_panel(client)
    await message.reply(text=text, reply_markup=kb, disable_web_page_preview=True)


@Bot.on_message(filters.command("fstgs") & filters.private)
async def fsettings_cmd(client: Bot, message: Message):
    if message.from_user.id != OWNER_ID:
        return await message.reply("⛔ Owner only.")
    from plugins.panel import _fs_main_panel
    text, kb = await _fs_main_panel(client)
    await message.reply(text=text, reply_markup=kb, disable_web_page_preview=True)


@Bot.on_message(filters.private & (filters.text | filters.photo) & ~filters.command([
    "start", "help", "settings", "fstgs", "request", "profile", "cc",
    "broadcast", "pbroadcast", "dbroadcast", "fbroadcast", "fdbroadcast",
    "batch", "genlink", "custom_batch", "gl", "gl1", "spoiler", "hidespoiler",
]))
async def pending_input_handler(client: Bot, message: Message):
    key = (message.chat.id, message.from_user.id)
    entry = client.pending.get(key)
    if not entry:
        return
    uid = message.from_user.id
    if not (uid == OWNER_ID or await client.db.admin_exist(uid)):
        return

    action = entry["action"]
    if action.startswith("fs_") and uid != OWNER_ID:
        client.pending.pop(key, None)
        return await message.reply("⛔ Owner only.", quote=True)

    if _expired(entry):
        client.pending.pop(key, None)
        return await message.reply(
            "⌛ <b>Time expired.</b>\nThe 30-second window has passed.",
            quote=True,
        )

    ok, text, back = await _process_pending(client, message, entry)
    client.pending.pop(key, None)
    try:
        await message.delete()
    except Exception:
        pass

    msg_id = entry.get("msg_id")
    if msg_id:
        try:
            await client.edit_message_text(
                chat_id=message.chat.id,
                message_id=msg_id,
                text=text,
                reply_markup=back_kb(back, "« ʙᴀᴄᴋ ᴛᴏ ᴘᴀɴᴇʟ"),
            )
            await asyncio.sleep(1.0)
            text2, kb2 = await _render_panel_by_key(client, back)
            await client.edit_message_text(
                chat_id=message.chat.id,
                message_id=msg_id,
                text=text2,
                reply_markup=kb2,
                disable_web_page_preview=True,
            )
        except Exception as e:
            print(f"[{client.bot_id}] pending panel re-render failed: {e}")

