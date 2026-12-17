# plugins/search.py
import asyncio
import logging
import math
import re
import time

from motor.motor_asyncio import AsyncIOMotorClient
from pyrogram import Client, filters, enums
from pyrogram.errors import MessageNotModified
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

import config
from bot import Bot
from utils import get_size, temp

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

_collections = []
_clients = []

for uri in config.FILE_URIS:
    cl = AsyncIOMotorClient(uri)
    _clients.append(cl)
    _collections.append(cl[config.FILE_DB_NAME][config.FILE_COLLECTION_NAME])

if not _collections:
    raise RuntimeError("At least FILE_URI_1 is required")

logger.info("Search shards enabled: %d", len(_collections))

BUTTONS = {}
SEARCH_META = {}
_CACHE_MAX = 512
RR = {}


def _remember(store, key, value):
    store[key] = value
    if len(store) > _CACHE_MAX:
        store.pop(next(iter(store)))


def _state(key):
    return SEARCH_META.get(key, {"lang": "any", "qual": "any"})


def _update_state(key, **kwargs):
    st = _state(key).copy()
    st.update(kwargs)
    _remember(SEARCH_META, key, st)


def parse_search_query(query):
    original = query
    year = language = quality = None
    main_title = query
    m = re.search(r"\b(19|20)\d{2}\b", main_title)
    if m:
        year = m.group()
        main_title = main_title.replace(year, "").strip()
    for q in config.QUALITY:
        if q.lower() in main_title.lower():
            quality = q.lower()
            main_title = re.sub(re.escape(q), "", main_title, flags=re.IGNORECASE).strip()
            break
    for lang in config.LANGUAGES:
        if lang.lower() in main_title.lower():
            language = lang.lower()
            main_title = re.sub(re.escape(lang), "", main_title, flags=re.IGNORECASE).strip()
            break
    main_title = re.sub(r"\s+", " ", main_title).strip()
    parts = [main_title] if main_title else []
    if year: parts.append(f"({year})")
    if language: parts.append(f"[{language.title()}]")
    if quality: parts.append(quality.upper())
    display = " ".join(parts) if parts else original
    return {"title": main_title, "year": year, "language": language,
            "quality": quality, "original": original, "display": display}


def _build_filter(query, language=None, quality=None):
    query = (query or "").strip()
    if not query:
        pat = "."
    elif " " not in query:
        boundary = r"[\.\+\-_\(\)\[\]\{\}\s]"
        pat = rf"(\b|{boundary}){re.escape(query)}(\b|{boundary})"
    else:
        pat = r".*".join(map(re.escape, query.split()))
    try:
        regex = re.compile(pat, flags=re.IGNORECASE)
    except re.error:
        regex = re.compile(re.escape(query), flags=re.IGNORECASE)
    base = {"$or": [{"file_name": regex}, {"caption": regex}]}
    and_parts = []
    if language and language != "any":
        lr = re.compile(rf"\b{re.escape(language)}\b", flags=re.IGNORECASE)
        and_parts.append({"$or": [{"file_name": lr}, {"caption": lr}]})
    if quality and quality != "any":
        qr = re.compile(re.escape(quality), flags=re.IGNORECASE)
        and_parts.append({"$or": [{"file_name": qr}, {"caption": qr}]})
    if and_parts:
        base = {"$and": [base] + and_parts}
    return base


async def get_search_results(query, language=None, quality=None,
                             max_results=10, offset=0):
    flt = _build_filter(query, language, quality)
    fetch_limit = offset + max_results + 1

    async def _fetch(col):
        try:
            return await (
                col.find(flt, {"_id": 1, "file_name": 1, "file_size": 1, "caption": 1})
                   .skip(0).limit(fetch_limit).to_list(length=fetch_limit)
            )
        except Exception as e:
            logger.warning(f"search fetch failed: {e}")
            return []

    parts = await asyncio.gather(*[_fetch(c) for c in _collections])
    merged = [d for part in parts for d in part]
    merged.sort(key=lambda d: d.get("_id", ""))
    total = len(merged)
    page = merged[offset:offset + max_results + 1]
    has_more = len(page) > max_results
    files = page[:max_results]
    next_offset = offset + max_results if has_more else ""
    return files, next_offset, total


