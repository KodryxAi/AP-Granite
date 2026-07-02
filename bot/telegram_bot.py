#!/usr/bin/env python3
"""
Telegram Bot — @KodryxPoultryBot
Wraps the full agentic poultry pipeline for Telegram.
Hinglish + Telugu support. Vision + Voice ready.
"""

import os, sys, json, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

from dotenv import load_dotenv
load_dotenv()

from agents.orchestrator import AgentOrchestrator

# ── Config ────────────────────────────────────────────
POULTRY_API = os.getenv("POULTRY_API", "http://127.0.0.1:8080")
BOT_TOKEN = os.getenv("POULTRY_BOT_TOKEN", "")
USE_LOCAL_ORCHESTRATOR = os.getenv("USE_LOCAL_ORCHESTRATOR", "1") == "1"

log = __import__("logging").getLogger(__name__)

# Local orchestrator (fallback/embedded mode)
orch = AgentOrchestrator() if USE_LOCAL_ORCHESTRATOR else None


# ═══════════════════════════════════════════════════════
# HANDLERS
# ═══════════════════════════════════════════════════════

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🐔 *Kodryx Poultry AI — Kadapa*\n\n"
        "AI-powered predictive analytics for your poultry supply chain.\n\n"
        "*What I can do:*\n"
        "📊 *Demand Forecast* — \"Kal demand kya hai?\"\n"
        "🛒 *Feed Optimization* — \"Feed kab order karein?\"\n"
        "🚚 *Transport Risk* — \"Route safe hai?\"\n"
        "🩺 *Disease Risk* — \"Bimari ka khatra?\"\n"
        "💰 *Market Prices* — \"Feed ka rate kya hai?\"\n"
        "📦 *Inventory* — \"Stock kitna bacha?\"\n\n"
        "*Ask in Hinglish, Telugu, or English!*",
        parse_mode="Markdown",
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🐔 *Commands:*\n"
        "/start — Welcome\n"
        "/help — This message\n\n"
        "*Just ask! Examples:*\n"
        "• \"Kal demand kya hai?\"\n"
        "• \"Feed order karna hai kitna?\"\n"
        "• \"Kya bimari ka khatra hai?\"\n"
        "• \"Transport ka kya haal hai?\"\n"
        "• \"Poora analysis de do\"\n\n"
        "📹 *Send a photo* of birds or feed for vision analysis\n"
        "🎤 *Send a voice message* in Telugu/Hinglish",
        parse_mode="Markdown",
    )

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle text queries — sends to agent orchestrator."""
    text = update.message.text
    user = update.message.from_user

    await update.message.reply_text("🔍 Analyzing... (agents running)")

    try:
        if USE_LOCAL_ORCHESTRATOR and orch:
            # Local mode
            response = orch.process_query(text=text, lang="hien")
        else:
            # API mode
            resp = requests.post(
                f"{POULTRY_API}/chat",
                json={"message": text, "language": "hien"},
                timeout=60,
            )
            if resp.status_code != 200:
                await update.message.reply_text("⚠ Server error. Try again.")
                return
            data = resp.json()
            response = data.get("response", "No response generated.")

        # Split if too long
        if len(response) > 4000:
            for i in range(0, len(response), 4000):
                await update.message.reply_text(response[i:i+4000], parse_mode="Markdown")
        else:
            await update.message.reply_text(response, parse_mode="Markdown")

    except requests.exceptions.ConnectionError:
        await update.message.reply_text("⚠ Server offline. Try again later.")
    except Exception as e:
        await update.message.reply_text(f"⚠ Error: {str(e)[:100]}")

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle photo messages — vision analysis."""
    msg = update.message
    photo = msg.photo[-1]  # Largest size

    await msg.reply_text("🔍 Analyzing image...")

    try:
        tg_file = await context.bot.get_file(photo.file_id)
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            tmp_path = tmp.name
            await tg_file.download_to_drive(tmp_path)

        caption = msg.caption or ""

        if USE_LOCAL_ORCHESTRATOR and orch:
            result = orch.process_query(
                text=f"Analyze this image: {caption}",
                media_path=tmp_path,
                lang="hien",
            )
            await msg.reply_text(result, parse_mode="Markdown")
        else:
            with open(tmp_path, "rb") as f:
                resp = requests.post(
                    f"{POULTRY_API}/analyze_media",
                    files={"file": ("image.jpg", f, "image/jpeg")},
                    data={"context": caption},
                    timeout=30,
                )
            if resp.status_code == 200:
                data = resp.json()
                reply = f"*Vision Analysis*\n\n"
                obs = data.get("observations", [])
                for o in obs:
                    reply += f"• {o}\n"
                if data.get("risk_level"):
                    reply += f"\n*Risk:* {data['risk_level']}"
                if data.get("recommendations"):
                    reply += f"\n*Advice:* {data['recommendations'][0]}"
                await msg.reply_text(reply, parse_mode="Markdown")
            else:
                await msg.reply_text("⚠ Vision analysis failed.")

        try: os.unlink(tmp_path)
        except: pass

    except Exception as e:
        await msg.reply_text(f"⚠ Error: {str(e)[:100]}")

async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle voice messages — STT + agent analysis."""
    msg = update.message
    voice = msg.voice

    await msg.reply_text("🎤 Transcribing voice...")

    try:
        tg_file = await context.bot.get_file(voice.file_id)
        with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as tmp:
            tmp_path = tmp.name
            await tg_file.download_to_drive(tmp_path)

        if USE_LOCAL_ORCHESTRATOR and orch:
            response = orch.process_query(voice_path=tmp_path, lang="hien")
            await msg.reply_text(response, parse_mode="Markdown")
        else:
            with open(tmp_path, "rb") as f:
                resp = requests.post(
                    f"{POULTRY_API}/transcribe",
                    files={"file": ("audio.ogg", f, "audio/ogg")},
                    data={"language": "hien"},
                    timeout=30,
                )
            if resp.status_code == 200:
                text = resp.json().get("transcribed_text", "")
                await msg.reply_text(f"📝 *I heard:* {text}", parse_mode="Markdown")
                # Then process as text
                await handle_text(update, context)
            else:
                await msg.reply_text("⚠ Transcription failed.")

        try: os.unlink(tmp_path)
        except: pass

    except Exception as e:
        await msg.reply_text(f"⚠ Error: {str(e)[:100]}")


# ═══════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════

def main():
    if not BOT_TOKEN:
        print("ERROR: POULTRY_BOT_TOKEN not set. Create .env with your token.")
        return

    print("=" * 40)
    print("Kodryx Poultry AI Telegram Bot")
    print("For Kadapa Poultry Supply Chain")
    print("=" * 40)
    print(f"Mode: {'Local Orchestrator' if USE_LOCAL_ORCHESTRATOR else 'API: ' + POULTRY_API}")
    print("Bot starting...")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.VOICE, handle_voice))

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
