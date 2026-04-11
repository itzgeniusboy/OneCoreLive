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

// Database Setup
let db: any;
async function initDb() {
  db = await open({
    filename: './support.db',
    driver: sqlite3.Database
  });
  await db.exec(`
    CREATE TABLE IF NOT EXISTS conversations (
      admin_msg_id INTEGER PRIMARY KEY,
      user_id INTEGER
    );
  `);
}

// Initialize Telegram Bot
const botToken = process.env.TELEGRAM_BOT_TOKEN || process.env.BOT_TOKEN;
const adminId = process.env.ADMIN_ID;
let bot: Telegraf | null = null;
let botStatus = "Not Started";

async function setupBot() {
  const currentToken = process.env.TELEGRAM_BOT_TOKEN || process.env.BOT_TOKEN;
  const currentAdmin = process.env.ADMIN_ID;
  
  if (currentToken && currentAdmin) {
    try {
      bot = new Telegraf(currentToken);

      bot.start(async (ctx) => {
        const userId = ctx.from.id;
        if (userId.toString() === currentAdmin.toString()) {
          await ctx.replyWithMarkdown("👋 *Admin Mode Active*\n\nUsers will send messages here. Reply to any message to chat back.");
        } else {
          await ctx.reply("👋 Welcome to Support! Send me any message and I'll forward it to the admin.");
        }
      });

      bot.on("text", async (ctx) => {
        const userId = ctx.from.id;
        const text = ctx.message.text;

        // 1. Admin Replying to a message
        if (userId.toString() === currentAdmin.toString() && ctx.message.reply_to_message) {
          const replyToId = ctx.message.reply_to_message.message_id;
          const row = await db.get("SELECT user_id FROM conversations WHERE admin_msg_id = ?", [replyToId]);
          
          if (row) {
            try {
              await ctx.telegram.sendMessage(row.user_id, `📩 *Message from Support:*\n\n${text}`, { parse_mode: "Markdown" });
              
              // Professional touch: React with a tick instead of sending a message
              try {
                // @ts-ignore - telegraf types might not have react yet but it works in 4.16+
                await ctx.react("✅");
              } catch (e) {
                // Fallback if reactions aren't supported in this chat type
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

        // 2. User sending message to Admin
        if (userId.toString() !== currentAdmin.toString()) {
          try {
            const adminMsg = await ctx.telegram.sendMessage(
              currentAdmin,
              `📩 *New Message*\n👤 From: @${ctx.from.username || 'N/A'} (\`${userId}\`)\n\n${text}`,
              { parse_mode: "Markdown" }
            );
            
            // Save mapping
            await db.run("INSERT OR REPLACE INTO conversations (admin_msg_id, user_id) VALUES (?, ?)", [adminMsg.message_id, userId]);
            
            await ctx.reply("✅ Your message has been sent to support.");
          } catch (e) {
            console.error("Error forwarding to admin:", e);
            await ctx.reply("❌ Failed to send message to admin.");
          }
        }
      });

      console.log("Launching bot...");
      await bot.launch();
      botStatus = "Running";
      console.log("Support Bot started successfully.");
    } catch (error) {
      console.error("Failed to start Telegram bot:", error);
      botStatus = "Error: " + (error instanceof Error ? error.message : String(error));
    }
  } else {
    botStatus = "Missing Token or Admin ID";
  }
}

async function startServer() {
  await initDb();
  await setupBot();

  app.get("/api/status", (req, res) => {
    res.json({ 
      status: botStatus,
      hasToken: !!(process.env.TELEGRAM_BOT_TOKEN || process.env.BOT_TOKEN),
      hasAdmin: !!process.env.ADMIN_ID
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

process.once("SIGINT", () => bot?.stop("SIGINT"));
process.once("SIGTERM", () => bot?.stop("SIGTERM"));