def _next_fsub_bot(chat_id, user_id, fsub_bots):
    if not fsub_bots:
        return None
    key = (chat_id, user_id)
    idx = RR.get(key, 0) % len(fsub_bots)
    RR[key] = idx + 1
    return fsub_bots[idx]


def _deep_link(chat_id, user_id, file_id, fsub_bots):
    bot = _next_fsub_bot(chat_id, user_id, fsub_bots)
    if not bot:
        return None
    return f"https://t.me/{bot.lstrip('@')}?start={file_id}"


def render_results(files, mode, chat_id, user_id, fsub_bots, start_num=1):
    if not files:
        return "<b>No results found.</b>", []
    if mode == "link":
        lines = []
        for num, f in enumerate(files, start=start_num):
            size = get_size(f.get("file_size", 0) or 0)
            name = f.get("file_name", "Unknown")
            link = _deep_link(chat_id, user_id, f.get("_id"), fsub_bots)
            if link:
                lines.append(f"**{num}.** 📁 {size} - [{name}]({link})")
        return "\n".join(lines), []
    buttons = []
    for f in files:
        size = get_size(f.get("file_size", 0) or 0)
        name = f.get("file_name", "Unknown")
        link = _deep_link(chat_id, user_id, f.get("_id"), fsub_bots)
        if link:
            buttons.append([InlineKeyboardButton(f"📂[{size}] {name}", url=link)])
    return "", buttons


def _filter_buttons(key, req, offset, lang, qual, filter_mode):
    row = []
    if filter_mode in ("filter", "multi_filter") and config.LANGUAGES:
        row.append(InlineKeyboardButton(
            "🌐 Languages" if lang == "any" else f"✅ {lang.title()}",
            callback_data=f"languages|{req}|{key}|{offset}"))
    if filter_mode == "multi_filter" and config.QUALITY:
        row.append(InlineKeyboardButton(
            "🎥 Quality" if qual == "any" else f"✅ {qual.title()}",
            callback_data=f"quality|{req}|{key}|{offset}"))
    elif filter_mode == "filter" and config.QUALITY and not config.LANGUAGES:
        row.append(InlineKeyboardButton(
            "🎥 Quality" if qual == "any" else f"✅ {qual.title()}",
            callback_data=f"quality|{req}|{key}|{offset}"))
    return row


def _pagination_row(key, req, offset, total, lang, qual, max_btn):
    row = []
    if offset >= max_btn:
        row.append(InlineKeyboardButton(
            "🔙 Back",
            callback_data=f"next|{req}|{key}|{offset - max_btn}|{lang}|{qual}"))
    pages = max(1, math.ceil(total / max_btn))
    row.append(InlineKeyboardButton(f"{offset // max_btn + 1}/{pages}",
                                    callback_data="p"))
    if offset + max_btn < total:
        row.append(InlineKeyboardButton(
            "Next ⏭",
            callback_data=f"next|{req}|{key}|{offset + max_btn}|{lang}|{qual}"))
    return row


def build_result_ui(mode, filter_mode, files, offset, total, key, req,
                    user_mention, time_taken, chat_id, user_id,
                    fsub_bots, lang, qual, max_btn):
    text, content_btns = render_results(files, mode, chat_id, user_id, fsub_bots,
                                         start_num=offset + 1)
    cap = (
        f"<b><blockquote expandable>👋 ʜᴇʏ {user_mention},\n\n"
        f"🍿 ʏᴏᴜʀ sᴇᴀʀᴄʜ  ⋟ {BUTTONS.get(key, '')}\n"
        f"🎯 sʜᴏᴡɴ ɪɴ  ⋟ {time_taken} sᴇᴄᴏɴᴅs</blockquote></b>"
    )
    if mode == "link":
        cap += "\n\n" + text
    rows = []
    if filter_mode in ("filter", "multi_filter"):
        filter_row = _filter_buttons(key, req, offset, lang, qual, filter_mode)
        if filter_row:
            rows.append(filter_row)
    rows.extend(content_btns)
    page_row = _pagination_row(key, req, offset, total, lang, qual, max_btn)
    if page_row:
        rows.append(page_row)
    return cap, rows


