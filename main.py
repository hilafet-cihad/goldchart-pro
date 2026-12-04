import os
import requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("BOT_TOKEN")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Selam! GoldChart Pro botu çalışıyor ✅\nAltın fiyatı için /gold yaz")

async def gold(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        r = requests.get("https://data-asg.goldprice.org/dbXRates/USD", timeout=10).json()
        price = r["items"][0]["curr"]
        await update.message.reply_text(f"💰 Ons Altın: ${price}")
    except:
        await update.message.reply_text("Şu an fiyat alınamadı, biraz sonra tekrar dene.")

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("gold", gold))
app.run_polling()
