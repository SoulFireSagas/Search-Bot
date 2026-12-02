# plugins/panel.py
import asyncio
import os
import aiohttp
from pyrogram import Client, filters
from pyrogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
)
from pyrogram.errors import FloodWait, InputUserDeactivated, UserIsBlocked

from bot import Bot
from config import (
    OWNER_ID, IMGBB_API_KEY, MEDIA_KEYS, TEXT_KEYS, _DEFAULTS,
)
from database.database import (
    DEFAULT_AUTO_DELETE_TIMER, DEFAULT_FS_EXPIRY_TIMER,
)
from helper_func import (
    admin, owner_only, get_exp_time, parse_duration,
    ask_input, ask_photo, flood_wait,
)

# ═══════════════════════════════════════════════════════════════════════
#  SMALL HELPERS
# ═══════════════════════════════════════════════════════════════════════
_on_off = lambda v: "ON ✅" if v else "OFF ❌"

_PHOTO_TARGETS = [
    ("start_pic", "start"),
    ("force_pic", "fsub"),
    ("shortener_pic", "shortner"),
]

_TEXT_TARGETS = [
    ("start_msg", "start"),
    ("force_msg", "fsub"),
    ("short_msg", "short"),
    ("non_short_msg", "non_short"),
    ("fallback_msg", "fallback"),
    ("about_txt", "about"),
    ("help_txt", "help"),
]

_TEXT_SHORT_TO_KEY = {short: key for key, short in _TEXT_TARGETS}


def _short_url(u: str) -> str:
    if not u or u == "Not Set":
        return "Not Set"
    return u if len(u) <= 36 else u[:33] + "..."


def _text_preview(txt: str) -> str:
    clean = " ".join((txt or "").split())
    if not clean:
        return "Empty"
    return clean if len(clean) <= 45 else clean[:42] + "..."


async def _upload_to_imgbb(client: Bot, msg: Message) -> str:
    """
    Uploads the sent photo to ImgBB using IMGBB_API_KEY and returns the hosted URL.
    Falls back to Telegram file_id if IMGBB_API_KEY is not set or upload fails.
    """
    tg_file_id = msg.photo.file_id if msg.photo else None
    if not IMGBB_API_KEY:
        return tg_file_id or ""

    tmp_path = None
    try:
        tmp_path = await client.download_media(msg)
        if not tmp_path or not os.path.exists(tmp_path):
            return tg_file_id or ""

        async with aiohttp.ClientSession() as session:
            with open(tmp_path, "rb") as f:
                data = aiohttp.FormData()
                data.add_field("key", IMGBB_API_KEY)
                data.add_field("image", f, filename=os.path.basename(tmp_path))
                async with session.post(
                    "https://api.imgbb.com/1/upload",
                    data=data,
                    timeout=aiohttp.ClientTimeout(total=30),
                ) as resp:
                    payload = await resp.json(content_type=None)
                    if resp.status == 200 and payload.get("success"):
                        url = (payload.get("data") or {}).get("url") or (payload.get("data") or {}).get("display_url")
                        if url:
                            return url
    except Exception as e:
        print(f"[{client.bot_id}] ImgBB upload error: {e}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass

    return tg_file_id or ""


def _back(to: str = "settings", label: str = "◀️ Back"):
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, callback_data=to)]])


async def _edit_or_send(target, text: str, reply_markup=None):
    if isinstance(target, CallbackQuery):
        try:
            return await target.message.edit_text(
                text, reply_markup=reply_markup, disable_web_page_preview=True,
            )
        except Exception:
            try:
                await target.message.delete()
            except Exception:
                pass
            return await target.message.reply_text(
                text, reply_markup=reply_markup, disable_web_page_preview=True,
            )
    return await target.reply_text(
        text, reply_markup=reply_markup, disable_web_page_preview=True,
    )


