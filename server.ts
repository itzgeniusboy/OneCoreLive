import express from "express";
import { createServer as createViteServer } from "vite";
import path from "path";
import { Telegraf, Context, Markup } from "telegraf";
import dotenv from "dotenv";
import sqlite3 from "sqlite3";
import { open } from "sqlite";

dotenv.config();

const app = express();
const PORT = 3000;

// Database Setup
let db: any;
async function initDb() {
  db = await open({
    filename: './livegram.db',
    driver: sqlite3.Database
  });
  await db.exec(`
    CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, username TEXT);
    CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, message_id INTEGER);
  `);
}

// Initialize Telegram Bot
const botToken = process.env.TELEGRAM_BOT_TOKEN;
const adminId = process.env.ADMIN_ID;
let bot: Telegraf | null = null;
let botStatus = "Not Started";

async function setupBot() {
  const currentToken = process.env.TELEGRAM_BOT_TOKEN;
  const currentAdmin = process.env.ADMIN_ID;
  
  console.log("Checking for token and admin ID...");
  if (currentToken && currentAdmin) {
    try {
      console.log("Initializing Telegraf with token...");
      bot = new Telegraf(currentToken);

      bot.catch((err, ctx) => {
        console.error(`Telegraf error for ${ctx.updateType}:`, err);
        botStatus = `Error: ${err instanceof Error ? err.message : String(err)}`;
      });

      bot.start(async (ctx) => {
        try {
          const userId = ctx.from.id;
          const username = ctx.from.username || "N/A";
          console.log(`User started: ${userId} (@${username})`);
          await db.run("INSERT OR REPLACE INTO users (user_id, username) VALUES (?, ?)", [userId, username]);

          let welcome = "👋 Welcome to the Support Bot!\n\nSend any message here, and it will be forwarded to the admin anonymously.";
          if (userId.toString() === currentAdmin.toString()) {
            welcome += "\n\n🛠 *Admin Mode:* You will receive messages from users here.";
          }
          await ctx.replyWithMarkdown(welcome);
        } catch (e) {
          console.error("Error in /start handler:", e);
        }
      });

      bot.command("reply", async (ctx) => {
        try {
          if (ctx.from.id.toString() !== currentAdmin.toString()) {
            console.log(`Unauthorized reply attempt from ${ctx.from.id}`);
            return;
          }
          const args = ctx.message.text.split(" ");
          if (args.length < 3) return ctx.reply("❌ Usage: /reply <user_id> <message>");
          
          const targetId = args[1];
          const message = args.slice(2).join(" ");
          
          await ctx.telegram.sendMessage(targetId, `📩 *Message from Admin:*\n\n${message}`, { parse_mode: "Markdown" });
          await ctx.reply(`✅ Reply sent to \`${targetId}\``, { parse_mode: "Markdown" });
        } catch (err) {
          console.error("Error in /reply command:", err);
          await ctx.reply(`❌ Failed to send: ${err}`);
        }
      });

      bot.command("stats", async (ctx) => {
        try {
          if (ctx.from.id.toString() !== currentAdmin.toString()) return;
          const row = await db.get("SELECT COUNT(*) as count FROM users");
          await ctx.reply(`📊 *Bot Statistics*\n\nTotal Users: ${row.count}`, { parse_mode: "Markdown" });
        } catch (e) {
          console.error("Error in /stats command:", e);
        }
      });

      bot.command("broadcast", async (ctx) => {
        try {
          if (ctx.from.id.toString() !== currentAdmin.toString()) return;
          const message = ctx.message.text.split(" ").slice(1).join(" ");
          if (!message) return ctx.reply("❌ Usage: /broadcast <message>");

          const users = await db.all("SELECT user_id FROM users");
          let count = 0;
          for (const user of users) {
            try {
              await ctx.telegram.sendMessage(user.user_id, `📢 *Broadcast Message:*\n\n${message}`, { parse_mode: "Markdown" });
              count++;
            } catch (e) {}
          }
          await ctx.reply(`✅ Broadcast sent to ${count} users.`);
        } catch (e) {
          console.error("Error in /broadcast command:", e);
        }
      });

      bot.on("text", async (ctx) => {
        try {
          const userId = ctx.from.id;
          if (userId.toString() === currentAdmin.toString()) return;

          console.log(`Forwarding message from ${userId} to admin ${currentAdmin}`);
          const forwardText = `📩 *New Message from User*\n🆔 ID: \`${userId}\`\n👤 User: @${ctx.from.username || 'N/A'}\n\n${ctx.message.text}`;
          
          await ctx.telegram.sendMessage(currentAdmin, forwardText, {
            parse_mode: "Markdown",
            ...Markup.inlineKeyboard([
              Markup.button.callback("💬 Reply", `reply_${userId}`)
            ])
          });
          await ctx.reply("✅ Your message has been sent to the admin.");
        } catch (e) {
          console.error("Error in text handler:", e);
          await ctx.reply("❌ Failed to send message to admin. Please try again later.");
        }
      });

      bot.action(/reply_(\d+)/, async (ctx) => {
        try {
          const userId = ctx.match[1];
          await ctx.reply(`To reply to this user, use:\n\`/reply ${userId} Your message here\``, { parse_mode: "Markdown" });
          await ctx.answerCbQuery();
        } catch (e) {
          console.error("Error in action handler:", e);
        }
      });

      console.log("Launching bot...");
      await bot.launch();
      botStatus = "Running";
      console.log("Livegram Bot started successfully.");
    } catch (error) {
      console.error("Failed to start Telegram bot:", error);
      botStatus = "Error: " + (error instanceof Error ? error.message : String(error));
    }
  } else {
    console.log("Bot startup skipped: Missing Token or Admin ID");
    botStatus = "Missing Token or Admin ID";
  }
}

async function startServer() {
  await initDb();
  await setupBot();

  app.get("/api/status", (req, res) => {
    res.json({ 
      status: botStatus,
      hasToken: !!process.env.TELEGRAM_BOT_TOKEN,
      hasAdmin: !!process.env.ADMIN_ID,
      hasApiId: !!process.env.TELEGRAM_API_ID,
      hasApiHash: !!process.env.TELEGRAM_API_HASH
    });
  });

  app.post("/api/restart", async (req, res) => {
    console.log("Restarting bot setup...");
    if (bot) {
      try {
        await bot.stop();
      } catch (e) {}
    }
    // Re-read env vars
    const newToken = process.env.TELEGRAM_BOT_TOKEN;
    const newAdmin = process.env.ADMIN_ID;
    
    if (newToken && newAdmin) {
      // We need to update the local variables or just use process.env directly in setupBot
      await setupBot();
      res.json({ status: "Attempting restart", botStatus });
    } else {
      res.status(400).json({ status: "Missing config", botStatus: "Missing Token or Admin ID" });
    }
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

process.once("SIGINT", () => bot?.stop("SIGINT"));
process.once("SIGTERM", () => bot?.stop("SIGTERM"));
