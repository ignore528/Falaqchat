
import random
import asyncio

from pymongo import MongoClient
from pyrogram import Client, filters
from pyrogram.errors import MessageEmpty
from pyrogram.enums import ChatAction, ChatMemberStatus as CMS
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, CallbackQuery
from deep_translator import GoogleTranslator

from ISTKHAR_CHATBOT.database.chats import add_served_chat
from ISTKHAR_CHATBOT.database.users import add_served_user
from ISTKHAR_CHATBOT.database import add_served_cchat, add_served_cuser
from config import MONGO_URL
from ISTKHAR_CHATBOT import ISTKHAR_CHATBOT, mongo, LOGGER, db
from ISTKHAR_CHATBOT.idchatbot.helpers import chatai, languages


translator = GoogleTranslator()

lang_db = db.ChatLangDb.LangCollection
status_db = db.chatbot_status_db.status

replies_cache = []


async def load_replies_cache():
    global replies_cache
    replies_cache = await chatai.find().to_list(length=None)


async def save_reply(original_message: Message, reply_message: Message):
    global replies_cache

    try:
        if not original_message or not original_message.text:
            return

        reply_data = {
            "word": original_message.text,
            "text": None,
            "check": "none",
        }

        if reply_message.sticker:
            reply_data["text"] = reply_message.sticker.file_id
            reply_data["check"] = "sticker"

        elif reply_message.photo:
            reply_data["text"] = reply_message.photo.file_id
            reply_data["check"] = "photo"

        elif reply_message.video:
            reply_data["text"] = reply_message.video.file_id
            reply_data["check"] = "video"

        elif reply_message.audio:
            reply_data["text"] = reply_message.audio.file_id
            reply_data["check"] = "audio"

        elif reply_message.animation:
            reply_data["text"] = reply_message.animation.file_id
            reply_data["check"] = "gif"

        elif reply_message.voice:
            reply_data["text"] = reply_message.voice.file_id
            reply_data["check"] = "voice"

        elif reply_message.text:
            reply_data["text"] = reply_message.text

        else:
            return

        is_chat = await chatai.find_one(reply_data)

        if not is_chat:
            await chatai.insert_one(reply_data)
            replies_cache.append(reply_data)

    except Exception as e:
        LOGGER.error(f"Error in save_reply: {e}")


async def get_reply(word: str):
    global replies_cache

    if not replies_cache:
        await load_replies_cache()

    relevant_replies = [
        reply for reply in replies_cache
        if reply.get("word") == word
    ]

    if not relevant_replies:
        relevant_replies = replies_cache

    return random.choice(relevant_replies) if relevant_replies else None


async def get_chat_language(chat_id, bot_id):
    chat_lang = await lang_db.find_one({
        "chat_id": chat_id,
        "bot_id": bot_id
    })

    return chat_lang["language"] if chat_lang and "language" in chat_lang else None


@Client.on_message(filters.incoming)
async def chatbot_response(client: Client, message: Message):

    try:
        if not message.from_user or message.from_user.is_bot:
            return

        chat_id = message.chat.id
        bot_id = client.me.id

        chat_status = await status_db.find_one({
            "chat_id": chat_id,
            "bot_id": bot_id
        })

        if chat_status and chat_status.get("status") == "disabled":
            return

        # Save served chats and users
        if message.text and any(
            message.text.startswith(prefix)
            for prefix in ["!", "/", ".", "?", "@", "#"]
        ):
            if message.chat.type in ["group", "supergroup"]:
                await add_served_chat(chat_id)
            else:
                await add_served_user(chat_id)
            return

        # Reply to every incoming normal text message.
        # No tag or reply-to-bot is required.
        if message.text:

            reply_data = await get_reply(message.text)

            if reply_data:

                response_text = reply_data["text"]
                check = reply_data["check"]

                if check == "sticker":
                    await message.reply_sticker(response_text)

                elif check == "photo":
                    await message.reply_photo(response_text)

                elif check == "video":
                    await message.reply_video(response_text)

                elif check == "audio":
                    await message.reply_audio(response_text)

                elif check == "gif":
                    await message.reply_animation(response_text)

                elif check == "voice":
                    await message.reply_voice(response_text)

                else:
                    chat_lang = await get_chat_language(chat_id, bot_id)

                    if chat_lang and chat_lang != "nolang":
                        try:
                            translated_text = GoogleTranslator(
                                source="auto",
                                target=chat_lang
                            ).translate(response_text)

                            if not translated_text:
                                translated_text = response_text

                        except Exception:
                            translated_text = response_text
                    else:
                        translated_text = response_text

                    await message.reply_text(translated_text)

            else:
                await message.reply_text(
                    "Hello! 😊 Mujhe abhi iska jawab nahi pata."
                )

        # Save replies for learning
        if message.reply_to_message:
            await save_reply(message.reply_to_message, message)

    except MessageEmpty:
        try:
            await message.reply_text("🙄🙄")
        except Exception:
            pass

    except Exception as e:
        LOGGER.error(f"Chatbot Error: {e}")
