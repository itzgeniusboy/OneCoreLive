import os
import logging
from flask import Flask
from threading import Thread
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from dotenv import load_dotenv

# Load local .env if exists
load_dotenv()

# Logging setup
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# Env variables
TOKEN = os.environ.get("BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN")
ADMIN_ID = os.environ.get("ADMIN_ID")

# --- KEEP ALIVE SERVER (Render/AI Studio requires this) ---
app = Flask(__name__)

@app.route('/')
def home():
    token_status = "SET ✅" if TOKEN else "MISSING ❌"
    return f"""
    <html>
        <head>
            <title>OneCore Bot - Live</title>
            <style>
                body {{ font-family: sans-serif; background: #E4E3E0; color: #141414; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }}
                .card {{ background: white; padding: 2.5rem; border: 3px solid #141414; box-shadow: 12px 12px 0px 0px #141414; max-width: 500px; width: 90%; }}
                h1 {{ font-style: italic; border-bottom: 3px solid #141414; padding-bottom: 0.5rem; margin-top: 0; }}
                .status {{ font-family: monospace; background: #141414; color: #E4E3E0; padding: 1rem; margin-top: 1rem; }}
                .green {{ color: #4ade80; }}
            </style>
        </head>
        <body>
            <div class="card">
                <h1>OneCore Live Bot</h1>
                <p>Status: <b class="green">Online 🚀</b></p>
                <div class="status">
                    Token: {token_status}<br>
                    Admin ID: {"SET ✅" if ADMIN_ID else "MISSING ❌"}
                </div>
                <p style="font-size: 0.8rem; margin-top: 1rem; opacity: 0.7;">
                    Telegram par <b>/start</b> bhej kar check karein.
                </p>
            </div>
        </body>
    </html>
    """

def run_flask():
    # AI Studio and Render both use port 3000 or PORT env
    port = int(os.environ.get("PORT", 3000))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()

# --- BOT HANDLERS ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("✅ OneCore Live Bot is Online and Ready!")

async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"I received: {update.message.text}")

def main():
    if not TOKEN:
        print("❌ Error: BOT_TOKEN not found!")
        # Still start flask so preview doesn't hang
        run_flask()
        return

    # Start Flask in background
    keep_alive()

    # Initialize Bot
    print("🚀 Starting Bot...")
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))

    application.run_polling()

if __name__ == "__main__":
    main()
