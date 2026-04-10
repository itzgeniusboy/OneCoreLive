import os
import logging
import sqlite3
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from dotenv import load_dotenv

# --- CONFIG ---
load_dotenv()
BOT_TOKEN = "PASTE_YOUR_TOKEN_HERE" # Factory bot will provide this
ADMIN_ID = "PASTE_YOUR_USER_ID_HERE" # Your numerical ID

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# --- DB ---
def init_db():
    conn = sqlite3.connect('support.db')
    c = conn.cursor()
    c.execute('CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, username TEXT)')
    conn.commit()
    conn.close()

init_db()

# --- HANDLERS ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome = "👋 Welcome! Send any message here to contact the admin."
    await update.message.reply_text(welcome)

async def handle_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if str(user.id) == str(ADMIN_ID):
        return # Admin messages handled by /reply

    # Forward to Admin
    text = f"📩 *New Message*\nFrom: @{user.username}\nID: `{user.id}`\n\n{update.message.text}"
    keyboard = [[InlineKeyboardButton("💬 Reply", callback_data=f"rep_{user.id}")]]
    
    await context.bot.send_message(chat_id=ADMIN_ID, text=text, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))
    await update.message.reply_text("✅ Sent to admin.")

async def reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if str(update.effective_user.id) != str(ADMIN_ID): return
    if len(context.args) < 2: return await update.message.reply_text("Usage: /reply <id> <msg>")
    
    target = context.args[0]
    msg = " ".join(context.args[1:])
    await context.bot.send_message(chat_id=target, text=f"📩 *Admin:* {msg}", parse_mode='Markdown')
    await update.message.reply_text("✅ Sent.")

async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.data.split("_")[1]
    await query.message.reply_text(f"Use: `/reply {uid} <message>`", parse_mode='Markdown')

if __name__ == '__main__':
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("reply", reply))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_msg))
    print("🚀 User Bot is running...")
    app.run_polling()
