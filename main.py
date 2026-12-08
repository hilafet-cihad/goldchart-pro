import os, time, threading, requests, json
from flask import Flask
import pandas as pd
import numpy as np

app = Flask(__name__)

TOKEN = os.environ.get("TELEGRAM_TOKEN", "") or os.environ.get("TELEGRAM_BOT_TOKEN", "") or os.environ.get("BOT_TOKEN", "") or os.environ.get("TOKEN", "") or os.environ.get("TELEGRAM_API_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "") or os.environ.get("CHAT_ID", "") or os.environ.get("TELEGRAM_CHATID", "") or os.environ.get("CHATID", "")

# YAK baktigin tum coinler + SILVER + GOLD
SYMBOLS = ["BTCUSDT","ETHUSDT","SOLUSDT","NEARUSDT","SUIUSDT","XRPUSDT","DOGEUSDT","ADAUSDT","AVAXUSDT","LINKUSDT","LTCUSDT","DOTUSDT","TRXUSDT","XAGUSDT","XAUUSDT"]
STATE_FILE = "yak_state.json"

def send_tg(msg):
    if not TOKEN or not CHAT_ID:
        print("TG yok:", msg)
        return
    try:
        requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                      json={"chat_id": CHAT_ID, "text": msg}, timeout=10)
    except Exception as e:
        print("TG hata:", e)

def get_klines(sym, limit=300):
    try:
        r = requests.get("https://api.mexc.com/api/v3/klines",
                         params={"symbol": sym, "interval": "1m", "limit": limit}, timeout=15)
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
        ha_open.append((ha_open[-1] + ha["close"].iloc[i-1]) / 2)
    ha["open"] = ha_open
    ha["high"] = pd.concat([df["high"], ha["open"], ha["close"]], axis=1).max(axis=1)
    ha["low"] = pd.concat([df["low"], ha["open"], ha["close"]], axis=1).min(axis=1)
    ha["volume"] = df["volume"]
    ha["time"] = df["open_time"]
    return ha

def rsi_calc(close, length=7):
    delta = close.diff()
    gain = delta.where(delta > 0, 0).ewm(alpha=1/length, adjust=False).mean()
    loss = -delta.where(delta < 0, 0).ewm(alpha=1/length, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))

class State:
    def __init__(self):
        self.longFrom50=False; self.shortFrom50=False
        self.longReArm=False; self.shortReArm=False
        self.longVol=False; self.shortVol=False
        self.longGate=False; self.shortGate=False
        self.longGateWasVol=False; self.shortGateWasVol=False
        self.LA=False; self.LT=None; self.LTw=None
        self.longUp30=False; self.longInRange=False; self.longSeen50=False
        self.longWatch=False; self.longGreenConfirm=False
        self.SA=False; self.SD=None; self.SDw=None
        self.shortInRange=False; self.shortSeen50=False; self.shortWatch=False; self.shortRedConfirm=False
        self.long50AfterOk_Y=False; self.short50AfterOk_Y=False
        self.LA_Y=False; self.LT_Y=None; self.LTw_Y=None
        self.longUp30_Y=False; self.longInRange_Y=False
        self.longYellowVolSeen_Y=False; self.longYellowReArm_Y=False
        self.longYellowGreenConfirm_Y=False; self.longYellowBelow30Vol_Y=False
        self.SA_Y=False; self.SD_Y=None; self.SDw_Y=None
        self.shortInRange_Y=False; self.shortYellowVolSeen_Y=False
        self.shortYellowReArm_Y=False; self.shortYellowRedConfirm_Y=False; self.shortYellowAbove70Vol_Y=False
        self.newLongArmed=False; self.newLongBar1=None; self.newLongLow1=None; self.newLongVol1=None
        self.newLongHasBlue=False; self.newLongReady=False; self.newLongBar2=None; self.newLongLow2=None; self.newLongReadyBar=None
        self.newShortArmed=False; self.newShortBar1=None; self.newShortHigh1=None; self.newShortVol1=None
        self.newShortHasRed=False; self.newShortReady=False; self.newShortBar2=None; self.newShortHigh2=None; self.newShortReadyBar=None
        self.last_bar=-1
        self.sent=set()
        self.built=False
    def to_dict(self):
        d = self.__dict__.copy()
        d["sent"] = list(self.sent)
        return d
    def from_dict(self, d):
        for k, v in d.items():
            if k == "sent":
                self.sent = set(v)
            else:
                setattr(self, k, v)

