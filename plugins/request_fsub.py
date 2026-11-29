# plugins/request_fsub.py
from pyrogram import Client
from pyrogram.enums import ChatMemberStatus
from bot import Bot


@Bot.on_chat_member_updated()
async def handle_Chatmembers(client: Bot, chat_member_updated):
    chat_id = chat_member_updated.chat.id
    if await client.db.reqChannel_exist(chat_id):
        old = chat_member_updated.old_chat_member
        if not old:
            return
        if old.status == ChatMemberStatus.MEMBER:
            user_id = old.user.id
            if await client.db.req_user_exist(chat_id, user_id):
                await client.db.del_req_user(chat_id, user_id)


@Bot.on_chat_join_request()
async def handle_join_request(client: Bot, chat_join_request):
    chat_id = chat_join_request.chat.id
    user_id = chat_join_request.from_user.id
    if await client.db.reqChannel_exist(chat_id):
        if not await client.db.req_user_exist(chat_id, user_id):
            await client.db.req_user(chat_id, user_id)
