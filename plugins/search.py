# plugins/search.py
# Search bot UI: buttons -> deep link to fsub bot (round-robin).
# Reads the shared index-bot file DB (FILE_URI_1..10), fields:
#   {_id, source, file_id, file_name, file_size, caption}
# No inline mode. No Atlas/Text backend. No profile/force-sub here
# (force-sub is the fsub bot's job).

import asyncio
import logging
import math
import re
import time
from collections import OrderedDict

from motor.motor_asyncio import AsyncIOMotorClient
from pyrogram import Client, filters, enums
from pyrogram.errors import MessageNotModified
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

import config
from bot import Bot
from utils import get_size, temp  # get_size helper (add if missing)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# ─────────────────────────────────────────────────────────────────────────────
# Shards (FILE_URI_1..10)
# ─────────────────────────────────────────────────────────────────────────────
_collections = []
_clients = []

for uri in config.FILE_URIS:
    cl = AsyncIOMotorClient(uri)
    _clients.append(cl)
    _collections.append(cl[config.FILE_DB_NAME][config.FILE_COLLECTION_NAME])

if not _collections:
    raise RuntimeError("At least FILE_URI_1 is required")

logger.info("Search shards enabled: %d", len(_collections))

# ─────────────────────────────────────────────────────────────────────────────
# In-memory state
# ─────────────────────────────────────────────────────────────────────────────
BUTTONS = {}         # key -> display query string
SEARCH_META = {}     # key -> {lang, qual}
_CACHE_MAX = 512
RR = {}              # (chat_id, user_id) -> round-robin counter (for FSUB_BOTS)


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