STATES = {s: State() for s in SYMBOLS}

def save_states():
    try:
        data = {s: STATES[s].to_dict() for s in SYMBOLS}
        with open(STATE_FILE, "w") as f:
            json.dump(data, f)
    except Exception as e:
        print("Kayit hata:", e)

def load_states():
    try:
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE, "r") as f:
                data = json.load(f)
            for s in SYMBOLS:
                if s in data:
                    STATES[s].from_dict(data[s])
                    STATES[s].built = True
            print("Hafiza yuklendi, kaldigi yerden devam")
    except Exception as e:
        print("Yukleme hata:", e)

load_states()

def check_symbol(sym):
    df = get_klines(sym)
    if df is None or len(df) < 100:
        return
    ha = heikin_ashi(df)
    ha["rsi"] = rsi_calc(ha["close"], 7)
    ha["vSma"] = ha["volume"].rolling(40).mean()
    st = STATES[sym]
    if not st.built:
        for idx in range(2, len(ha)-1):
            process_bar(ha, idx, st, sym, send=False)
        st.built = True
        st.last_bar = int(ha["time"].iloc[len(ha)-2])
        st.sent.clear()
        save_states()
        return
    i = len(ha) - 2
    if i < 5:
        return
    bar = int(ha["time"].iloc[i])
    if bar == st.last_bar:
        return
    process_bar(ha, i, st, sym, send=True)
    st.last_bar = bar
    save_states()

def is_double(row):
    return row["high"] > max(row["open"], row["close"]) and row["low"] < min(row["open"], row["close"])
def is_single(row):
    return (row["high"] > max(row["open"], row["close"])) != (row["low"] < min(row["open"], row["close"]))
def is_single_down(row):
    return row["low"] < min(row["open"], row["close"]) and not (row["high"] > max(row["open"], row["close"]))
def is_single_up(row):
    return row["high"] > max(row["open"], row["close"]) and not (row["low"] < min(row["open"], row["close"]))

def do_send(st, key, msg, send):
    if not send:
        return
    if key in st.sent:
        return
    st.sent.add(key)
    send_tg(msg)

def process_bar(ha, idx, st, sym, send=True):
    if idx < 2:
        return
    row = ha.iloc[idx]; prev = ha.iloc[idx-1]
    rsi = float(row["rsi"]); rsi_prev = float(prev["rsi"])
    vol = float(row["volume"]); vSma = float(row["vSma"]) if not pd.isna(row["vSma"]) else 0
    isVol = vol > vSma
    prevVol = float(prev["volume"]) > float(prev["vSma"]) if not pd.isna(prev["vSma"]) else False
    prevDouble = is_double(prev); prevSingle = is_single(prev)
    prevSingleDown = is_single_down(prev); prevSingleUp = is_single_up(prev)
    rsi_prev2 = float(ha.iloc[idx-2]["rsi"]) if idx >= 2 else rsi
    cU30 = rsi_prev2 <= 30 and rsi > 30
    cD30 = rsi_prev2 >= 30 and rsi < 30
    cU50 = rsi_prev2 <= 50 and rsi > 50
    cD50 = rsi_prev2 >= 50 and rsi < 50
    cU70 = rsi_prev2 <= 70 and rsi > 70
    cD70 = rsi_prev2 >= 70 and rsi < 70
    longRange = 30 < rsi < 80
    shortRange = 20 < rsi < 70
    prevLongConfirm = st.longGreenConfirm
    prevShortConfirm = st.shortRedConfirm
    prevLongConfirm_Y = st.longYellowGreenConfirm_Y
    prevShortConfirm_Y = st.shortYellowRedConfirm_Y
    if rsi < 30 and row["close"] < row["open"] and isVol:
        st.longVol = True
    if rsi > 70 and row["close"] > row["open"] and isVol:
        st.shortVol = True
    if rsi > 50:
        st.longFrom50 = True
    if rsi < 50:
        st.shortFrom50 = True
    if cD50:
        st.longGate = is_double(row) or isVol
        st.longGateWasVol = isVol and not is_double(row)
    if cU50:
        st.longGate = False; st.longGateWasVol = False
    if cU50:
        st.shortGate = is_double(row) or isVol
        st.shortGateWasVol = isVol and
