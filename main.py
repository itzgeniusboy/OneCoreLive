import os
import logging
from flask import Flask
from threading import Thread
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

# Logging setup
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# --- Flask Server for Render ---
# Render requires a web server to bind to a port, otherwise it kills the process.
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is Online! 🚀"

def run_flask():
    # Render automatically provides the PORT environment variable
    port = int(os.environ.get("PORT", 3000))
    app.run(host='0.0.0.0', port=port)

# --- Bot Handlers ---
async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot is working")

async def echo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Message received")

if __name__ == '__main__':
    # 1. Start Flask in a separate thread
    Thread(target=run_flask, daemon=True).start()
    
    # 2. Get Token from Environment Variables
    # Make sure you set 'BOT_TOKEN' in Render's Environment Variables
    token = os.environ.get("BOT_TOKEN")
    
    if not token:
        print("❌ ERROR: BOT_TOKEN environment variable is missing!")
    else:
        # 3. Initialize and Start the Bot
        print("🚀 Starting Telegram Bot...")
        application = ApplicationBuilder().token(token).build()
        
        # Add handlers
        application.add_handler(CommandHandler("start", start_handler))
        application.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), echo_handler))
        
        # Run polling
        application.run_polling()
