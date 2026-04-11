import os
import logging
import asyncio
import sqlite3
from flask import Flask
from threading import Thread
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
from dotenv import load_dotenv

# Load Env
load_dotenv()
FACTORY_TOKEN = os.environ.get("BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN")
ADMIN_ID = os.environ.get("ADMIN_ID")

# Logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect('factory.db')
    c = conn.cursor()
    # Stores which user owns which bot
    c.execute('''CREATE TABLE IF NOT EXISTS user_bots 
                 (user_id INTEGER, bot_token TEXT PRIMARY KEY, username TEXT)''')
    # Stores mapping for replies
    c.execute('''CREATE TABLE IF NOT EXISTS bot_conversations 
                 (bot_token TEXT, admin_msg_id INTEGER, user_id INTEGER, 
                  PRIMARY KEY (bot_token, admin_msg_id))''')
    conn.commit()
    conn.close()

init_db()

# --- BOT MANAGER ---
# Dictionary to keep track of running applications
running_apps = {}

async def start_user_bot(token, owner_id):
    if token in running_apps:
        return
    
    try:
        app = ApplicationBuilder().token(token).build()
        
        # --- User Bot Handlers ---
        async def user_bot_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if str(update.effective_user.id) == str(owner_id):
                await update.message.reply_text("🛠 *Admin Mode Active*\n\nMessages from users will appear here. Reply to any message to chat back.", parse_mode='Markdown')
            else:
                await update.message.reply_text("👋 Welcome! Send a message and the admin will get back to you.")

        async def user_bot_handle_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
            user_id = update.effective_user.id
            text = update.message.text
            
            # 1. Owner Replying
            if str(user_id) == str(owner_id) and update.message.reply_to_message:
                reply_to_id = update.message.reply_to_message.message_id
                
                conn = sqlite3.connect('factory.db')
                c = conn.cursor()
                c.execute("SELECT user_id FROM bot_conversations WHERE bot_token = ? AND admin_msg_id = ?", (token, reply_to_id))
                row = c.fetchone()
                conn.close()
                
                if row:
                    target_user_id = row[0]
                    try:
                        await context.bot.send_message(chat_id=target_user_id, text=f"📩 *Message from Support:*\n\n{text}", parse_mode='Markdown')
                        # Professional touch: React with tick (using emoji for now as PTB reaction support varies)
                        await update.message.reply_text("✅ Sent")
                    except Exception as e:
                        await update.message.reply_text(f"❌ Failed: {e}")
                return

            # 2. User sending to Owner
            if str(user_id) != str(owner_id):
                try:
                    admin_msg = await context.bot.send_message(
                        chat_id=owner_id,
                        text=f"📩 *New Message*\n👤 From: @{update.effective_user.username or 'N/A'} (`{user_id}`)\n\n{text}",
                        parse_mode='Markdown'
                    )
                    # Save mapping
                    conn = sqlite3.connect('factory.db')
                    c = conn.cursor()
                    c.execute("INSERT OR REPLACE INTO bot_conversations VALUES (?, ?, ?)", (token, admin_msg.message_id, user_id))
                    conn.commit()
                    conn.close()
                    await update.message.reply_text("✅ Sent to support.")
                except Exception as e:
                    await update.message.reply_text("❌ Support currently unavailable.")

        app.add_handler(CommandHandler("start", user_bot_start))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, user_bot_handle_msg))
        
        await app.initialize()
        await app.start()
        await app.updater.start_polling()
        
        running_apps[token] = app
        logger.info(f"Started bot for user {owner_id}")
    except Exception as e:
        logger.error(f"Failed to start bot {token}: {e}")

# --- FACTORY BOT HANDLERS ---
async def factory_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🚀 *Welcome to Bot Factory Pro!*\n\n"
        "I can host your support bot for you instantly.\n\n"
        "📌 *Step 1:* Go to @BotFather and create a bot.\n"
        "📌 *Step 2:* Copy the API Token.\n"
        "📌 *Step 3:* Send `/newbot <your_token>` here.",
        parse_mode='Markdown'
    )

async def factory_newbot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("❌ Usage: `/newbot <your_token>`")
        return
    
    token = context.args[0]
    user_id = update.effective_user.id
    
    status_msg = await update.message.reply_text("⏳ Validating token...")
    
    try:
        # Validate token
        temp_app = ApplicationBuilder().token(token).build()
        bot_info = await temp_app.bot.get_me()
        
        # Save to DB
        conn = sqlite3.connect('factory.db')
        c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO user_bots VALUES (?, ?, ?)", (user_id, token, bot_info.username))
        conn.commit()
        conn.close()
        
        # Start the bot
        asyncio.create_task(start_user_bot(token, user_id))
        
        await status_msg.edit_text(
            f"✅ *Bot is Live!*\n\n🤖 Bot: @{bot_info.username}\n👤 Owner: `{user_id}`\n\nYour bot is now ready for anonymous messaging!",
            parse_mode='Markdown'
        )
    except Exception as e:
        await status_msg.edit_text(f"❌ *Invalid Token:* {e}")

# --- WEB SERVER (Render Keep-Alive) ---
flask_app = Flask(__name__)
@flask_app.route('/')
def home():
    return f"Bot Factory is Live! 🚀 Running {len(running_apps)} bots."

def run_flask():
    port = int(os.environ.get("PORT", 3000))
    flask_app.run(host='0.0.0.0', port=port)

# --- MAIN RUNNER ---
async def main():
    if not FACTORY_TOKEN:
        print("❌ Error: FACTORY_TOKEN missing!")
        return

    # Start Flask
    Thread(target=run_flask, daemon=True).start()
    
    # Initialize Factory Bot
    factory_app = ApplicationBuilder().token(FACTORY_TOKEN).build()
    factory_app.add_handler(CommandHandler("start", factory_start))
    factory_app.add_handler(CommandHandler("newbot", factory_newbot))
    
    await factory_app.initialize()
    await factory_app.start()
    await factory_app.updater.start_polling()
    
    # Restart existing bots from DB
    conn = sqlite3.connect('factory.db')
    c = conn.cursor()
    c.execute("SELECT user_id, bot_token FROM user_bots")
    rows = c.fetchall()
    conn.close()
    
    for row in rows:
        asyncio.create_task(start_user_bot(row[1], row[0]))
    
    print("🚀 Factory Bot is running...")
    
    # Keep the main loop alive
    while True:
        await asyncio.sleep(3600)

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