# ═══════════════════════════════════════════════════════════════════════
#  MAIN PANEL  (/settings)
# ═══════════════════════════════════════════════════════════════════════
async def _main_text(client: Bot) -> str:
    db = client.db
    del_t = await db.get_del_timer()
    fs_t = await db.get_fs_timer()
    protect = await db.get_protect_content()
    btn = await db.get_button()
    short_on = await db.get_shortner_status()
    ver_on = await db.verification_status()
    bp = await db.get_bypass_cfg()
    fsub = await db.get_fsub_stats()
    admins = await db.get_all_admins()

    return (
        f"<b>⚙️ BOT SETTINGS</b>  <code>({client.bot_id})</code>\n\n"
        f"<b>• Auto-Delete:</b> {get_exp_time(del_t) if del_t else 'OFF ❌'}\n"
        f"<b>• FSub Expiry:</b> {get_exp_time(fs_t) if fs_t else 'OFF ❌'}\n"
        f"<b>• Protect Content:</b> {_on_off(protect)}\n"
        f"<b>• Channel Button:</b> {_on_off(btn['enabled'])}\n"
        f"<b>• Shortener:</b> {_on_off(short_on)}\n"
        f"<b>• Verification:</b> {_on_off(ver_on)}\n"
        f"<b>• Bypass Timings:</b> TTL <code>{bp['token_ttl']}s</code> | Min <code>{bp['min_seconds']}s</code>\n"
        f"<b>• Force-Sub Channels:</b> {fsub['enabled']}/{fsub['total']} active\n"
        f"<b>• Admins:</b> {len(admins)}"
    )


def _main_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⏱ Auto-Delete", callback_data="p_del"),
         InlineKeyboardButton("⏳ FSub Expiry", callback_data="p_fsexp")],
        [InlineKeyboardButton("🔒 Protect Content", callback_data="p_protect"),
         InlineKeyboardButton("🔘 Channel Button", callback_data="p_btn")],
        [InlineKeyboardButton("🔗 Shortener", callback_data="p_short"),
         InlineKeyboardButton("🛡 Verification", callback_data="p_verify")],
        [InlineKeyboardButton("🚨 Bypass", callback_data="p_bypass"),
         InlineKeyboardButton("📢 Force-Sub", callback_data="p_fsub")],
        [InlineKeyboardButton("🖼 Photo", callback_data="p_photo_menu"),
         InlineKeyboardButton("📝 Text", callback_data="p_text_menu")],
        [InlineKeyboardButton("💎 Premium URL", callback_data="p_premurl"),
         InlineKeyboardButton("💬 Caption", callback_data="p_caption")],
        [InlineKeyboardButton("👮 Admins", callback_data="p_admins"),
         InlineKeyboardButton("🔄 Refresh", callback_data="settings")],
        [InlineKeyboardButton("✖ Close", callback_data="close")],
    ])


@Bot.on_message(filters.command("settings") & filters.private & admin)
async def settings_cmd(client: Bot, message: Message):
    await message.reply_text(
        await _main_text(client), reply_markup=_main_markup(),
    )


@Bot.on_callback_query(filters.regex("^settings$") & admin)
async def settings_home_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await _edit_or_send(query, await _main_text(client), _main_markup())


# ═══════════════════════════════════════════════════════════════════════
#  BYPASS TIMINGS  (per-bot token_ttl & min_seconds)
# ═══════════════════════════════════════════════════════════════════════
async def _show_bypass(client: Bot, target):
    bp = await client.get_bypass_cfg()
    text = (
        f"<b>🚨 BYPASS TIMINGS</b>  <code>({client.bot_id})</code>\n\n"
        f"<b>• Token TTL:</b> <code>{bp['token_ttl']}s</code> ({get_exp_time(bp['token_ttl'])})\n"
        f"<b>• Min Seconds:</b> <code>{bp['min_seconds']}s</code>\n\n"
        "<i>Applies to both shortener and verification tokens for this bot.</i>"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("⌛ Set Token TTL", callback_data="p_bp_ttl"),
         InlineKeyboardButton("⚡ Set Min Seconds", callback_data="p_bp_min")],
        [InlineKeyboardButton("◀️ Back", callback_data="settings")],
    ])
    await _edit_or_send(target, text, kb)


@Bot.on_callback_query(filters.regex("^p_bypass$") & admin)
async def bypass_menu_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await _show_bypass(client, query)


@Bot.on_callback_query(filters.regex("^p_bp_ttl$") & admin)
async def bypass_ttl_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    val = await ask_input(
        client, query.message.chat.id, query.from_user.id,
        "Send new Token TTL in seconds (e.g. <code>660</code> or <code>10m</code>):",
        "p_bypass",
    )
    if val is None:
        return
    sec = parse_duration(val)
    if sec is None or sec <= 0:
        await query.message.reply_text(
            "❌ Invalid duration. Use a positive number or suffix like <code>10m</code>.",
            reply_markup=_back("p_bypass"),
        )
        return
    await client.db.set_bypass_ttl(sec)
    await _show_bypass(client, query)


