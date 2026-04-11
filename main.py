import os
import logging
from flask import Flask
from threading import Thread
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
from dotenv import load_dotenv

# Load Env
load_dotenv()
TOKEN = os.environ.get("BOT_TOKEN")
ADMIN_ID = os.environ.get("ADMIN_ID")

# Logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# --- WEB SERVER (For Render) ---
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is Online! 🚀"

def run_flask():
    port = int(os.environ.get("PORT", 3000))
    app.run(host='0.0.0.0', port=port)

# --- BOT HANDLERS ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("✅ Bot is working! Send me a message and I will forward it to the admin.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not ADMIN_ID:
        await update.message.reply_text("❌ Admin ID is not set.")
        return

    user = update.effective_user
    # Forward message to admin
    try:
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=f"📩 *New Message*\n👤 From: {user.full_name} (@{user.username or 'N/A'})\n🆔 ID: `{user.id}`\n\n{update.message.text}",
            parse_mode='Markdown'
        )
        await update.message.reply_text("✅ Message received and forwarded to admin.")
    except Exception as e:
        logging.error(f"Error forwarding: {e}")
        await update.message.reply_text("❌ Failed to forward message.")

if __name__ == '__main__':
    # Start Flask in background
    Thread(target=run_flask, daemon=True).start()

    if not TOKEN:
        print("❌ Error: BOT_TOKEN is missing!")
    else:
        print("🚀 Starting Bot...")
        application = ApplicationBuilder().token(TOKEN).build()
        
        application.add_handler(CommandHandler("start", start))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        
        application.run_polling()
