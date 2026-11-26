# plugins/panel.py
import asyncio
import time
from pyrogram import Client, filters
from pyrogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import MessageNotModified

from bot import Bot, db
from config import *
from helper_func import get_exp_time, get_readable_time, admin
from datetime import datetime


# ═══════════════════════════════════════════════════════════════════════
#  IN-MEMORY PENDING-INPUT STORE
#  key   = (chat_id, user_id)
#  value = {"action": str, "extra": dict, "deadline": float}
#  A single global handler consumes it. 30-second hard limit.
# ═══════════════════════════════════════════════════════════════════════
PENDING = {}          # dict[(int, int), dict]
PENDING_TTL = 30      # seconds

def _set_pending(chat_id, user_id, action, extra=None):
    PENDING[(chat_id, user_id)] = {
        "action": action,
        "extra": extra or {},
        "deadline": time.time() + PENDING_TTL,
    }

def _pop_pending(chat_id, user_id):
    return PENDING.pop((chat_id, user_id), None)

def _pending_alive(entry):
    return entry and time.time() <= entry["deadline"]


# ═══════════════════════════════════════════════════════════════════════
#  SMALL HELPERS
# ═══════════════════════════════════════════════════════════════════════
def mark(b): return "✅" if b else "❌"

def back_kb(target, label="« ʙᴀᴄᴋ"):
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, callback_data=target)]])


async def safe_edit(query, text, markup=None, disable_preview=True):
    try:
        await query.message.edit_text(
            text=text, reply_markup=markup, disable_web_page_preview=disable_preview
        )
    except MessageNotModified:
        pass