@Bot.on_callback_query(filters.regex("^p_bp_min$") & admin)
async def bypass_min_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    val = await ask_input(
        client, query.message.chat.id, query.from_user.id,
        "Send new Minimum Seconds required before completing link (e.g. <code>60</code>):",
        "p_bypass",
    )
    if val is None:
        return
    sec = parse_duration(val)
    if sec is None or sec < 0:
        await query.message.reply_text(
            "❌ Invalid value. Send <code>0</code> or a positive number of seconds.",
            reply_markup=_back("p_bypass"),
        )
        return
    await client.db.set_bypass_min_seconds(sec)
    await _show_bypass(client, query)


# ═══════════════════════════════════════════════════════════════════════
#  PHOTO MENU  ->  [start] [fsub] [shortner]  ->  [Edit] [Default] [None]
# ═══════════════════════════════════════════════════════════════════════
async def _show_photo_menu(client: Bot, target):
    lines = [f"<b>🖼 PHOTO SETTINGS</b>  <code>({client.bot_id})</code>\n"]
    for key, label in _PHOTO_TARGETS:
        mode, val = await client.resolve_media(key)
        status = f"CUSTOM ({_short_url(val)})" if mode == "custom" else (
            "NONE (Text fallback)" if mode == "none" else f"DEFAULT ({_short_url(val)})"
        )
        lines.append(f"<b>• {label}:</b> <code>{status}</code>")

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("start", callback_data="p_pic_start_pic"),
         InlineKeyboardButton("fsub", callback_data="p_pic_force_pic"),
         InlineKeyboardButton("shortner", callback_data="p_pic_shortener_pic")],
        [InlineKeyboardButton("◀️ Back", callback_data="settings")],
    ])
    await _edit_or_send(target, "\n".join(lines), kb)


async def _show_photo_detail(client: Bot, target, key: str):
    short_name = dict(_PHOTO_TARGETS).get(key, key)
    mode, val = await client.resolve_media(key)
    default_val = client._cfg.get(key) or _DEFAULTS.get(key, "Not Set")

    if mode == "custom":
        current_line = f"<b>Current Photo:</b> Custom — <code>{val}</code>"
    elif mode == "none":
        current_line = "<b>Current Photo:</b> None (sends text message instead)"
    else:
        current_line = f"<b>Current Photo:</b> Default — <code>{val or default_val}</code>"

    text = (
        f"<b>🖼 PHOTO: {short_name}</b>  <code>({client.bot_id})</code>\n\n"
        f"{current_line}\n"
        f"<b>Default Value:</b> <code>{default_val}</code>"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✏️ Edit", callback_data=f"p_pic_edit_{key}"),
         InlineKeyboardButton("♻️ Default", callback_data=f"p_pic_def_{key}"),
         InlineKeyboardButton("🚫 None", callback_data=f"p_pic_none_{key}")],
        [InlineKeyboardButton("◀️ Back", callback_data="p_photo_menu")],
    ])
    await _edit_or_send(target, text, kb)


@Bot.on_callback_query(filters.regex("^p_photo_menu$") & admin)
async def photo_menu_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await _show_photo_menu(client, query)


@Bot.on_callback_query(filters.regex("^p_pic_(start_pic|force_pic|shortener_pic)$") & admin)
async def photo_detail_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    key = query.data.replace("p_pic_", "", 1)
    await _show_photo_detail(client, query, key)


@Bot.on_callback_query(filters.regex("^p_pic_edit_(start_pic|force_pic|shortener_pic)$") & admin)
async def photo_edit_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    key = query.data.replace("p_pic_edit_", "", 1)
    msg = await ask_photo(
        client, query.message.chat.id, query.from_user.id,
        f"Send a photo for <code>{key}</code> (it will be uploaded to ImgBB):",
        f"p_pic_{key}",
    )
    if msg is None:
        return
    saved_val = await _upload_to_imgbb(client, msg)
    if not saved_val:
        await query.message.reply_text(
            "❌ Could not process photo. Try again.",
            reply_markup=_back(f"p_pic_{key}"),
        )
        return
    client.photo_cache.pop(saved_val, None)
    await client.db.set_media_custom(key, saved_val)
    await _show_photo_detail(client, query, key)


