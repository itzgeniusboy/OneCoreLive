import os
import logging
import sqlite3
from threading import Thread
from flask import Flask
from telegram import Bot, Update, ParseMode
from telegram.ext import Updater, CommandHandler, MessageHandler, Filters, CallbackContext
from dotenv import load_dotenv

# Load Environment Variables
load_dotenv()
FACTORY_TOKEN = os.environ.get("BOT_TOKEN")
# Note: ADMIN_ID in factory is usually for the factory owner, 
# but each cloned bot has its own owner as admin.

# Logging Setup
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect('factory.db', check_same_thread=False)
    c = conn.cursor()
    # Stores user bots
    c.execute('''CREATE TABLE IF NOT EXISTS user_bots 
                 (user_id INTEGER, bot_token TEXT PRIMARY KEY, username TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    # Stores message mapping for replies (bot_token + admin_msg_id -> original_user_id)
    c.execute('''CREATE TABLE IF NOT EXISTS conversations 
                 (bot_token TEXT, admin_msg_id INTEGER, user_id INTEGER, PRIMARY KEY (bot_token, admin_msg_id))''')
    conn.commit()
    return conn

db_conn = init_db()

# --- CLONED BOT LOGIC ---
def cloned_bot_start(update: Update, context: CallbackContext):
    bot_token = context.bot.token
    owner_id = context.bot_data['owner_id']
    user_id = update.effective_user.id
    
    if user_id == owner_id:
        update.message.reply_text("🛠 *Admin Mode Active*\n\nMessages from users will appear here. Reply to any message to chat back.", parse_mode=ParseMode.MARKDOWN)
    else:
        update.message.reply_text("👋 Welcome! Send a message and the admin will get back to you.")

def cloned_bot_handle_msg(update: Update, context: CallbackContext):
    bot_token = context.bot.token
    owner_id = context.bot_data['owner_id']
    user_id = update.effective_user.id
    message = update.message
    
    # 1. Admin/Owner Replying to a forwarded message
    if user_id == owner_id and message.reply_to_message:
        reply_to_id = message.reply_to_message.message_id
        
        c = db_conn.cursor()
        c.execute("SELECT user_id FROM conversations WHERE bot_token = ? AND admin_msg_id = ?", (bot_token, reply_to_id))
        row = c.fetchone()
        
        if row:
            target_user_id = row[0]
            try:
                # Forwarding message to user (Silent - no confirmation to admin)
                if message.text:
                    context.bot.send_message(chat_id=target_user_id, text=message.text)
                elif message.photo:
                    context.bot.send_photo(chat_id=target_user_id, photo=message.photo[-1].file_id, caption=message.caption)
                elif message.voice:
                    context.bot.send_voice(chat_id=target_user_id, voice=message.voice.file_id)
                # Add more types if needed
            except Exception as e:
                logger.error(f"Error sending reply: {e}")
        return

    # 2. User sending message to Admin (Forwarding)
    if user_id != owner_id:
        try:
            # Forward to owner with user info
            user_info = f"📩 *New Message*\n👤 From: {update.effective_user.full_name} (`{user_id}`)\n"
            if update.effective_user.username:
                user_info += f"🆔 Username: @{update.effective_user.username}\n"
            
            # Send info first
            context.bot.send_message(chat_id=owner_id, text=user_info, parse_mode=ParseMode.MARKDOWN)
            
            # Forward the actual message
            admin_msg = context.bot.copy_message(chat_id=owner_id, from_chat_id=update.message.chat_id, message_id=update.message.message_id)
            
            # Save mapping for reply (Silent - no confirmation to user)
            c = db_conn.cursor()
            c.execute("INSERT OR REPLACE INTO conversations (bot_token, admin_msg_id, user_id) VALUES (?, ?, ?)", 
                      (bot_token, admin_msg.message_id, user_id))
            db_conn.commit()
        except Exception as e:
            logger.error(f"Error forwarding: {e}")

# Dictionary to keep track of active updaters
active_updaters = {}

def start_cloned_bot(token, owner_id):
    if token in active_updaters:
        return
    
    try:
        updater = Updater(token=token, use_context=True)
        dp = updater.dispatcher
        dp.bot_data['owner_id'] = owner_id
        
        dp.add_handler(CommandHandler("start", cloned_bot_start))
        dp.add_handler(MessageHandler(Filters.all & ~Filters.command, cloned_bot_handle_msg))
        
        updater.start_polling()
        active_updaters[token] = updater
        logger.info(f"Cloned bot @{updater.bot.username} started for user {owner_id}")
    except Exception as e:
        logger.error(f"Failed to start bot {token}: {e}")

# --- FACTORY BOT LOGIC ---
def factory_start(update: Update, context: CallbackContext):
    update.message.reply_text(
        "🚀 *Welcome to Bot Factory!*\n\n"
        "I can host your support bot for you instantly.\n\n"
        "📌 *How to use:*\n"
        "1. Go to @BotFather and create a bot.\n"
        "2. Copy the API Token.\n"
        "3. Send `/newbot <your_token>` here.",
        parse_mode=ParseMode.MARKDOWN
    )

def factory_newbot(update: Update, context: CallbackContext):
    if not context.args:
        update.message.reply_text("❌ Usage: `/newbot <your_token>`")
        return
    
    token = context.args[0]
    user_id = update.effective_user.id
    
    status_msg = update.message.reply_text("⏳ Validating token...")
    
    try:
        # Validate token
        temp_bot = Bot(token)
        bot_info = temp_bot.get_me()
        
        # Save to DB
        c = db_conn.cursor()
        c.execute("INSERT OR REPLACE INTO user_bots (user_id, bot_token, username) VALUES (?, ?, ?)", 
                  (user_id, token, bot_info.username))
        db_conn.commit()
        
        # Start the bot
        start_cloned_bot(token, user_id)
        
        status_msg.edit_text(
            f"✅ *Bot is Live!*\n\n🤖 Bot: @{bot_info.username}\n👤 Owner: `{user_id}`\n\nYour bot is now ready. All messages sent to it will be forwarded here.",
            parse_mode=ParseMode.MARKDOWN
        )
    except Exception as e:
        status_msg.edit_text(f"❌ *Invalid Token:* {e}")

# --- WEB SERVER (Render Keep-Alive) ---
app = Flask(__name__)
@app.route('/')
def home():
    return f"Bot Factory is Running! 🚀 Active Bots: {len(active_updaters)}"

def run_flask():
    port = int(os.environ.get("PORT", 3000))
    app.run(host='0.0.0.0', port=port)

# --- MAIN ---
if __name__ == '__main__':
    if not FACTORY_TOKEN:
        print("❌ Error: BOT_TOKEN (Factory) is missing!")
        exit(1)

    # Start Keep-Alive Server
    Thread(target=run_flask, daemon=True).start()
    
    # Initialize Factory Bot
    factory_updater = Updater(token=FACTORY_TOKEN, use_context=True)
    factory_dp = factory_updater.dispatcher
    
    factory_dp.add_handler(CommandHandler("start", factory_start))
    factory_dp.add_handler(CommandHandler("newbot", factory_newbot))
    
    # Restart existing bots from DB
    c = db_conn.cursor()
    c.execute("SELECT user_id, bot_token FROM user_bots")
    rows = c.fetchall()
    for row in rows:
        start_cloned_bot(row[1], row[0])
    
    logger.info("Factory Bot is starting...")
    factory_updater.start_polling()
    factory_updater.idle()