# ═══════════════════════════════════════════════════════════════════════
#  MAIN PANEL BUILDER  (called from /settings and every "back to settings")
# ═══════════════════════════════════════════════════════════════════════
async def build_main_panel():
    total_channels   = len(await db.show_channels())
    total_admins     = len(await db.get_all_admins())
    total_banned     = len(await db.get_ban_users())
    fsub_stats       = await db.get_fsub_stats()
    auto_delete_on   = await db.get_auto_delete_status()
    auto_delete_time = await db.get_del_timer()
    protect_on       = await db.get_protect_content()
    hide_caption     = await db.get_hide_caption()
    button_on        = await db.get_button_status()
    shortner_on      = await db.get_shortner_status()
    verify_on        = await db.verification_status()
    verify_time      = await db.get_verify_expire()

    text = f"""<b>⚙️ Bᴏᴛ Sᴇᴛᴛɪɴɢs Pᴀɴᴇʟ</b>

<blockquote expandable><b>📊 Sᴛᴀᴛs
» Fᴏʀᴄᴇ-Sᴜʙ Cʜᴀɴɴᴇʟs : <code>{total_channels}</code> (enabled {fsub_stats['enabled']})
» Aᴅᴍɪɴs : <code>{total_admins}</code>
» Bᴀɴɴᴇᴅ Usᴇʀs : <code>{total_banned}</code>

🛡 Fɪʟᴇ
» Pʀᴏᴛᴇᴄᴛ : {mark(protect_on)}
» Hɪᴅᴇ Cᴀᴘᴛɪᴏɴ : {mark(hide_caption)}
» Cʜᴀɴɴᴇʟ Bᴜᴛᴛᴏɴ : {mark(button_on)}
» Sʜᴏʀᴛᴇɴᴇʀ : {mark(shortner_on)}
» Vᴇʀɪғʏ : {mark(verify_on)}

⏱ Tɪᴍᴇʀs
» Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ : {mark(auto_delete_on)} (<code>{auto_delete_time}s</code>)
» Vᴇʀɪғʏ Exᴘɪʀʏ : <code>{get_exp_time(verify_time)}</code></b></blockquote>"""

    kb = [
        # Row 1 — file toggles
        [InlineKeyboardButton(f"🛡 Pʀᴏᴛᴇᴄᴛ: {mark(protect_on)}",
                              callback_data=f"toggle_protect_{'off' if protect_on else 'on'}"),
         InlineKeyboardButton(f"🙈 Hɪᴅᴇ Cᴀᴘ: {mark(hide_caption)}",
                              callback_data=f"toggle_hidecap_{'off' if hide_caption else 'on'}")],
        [InlineKeyboardButton(f"🔘 Bᴜᴛᴛᴏɴ: {mark(button_on)}",
                              callback_data=f"toggle_channel_button_{'off' if button_on else 'on'}"),
         InlineKeyboardButton(f"🔗 Sʜᴏʀᴛ: {mark(shortner_on)}",
                              callback_data=f"toggle_shortner_{'off' if shortner_on else 'on'}")],
        [InlineKeyboardButton(f"✅ Vᴇʀɪғʏ: {mark(verify_on)}",
                              callback_data=f"toggle_verification_{'off' if verify_on else 'on'}"),
         InlineKeyboardButton(f"⏱ Aᴜᴛᴏ-Dᴇʟ: {mark(auto_delete_on)}",
                              callback_data=f"toggle_auto_delete_{'off' if auto_delete_on else 'on'}")],
        # Row 2 — sections
        [InlineKeyboardButton("👤 Aᴅᴍɪɴs",      callback_data="p_admin"),
         InlineKeyboardButton("📢 Fᴏʀᴄᴇ-Sᴜʙ",   callback_data="p_fsub")],
        [InlineKeyboardButton("📝 Cᴀᴘᴛɪᴏɴ",      callback_data="p_caption"),
         InlineKeyboardButton("🔘 Bᴜᴛᴛᴏɴ",       callback_data="p_button")],
        [InlineKeyboardButton("🔗 Sʜᴏʀᴛ / Vᴇʀɪғʏ", callback_data="p_short"),
         InlineKeyboardButton("⏱ Tɪᴍᴇʀs",       callback_data="p_timer")],
        [InlineKeyboardButton("🚫 Bᴀɴ Lɪsᴛ", callback_data="p_bans"),
         InlineKeyboardButton("📊 Sᴛᴀᴛs",        callback_data="p_stats")],
        [InlineKeyboardButton("🔄 Rᴇғʀᴇsʜ",      callback_data="settings"),
         InlineKeyboardButton("✖ Cʟᴏsᴇ",         callback_data="close")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  /settings — the ONLY admin entry point
# ═══════════════════════════════════════════════════════════════════════
@Bot.on_message(filters.command("settings") & filters.private & admin)
async def settings_cmd(client: Client, message: Message):
    text, kb = await build_main_panel()
    await message.reply_photo(
        photo=START_PIC, caption=text, reply_markup=kb,
        message_effect_id=5104841245755180586,   # 🔥
    )

# ═══════════════════════════════════════════════════════════════════════
#  SECTION: ADMINS
# ═══════════════════════════════════════════════════════════════════════
async def _admins_panel_text():
    admins = await db.get_all_admins()
    body = "\n".join(f"• <code>{a}</code>" for a in admins) or "— none —"
    text = f"<b>👤 Aᴅᴍɪɴs ({len(admins)})</b>\n\n<blockquote>{body}</blockquote>"
    kb = [
        [InlineKeyboardButton("➕ Aᴅᴅ", callback_data="p_admin_add"),
         InlineKeyboardButton("➖ Rᴇᴍᴏᴠᴇ", callback_data="p_admin_rm")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: FORCE-SUB
# ═══════════════════════════════════════════════════════════════════════
async def _fsub_panel(client: Client):
    channels = await db.show_channels()
    if not channels:
        body = "— no channels —"
    else:
        lines = []
        for cid in channels:
            try:
                chat = await client.get_chat(cid)
                mode = await db.get_channel_mode(cid)
                lines.append(f"{'🟢' if mode == 'on' else '🔴'} {chat.title} · <code>{cid}</code>")
            except Exception:
                lines.append(f"⚠️ <code>{cid}</code> (unavailable)")
        body = "\n".join(lines)

    text = f"<b>📢 Fᴏʀᴄᴇ-Sᴜʙ Cʜᴀɴɴᴇʟs ({len(channels)})</b>\n\n<blockquote>{body}</blockquote>"
    kb = [
        [InlineKeyboardButton("➕ Aᴅᴅ Cʜᴀɴɴᴇʟ", callback_data="p_fsub_add"),
         InlineKeyboardButton("➖ Rᴇᴍᴏᴠᴇ", callback_data="p_fsub_rm")],
        [InlineKeyboardButton("🟢/🔴 Tᴏɢɢʟᴇ Mᴏᴅᴇ", callback_data="p_fsub_mode")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: CAPTION
# ═══════════════════════════════════════════════════════════════════════
async def _caption_panel():
    cap = await db.get_custom_caption()
    hide = await db.get_hide_caption()
    preview = (cap[:120] + ("…" if len(cap) > 120 else "")) if cap else "— not set —"
    text = (f"<b>📝 Cᴀᴘᴛɪᴏɴ Sᴇᴛᴛɪɴɢs</b>\n\n"
            f"<blockquote><b>Hɪᴅᴇ Cᴀᴘᴛɪᴏɴ:</b> {mark(hide)}\n"
            f"<b>Cᴜʀʀᴇɴᴛ:</b> <code>{preview}</code></blockquote>")
    kb = [
        [InlineKeyboardButton(f"🙈 Tᴏɢɢʟᴇ Hɪᴅᴇ: {mark(hide)}",
                              callback_data=f"toggle_hidecap_{'off' if hide else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ Cᴀᴘᴛɪᴏɴ", callback_data="p_caption_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: CHANNEL BUTTON
# ═══════════════════════════════════════════════════════════════════════
async def _button_panel():
    data = await db.get_button()
    on = await db.get_button_status()
    text = (f"<b>🔘 Cʜᴀɴɴᴇʟ Bᴜᴛᴛᴏɴ</b>\n\n"
            f"<blockquote><b>Sᴛᴀᴛᴜs:</b> {mark(on)}\n"
            f"<b>Tᴇxᴛ:</b> <code>{data['text']}</code>\n"
            f"<b>URL:</b> <code>{data['url']}</code></blockquote>")
    kb = [
        [InlineKeyboardButton(f"🔘 Tᴏɢɢʟᴇ: {mark(on)}",
                              callback_data=f"toggle_channel_button_{'off' if on else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ Bᴜᴛᴛᴏɴ", callback_data="p_button_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: SHORTENER + VERIFICATION
# ═══════════════════════════════════════════════════════════════════════
async def _short_panel():
    shtr = await db.get_shortner()
    shtr_on = await db.get_shortner_status()
    vry_on = await db.verification_status()
    vry_time = await db.get_verify_expire()
    tut = await db.get_tutorial()
    text = (f"<b>🔗 Sʜᴏʀᴛᴇɴᴇʀ & Vᴇʀɪғɪᴄᴀᴛɪᴏɴ</b>\n\n"
            f"<blockquote><b>Sʜᴏʀᴛᴇɴᴇʀ:</b> {mark(shtr_on)}\n"
            f"» API: <code>{shtr['api']}</code>\n"
            f"» URL: <code>{shtr['url']}</code>\n"
            f"<b>Vᴇʀɪғɪᴄᴀᴛɪᴏɴ:</b> {mark(vry_on)}\n"
            f"» Exᴘɪʀʏ: <code>{get_exp_time(vry_time)}</code>\n"
            f"» Tᴜᴛᴏʀɪᴀʟ: <code>{tut}</code></blockquote>")
    kb = [
        [InlineKeyboardButton(f"🔗 Sʜᴏʀᴛ: {mark(shtr_on)}",
                              callback_data=f"toggle_shortner_{'off' if shtr_on else 'on'}"),
         InlineKeyboardButton(f"✅ Vᴇʀɪғʏ: {mark(vry_on)}",
                              callback_data=f"toggle_verification_{'off' if vry_on else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ API+URL", callback_data="p_short_set"),
         InlineKeyboardButton("🎓 Sᴇᴛ Tᴜᴛᴏʀɪᴀʟ", callback_data="p_tut_set")],
        [InlineKeyboardButton("🔐 Sᴇᴛ Vᴇʀɪғʏ Exᴘɪʀʏ", callback_data="p_vry_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: TIMERS
# ═══════════════════════════════════════════════════════════════════════
async def _timer_panel():
    auto_on = await db.get_auto_delete_status()
    auto_time = await db.get_del_timer()
    fs_time = await db.get_fs_timer()
    text = (f"<b>⏱ Tɪᴍᴇʀs</b>\n\n"
            f"<blockquote><b>Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ:</b> {mark(auto_on)}  ·  "
            f"<code>{auto_time}s</code>\n"
            f"<b>Fᴏʀᴄᴇ-Sᴜʙ Lɪɴᴋ Exᴘɪʀʏ:</b> <code>{fs_time}s</code>  "
            f"(<code>{get_exp_time(fs_time)}</code>)</blockquote>")
    kb = [
        [InlineKeyboardButton(f"⏱ Aᴜᴛᴏ-Dᴇʟ: {mark(auto_on)}",
                              callback_data=f"toggle_auto_delete_{'off' if auto_on else 'on'}")],
        [InlineKeyboardButton("✏️ Sᴇᴛ Aᴜᴛᴏ-Dᴇʟ Tɪᴍᴇ", callback_data="p_dlt_set"),
         InlineKeyboardButton("✏️ Sᴇᴛ F-S Lɪɴᴋ Exᴘ", callback_data="p_fs_set")],
        [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")],
    ]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: STATS
# ═══════════════════════════════════════════════════════════════════════
async def _stats_panel(client: Client):
    users = await db.full_userbase()
    admins = await db.get_all_admins()
    banned = await db.get_ban_users()
    channels = await db.show_channels()
    fsub_stats = await db.get_fsub_stats()
    total_verify = await db.get_total_verify_count()
    uptime = get_readable_time((datetime.now() - client.uptime).seconds)

    text = f"""<b>📊 Bᴏᴛ Sᴛᴀᴛs</b>

<blockquote expandable><b>⏳ Uᴘᴛɪᴍᴇ:</b> <code>{uptime}</code>
<b>👥 Usᴇʀs:</b> <code>{len(users)}</code>
<b>👤 Aᴅᴍɪɴs:</b> <code>{len(admins)}</code>
<b>🚫 Bᴀɴɴᴇᴅ:</b> <code>{len(banned)}</code>
<b>📢 Fᴏʀᴄᴇ-Sᴜʙ:</b> <code>{len(channels)}</code> (enabled {fsub_stats['enabled']})
<b>✅ Tᴏᴛᴀʟ Vᴇʀɪғɪᴇᴅ Tᴏᴅᴀʏ:</b> <code>{total_verify}</code></b></blockquote>"""
    kb = [[InlineKeyboardButton("🔄 Rᴇғʀᴇsʜ", callback_data="p_stats"),
           InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")]]
    return text, InlineKeyboardMarkup(kb)


# ═══════════════════════════════════════════════════════════════════════
#  SECTION: BAN LIST (view-only from panel — /ban /unban unchanged)
# ═══════════════════════════════════════════════════════════════════════
async def _ban_panel(client: Client):
    banned = await db.get_ban_users()
    if not banned:
        body = "— no banned users —"
    else:
        lines = []
        for uid in banned:
            try:
                u = await client.get_users(uid)
                lines.append(f"• <a href='tg://user?id={uid}'>{u.first_name}</a> · <code>{uid}</code>")
            except Exception:
                lines.append(f"• <code>{uid}</code> (unresolved)")
        body = "\n".join(lines)
    text = f"<b>🚫 Bᴀɴɴᴇᴅ Usᴇʀs ({len(banned)})</b>\n\n<blockquote expandable>{body}</blockquote>"
    kb = [[InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data="settings")]]
    return text, InlineKeyboardMarkup(kb)



# ═══════════════════════════════════════════════════════════════════════
#  30-SECOND PENDING INPUT CONSUMER
# ═══════════════════════════════════════════════════════════════════════

def _expired(entry):
    return time.time() > entry["deadline"]

def _try_int(s):
    try:    return int(s.strip())
    except: return None

async def _process_pending(client, message, entry):
    """Return (ok: bool, reply_text: str, back_target: str)."""
    action = entry["action"]
    text = (message.text or "").strip()

    # ---- admin_add ----
    if action == "admin_add":
        uid = _try_int(text)
        if uid is None or len(str(abs(uid))) < 6:
            return False, "❌ Invalid user ID. Send a numeric Telegram ID.", "p_admin"
        if await db.admin_exist(uid):
            return False, f"⚠️ <code>{uid}</code> is already an admin.", "p_admin"
        await db.add_admin(uid)
        return True, f"✅ Admin <code>{uid}</code> added.", "p_admin"

    # ---- fsub_add ----
    if action == "fsub_add":
        cid = _try_int(text)
        if cid is None or not str(cid).startswith("-100"):
            return False, "❌ Invalid channel ID (must start with -100).", "p_fsub"
        if await db.channel_exist(cid):
            return False, f"⚠️ Channel <code>{cid}</code> already exists.", "p_fsub"
        try:
            chat = await client.get_chat(cid)
            from pyrogram.enums import ChatMemberStatus, ChatType
            if chat.type not in (ChatType.CHANNEL, ChatType.SUPERGROUP):
                return False, "❌ Not a channel/supergroup.", "p_fsub"
            bot_member = await client.get_chat_member(chat.id, "me")
            if bot_member.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER):
                return False, "❌ Bot must be admin in that chat.", "p_fsub"
        except Exception as e:
            return False, f"❌ Cannot access channel: <code>{e}</code>", "p_fsub"
        await db.add_channel(cid)
        return True, f"✅ Channel <code>{cid}</code> added.", "p_fsub"

    # ---- caption_set ----
    if action == "caption_set":
        if not text:
            return False, "❌ Caption cannot be empty.", "p_caption"
        await db.set_custom_caption(text)
        return True, "✅ Caption updated.", "p_caption"

    # ---- button_set ----
    if action == "button_set":
        if "|" not in text:
            return False, "❌ Format: <code>Text | https://t.me/link</code>", "p_button"
        label, url = [x.strip() for x in text.split("|", 1)]
        if not label or not url.startswith(("http://", "https://", "tg://")):
            return False, "❌ Invalid text or URL.", "p_button"
        await db.set_button(label, url)
        return True, "✅ Button updated.", "p_button"

    # ---- short_set ----
    if action == "short_set":
        if "|" not in text:
            return False, "❌ Format: <code>API_KEY | https://shorturl.com/api</code>", "p_short"
        api, url = [x.strip() for x in text.split("|", 1)]
        if not url.startswith(("http://", "https://")):
            return False, "❌ Invalid shortener URL.", "p_short"
        await db.set_shortner(api, url)
        return True, "✅ Shortener updated.", "p_short"

    # ---- tut_set ----
    if action == "tut_set":
        if not text.startswith(("http://", "https://")):
            return False, "❌ Must start with http:// or https://", "p_short"
        await db.set_tutorial(text)
        return True, "✅ Tutorial updated.", "p_short"

    # ---- vry_set ----
    if action == "vry_set":
        n = _try_int(text)
        if n is None or n <= 0:
            return False, "❌ Send a positive integer (seconds).", "p_short"
        await db.set_verify_expire(n)
        return True, f"✅ Verify expiry set to <code>{n}s</code>.", "p_short"

    # ---- dlt_set ----
    if action == "dlt_set":
        n = _try_int(text)
        if n is None or n < 0:
            return False, "❌ Send a non-negative integer (seconds).", "p_timer"
        await db.set_del_timer(n)
        return True, f"✅ Auto-delete set to <code>{n}s</code>.", "p_timer"

    # ---- fs_set ----
    if action == "fs_set":
        n = _try_int(text)
        if n is None or n <= 0:
            return False, "❌ Send a positive integer (seconds).", "p_timer"
        await db.set_fs_timer(n)
        return True, f"✅ Force-sub link expiry set to <code>{n}s</code>.", "p_timer"

    return False, "⚠️ Unknown action.", "settings"


@Bot.on_message(filters.private & filters.text & ~filters.command([
    "start", "help", "settings", "plan", "myplan",
    "ban", "unban", "banlist", "broadcast", "pbroadcast", "dbroadcast",
    "batch", "genlink", "custom_batch", "request", "stats", "users",
    "dlt_time", "check_dlt_time", "setcaption", "getcaption", "setbutton",
    "getbutton", "setshortner", "getshortner", "settut", "gettut",
    "verify_time", "check_verify", "fs_exp", "check_fs", "count", "cc",
    "add_admin", "deladmin", "admins", "addchnl", "delchnl", "listchnl",
    "fsub_mode", "addpremium", "remove_premium", "premium_users",
    "fsub_t", "fsettings", "spoiler", "hidespoiler",
]))
async def pending_input_handler(client: Client, message: Message):
    key = (message.chat.id, message.from_user.id)
    entry = PENDING.get(key)
    if not entry:
        return

    # Admin-only guard
    if not (message.from_user.id == OWNER_ID or await db.admin_exist(message.from_user.id)):
        return

    # Hard timeout — reject anything after the deadline, then clear
    if _expired(entry):
        PENDING.pop(key, None)
        return await message.reply(
            "⌛ <b>Tɪᴍᴇ ʟɪᴍɪᴛ ᴇxᴘɪʀᴇᴅ.</b>\n"
            "The 30-second window has passed. Start again from <b>/settings</b>.",
            quote=True,
        )

    ok, reply_text, back = await _process_pending(client, message, entry)

    if ok:
        PENDING.pop(key, None)
        await message.reply(
            reply_text,
            quote=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« ʙᴀᴄᴋ", callback_data=back)]
            ]),
        )
    else:
        # Wrong value BUT within window → keep pending, let them retry
        remaining = int(entry["deadline"] - time.time())
        await message.reply(
            f"{reply_text}\n\n⏱ <i>Still have {remaining}s — try again.</i>",
            quote=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« ᴄᴀɴᴄᴇʟ", callback_data=back)]
            ]),
        )