@Bot.on_callback_query(filters.regex("^p_pic_def_(start_pic|force_pic|shortener_pic)$") & admin)
async def photo_default_cb(client: Bot, query: CallbackQuery):
    await query.answer("Restored to default.")
    key = query.data.replace("p_pic_def_", "", 1)
    default_val = client._cfg.get(key) or _DEFAULTS.get(key, "")
    client.photo_cache.pop(default_val, None)
    await client.db.set_media_default(key, default_val)
    await _show_photo_detail(client, query, key)


@Bot.on_callback_query(filters.regex("^p_pic_none_(start_pic|force_pic|shortener_pic)$") & admin)
async def photo_none_cb(client: Bot, query: CallbackQuery):
    await query.answer("Set to None (text mode).")
    key = query.data.replace("p_pic_none_", "", 1)
    await client.db.set_media_none(key)
    await _show_photo_detail(client, query, key)


# ═══════════════════════════════════════════════════════════════════════
#  TEXT MENU  ->  all 7 keys  ->  [Edit] [Default] (no None)
# ═══════════════════════════════════════════════════════════════════════
async def _show_text_menu(client: Bot, target):
    lines = [f"<b>📝 TEXT SETTINGS</b>  <code>({client.bot_id})</code>\n"]
    for key, label in _TEXT_TARGETS:
        entry = await client.db.get_text_entry(
            key, fallback_default=client._cfg.get(key) or _DEFAULTS.get(key, ""),
        )
        mode_tag = "CUSTOM" if entry.get("mode") == "custom" else "DEFAULT"
        active_txt = await client.resolve_text(key)
        lines.append(f"<b>• {label}</b> [<code>{mode_tag}</code>]: <i>{_text_preview(active_txt)}</i>")

    rows = [
        [InlineKeyboardButton("start", callback_data="p_txt_item_start"),
         InlineKeyboardButton("fsub", callback_data="p_txt_item_fsub"),
         InlineKeyboardButton("short", callback_data="p_txt_item_short")],
        [InlineKeyboardButton("non_short", callback_data="p_txt_item_non_short"),
         InlineKeyboardButton("fallback", callback_data="p_txt_item_fallback")],
        [InlineKeyboardButton("about", callback_data="p_txt_item_about"),
         InlineKeyboardButton("help", callback_data="p_txt_item_help")],
        [InlineKeyboardButton("◀️ Back", callback_data="settings")],
    ]
    await _edit_or_send(target, "\n".join(lines), InlineKeyboardMarkup(rows))


async def _show_text_detail(client: Bot, target, key: str):
    short_name = next((s for k, s in _TEXT_TARGETS if k == key), key)
    entry = await client.db.get_text_entry(
        key, fallback_default=client._cfg.get(key) or _DEFAULTS.get(key, ""),
    )
    mode_tag = "CUSTOM" if entry.get("mode") == "custom" else "DEFAULT"
    active_txt = await client.resolve_text(key)
    default_txt = client._cfg.get(key) or _DEFAULTS.get(key, "")

    text = (
        f"<b>📝 TEXT: {short_name}</b> (<code>{key}</code>)\n"
        f"<b>Status:</b> <code>{mode_tag}</code>\n\n"
        f"<b>Active Text:</b>\n<blockquote>{active_txt}</blockquote>\n\n"
        f"<b>Default Text:</b>\n<blockquote>{default_txt}</blockquote>"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✏️ Edit", callback_data=f"p_txt_edit_{short_name}"),
         InlineKeyboardButton("♻️ Default", callback_data=f"p_txt_def_{short_name}")],
        [InlineKeyboardButton("◀️ Back", callback_data="p_text_menu")],
    ])
    await _edit_or_send(target, text, kb)


@Bot.on_callback_query(filters.regex("^p_text_menu$") & admin)
async def text_menu_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await _show_text_menu(client, query)


@Bot.on_callback_query(filters.regex("^p_txt_item_(start|fsub|short|non_short|fallback|about|help)$") & admin)
async def text_detail_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    short_name = query.data.replace("p_txt_item_", "", 1)
    key = _TEXT_SHORT_TO_KEY[short_name]
    await _show_text_detail(client, query, key)


@Bot.on_callback_query(filters.regex("^p_txt_edit_(start|fsub|short|non_short|fallback|about|help)$") & admin)
async def text_edit_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    short_name = query.data.replace("p_txt_edit_", "", 1)
    key = _TEXT_SHORT_TO_KEY[short_name]
    new_val = await ask_input(
        client, query.message.chat.id, query.from_user.id,
        f"Send new HTML text for <code>{key}</code>:",
        f"p_txt_item_{short_name}",
    )
    if new_val is None:
        return
    await client.db.set_text_custom(key, new_val)
    await _show_text_detail(client, query, key)


