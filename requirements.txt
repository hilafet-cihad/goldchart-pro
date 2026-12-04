import os
import requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("BOT_TOKEN")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Selam! Altın fiyatını öğrenmek için /altin yaz.")

async def altin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        r = requests.get("https://data-asg.goldprice.org/dbXRates/USD,TRY,EUR")
        fiyat = r.json()["items"][0]["curr"]
        await update.message.reply_text(f"Altın fiyatı: {fiyat}")
    except:
        await update.message.reply_text("Şu an fiyat alınamadı.")

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("altin", altin))
app.run_polling()