# ─────────────────────────────────────────────────────────────────────────────
# Query parser (title/year/language/quality)
# ─────────────────────────────────────────────────────────────────────────────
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

    return {
        "title": main_title, "year": year, "language": language,
        "quality": quality, "original": original, "display": display,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Search — regex on file_name + caption, merge across shards
# ─────────────────────────────────────────────────────────────────────────────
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
    """Return (files, next_offset, total)."""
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
    # No created_at in the index doc — order by _id (sha1, arbitrary but stable)
    merged.sort(key=lambda d: d.get("_id", ""))
    total = len(merged)  # approximate (capped by fetch_limit × shards)
    page = merged[offset:offset + max_results + 1]
    has_more = len(page) > max_results
    files = page[:max_results]
    next_offset = offset + max_results if has_more else ""
    return files, next_offset, total


# ─────────────────────────────────────────────────────────────────────────────
# Round-robin deep link to fsub bots
# ─────────────────────────────────────────────────────────────────────────────
def _next_fsub(chat_id, user_id):
    if not config.FSUB_BOTS:
        return None
    key = (chat_id, user_id)
    idx = RR.get(key, 0) % len(config.FSUB_BOTS)
    RR[key] = idx + 1
    return config.FSUB_BOTS[idx]


def _deep_link(chat_id, user_id, file_id):
    bot = _next_fsub(chat_id, user_id)
    if not bot:
        return None
    return f"https://t.me/{bot.lstrip('@')}?start={file_id}"


# ─────────────────────────────────────────────────────────────────────────────
# Rendering — buttons -> deep links (no inline mode)
# ─────────────────────────────────────────────────────────────────────────────
def _file_link(chat_id, user_id, file):
    fid = file.get("_id")
    return _deep_link(chat_id, user_id, fid)


def render_results(files, chat_id, user_id, start_num=1):
    if not files:
        return "<b>No results found.</b>", []

    if config.HYPER_MODE:
        lines = []
        for num, f in enumerate(files, start=start_num):
            size = get_size(f.get("file_size", 0) or 0)
            name = f.get("file_name", "Unknown")
            link = _file_link(chat_id, user_id, f)
            lines.append(f"**{num}.** 📁 {size} - [{name}]({link})")
        return "\n".join(lines), []

    buttons = []
    if config.SINGLE_BUTTON:
        for f in files:
            size = get_size(f.get("file_size", 0) or 0)
            name = f.get("file_name", "Unknown")
            link = _file_link(chat_id, user_id, f)
            if link:
                buttons.append([InlineKeyboardButton(f"📂[{size}] {name}", url=link)])
    else:
        for f in files:
            size = get_size(f.get("file_size", 0) or 0)
            name = f.get("file_name", "Unknown")
            link = _file_link(chat_id, user_id, f)
            if link:
                buttons.append([
                    InlineKeyboardButton(name, url=link),
                    InlineKeyboardButton(size, url=link),
                ])
    return "", buttons


# ─────────────────────────────────────────────────────────────────────────────
# Pagination + filter buttons
# ─────────────────────────────────────────────────────────────────────────────
def _pagination_row(key, req, offset, total, lang, qual):
    row = []
    if offset >= config.MAX_BTN:
        row.append(InlineKeyboardButton(
            "🔙 Back",
            callback_data=f"next|{req}|{key}|{offset - config.MAX_BTN}|{lang}|{qual}",
        ))
    pages = max(1, math.ceil(total / config.MAX_BTN))
    row.append(InlineKeyboardButton(f"{offset // config.MAX_BTN + 1}/{pages}", callback_data="p"))
    if offset + config.MAX_BTN < total:
        row.append(InlineKeyboardButton(
            "Next ⏭",
            callback_data=f"next|{req}|{key}|{offset + config.MAX_BTN}|{lang}|{qual}",
        ))
    return row


def _filter_buttons(key, req, offset, lang, qual):
    if not config.LANGUAGES and not config.QUALITY:
        return []
    lang_text = "🌐 Languages" if lang == "any" else f"✅ {lang.title()}"
    qual_text = "🎥 Quality" if qual == "any" else f"✅ {qual.title()}"
    row = []
    if config.LANGUAGES:
        row.append(InlineKeyboardButton(
            lang_text, callback_data=f"languages|{req}|{key}|{offset}"))
    if config.QUALITY:
        row.append(InlineKeyboardButton(
            qual_text, callback_data=f"quality|{req}|{key}|{offset}"))
    return [row] if row else []


def build_result_ui(search, files, offset, total, key, req, user_mention,
                    time_taken, chat_id, user_id):
    st = _state(key)
    lang, qual = st["lang"], st["qual"]

    text, buttons = render_results(files, chat_id, user_id, start_num=offset + 1)
    cap = (
        f"<b><blockquote expandable>👋 ʜᴇʏ {user_mention},\n\n"
        f"🍿 ʏᴏᴜʀ sᴇᴀʀᴄʜ  ⋟ {search}\n"
        f"🎯 sʜᴏᴡɴ ɪɴ  ⋟ {time_taken} sᴇᴄᴏɴᴅs</blockquote></b>"
    )
    if config.HYPER_MODE:
        cap += "\n\n" + text
    page_row = _pagination_row(key, req, offset, total, lang, qual)
    filter_row = _filter_buttons(key, req, offset, lang, qual)
    buttons = ([page_row] if page_row else []) + filter_row + buttons
    buttons.append([InlineKeyboardButton("❌ Close", callback_data="c")])
    return cap, buttons


# ─────────────────────────────────────────────────────────────────────────────
# Core search runner
# ─────────────────────────────────────────────────────────────────────────────
async def _run_search(key, req, search_text, lang="any", qual="any", offset=0):
    started = time.perf_counter()
    files, next_offset, total = await get_search_results(
        search_text,
        language=None if lang == "any" else lang,
        quality=None if qual == "any" else qual,
        offset=offset,
        max_results=config.MAX_BTN,
    )
    elapsed = round(time.perf_counter() - started, 2)
    _update_state(key, lang=lang, qual=qual)
    return files, next_offset, total, elapsed


# ─────────────────────────────────────────────────────────────────────────────
# Handlers
# ─────────────────────────────────────────────────────────────────────────────
def _search_filter(_, __, message):
    if not message.text or message.text.startswith("/"):
        return False
    if message.chat.type != enums.ChatType.PRIVATE:
        return True
    return message.from_user is not None and message.from_user.id not in temp.BANNED_USERS


@Client.on_message((filters.group | filters.private) & filters.text & filters.incoming
                   & filters.create(_search_filter))
async def give_filter(client: Bot, message):
    parsed = parse_search_query(message.text)
    key = f"{message.chat.id}-{message.id}-{int(time.time() * 1000)}"
    _remember(BUTTONS, key, parsed["display"])
    _remember(SEARCH_META, key, {"lang": "any", "qual": "any"})

    s = await message.reply("<b>🔍 Searching...</b>")
    req = message.from_user.id if message.from_user else 0

    files, next_offset, total, elapsed = await _run_search(
        key, req, parsed["title"],
        lang=parsed["language"] or "any",
        qual=parsed["quality"] or "any",
        offset=0,
    )
    if not files:
        await s.edit(f"❌ No results found for <b>{parsed['display']}</b>")
        return

    user_mention = message.from_user.mention if message.from_user else "ᴀɴᴏɴʏᴍᴏᴜs"
    content, buttons = build_result_ui(
        parsed["display"], files, 0, total, key, req, user_mention, elapsed,
        chat_id=message.chat.id, user_id=req,
    )
    try:
        await s.edit(content, reply_markup=InlineKeyboardMarkup(buttons),
                     disable_web_page_preview=True, parse_mode=enums.ParseMode.HTML)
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
    files, next_offset, total, elapsed = await _run_search(
        key, req, search, lang=lang, qual=qual, offset=offset)
    if not files:
        return await query.answer("❌ No more results", show_alert=True)

    content, buttons = build_result_ui(
        search, files, offset, total, key, req, query.from_user.mention, elapsed,
        chat_id=query.message.chat.id, user_id=query.from_user.id,
    )
    try:
        await query.message.edit(content, reply_markup=InlineKeyboardMarkup(buttons),
                                 disable_web_page_preview=True, parse_mode=enums.ParseMode.HTML)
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
    # simple list from config (no DB scan for now)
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

    files, next_offset, total, elapsed = await _run_search(
        key, req, search, lang=lang, qual=qual, offset=0)
    if not files:
        return await query.answer("😕 No files with that language", show_alert=True)
    content, buttons = build_result_ui(
        search, files, 0, total, key, req, query.from_user.mention, elapsed,
        chat_id=query.message.chat.id, user_id=query.from_user.id,
    )
    try:
        await query.message.edit(content, reply_markup=InlineKeyboardMarkup(buttons),
                                 disable_web_page_preview=True, parse_mode=enums.ParseMode.HTML)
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

    files, next_offset, total, elapsed = await _run_search(
        key, req, search, lang=lang, qual=qual, offset=0)
    if not files:
        return await query.answer("😕 No files with that quality", show_alert=True)
    content, buttons = build_result_ui(
        search, files, 0, total, key, req, query.from_user.mention, elapsed,
        chat_id=query.message.chat.id, user_id=query.from_user.id,
    )
    try:
        await query.message.edit(content, reply_markup=InlineKeyboardMarkup(buttons),
                                 disable_web_page_preview=True, parse_mode=enums.ParseMode.HTML)
        await query.answer(f"✅ Showing {qual.upper() if qual != 'any' else 'all qualities'}")
    except MessageNotModified:
        await query.answer("Already showing this filter")


@Client.on_callback_query(filters.regex(r"^c$"))
async def close_cb(client: Bot, query: CallbackQuery):
    try:
        await query.message.delete()
    except Exception:
        pass
    await query.answer()