@Bot.on_callback_query(filters.regex("^p_txt_def_(start|fsub|short|non_short|fallback|about|help)$") & admin)
async def text_default_cb(client: Bot, query: CallbackQuery):
    await query.answer("Restored to default.")
    short_name = query.data.replace("p_txt_def_", "", 1)
    key = _TEXT_SHORT_TO_KEY[short_name]
    await client.db.set_text_default(key)
    await _show_text_detail(client, query, key)


# ═══════════════════════════════════════════════════════════════════════
#  AUTO-DELETE
# ═══════════════════════════════════════════════════════════════════════
async def _show_del(client: Bot, target):
    cur = await client.db.get_del_timer()
    saved = await client.db.get_del_timer_saved()
    on = cur > 0
    text = (
        f"<b>⏱ AUTO-DELETE</b>\n\n"
        f"<b>Status:</b> {_on_off(on)}\n"
        f"<b>Current:</b> {get_exp_time(cur) if on else 'OFF'}\n"
        f"<b>Saved Timer:</b> {get_exp_time(saved)}"
    )
    toggle = InlineKeyboardButton(
        "Turn OFF" if on else "Turn ON",
        callback_data=f"p_del_{'off' if on else 'on'}",
    )
    kb = InlineKeyboardMarkup([
        [toggle, InlineKeyboardButton("Set Timer", callback_data="p_del_set")],
        [InlineKeyboardButton("◀️ Back", callback_data="settings")],
    ])
    await _edit_or_send(target, text, kb)


@Bot.on_callback_query(filters.regex("^p_del$") & admin)
async def del_menu_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await _show_del(client, query)


@Bot.on_callback_query(filters.regex("^p_del_(on|off)$") & admin)
async def del_toggle_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await client.db.toggle_auto_delete(query.data.endswith("_on"))
    await _show_del(client, query)


@Bot.on_callback_query(filters.regex("^p_del_set$") & admin)
async def del_set_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    val = await ask_input(
        client, query.message.chat.id, query.from_user.id,
        "Send auto-delete time in seconds (or <code>0</code> to disable):", "p_del",
    )
    if val is None:
        return
    sec = parse_duration(val)
    if sec is None or sec < 0:
        await query.message.reply_text("❌ Invalid time.", reply_markup=_back("p_del"))
        return
    await client.db.set_del_timer(sec)
    await _show_del(client, query)


# ═══════════════════════════════════════════════════════════════════════
#  FSUB EXPIRY
# ═══════════════════════════════════════════════════════════════════════
async def _show_fsexp(client: Bot, target):
    cur = await client.db.get_fs_timer()
    saved = await client.db.get_fs_timer_saved()
    on = cur > 0
    text = (
        f"<b>⏳ FSUB LINK EXPIRY</b>\n\n"
        f"<b>Status:</b> {_on_off(on)}\n"
        f"<b>Current:</b> {get_exp_time(cur) if on else 'OFF'}\n"
        f"<b>Saved Timer:</b> {get_exp_time(saved)}"
    )
    toggle = InlineKeyboardButton(
        "Turn OFF" if on else "Turn ON",
        callback_data=f"p_fsexp_{'off' if on else 'on'}",
    )
    kb = InlineKeyboardMarkup([
        [toggle, InlineKeyboardButton("Set Timer", callback_data="p_fsexp_set")],
        [InlineKeyboardButton("◀️ Back", callback_data="settings")],
    ])
    await _edit_or_send(target, text, kb)


@Bot.on_callback_query(filters.regex("^p_fsexp$") & admin)
async def fsexp_menu_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await _show_fsexp(client, query)


@Bot.on_callback_query(filters.regex("^p_fsexp_(on|off)$") & admin)
async def fsexp_toggle_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await client.db.toggle_fs_timer(query.data.endswith("_on"))
    await _show_fsexp(client, query)


@Bot.on_callback_query(filters.regex("^p_fsexp_set$") & admin)
async def fsexp_set_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    val = await ask_input(
        client, query.message.chat.id, query.from_user.id,
        "Send invite link expiry in seconds (or <code>0</code> for no expiry):", "p_fsexp",
    )
    if val is None:
        return
    sec = parse_duration(val)
    if sec is None or sec < 0:
        await query.message.reply_text("❌ Invalid time.", reply_markup=_back("p_fsexp"))
        return
    await client.db.set_fs_timer(sec)
    await _show_fsexp(client, query)


