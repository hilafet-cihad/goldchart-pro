import os
import time
import threading
import requests
import json
from flask import Flask
import pandas as pd
import numpy as np

app = Flask(__name__)

TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
if not TOKEN:
    TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
if not TOKEN:
    TOKEN = os.environ.get("BOT_TOKEN", "")
if not TOKEN:
    TOKEN = os.environ.get("TOKEN", "")

CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
if not CHAT_ID:
    CHAT_ID = os.environ.get("CHAT_ID", "")

SYMBOLS = ["BTCUSDT","ETHUSDT","SOLUSDT","NEARUSDT","SUIUSDT","XRPUSDT","DOGEUSDT","ADAUSDT","AVAXUSDT","LINKUSDT","LTCUSDT","DOTUSDT","TRXUSDT","XAGUSDT","XAUUSDT"]
STATE_FILE = "yak_state.json"

def send_tg(msg):
    if not TOKEN or not CHAT_ID:
        print("TG yok:", msg)
        return
    try:
        url = "https://api.telegram.org/bot" + TOKEN + "/sendMessage"
        requests.post(url, json={"chat_id": CHAT_ID, "text": msg}, timeout=10)
    except Exception as e:
        print("TG hata:", e)

def get_klines(sym, limit=300):
    try:
        r = requests.get(
            "https://api.mexc.com/api/v3/klines",
            params={"symbol": sym, "interval": "1m", "limit": limit},
            timeout=15
        )
        d = r.json()
        if not d:
            return None
        if len(d[0]) == 8:
            cols = ["open_time","open","high","low","close","volume","close_time","qav"]
        else:
            cols = ["open_time","open","high","low","close","volume","close_time","qav","trades","taker_base","taker_quote","ignore"]
        df = pd.DataFrame(d, columns=cols)
        for c in ["open","high","low","close","volume"]:
            df[c] = df[c].astype(float)
        return df
    except Exception as e:
        print(sym, "kline hata", e)
        return None

def heikin_ashi(df):
    ha = pd.DataFrame()
    ha["close"] = (df["open"] + df["high"] + df["low"] + df["close"]) / 4
    ha_open = [(df["open"].iloc[0] + df["close"].iloc[0]) / 2]
    for i in range(1, len(df)):
        prev_o = ha_open[-1]
        prev_c = ha["close"].iloc[i-1]
        ha_open.append((prev_o + prev_c) / 2)
    ha["open"] = ha_open
    ha["high"] = pd.concat([df["high"], ha["open"], ha["close"]], axis=1).max(axis=
