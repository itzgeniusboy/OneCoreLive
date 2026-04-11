import os
import logging
import sqlite3
from flask import Flask
from threading import Thread
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from dotenv import load_dotenv

# Load Env
load_dotenv()
TOKEN = os.environ.get("BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN")
ADMIN_ID = os.environ.get("ADMIN_ID")

# Logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect('support.db')
    c = conn.cursor()
    # Stores mapping between admin's message and the original user
    c.execute('''CREATE TABLE IF NOT EXISTS conversations 
                 (admin_msg_id INTEGER PRIMARY KEY, user_id INTEGER)''')
    conn.commit()
    conn.close()

def save_conversation(admin_msg_id, user_id):
    conn = sqlite3.connect('support.db')
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO conversations VALUES (?, ?)", (admin_msg_id, user_id))
    conn.commit()
    conn.close()

def get_user_id(admin_msg_id):
    conn = sqlite3.connect('support.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM conversations WHERE admin_msg_id = ?", (admin_msg_id,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None

init_db()

# --- WEB SERVER (For Render/AI Studio) ---
app = Flask(__name__)
@app.route('/')
def home():
    return "Support Bot is Running! 🚀"

def run_flask():
    port = int(os.environ.get("PORT", 3000))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()

# --- BOT HANDLERS ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if str(user.id) == str(ADMIN_ID):
        await update.message.reply_text(
            "👋 *Admin Mode Active*\n\nUsers will send messages to this bot, and they will appear here. "
            "Simply *reply* to any message to send a response back to the user.",
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(
            "👋 *Welcome to Support!*\n\nSend me any message, and the admin will get back to you soon.",
            parse_mode='Markdown'
        )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    username = update.effective_user.username or "N/A"
    message_text = update.message.text

    # 1. If Admin is replying to a message
    if str(user_id) == str(ADMIN_ID) and update.message.reply_to_message:
        target_user_id = get_user_id(update.message.reply_to_message.message_id)
        if target_user_id:
            try:
                await context.bot.send_message(
                    chat_id=target_user_id,
                    text=f"📩 *Message from Support:*\n\n{message_text}",
                    parse_mode='Markdown'
                )
                await update.message.reply_text("✅ Reply sent to user.")
            except Exception as e:
                await update.message.reply_text(f"❌ Failed to send: {e}")
        else:
            await update.message.reply_text("❌ Could not find the user for this message. They might have been too long ago.")
        return

    # 2. If User is sending a message to Admin
    if str(user_id) != str(ADMIN_ID):
        try:
            # Forward info to admin
            admin_msg = await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"📩 *New Message*\n👤 From: @{username} (`{user_id}`)\n\n{message_text}",
                parse_mode='Markdown'
            )
            # Save mapping
            save_conversation(admin_msg.message_id, user_id)
            await update.message.reply_text("✅ Your message has been sent to support.")
        except Exception as e:
            logging.error(f"Error forwarding to admin: {e}")
            await update.message.reply_text("❌ Sorry, something went wrong. Please try again later.")

def main():
    if not TOKEN or not ADMIN_ID:
        print("❌ Error: BOT_TOKEN or ADMIN_ID missing!")
        return

    keep_alive()
    
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("🚀 Support Bot is starting...")
    application.run_polling()

if __name__ == "__main__":
    main()