# ═══════════════════════════════════════════════════════════════════════
#  PROTECT CONTENT
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_callback_query(filters.regex("^p_protect$") & admin)
async def protect_cb(client: Bot, query: CallbackQuery):
    cur = await client.db.get_protect_content()
    await client.db.set_protect_content(not cur)
    await query.answer(f"Protect content: {_on_off(not cur)}")
    await _edit_or_send(query, await _main_text(client), _main_markup())


# ═══════════════════════════════════════════════════════════════════════
#  CHANNEL BUTTON
# ═══════════════════════════════════════════════════════════════════════
async def _show_btn(client: Bot, target):
    btn = await client.db.get_button()
    on = btn["enabled"]
    text = (
        f"<b>🔘 CHANNEL BUTTON</b>\n\n"
        f"<b>Status:</b> {_on_off(on)}\n"
        f"<b>Text:</b> {btn['text']}\n"
        f"<b>URL:</b> <code>{btn['url']}</code>"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("Turn OFF" if on else "Turn ON", callback_data=f"p_btn_{'off' if on else 'on'}"),
         InlineKeyboardButton("Set Button", callback_data="p_btn_set")],
        [InlineKeyboardButton("◀️ Back", callback_data="settings")],
    ])
    await _edit_or_send(target, text, kb)


@Bot.on_callback_query(filters.regex("^p_btn$") & admin)
async def btn_menu_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await _show_btn(client, query)


@Bot.on_callback_query(filters.regex("^p_btn_(on|off)$") & admin)
async def btn_toggle_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await client.db.toggle_button(query.data.endswith("_on"))
    await _show_btn(client, query)


@Bot.on_callback_query(filters.regex("^p_btn_set$") & admin)
async def btn_set_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    chat_id, uid = query.message.chat.id, query.from_user.id
    label = await ask_input(client, chat_id, uid, "Send button text:", "p_btn")
    if label is None:
        return
    url = await ask_input(client, chat_id, uid, "Send button URL (https://... or tg://...):", "p_btn")
    if url is None:
        return
    if not url.startswith(("https://", "http://", "tg://")):
        await query.message.reply_text("❌ URL must start with https://, http://, or tg://", reply_markup=_back("p_btn"))
        return
    await client.db.set_button(label.strip(), url.strip())
    await _show_btn(client, query)


# ═══════════════════════════════════════════════════════════════════════
#  SHORTENER
# ═══════════════════════════════════════════════════════════════════════
async def _show_short(client: Bot, target):
    cfg = await client.db.get_shortener_cfg()
    on = cfg["enabled"]
    text = (
        f"<b>🔗 SHORTENER</b>\n\n"
        f"<b>Status:</b> {_on_off(on)}\n"
        f"<b>URL:</b> <code>{_short_url(cfg['url'])}</code>\n"
        f"<b>API:</b> <code>{_short_url(cfg['api'])}</code>\n"
        f"<b>Tutorial:</b> <code>{_short_url(cfg['tutorial'])}</code>"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("Turn OFF" if on else "Turn ON", callback_data=f"p_short_{'off' if on else 'on'}"),
         InlineKeyboardButton("Set URL & API", callback_data="p_short_set")],
        [InlineKeyboardButton("Set Tutorial", callback_data="p_short_tut")],
        [InlineKeyboardButton("◀️ Back", callback_data="settings")],
    ])
    await _edit_or_send(target, text, kb)


@Bot.on_callback_query(filters.regex("^p_short$") & admin)
async def short_menu_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await _show_short(client, query)


@Bot.on_callback_query(filters.regex("^p_short_(on|off)$") & admin)
async def short_toggle_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await client.db.toggle_shortner(query.data.endswith("_on"))
    await _show_short(client, query)


@Bot.on_callback_query(filters.regex("^p_short_set$") & admin)
async def short_set_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    chat_id, uid = query.message.chat.id, query.from_user.id
    url = await ask_input(client, chat_id, uid, "Send shortener domain (e.g. <code>shrinkearn.com</code>):", "p_short")
    if url is None:
        return
    api = await ask_input(client, chat_id, uid, "Send shortener API key:", "p_short")
    if api is None:
        return
    clean_url = url.strip().removeprefix("https://").removeprefix("http://").rstrip("/")
    await client.db.set_shortener_cfg(api.strip(), clean_url)
    await _show_short(client, query)