async def _run_search(key, req, search_text, lang="any", qual="any", offset=0, max_btn=10):
    started = time.perf_counter()
    files, next_offset, total = await get_search_results(
        search_text,
        language=None if lang == "any" else lang,
        quality=None if qual == "any" else qual,
        offset=offset,
        max_results=max_btn,
    )
    elapsed = round(time.perf_counter() - started, 2)
    _update_state(key, lang=lang, qual=qual)
    return files, next_offset, total, elapsed


def _search_filter(_, __, message):
    if not message.text or message.text.startswith("/"):
        return False
    if message.chat.type != enums.ChatType.PRIVATE:
        return True
    return message.from_user is not None and message.from_user.id not in temp.BANNED_USERS


async def _auto_delete(client, chat_id, message, delay):
    if delay <= 0 or not message:
        return
    try:
        await client.db.add_autodel(chat_id, [message.id], delay)
    except Exception:
        pass


@Client.on_message((filters.group | filters.private) & filters.text & filters.incoming
                   & filters.create(_search_filter))
async def give_filter(client: Bot, message):
    parsed = parse_search_query(message.text)
    key = f"{message.chat.id}-{message.id}-{int(time.time() * 1000)}"
    _remember(BUTTONS, key, parsed["display"])
    _remember(SEARCH_META, key, {"lang": "any", "qual": "any"})

    s = await message.reply("<b>🔍 Searching...</b>")
    req = message.from_user.id if message.from_user else 0
    mode = await client.db.get_search_mode()
    filter_mode = await client.db.get_filter_mode()
    max_btn = await client.db.get_max_btn()
    del_time = await client.db.get_del_time()
    fsub_bots = await client.db.get_fsub_bots()

    files, next_offset, total, elapsed = await _run_search(
        key, req, parsed["title"],
        lang=parsed["language"] or "any",
        qual=parsed["quality"] or "any",
        offset=0, max_btn=max_btn,
    )

    # ── no results ────────────────────────────────────────────────────
    if not files:
        query = parsed["display"]
        q_enc = query.replace(" ", "+")
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("🔍 Search on Google",
                                 url=f"https://www.google.com/search?q={q_enc}")
        ]])
        await s.edit(
            f"❌ No results found for <b>{query}</b>\n\n"
            f"💡 <i>Check spelling and try again.</i>",
            reply_markup=kb,
            disable_web_page_preview=True,
        )
        # log to channel
        try:
            u = message.from_user
            uname = f"@{u.username}" if u.username else (u.first_name or "Unknown")
            uid = u.id if u else 0
            await client.send_message(
                client.channel_id,
                f"#No_Result\n\n"
                f"Requester: {uname}\n"
                f"User ID: {uid}\n"
                f"Content: {query}"
            )
        except Exception as e:
            logger.warning(f"no-result log failed: {e}")
        await _auto_delete(client, message.chat.id, s, del_time)
        await _auto_delete(client, message.chat.id, message, del_time)
        return

    # ── no fsub bots configured ───────────────────────────────────────
    if not fsub_bots:
        await s.edit(
            "⚠️ <b>File delivery is not configured.</b>\n\n"
            "Please contact the bot admin to enable file delivery.",
        )
        await _auto_delete(client, message.chat.id, s, del_time)
        return

    user_mention = message.from_user.mention if message.from_user else "ᴀɴᴏɴʏᴍᴏᴜs"
    content, buttons = build_result_ui(
        mode, filter_mode, files, 0, total, key, req, user_mention, elapsed,
        chat_id=message.chat.id, user_id=req,
        fsub_bots=fsub_bots, lang=parsed["language"] or "any",
        qual=parsed["quality"] or "any", max_btn=max_btn,
    )
    try:
        await s.edit(content,
                     reply_markup=InlineKeyboardMarkup(buttons) if buttons else None,
                     disable_web_page_preview=True,
                     parse_mode=enums.ParseMode.HTML)
        await _auto_delete(client, message.chat.id, s, del_time)
        await _auto_delete(client, message.chat.id, message, del_time)
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r"^next\|"))
async def next_page(client: Bot, query: CallbackQuery):
    parts = query.data.split("|")
    if len(parts) < 6:
        return await query.answer("⚠️ Invalid callback", show_alert=True)
    _, req, key, offset, lang, qual = parts
    if int(req) not in (query.from_user.id, 0):
        return await query.answer("🔒 Not your search results!", show_alert=True)
    search = BUTTONS.get(key)
    if not search:
        return await query.answer("⚠️ Old message — search again.", show_alert=True)

    offset = int(offset)
    mode = await client.db.get_search_mode()
    filter_mode = await client.db.get_filter_mode()
    max_btn = await client.db.get_max_btn()
    fsub_bots = await client.db.get_fsub_bots()

    files, next_offset, total, elapsed = await _run_search(
        key, req, search, lang=lang, qual=qual, offset=offset, max_btn=max_btn)
    if not files:
        return await query.answer("❌ No more results", show_alert=True)

    content, buttons = build_result_ui(
        mode, filter_mode, files, offset, total, key, req,
        query.from_user.mention, elapsed,
        chat_id=query.message.chat.id, user_id=query.from_user.id,
        fsub_bots=fsub_bots, lang=lang, qual=qual, max_btn=max_btn,
    )
    try:
        await query.message.edit(content,
                                 reply_markup=InlineKeyboardMarkup(buttons) if buttons else None,
                                 disable_web_page_preview=True,
                                 parse_mode=enums.ParseMode.HTML)
        await query.answer()
    except MessageNotModified:
        await query.answer("📄 Already on this page!")


