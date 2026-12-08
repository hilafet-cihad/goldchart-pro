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
        df = pd.DataFrame(d, columns=["open_time","open","high","low","close","volume","close_time","qav","trades","taker_base","taker_quote","ignore"])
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
        st.shortGateWasVol = isVol and not is_double(row)
    if cD50:
        st.shortGate = False; st.shortGateWasVol = False
    if cD50:
        st.long50AfterOk_Y = is_single(row) and (vol <= vSma)
    if cU50:
        st.short50AfterOk_Y = is_single(row) and (vol <= vSma)
    if cD30 and (st.longFrom50 or st.longReArm) and st.longGate and prevDouble and 30 < rsi_prev < 50 and (not st.longGateWasVol or prevVol == False):
        st.LT = max(float(prev["open"]), float(prev["close"])); st.LTw = float(prev["high"])
        st.LA = True; st.longUp30=False; st.longInRange=False; st.longFrom50=False; st.longReArm=False; st.longVol=False; st.longGreenConfirm=False
    if st.LA and cU30:
        st.longUp30 = True
    if st.LA and longRange:
        st.longInRange = True
    if st.LA and st.longInRange and (rsi <= 30 or rsi >= 80):
        st.LA=False; st.longUp30=False; st.longInRange=False; st.longReArm=True
    if st.LA and float(row["high"]) >= (st.LTw or 999999) and float(row["close"]) < (st.LT or -999999):
        st.LA=False; st.longUp30=False; st.longInRange=False; st.longReArm=True
    if st.LA and st.longInRange and longRange and row["close"] > row["open"] and (isVol or (is_double(row) and vol <= vSma)):
        st.longGreenConfirm = True
    if st.LA and rsi > 50:
        st.longSeen50 = True
    if st.LA and st.longSeen50 and cD50:
        st.longWatch = True
    if st.LA and st.longWatch and isVol:
        st.LA=False; st.longUp30=False; st.longInRange=False; st.longSeen50=False; st.longWatch=False; st.longFrom50=False; st.longReArm=False; st.longGate=False
    if st.LA and st.longWatch and cU50:
        st.longWatch=False; st.longSeen50=False
    if not st.LA:
        st.longSeen50=False; st.longWatch=False
    if st.LA and st.longInRange and ( (row["close"] < row["open"] and is_double(row)) or (row["close"] < row["open"] and is_single(row) and isVol) ):
        st.LA=False; st.longUp30=False; st.longInRange=False; st.longReArm=True
    if st.LA and float(row["high"]) >= (st.LTw or 999999) and float(row["close"]) >= (st.LT or -999999) and not prevLongConfirm:
        st.LA=False; st.longUp30=False; st.longInRange=False; st.longReArm=True; st.longGreenConfirm=False
    if cU70 and (st.shortFrom50 or st.shortReArm) and st.shortGate and prevDouble and 50 < rsi_prev < 70 and (not st.shortGateWasVol or prevVol == False):
        st.SD = min(float(prev["open"]), float(prev["close"])); st.SDw = float(prev["low"])
        st.SA=True; st.shortInRange=False; st.shortFrom50=False; st.shortReArm=False; st.shortVol=False; st.shortRedConfirm=False
    if st.SA and shortRange:
        st.shortInRange = True
    if st.SA and st.shortInRange and (rsi >= 70 or rsi <= 20):
        st.SA=False; st.shortInRange=False; st.shortReArm=True
    if st.SA and float(row["low"]) <= (st.SDw or -999999) and float(row["close"]) > (st.SD or 999999):
        st.SA=False; st.shortInRange=False; st.shortReArm=True
    if st.SA and st.shortInRange and shortRange and row["close"] < row["open"] and (isVol or (is_double(row) and vol <= vSma)):
        st.shortRedConfirm = True
    if st.SA and rsi < 50:
        st.shortSeen50 = True
    if st.SA and st.shortSeen50 and cU50:
        st.shortWatch = True
    if st.SA and st.shortWatch and isVol:
        st.SA=False; st.shortInRange=False; st.shortSeen50=False; st.shortWatch=False; st.shortFrom50=False; st.shortReArm=False; st.shortGate=False
    if st.SA and st.shortWatch and cD50:
        st.shortWatch=False; st.shortSeen50=False
    if not st.SA:
        st.shortSeen50=False; st.shortWatch=False
    if st.SA and st.shortInRange and ( (row["close"] > row["open"] and is_double(row)) or (row["close"] > row["open"] and is_single(row) and isVol) ):
        st.SA=False; st.shortInRange=False; st.shortReArm=True
    if st.SA and float(row["low"]) <= (st.SDw or -999999) and float(row["close"]) <= (st.SD or 999999) and not prevShortConfirm:
        st.SA=False; st.shortInRange=False; st.shortReArm=True; st.shortRedConfirm=False
    if st.LA and row["close"] > row["open"] and float(row["high"]) >= (st.LTw or 999999) and float(row["close"]) >= (st.LT or -999999) and st.longVol and prevLongConfirm:
        do_send(st, f"AL-{bar_key(ha, idx)}", f"YAK AL Geldi! {sym} Fiyat: {row['close']:.4f}", send)
        st.LA=False; st.longUp30=False; st.longInRange=False
    if st.SA and row["close"] < row["open"] and float(row["low"]) <= (st.SDw or -999999) and float(row["close"]) <= (st.SD or 999999) and st.shortVol and prevShortConfirm:
        do_send(st, f"SAT-{bar_key(ha, idx)}", f"YAK SAT Geldi! {sym} Fiyat: {row['close']:.4f}", send)
        st.SA=False; st.shortInRange=False
    if cD30 and st.long50AfterOk_Y and prevSingle and prevSingleDown and prevVol == False and 30 < rsi_prev < 50:
        st.LT_Y = max(float(prev["open"]), float(prev["close"])); st.LTw_Y = float(prev["high"])
        st.LA_Y=True; st.longYellowVolSeen_Y=False; st.longYellowReArm_Y=False; st.longUp30_Y=False; st.longInRange_Y=False; st.longYellowGreenConfirm_Y=False; st.longYellowBelow30Vol_Y=False
    if st.LA_Y and cU30:
        st.longUp30_Y=True
    if st.LA_Y and longRange:
        st.longInRange_Y=True
    if st.LA_Y and rsi < 30 and row["close"] < row["open"] and isVol:
        st.longYellowVolSeen_Y=True
    if st.LA_Y and rsi < 30 and isVol:
        st.longYellowBelow30Vol_Y=True
    if st.LA_Y and st.longInRange_Y and longRange and row["close"] > row["open"] and (isVol or (is_double(row) and vol <= vSma)):
        st.longYellowGreenConfirm_Y=True
    if st.LA_Y and rsi > 80:
        st.LA_Y=False; st.longYellowVolSeen_Y=False; st.longYellowReArm_Y=True
    if st.LA_Y and st.longInRange_Y and ( (row["close"] < row["open"] and is_double(row)) or (row["close"] < row["open"] and is_single(row) and isVol) ):
        st.LA_Y=False; st.longUp30_Y=False; st.longInRange_Y=False; st.longYellowVolSeen_Y=False; st.longYellowReArm_Y=True
    if st.LA_Y and float(row["high"]) >= (st.LTw_Y or 999999) and float(row["close"]) < (st.LT_Y or -999999):
        st.LA_Y=False; st.longUp30_Y=False; st.longInRange_Y=False; st.longYellowVolSeen_Y=False; st.longYellowReArm_Y=True
    if st.LA_Y and float(row["close"]) >= (st.LT_Y or -999999) and not prevLongConfirm_Y:
        st.LA_Y=False; st.longUp30_Y=False; st.longInRange_Y=False; st.longYellowVolSeen_Y=False; st.longYellowReArm_Y=True; st.longYellowGreenConfirm_Y=False
    if cU70 and st.short50AfterOk_Y and prevSingle and prevSingleUp and prevVol == False and 50 < rsi_prev < 70:
        st.SD_Y = min(float(prev["open"]), float(prev["close"])); st.SDw_Y = float(prev["low"])
        st.SA_Y=True; st.shortYellowVolSeen_Y=False; st.shortYellowReArm_Y=False; st.shortInRange_Y=False; st.shortYellowRedConfirm_Y=False; st.shortYellowAbove70Vol_Y=False
    if st.SA_Y and shortRange:
        st.shortInRange_Y=True
    if st.SA_Y and rsi > 70 and row["close"] > row["open"] and isVol:
        st.shortYellowVolSeen_Y=True
    if st.SA_Y and rsi > 70 and isVol:
        st.shortYellowAbove70Vol_Y=True
    if st.SA_Y and st.shortInRange_Y and shortRange and row["close"] < row["open"] and (isVol or (is_double(row) and vol <= vSma)):
        st.shortYellowRedConfirm_Y=True
    if st.SA_Y and rsi < 20:
        st.SA_Y=False; st.shortYellowVolSeen_Y=False; st.shortYellowReArm_Y=True
    if st.SA_Y and st.shortInRange_Y and ( (row["close"] > row["open"] and is_double(row)) or (row["close"] > row["open"] and is_single(row) and isVol) ):
        st.SA_Y=False; st.shortInRange_Y=False; st.shortYellowVolSeen_Y=False; st.shortYellowReArm_Y=True
    if st.SA_Y and float(row["low"]) <= (st.SDw_Y or -999999) and float(row["close"]) > (st.SD_Y or 999999):
        st.SA_Y=False; st.shortInRange_Y=False; st.shortYellowVolSeen_Y=False; st.shortYellowReArm_Y=True
    if st.SA_Y and float(row["close"]) <= (st.SD_Y or 999999) and not prevShortConfirm_Y:
        st.SA_Y=False; st.shortInRange_Y=False; st.shortYellowVolSeen_Y=False; st.shortYellowReArm_Y=True; st.shortYellowRedConfirm_Y=False
    if st.LA_Y and row["close"] > row["open"] and float(row["close"]) >= (st.LT_Y or -999999) and st.longYellowVolSeen_Y and st.longYellowBelow30Vol_Y and prevLongConfirm_Y:
        do_send(st, f"ALSARI-{bar_key(ha, idx)}", f"YAK AL SARI Geldi! {sym} Fiyat: {row['close']:.4f}", send)
        st.LA_Y=False; st.longYellowVolSeen_Y=False
    if st.SA_Y and row["close"] < row["open"] and float(row["close"]) <= (st.SD_Y or 999999) and st.shortYellowVolSeen_Y and st.shortYellowAbove70Vol_Y and prevShortConfirm_Y:
        do_send(st, f"SATSARI-{bar_key(ha, idx)}", f"YAK SAT SARI Geldi! {sym} Fiyat: {row['close']:.4f}", send)
        st.SA_Y=False; st.shortYellowVolSeen_Y=False
    if not st.newLongArmed and not st.newLongReady:
        if row["close"] < row["open"] and is_single(row) and isVol:
            st.newLongArmed=True; st.newLongBar1=idx; st.newLongLow1=float(row["low"]); st.newLongVol1=vol; st.newLongHasBlue=False
    if st.newLongArmed and not st.newLongReady and idx > (st.newLongBar1 or -1):
        if idx - (st.newLongBar1 or 0) > 20:
            st.newLongArmed=False
        else:
            isMum2Long = row["close"] < row["open"] and is_double(row) and isVol and st.newLongHasBlue and float(row["low"]) > (st.newLongLow1 or -999999) and vol < (st.newLongVol1 or 999999)
            if isMum2Long:
                st.newLongReady=True; st.newLongBar2=idx; st.newLongLow2=float(row["low"]); st.newLongReadyBar=idx; st.newLongArmed=False
            else:
                if row["close"] < row["open"] and isVol:
                    st.newLongArmed=False
                else:
                    if row["close"] > row["open"] and is_double(row) and not isVol:
                        st.newLongHasBlue=True
    if st.newLongReady and idx > (st.newLongReadyBar or -1):
        if row["close"] < row["open"] and isVol:
            st.newLongReady=False
        elif row["close"] > row["open"] and isVol:
            do_send(st, f"LONG-{bar_key(ha, idx)}", f"YAK LONG Geldi! {sym} Fiyat: {row['close']:.4f}", send)
            st.newLongReady=False
    if not st.newShortArmed and not st.newShortReady:
        if row["close"] > row["open"] and is_single(row) and isVol:
            st.newShortArmed=True; st.newShortBar1=idx; st.newShortHigh1=float(row["high"]); st.newShortVol1=vol; st.newShortHasRed=False
    if st.newShortArmed and not st.newShortReady and idx > (st.newShortBar1 or -1):
        if idx - (st.newShortBar1 or 0) > 20:
            st.newShortArmed=False
        else:
            isMum2Short = row["close"] > row["open"] and is_double(row) and isVol and st.newShortHasRed and float(row["high"]) < (st.newShortHigh1 or 999999) and vol > (st.newShortVol1 or 0)
            if isMum2Short:
                st.newShortReady=True; st.newShortBar2=idx; st.newShortHigh2=float(row["high"]); st.newShortReadyBar=idx; st.newShortArmed=False
            else:
                if row["close"] > row["open"] and isVol:
                    st.newShortArmed=False
                else:
                    if row["close"] < row["open"] and is_double(row) and not isVol:
                        st.newShortHasRed=True
    if st.newShortReady and idx > (st.newShortReadyBar or -1):
        if row["close"] > row["open"] and isVol:
            st.newShortReady=False
        elif row["close"] < row["open"] and isVol:
            do_send(st, f"SHORT-{bar_key(ha, idx)}", f"YAK SHORT Geldi! {sym} Fiyat: {row['close']:.4f}", send)
            st.newShortReady=False

def bar_key(ha, idx):
    return str(int(ha["time"].iloc[idx]))

def loop():
    send_tg("YAK Bot basladi... v124 - 6 sinyal - Heikin Ashi 1m MEXC - Hafizali - SILVER+GOLD var")
    while True:
        try:
            for s in SYMBOLS:
                check_symbol(s)
        except Exception as e:
            print("Dongu hatasi:", e)
        time.sleep(10)

@app.route("/")
def home():
    return "Bot calisiyor - YAK v124 - 6 sinyal - Hafizali"

threading.Thread(target=loop, daemon=True).start()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