@Bot.on_callback_query(filters.regex("^p_short_tut$") & admin)
async def short_tut_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    tut = await ask_input(client, query.message.chat.id, query.from_user.id, "Send tutorial link URL:", "p_short")
    if tut is None:
        return
    await client.db.set_tutorial(tut.strip())
    await _show_short(client, query)


# ═══════════════════════════════════════════════════════════════════════
#  VERIFICATION
# ═══════════════════════════════════════════════════════════════════════
async def _show_verify(client: Bot, target):
    cfg = await client.db.get_verification_cfg()
    on = cfg["enabled"]
    text = (
        f"<b>🛡 VERIFICATION</b>\n\n"
        f"<b>Status:</b> {_on_off(on)}\n"
        f"<b>URL:</b> <code>{_short_url(cfg['url'])}</code>\n"
        f"<b>API:</b> <code>{_short_url(cfg['api'])}</code>\n"
        f"<b>Duration:</b> {get_exp_time(cfg['duration'])}"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("Turn OFF" if on else "Turn ON", callback_data=f"p_ver_{'off' if on else 'on'}"),
         InlineKeyboardButton("Set URL & API", callback_data="p_ver_set")],
        [InlineKeyboardButton("Set Duration", callback_data="p_ver_dur")],
        [InlineKeyboardButton("◀️ Back", callback_data="settings")],
    ])
    await _edit_or_send(target, text, kb)


@Bot.on_callback_query(filters.regex("^p_verify$") & admin)
async def verify_menu_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await _show_verify(client, query)


@Bot.on_callback_query(filters.regex("^p_ver_(on|off)$") & admin)
async def verify_toggle_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await client.db.toggle_verification(query.data.endswith("_on"))
    await _show_verify(client, query)


@Bot.on_callback_query(filters.regex("^p_ver_set$") & admin)
async def verify_set_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    chat_id, uid = query.message.chat.id, query.from_user.id
    url = await ask_input(client, chat_id, uid, "Send verification shortener domain:", "p_verify")
    if url is None:
        return
    api = await ask_input(client, chat_id, uid, "Send verification shortener API key:", "p_verify")
    if api is None:
        return
    clean_url = url.strip().removeprefix("https://").removeprefix("http://").rstrip("/")
    await client.db.set_verification_cfg(api.strip(), clean_url)
    await _show_verify(client, query)


@Bot.on_callback_query(filters.regex("^p_ver_dur$") & admin)
async def verify_dur_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    val = await ask_input(
        client, query.message.chat.id, query.from_user.id,
        "Send verification duration (e.g. <code>24h</code> or <code>86400</code>):", "p_verify",
    )
    if val is None:
        return
    sec = parse_duration(val)
    if not sec or sec <= 0:
        await query.message.reply_text("❌ Invalid duration.", reply_markup=_back("p_verify"))
        return
    await client.db.set_verify_expire(sec)
    await _show_verify(client, query)


# ═══════════════════════════════════════════════════════════════════════
#  FORCE-SUB CHANNELS
# ═══════════════════════════════════════════════════════════════════════
async def _show_fsub(client: Bot, target):
    channels = await client.db.show_channels()
    lines = [f"<b>📢 FORCE-SUB CHANNELS</b> ({len(channels)})\n"]
    rows = []
    for cid in channels:
        mode = await client.db.get_channel_mode(cid)
        try:
            chat = await client.get_chat(cid)
            title = chat.title or str(cid)
        except Exception:
            title = str(cid)
        lines.append(f"• <b>{title}</b> — <code>{mode.upper()}</code>")
        rows.append([
            InlineKeyboardButton(f"{title[:22]} [{mode}]", callback_data=f"p_fsub_mode_{cid}"),
            InlineKeyboardButton("🗑", callback_data=f"p_fsub_rm_{cid}"),
        ])
    rows.append([InlineKeyboardButton("➕ Add Channel", callback_data="p_fsub_add")])
    rows.append([InlineKeyboardButton("◀️ Back", callback_data="settings")])
    await _edit_or_send(target, "\n".join(lines), InlineKeyboardMarkup(rows))


@Bot.on_callback_query(filters.regex("^p_fsub$") & admin)
async def fsub_menu_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await _show_fsub(client, query)


