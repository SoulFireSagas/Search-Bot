# plugins/request_fsub.py
from pyrogram.enums import ChatMemberStatus
from bot import Bot
from config import LOGGER


_log = LOGGER("request_fsub")


@Bot.on_chat_member_updated()
async def handle_Chatmembers(client: Bot, chat_member_updated):
    try:
        chat = getattr(chat_member_updated, "chat", None)
        old = getattr(chat_member_updated, "old_chat_member", None)
        new = getattr(chat_member_updated, "new_chat_member", None)
        if not chat or not old or not getattr(old, "user", None):
            return

        chat_id = chat.id
        if not await client.db.reqChannel_exist(chat_id):
            return

        new_status = getattr(new, "status", None)
        if old.status in {ChatMemberStatus.MEMBER, ChatMemberStatus.RESTRICTED} and new_status in {
            None,
            ChatMemberStatus.LEFT,
            ChatMemberStatus.BANNED,
        }:
            user_id = old.user.id
            if await client.db.req_user_exist(chat_id, user_id):
                await client.db.del_req_user(chat_id, user_id)
    except Exception as e:
        # L15 FIX: log instead of silently swallowing
        _log.warning(f"[{getattr(client, 'bot_id', 'bot')}] chat_member_updated error: {e}")


@Bot.on_chat_join_request()
async def handle_join_request(client: Bot, chat_join_request):
    try:
        chat = getattr(chat_join_request, "chat", None)
        user = getattr(chat_join_request, "from_user", None)
        if not chat or not user:
            return

        chat_id = chat.id
        user_id = user.id
        if await client.db.reqChannel_exist(chat_id):
            if not await client.db.req_user_exist(chat_id, user_id):
                await client.db.req_user(chat_id, user_id)
    except Exception as e:
        # L15 FIX: log instead of silently swallowing
        _log.warning(f"[{getattr(client, 'bot_id', 'bot')}] chat_join_request error: {e}")
