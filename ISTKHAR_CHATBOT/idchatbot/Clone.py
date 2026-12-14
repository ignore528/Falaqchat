
import logging
import config

from pyrogram import Client, filters
from pyrogram.errors.exceptions.bad_request_400 import AccessTokenInvalid

from config import OWNER_ID
from ISTKHAR_CHATBOT import ISTKHAR_CHATBOT as app
from ISTKHAR_CHATBOT import db as mongodb

OWNER = int(OWNER_ID)

IDCLONES = set()
idclonebotdb = mongodb.idclonebotdb


# Only main OWNER can add a clone
@Client.on_message(
    filters.command(["idclone", "cloneid"], prefixes=["."])
    & filters.user(OWNER)
)
async def clone_txt(client, message):
    if len(message.command) < 2:
        return await message.reply_text(
            "**Send your own Pyrogram Session String after .idclone**"
        )

    string_session = " ".join(message.command[1:])
    mi = await message.reply_text("**Checking Session...**")

    ai = None
    try:
        ai = Client(
            name="ISTKHARIDCHATBOT",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=string_session,
            no_updates=False,
            plugins=dict(root="ISTKHAR_CHATBOT.idchatbot"),
        )

        await ai.start()
        user = await ai.get_me()

        details = {
            "user_id": user.id,
            "username": user.username or user.first_name,
            "name": user.first_name,
            "session": string_session,
        }

        await idclonebotdb.update_one(
            {"user_id": user.id},
            {"$set": details},
            upsert=True
        )

        IDCLONES.add(user.id)

        total = await idclonebotdb.count_documents({})

        # Never send the Session String to any Owner
        await app.send_message(
            OWNER,
            f"**New ID Clone Added**\n\n"
            f"**Name:** {user.first_name}\n"
            f"**User ID:** `{user.id}`\n"
            f"**Total Clones:** {total}"
        )

        await mi.edit_text(
            "**Your ID Clone was added successfully ✅**\n\n"
            "**Check:** `.idcloned`\n"
            "**Delete:** `.delidclone USER_ID`"
        )

    except AccessTokenInvalid:
        await mi.edit_text("**Invalid Session String.**")

    except Exception:
        logging.exception("ID Clone error")
        await mi.edit_text("**Unable to add this Session. Check the logs.**")


# Only main OWNER can see the clone list
@Client.on_message(
    filters.command(["idcloned", "clonedid"], prefixes=[".", "/"])
    & filters.user(OWNER)
)
async def list_cloned_sessions(client, message):
    try:
        bots = await idclonebotdb.find().to_list(length=None)

        if not bots:
            return await message.reply_text("**No cloned sessions found.**")

        text = f"**Total Clones:** {len(bots)}\n\n"

        for bot in bots:
            text += (
                f"**Name:** {bot.get('name', 'Unknown')}\n"
                f"**User ID:** `{bot['user_id']}`\n"
                f"**Username:** @{bot.get('username') or 'None'}\n\n"
            )

        await message.reply_text(text)

    except Exception:
        logging.exception("Clone list error")
        await message.reply_text("**Unable to get clone list.**")


# Only main OWNER can delete a clone
@Client.on_message(
    filters.command(
        ["delidclone", "delcloneid", "deleteidclone", "removeidclone"],
        prefixes=[".", "/"]
    )
    & filters.user(OWNER)
)
async def delete_cloned_session(client, message):
    if len(message.command) < 2:
        return await message.reply_text(
            "**Usage:** `.delidclone USER_ID`"
        )

    try:
        user_id = int(message.command[1])

        result = await idclonebotdb.delete_one(
            {"user_id": user_id}
        )

        IDCLONES.discard(user_id)

        if result.deleted_count:
            await message.reply_text(
                "**Clone removed from database ✅**\n"
                "**It may stop completely after restart.**"
            )
        else:
            await message.reply_text("**Clone not found.**")

    except ValueError:
        await message.reply_text("**Please provide a valid numeric User ID.**")

    except Exception:
        logging.exception("Clone delete error")
        await message.reply_text("**Unable to delete clone.**")


# Only main OWNER can delete all clones
@Client.on_message(
    filters.command("delallidclone", prefixes=[".", "/"])
    & filters.user(OWNER)
)
async def delete_all_cloned_sessions(client, message):
    try:
        await idclonebotdb.delete_many({})
        IDCLONES.clear()

        await message.reply_text(
            "**All clone records deleted successfully ✅**"
        )

    except Exception:
        logging.exception("Delete all clones error")
        await message.reply_text("**Unable to delete clone records.**")
