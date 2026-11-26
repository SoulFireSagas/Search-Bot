@Bot.on_message(filters.private & filters.command(['spoiler', 'hidespoiler']) & admin)
async def spoiler_photo(bot: Bot, message: Message):
    # Check if user replied to a photo
    if not message.reply_to_message:
        await message.reply_text(
            "**Usage:**\n"
            "Reply to a photo with `/spoiler` to resend it as hidden content\n\n"
            "Or send /spoiler with a photo directly"
        )
        return
    
    # Handle replied photo
    if message.reply_to_message.photo:
        try:
            await message.reply_to_message.copy(
                message.chat.id,
                reply_to_message_id=message.reply_to_message.id,
                has_spoiler=True
            )
        except Exception as e:
            await message.reply_text(f"❌ Failed to send spoiler: {e}")
    
    # Handle replied document (if it's an image)
    elif message.reply_to_message.document:
        mime_type = message.reply_to_message.document.mime_type or ""
        if mime_type.startswith('image/'):
            try:
                await message.reply_to_message.copy(
                    message.chat.id,
                    reply_to_message_id=message.reply_to_message.id,
                    has_spoiler=True
                )
            except Exception as e:
                await message.reply_text(f"❌ Failed to send spoiler: {e}")
        else:
            await message.reply_text("❌ Please reply to an image file")
    else:
        await message.reply_text("❌ Please reply to a photo or image file")

# Handle when user sends /spoiler with a photo directly
@Bot.on_message(filters.private & filters.command('spoiler') & admin & filters.photo)
async def spoiler_direct_photo(bot: Bot, message: Message):
    try:
        await message.copy(
            message.chat.id,
            reply_to_message_id=message.id,
            has_spoiler=True
        )
    except Exception as e:
        await message.reply_text(f"❌ Failed to send spoiler: {e}")
