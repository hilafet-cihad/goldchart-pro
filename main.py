import threading
from flask import Flask
import os
import time
import requests
import pandas as pd

# --- RENDER'IN UYUMAMASI ICIN WEB SERVER ---
app = Flask(__name__)
@app.route('/')
def home():
    return "Bot calisiyor"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

threading.Thread(target=run_web, daemon=True).start()

# --- AYARLAR ---
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "SUIUSDT", "XRPUSDT", "DOGEUSDT", "BNBUSDT", "ADAUSDT", "AVAXUSDT", "LINKUSDT"]
INTERVAL = "15m"
LIMIT = 100

def send_telegram(msg):
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": CHAT_ID, "text": msg}, timeout=10)
    except Exception as e:
        print("Telegram hatasi:", e)

def get_klines(symbol):
    url = f"https://fapi.binance.com/fapi/v1/klines?symbol={symbol}&interval={INTERVAL}&limit={LIMIT}"
    r = requests.get(url, timeout=10).json()
    df = pd.DataFrame(r, columns=["time","open","high","low","close","volume","ct","qa","n","tb","tq","ig"])
    for c in ["open","high","low","close","volume"]:
        df[c] = df[c].astype(float)
    return df

def heikin_ashi(df):
    ha_close = (df["open"] + df["high"] + df["low"] + df["close"]) / 4
    ha_open = [df["open"].iloc[0]]
    for i in range(1, len(df)):
        ha_open.append((ha_open[-1] + ha_close.iloc[i-1]) / 2)
    df["ha_open"] = ha_open
    df["ha_close"] = ha_close
    df["ha_high"] = df[["high","ha_open","ha_close"]].max(axis=1)
    df["ha_low"] = df[["low","ha_open","ha_close"]].min(axis=1)
    return df

def check_coin(symbol):
    try:
        df = get_klines(symbol)
        df = heikin_ashi(df)
        # Son kapanan mum (son mum henuz kapanmadi)
        last = df.iloc[-2]
        prev = df.iloc[-3]

        # YAK AL: Kirmizidan yesile donus + S2 / dip destegi
        is_green = last["ha_close"] > last["ha_open"]
        was_red = prev["ha_close"] < prev["ha_open"]

        # YAK SAT: Yesilden kirmiziya donus
        is_red = last["ha_close"] < last["ha_open"]
        was_green = prev["ha_close"] > prev["ha_open"]

        price = df["close"].iloc[-2]

        if is_green and was_red:
            msg = f"🟢 {symbol}.P - YAK AL - {price}\nHeikin Ashi donus | {INTERVAL}"
            send_telegram(msg)
            print(msg)
        elif is_red and was_green:
            msg = f"🔴 {symbol}.P - YAK SAT - {price}\nHeikin Ashi donus | {INTERVAL}"
            send_telegram(msg)
            print(msg)
    except Exception as e:
        print(f"{symbol} hatasi: {e}")

# --- BASLAT ---
print("Bot basladi...")
send_telegram("✅ YAK Bot basladi - Heikin Ashi aktif")

last_time = 0
while True:
    try:
        # Her 15m mum kapanisinda 1 kez tara
        df_test = get_klines("BTCUSDT")
        cur_time = int(df_test["time"].iloc[-1])
        if cur_time != last_time:
            last_time = cur_time
            for coin in COINS:
                check_coin(coin)
                time.sleep(1)
            print("Tarama bitti, yeni mum bekleniyor...")
        time.sleep(30)
    except Exception as e:
        print("Dongu hatasi:", e)
        time.sleep(30)
