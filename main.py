import os
import re
import asyncio
import logging
import sqlite3
from telethon import TelegramClient, events
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
from dotenv import load_dotenv

# Load Env
load_dotenv()
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN") or os.getenv("BOT_TOKEN")
API_ID = os.getenv("TELEGRAM_API_ID") or os.getenv("API_ID")
API_HASH = os.getenv("TELEGRAM_API_HASH") or os.getenv("API_HASH")
ADMIN_ID = os.getenv("ADMIN_ID")

print(f"DEBUG: BOT_TOKEN present: {bool(BOT_TOKEN)}")
print(f"DEBUG: API_ID present: {bool(API_ID)}")
print(f"DEBUG: API_HASH present: {bool(API_HASH)}")

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# --- DATABASE ---
def init_db():
    conn = sqlite3.connect('factory.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS bots (id INTEGER PRIMARY KEY, owner_id INTEGER, token TEXT, username TEXT)''')
    conn.commit()
    conn.close()

init_db()

# --- TELETHON CLIENT (BotFather Automator) ---
# This client acts as a USER to talk to @BotFather
client = TelegramClient('session_name', int(API_ID) if API_ID else 0, API_HASH)

async def create_new_bot_via_botfather(name, username):
    async with client:
        # Start conversation with BotFather
        await client.send_message('BotFather', '/newbot')
        await asyncio.sleep(2)
        
        await client.send_message('BotFather', name)
        await asyncio.sleep(2)
        
        await client.send_message('BotFather', username)
        await asyncio.sleep(3)
        
        # Get the last message from BotFather
        messages = await client.get_messages('BotFather', limit=1)
        response_text = messages[0].text
        
        # Extract Token using Regex
        token_match = re.search(r'(\d+:[A-Za-z0-9_-]+)', response_text)
        if token_match:
            return token_match.group(1)
        else:
            return None

# --- FACTORY BOT LOGIC ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🚀 *Welcome to Bot Factory!*\n\n"
        "I can create a new Support Bot for you automatically.\n\n"
        "📌 *Command:* `/newbot <name> <username>`\n"
        "Example: `/newbot MySupportBot MySupport_Bot`",
        parse_mode='Markdown'
    )

async def handle_newbot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("❌ Usage: `/newbot <name> <username>`\nNote: Username must end with 'bot'.")
        return

    name = context.args[0]
    username = context.args[1]
    
    if not username.lower().endswith('bot'):
        await update.message.reply_text("❌ Username must end with 'bot' (e.g. MyHelperBot).")
        return

    status_msg = await update.message.reply_text("⏳ *Connecting to BotFather...*", parse_mode='Markdown')
    
    try:
        await status_msg.edit_text("🛠 *Creating bot on Telegram...*")
        token = await create_new_bot_via_botfather(name, username)
        
        if token:
            await status_msg.edit_text(f"✅ *Bot Created!*\n\n🤖 Name: {name}\n🆔 Username: @{username}\n🔑 Token: `{token}`\n\n⚙️ *Configuring Livegram features...*", parse_mode='Markdown')
            
            # Save to DB
            conn = sqlite3.connect('factory.db')
            c = conn.cursor()
            c.execute("INSERT INTO bots (owner_id, token, username) VALUES (?, ?, ?)", (update.effective_user.id, token, username))
            conn.commit()
            conn.close()
            
            await asyncio.sleep(2)
            await status_msg.edit_text(
                f"🎉 *Setup Complete!*\n\n"
                f"Your bot @{username} is now ready.\n"
                f"Token: `{token}`\n\n"
                f"🚀 *How to run:* Use the `user_bot.py` template provided and paste this token.",
                parse_mode='Markdown'
            )
        else:
            await status_msg.edit_text("❌ *Failed to get token.* Maybe the username is already taken or BotFather is slow.")
            
    except Exception as e:
        await status_msg.edit_text(f"❌ *Error:* {str(e)}")

from flask import Flask
from threading import Thread

# --- WEB SERVER (For AI Studio Preview) ---
app = Flask(__name__)

@app.route('/')
def home():
    token_status = "SET ✅" if BOT_TOKEN else "MISSING ❌"
    api_status = "SET ✅" if API_ID and API_HASH else "MISSING ❌"
    
    return f"""
    <html>
        <head>
            <title>Bot Factory Pro - Live</title>
            <style>
                body {{ font-family: sans-serif; background: #E4E3E0; color: #141414; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }}
                .card {{ background: white; padding: 2.5rem; border: 3px solid #141414; box-shadow: 12px 12px 0px 0px #141414; max-width: 500px; width: 90%; }}
                h1 {{ font-style: italic; border-bottom: 3px solid #141414; padding-bottom: 0.5rem; margin-top: 0; font-size: 2.5rem; }}
                .status-box {{ font-family: monospace; background: #141414; color: #E4E3E0; padding: 1.5rem; margin-top: 1.5rem; border-radius: 4px; }}
                .status-item {{ margin-bottom: 0.5rem; display: flex; justify-content: space-between; }}
                .green {{ color: #4ade80; font-weight: bold; }}
                .red {{ color: #f87171; font-weight: bold; }}
                .pulse {{ animation: pulse 2s infinite; }}
                @keyframes pulse {{ 0% {{ opacity: 1; }} 50% {{ opacity: 0.5; }} 100% {{ opacity: 1; }} }}
            </style>
        </head>
        <body>
            <div class="card">
                <h1>Bot Factory Pro</h1>
                <p>Aapka bot yahan se <b>Live</b> chal raha hai!</p>
                <div class="status-box">
                    <div class="status-item"><span>SYSTEM:</span> <span class="green pulse">RUNNING 🚀</span></div>
                    <div class="status-item"><span>BOT_TOKEN:</span> <span>{token_status}</span></div>
                    <div class="status-item"><span>API_ID/HASH:</span> <span>{api_status}</span></div>
                </div>
                <p style="font-size: 0.85rem; margin-top: 1.5rem; opacity: 0.8; line-height: 1.4;">
                    Telegram par apne bot ko <b>/start</b> bhej kar check karein.<br>
                    Naya bot banane ke liye: <code>/newbot Name UsernameBot</code>
                </p>
            </div>
        </body>
    </html>
    """

def run_flask():
    # AI Studio requires port 3000
    app.run(host='0.0.0.0', port=3000)

def keep_alive():
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()

# --- MAIN ---
if __name__ == '__main__':
    print("--- Starting Bot Factory Pro ---")
    # Start Web Server first so preview doesn't hang
    keep_alive()

    if not BOT_TOKEN:
        print("❌ Error: BOT_TOKEN is missing!")
    if not API_ID or not API_HASH:
        print("⚠️ Warning: API_ID or API_HASH is missing. /newbot will not work.")

    if not BOT_TOKEN:
        print("Waiting for configuration...")
        import time
        while True:
            time.sleep(10)
            
    try:
        # Initialize the python-telegram-bot application
        print("Initializing Telegram application...")
        application = ApplicationBuilder().token(BOT_TOKEN).build()
        
        application.add_handler(CommandHandler("start", start))
        application.add_handler(CommandHandler("newbot", handle_newbot))
        
        print("🚀 Factory Bot is starting polling...")
        application.run_polling()
    except Exception as e:
        print(f"💥 Fatal Error: {e}")
        import time
        while True:
            time.sleep(10)
