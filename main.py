import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")

# Render port istiyor diye sahte web sunucusu
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot calisiyor")
    def log_message(self, *args):
        pass

def run_web():
    port = int(os.environ.get("PORT", 10000))
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()

threading.Thread(target=run_web, daemon=True).start()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Selam! Altın fiyatını öğrenmek için /altin yaz.")

async def altin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        r = requests.get("https://data-asg.goldprice.org/dbXRates/USD,TRY,EUR", timeout=10)
        fiyat = r.json()["items"][0]["curr"]
        await update.message.reply_text(f"Altın fiyatı: {fiyat}")
    except:
        await update.message.reply_text("Şu an fiyat alınamadı.")

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("altin", altin))
app.run_polling()