@Client.on_callback_query(filters.regex(r"^languages\|"))
async def languages_cb(client: Bot, query: CallbackQuery):
    _, req, key, offset = query.data.split("|")
    if int(req) not in (query.from_user.id, 0):
        return await query.answer("🔒 Not your search results!", show_alert=True)
    search = BUTTONS.get(key)
    if not search:
        return await query.answer("⚠️ Old message", show_alert=True)
    st = _state(key)
    langs = [x.lower() for x in config.LANGUAGES] or []
    if not langs:
        return await query.answer("😕 No language filters configured", show_alert=True)
    btn = []
    for i in range(0, len(langs), 2):
        row = []
        for l in langs[i:i + 2]:
            label = l.title() + (" •" if st["lang"] == l else "")
            row.append(InlineKeyboardButton(
                label, callback_data=f"pick_lang|{req}|{key}|{offset}|{l}|{st['qual']}"))
        btn.append(row)
    btn.append([InlineKeyboardButton("🌐 Any Language",
                                     callback_data=f"pick_lang|{req}|{key}|{offset}|any|{st['qual']}")])
    btn.append([InlineKeyboardButton("🔙 Back",
                                     callback_data=f"next|{req}|{key}|{offset}|{st['lang']}|{st['qual']}")])
    await query.message.edit(f"<b>🌐 Select Language for: {search}</b>",
                             reply_markup=InlineKeyboardMarkup(btn))
    await query.answer()