@Bot.on_callback_query(filters.regex("^p_fsub_add$") & admin)
async def fsub_add_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    raw = await ask_input(
        client, query.message.chat.id, query.from_user.id,
        "Send channel ID (e.g. <code>-1001234567890</code>):", "p_fsub",
    )
    if raw is None:
        return
    try:
        cid = int(raw.strip())
    except ValueError:
        await query.message.reply_text("❌ Send a numeric channel ID.", reply_markup=_back("p_fsub"))
        return
    await client.db.add_channel(cid)
    await _show_fsub(client, query)


@Bot.on_callback_query(filters.regex(r"^p_fsub_mode_-?\d+$") & admin)
async def fsub_mode_cb(client: Bot, query: CallbackQuery):
    cid = int(query.data.rsplit("_", 1)[1])
    cur = await client.db.get_channel_mode(cid)
    nxt = "on" if cur != "on" else "off"
    await client.db.set_channel_mode(cid, nxt)
    await query.answer(f"Mode: {nxt.upper()}")
    await _show_fsub(client, query)


@Bot.on_callback_query(filters.regex(r"^p_fsub_rm_-?\d+$") & admin)
async def fsub_rm_cb(client: Bot, query: CallbackQuery):
    cid = int(query.data.rsplit("_", 1)[1])
    await client.db.rem_channel(cid)
    await query.answer("Removed.")
    await _show_fsub(client, query)


# ═══════════════════════════════════════════════════════════════════════
#  PREMIUM URL & CAPTION
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_callback_query(filters.regex("^p_premurl$") & admin)
async def premurl_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    cur = await client.db.get_premium_url()
    url = await ask_input(
        client, query.message.chat.id, query.from_user.id,
        f"Current: <code>{cur}</code>\nSend new Premium URL:", "settings",
    )
    if url is None:
        return
    await client.db.set_premium_url(url.strip())
    await _edit_or_send(query, await _main_text(client), _main_markup())


@Bot.on_callback_query(filters.regex("^p_caption$") & admin)
async def caption_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    cur = await client.db.get_custom_caption() or "None"
    cap = await ask_input(
        client, query.message.chat.id, query.from_user.id,
        f"Current custom caption: <code>{cur}</code>\nSend new custom caption (or <code>clear</code> to remove):",
        "settings",
    )
    if cap is None:
        return
    if cap.strip().lower() == "clear":
        await client.db.set_custom_caption("")
    else:
        await client.db.set_custom_caption(cap)
    await _edit_or_send(query, await _main_text(client), _main_markup())


# ═══════════════════════════════════════════════════════════════════════
#  ADMINS
# ═══════════════════════════════════════════════════════════════════════
async def _show_admins(client: Bot, target):
    admins = await client.db.get_all_admins()
    text = (
        f"<b>👮 BOT ADMINS</b>  <code>({client.bot_id})</code>\n\n"
        f"<b>Owner ID:</b> <code>{OWNER_ID}</code>\n"
        f"<b>Admins:</b> {', '.join(f'<code>{a}</code>' for a in admins) or 'None'}"
    )
    rows = []
    if query_is_owner := True:
        rows.append([
            InlineKeyboardButton("➕ Add Admin", callback_data="p_adm_add"),
            InlineKeyboardButton("➖ Remove Admin", callback_data="p_adm_rm"),
        ])
    rows.append([InlineKeyboardButton("◀️ Back", callback_data="settings")])
    await _edit_or_send(target, text, InlineKeyboardMarkup(rows))


@Bot.on_callback_query(filters.regex("^p_admins$") & admin)
async def admins_menu_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    await _show_admins(client, query)


@Bot.on_callback_query(filters.regex("^p_adm_add$") & owner_only)
async def adm_add_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    raw = await ask_input(
        client, query.message.chat.id, query.from_user.id,
        "Send user ID to add as admin:", "p_admins",
    )
    if raw is None:
        return
    try:
        uid = int(raw.strip())
    except ValueError:
        await query.message.reply_text("❌ Invalid user ID.", reply_markup=_back("p_admins"))
        return
    await client.db.add_admin(uid)
    await _show_admins(client, query)


@Bot.on_callback_query(filters.regex("^p_adm_rm$") & owner_only)
async def adm_rm_cb(client: Bot, query: CallbackQuery):
    await query.answer()
    raw = await ask_input(
        client, query.message.chat.id, query.from_user.id,
        "Send user ID to remove from admins:", "p_admins",
    )
    if raw is None:
        return
    try:
        uid = int(raw.strip())
    except ValueError:
        await query.message.reply_text("❌ Invalid user ID.", reply_markup=_back("p_admins"))
        return
    await client.db.del_admin(uid)
    await _show_admins(client, query)
