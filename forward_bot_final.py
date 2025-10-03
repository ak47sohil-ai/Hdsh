import json
import logging
from pathlib import Path
from typing import Dict

from telegram import Update
from telegram.constants import ChatType
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# ---------- CONFIG ----------
BOT_TOKEN = "PASTE_YOUR_NEW_BOT_TOKEN_HERE"
OWNER_ID = 7464894799  # ✅ Aapka Owner ID
MAPPING_FILE = "forward_mapping.json"
# ----------------------------

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)


def load_mapping() -> Dict[str, int]:
    if not Path(MAPPING_FILE).exists():
        return {}
    try:
        with open(MAPPING_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return {k: int(v) for k, v in data.items()}
    except Exception as e:
        logger.exception("Failed loading mapping file: %s", e)
        return {}


def save_mapping(mapping: Dict[str, int]):
    try:
        with open(MAPPING_FILE, "w", encoding="utf-8") as f:
            json.dump({k: int(v) for k, v in mapping.items()}, f, indent=2)
    except Exception:
        logger.exception("Failed saving mapping file")


mapping = load_mapping()


def make_map_key(owner_chat_id: int, forwarded_message_id: int) -> str:
    return f"{owner_chat_id}:{forwarded_message_id}"


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Hello! Aapka message owner tak chala jayega.")


async def me_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    await update.message.reply_text(f"Your Telegram id is: {uid}")
    print("Owner/User ID:", uid)


async def handle_incoming(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != ChatType.PRIVATE:
        return

    if OWNER_ID is None:
        await update.message.reply_text("Owner abhi configure nahi hai. Bot admin se contact karein.")
        return

    from_chat_id = update.effective_chat.id

    try:
        forwarded = await context.bot.forward_message(
            chat_id=OWNER_ID,
            from_chat_id=from_chat_id,
            message_id=update.effective_message.message_id,
        )
    except Exception as e:
        logger.exception("Failed to forward message: %s", e)
        await update.message.reply_text("Message owner tak forward nahi ho paya. Please try later.")
        return

    key = make_map_key(OWNER_ID, forwarded.message_id)
    mapping[key] = from_chat_id
    save_mapping(mapping)

    await update.message.reply_text("Aapka message owner ko forward kar diya gaya hai.")


async def handle_owner_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        return

    if not update.message.reply_to_message:
        return

    replied_msg = update.message.reply_to_message
    key = make_map_key(OWNER_ID, replied_msg.message_id)
    target_chat_id = mapping.get(key)
    if not target_chat_id:
        await update.message.reply_text("Target user not found in mapping. Use /reply <user_id> <text> if needed.")
        return

    try:
        if update.message.text:
            await context.bot.send_message(chat_id=target_chat_id, text=update.message.text)
        else:
            await context.bot.forward_message(chat_id=target_chat_id, from_chat_id=update.effective_chat.id, message_id=update.message.message_id)
    except Exception as e:
        logger.exception("Failed sending owner's reply to user: %s", e)
        await update.message.reply_text("Failed to deliver reply to the user.")
        return

    await update.message.reply_text("Reply sent to user.")


async def reply_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        await update.message.reply_text("You are not authorized to use this command.")
        return

    args = context.args
    if len(args) < 2:
        await update.message.reply_text("Usage: /reply <user_id> <message text>")
        return

    try:
        target_id = int(args[0])
    except ValueError:
        await update.message.reply_text("user_id must be a number.")
        return

    text = " ".join(args[1:])
    try:
        await context.bot.send_message(chat_id=target_id, text=text)
        await update.message.reply_text("Message sent.")
    except Exception as e:
        logger.exception("Failed to send /reply message: %s", e)
        await update.message.reply_text("Failed to send message.")


def main():
    if BOT_TOKEN.startswith("PASTE_") or not BOT_TOKEN:
        raise RuntimeError("Please set BOT_TOKEN at the top of the script before running.")

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("me", me_cmd))
    app.add_handler(CommandHandler("reply", reply_cmd))

    app.add_handler(MessageHandler(filters.ChatType.PRIVATE, handle_incoming))
    app.add_handler(MessageHandler(filters.Chat(OWNER_ID) & filters.REPLY, handle_owner_reply))

    logger.info("Bot started. OWNER_ID=%s", OWNER_ID)
    print("Bot chal raha hai...")
    app.run_polling(allowed_updates=["message", "edited_message"]) 


if __name__ == "__main__":
    main()
