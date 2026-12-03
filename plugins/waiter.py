# plugins/waiter.py
"""
Tiny "wait for the user's next message" helper.

Why: pyromod's ask/listen depends on handler order / library version, and in
Pyrogram only the FIRST matching handler of a group runs, so a catch-all
handler can steal the user's reply. This router runs in group=-1 (before every
normal handler), hands the reply to whoever is waiting, and stops propagation.

Needs `self.waiters = {}` in Bot.__init__ (bot.py).
"""
import asyncio

from pyrogram import filters

from bot import Bot


async def _not_command(_, __, m):
    return not (m.text and m.text.startswith("/"))


NOT_COMMAND = filters.create(_not_command)

DONE = object()   # sentinel returned by wait_for when the admin taps the "Done" button


def signal_done(client, chat_id, user_id) -> bool:
    """Called from the 'Done' inline button. True if a flow was waiting for it."""
    entry = client.waiters.get((chat_id, user_id))
    if entry and not entry[0].done() and entry[2]:     # entry[2] = allow_done
        entry[0].set_result(DONE)
        return True
    return False


def _drop(client, key, fut):
    cur = client.waiters.get(key)
    if cur and cur[0] is fut:          # don't remove a newer waiter
        client.waiters.pop(key, None)


async def wait_for(client, chat_id, user_id, flt=None, timeout=60, prompt=None,
                   allow_done=False, **send_kw):
    """Optionally send `prompt`, then wait for the next message matching `flt`.
    Returns the Message, DONE (if allow_done and the Done button was tapped),
    or None on timeout / when replaced by a newer wait."""
    key = (chat_id, user_id)

    old = client.waiters.pop(key, None)       # a newer command replaces the old wait
    if old and not old[0].done():
        old[0].set_result(None)

    fut = asyncio.get_running_loop().create_future()
    client.waiters[key] = (fut, flt, allow_done)   # register BEFORE sending the prompt
    try:
        if prompt:
            await client.send_message(chat_id, prompt, **send_kw)
        return await asyncio.wait_for(fut, timeout)
    except asyncio.TimeoutError:
        return None
    finally:
        _drop(client, key, fut)


@Bot.on_message(filters.private & filters.incoming, group=-1)
async def _waiter_router(client, message):
    if not message.from_user:
        return
    entry = client.waiters.get((message.chat.id, message.from_user.id))
    if not entry:
        return
    fut, flt, _ = entry
    if fut.done():
        return
    if flt is not None and not await flt(client, message):
        return                                  # not an answer -> normal handlers run
    fut.set_result(message)
    message.stop_propagation()
