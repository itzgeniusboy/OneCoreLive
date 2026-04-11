import express from "express";
import { createServer as createViteServer } from "vite";
import path from "path";
import { Telegraf, Markup } from "telegraf";
import dotenv from "dotenv";
import sqlite3 from "sqlite3";
import { open } from "sqlite";

dotenv.config();

const app = express();
const PORT = 3000;

// --- DATABASE SETUP ---
let db: any;
async function initDb() {
  db = await open({
    filename: './factory.db',
    driver: sqlite3.Database
  });
  // Table for the Factory: stores which user owns which bot token
  await db.exec(`
    CREATE TABLE IF NOT EXISTS user_bots (
      user_id INTEGER PRIMARY KEY,
      bot_token TEXT UNIQUE,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS bot_conversations (
      bot_token TEXT,
      admin_msg_id INTEGER,
      user_id INTEGER,
      PRIMARY KEY (bot_token, admin_msg_id)
    );
  `);
}

// --- BOT MANAGER ---
// This will keep track of all running user bots
const activeBots: Map<string, Telegraf> = new Map();

async function startSupportBot(token: string, ownerId: number) {
  if (activeBots.has(token)) return;

  const userBot = new Telegraf(token);

  userBot.start(async (ctx) => {
    if (ctx.from.id === ownerId) {
      await ctx.replyWithMarkdown("🛠 *Admin Mode Active*\n\nMessages from users will appear here. Reply to any message to chat back.");
    } else {
      await ctx.reply("👋 Welcome! Send me a message and the admin will get back to you.");
    }
  });

  userBot.on("text", async (ctx) => {
    const senderId = ctx.from.id;
    const text = ctx.message.text;

    // 1. Owner Replying
    if (senderId === ownerId && ctx.message.reply_to_message) {
      const replyToId = ctx.message.reply_to_message.message_id;
      const row = await db.get("SELECT user_id FROM bot_conversations WHERE bot_token = ? AND admin_msg_id = ?", [token, replyToId]);
      
      if (row) {
        try {
          await ctx.telegram.sendMessage(row.user_id, `📩 *Message from Admin:*\n\n${text}`, { parse_mode: "Markdown" });
          // Professional touch: React with ✅
          try {
            // @ts-ignore
            await ctx.react("✅");
          } catch (e) {
            const msg = await ctx.reply("✅ Sent");
            setTimeout(() => ctx.telegram.deleteMessage(ctx.chat.id, msg.message_id).catch(() => {}), 2000);
          }
        } catch (err) {
          await ctx.reply(`❌ Failed to send: ${err}`);
        }
      } else {
        await ctx.reply("❌ User not found for this message.");
      }
      return;
    }

    // 2. User sending message to Owner
    if (senderId !== ownerId) {
      try {
        const adminMsg = await ctx.telegram.sendMessage(
          ownerId,
          `📩 *New Message*\n👤 From: @${ctx.from.username || 'N/A'} (\`${senderId}\`)\n\n${text}`,
          { parse_mode: "Markdown" }
        );
        
        await db.run("INSERT OR REPLACE INTO bot_conversations (bot_token, admin_msg_id, user_id) VALUES (?, ?, ?)", [token, adminMsg.message_id, senderId]);
        await ctx.reply("✅ Your message has been sent.");
      } catch (e) {
        await ctx.reply("❌ Failed to reach admin.");
      }
    }
  });

  try {
    await userBot.launch();
    activeBots.set(token, userBot);
    console.log(`Started support bot for user ${ownerId}`);
  } catch (err) {
    console.error(`Failed to start bot for token ${token}:`, err);
  }
}

// --- MAIN FACTORY BOT ---
const factoryToken = process.env.TELEGRAM_BOT_TOKEN || process.env.BOT_TOKEN;
let factoryBot: Telegraf | null = null;

async function setupFactory() {
  if (!factoryToken) return;

  factoryBot = new Telegraf(factoryToken);

  factoryBot.start((ctx) => {
    ctx.replyWithMarkdown(
      "🚀 *Welcome to Bot Factory!*\n\n" +
      "I can host your support bot for you. No hosting required!\n\n" +
      "📌 *How to use:*\n" +
      "1. Go to @BotFather and create a new bot.\n" +
      "2. Copy the API Token.\n" +
      "3. Send `/newbot <your_token>` here.\n\n" +
      "Your bot will be live instantly!"
    );
  });

  factoryBot.command("newbot", async (ctx) => {
    const args = ctx.message.text.split(" ");
    if (args.length < 2) {
      return ctx.reply("❌ Usage: /newbot <your_bot_token>");
    }

    const token = args[1];
    const userId = ctx.from.id;

    const statusMsg = await ctx.reply("⏳ Validating token...");

    try {
      // Validate token by trying to get bot info
      const tempBot = new Telegraf(token);
      const botInfo = await tempBot.telegram.getMe();
      
      await db.run("INSERT OR REPLACE INTO user_bots (user_id, bot_token) VALUES (?, ?)", [userId, token]);
      
      await startSupportBot(token, userId);
      
      await ctx.telegram.editMessageText(
        ctx.chat.id,
        statusMsg.message_id,
        undefined,
        `✅ *Bot is Live!*\n\n🤖 Bot: @${botInfo.username}\n👤 Owner: \`${userId}\`\n\nYou can now use your bot for anonymous messaging.`,
        { parse_mode: "Markdown" }
      );
    } catch (err) {
      await ctx.telegram.editMessageText(
        ctx.chat.id,
        statusMsg.message_id,
        undefined,
        "❌ *Invalid Token!*\n\nPlease make sure you copied the token correctly from @BotFather."
      );
    }
  });

  // Restart all existing bots from DB
  const savedBots = await db.all("SELECT user_id, bot_token FROM user_bots");
  for (const b of savedBots) {
    await startSupportBot(b.bot_token, b.user_id);
  }

  await factoryBot.launch();
  console.log("Factory Bot is running...");
}

async function startServer() {
  await initDb();
  await setupFactory();

  app.get("/api/status", (req, res) => {
    res.json({ 
      factoryStatus: "Running",
      activeBots: activeBots.size,
      hasToken: !!factoryToken
    });
  });

  if (process.env.NODE_ENV !== "production") {
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: "spa",
    });
    app.use(vite.middlewares);
  } else {
    const distPath = path.join(process.cwd(), "dist");
    app.use(express.static(distPath));
    app.get("*", (req, res) => {
      res.sendFile(path.join(distPath, "index.html"));
    });
  }

  app.listen(PORT, "0.0.0.0", () => {
    console.log(`Server running on http://localhost:${PORT}`);
  });
}

startServer();

process.once("SIGINT", () => {
  factoryBot?.stop("SIGINT");
  activeBots.forEach(b => b.stop("SIGINT"));
});
process.once("SIGTERM", () => {
  factoryBot?.stop("SIGTERM");
  activeBots.forEach(b => b.stop("SIGTERM"));
});