@Client.on_callback_query(filters.regex(r"^pick_lang\|"))
async def pick_lang_cb(client: Bot, query: CallbackQuery):
    _, req, key, offset, lang, qual = query.data.split("|")
    if int(req) not in (query.from_user.id, 0):
        return await query.answer("🔒 Not your search results!", show_alert=True)
    search = BUTTONS.get(key)
    if not search:
        return await query.answer("⚠️ Old message", show_alert=True)

    mode = await client.db.get_search_mode()
    filter_mode = await client.db.get_filter_mode()
    max_btn = await client.db.get_max_btn()
    fsub_bots = await client.db.get_fsub_bots()

    files, next_offset, total, elapsed = await _run_search(
        key, req, search, lang=lang, qual=qual, offset=0, max_btn=max_btn)
    if not files:
        return await query.answer("😕 No files with that language", show_alert=True)
    content, buttons = build_result_ui(
        mode, filter_mode, files, 0, total, key, req, query.from_user.mention, elapsed,
        chat_id=query.message.chat.id, user_id=query.from_user.id,
        fsub_bots=fsub_bots, lang=lang, qual=qual, max_btn=max_btn,
    )
    try:
        await query.message.edit(content,
                                 reply_markup=InlineKeyboardMarkup(buttons) if buttons else None,
                                 disable_web_page_preview=True,
                                 parse_mode=enums.ParseMode.HTML)
        await query.answer(f"✅ Showing {lang.title() if lang != 'any' else 'all languages'}")
    except MessageNotModified:
        await query.answer("Already showing this filter")


@Client.on_callback_query(filters.regex(r"^quality\|"))
async def quality_cb(client: Bot, query: CallbackQuery):
    _, req, key, offset = query.data.split("|")
    if int(req) not in (query.from_user.id, 0):
        return await query.answer("🔒 Not your search results!", show_alert=True)
    search = BUTTONS.get(key)
    if not search:
        return await query.answer("⚠️ Old message", show_alert=True)
    st = _state(key)
    quals = [x.lower() for x in config.QUALITY] or []
    if not quals:
        return await query.answer("😕 No quality filters configured", show_alert=True)
    btn = []
    for i in range(0, len(quals), 2):
        row = []
        for q in quals[i:i + 2]:
            label = q.upper() + (" •" if st["qual"] == q else "")
            row.append(InlineKeyboardButton(
                label, callback_data=f"pick_qual|{req}|{key}|{offset}|{st['lang']}|{q}"))
        btn.append(row)
    btn.append([InlineKeyboardButton("🎞 Any Quality",
                                     callback_data=f"pick_qual|{req}|{key}|{offset}|{st['lang']}|any")])
    btn.append([InlineKeyboardButton("🔙 Back",
                                     callback_data=f"next|{req}|{key}|{offset}|{st['lang']}|{st['qual']}")])
    await query.message.edit(f"<b>🎥 Select Quality for: {search}</b>",
                             reply_markup=InlineKeyboardMarkup(btn))
    await query.answer()


@Client.on_callback_query(filters.regex(r"^pick_qual\|"))
async def pick_qual_cb(client: Bot, query: CallbackQuery):
    _, req, key, offset, lang, qual = query.data.split("|")
    if int(req) not in (query.from_user.id, 0):
        return await query.answer("🔒 Not your search results!", show_alert=True)
    search = BUTTONS.get(key)
    if not search:
        return await query.answer("⚠️ Old message", show_alert=True)

    mode = await client.db.get_search_mode()
    filter_mode = await client.db.get_filter_mode()
    max_btn = await client.db.get_max_btn()
    fsub_bots = await client.db.get_fsub_bots()

    files, next_offset, total, elapsed = await _run_search(
        key, req, search, lang=lang, qual=qual, offset=0, max_btn=max_btn)
    if not files:
        return await query.answer("😕 No files with that quality", show_alert=True)
    content, buttons = build_result_ui(
        mode, filter_mode, files, 0, total, key, req, query.from_user.mention, elapsed,
        chat_id=query.message.chat.id, user_id=query.from_user.id,
        fsub_bots=fsub_bots, lang=lang, qual=qual, max_btn=max_btn,
    )
    try:
        await query.message.edit(content,
                                 reply_markup=InlineKeyboardMarkup(buttons) if buttons else None,
                                 disable_web_page_preview=True,
                                 parse_mode=enums.ParseMode.HTML)
        await query.answer(f"✅ Showing {qual.upper() if qual != 'any' else 'all qualities'}")
    except MessageNotModified:
        await query.answer("Already showing this filter")


@Client.on_callback_query(filters.regex(r"^p$"))
async def page_noop(client: Bot, query: CallbackQuery):
    await query.answer()
