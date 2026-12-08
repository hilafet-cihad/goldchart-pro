import os
import time
import requests
import pandas as pd

TOKEN = os.environ.get("TELEGRAM_TOKEN", "") or os.environ.get("BOT_TOKEN", "") or os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "") or os.environ.get("CHAT_ID", "")
SYMBOLS = ["XAU_USDT", "XAG_USDT", "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT", "AVAXUSDT", "LINKUSDT", "DOTUSDT", "SUIUSDT", "NEARUSDT", "APTUSDT", "ARBUSDT", "OPUSDT", "PEPEUSDT", "SHIBUSDT", "LTCUSDT", "TRXUSDT", "ATOMUSDT", "FILUSDT", "TIAUSDT", "SEIUSDT", "WLDUSDT", "INJUSDT", "FETUSDT", "RENDERUSDT", "TAOUSDT", "ONDOUSDT", "ENAUSDT"]
def send_tg(msg):
    if not TOKEN or not CHAT_ID:
        print(msg, flush=True)
        return
    try:
        requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", json={"chat_id": CHAT_ID, "text": msg}, timeout=10)
    except Exception as e:
        print(f"[TG HATA] {e}", flush=True)

class State:
    def __init__(self):
        self.built = False
        self.last_bar = 0
        self.sent = set()
        self.LA = False
        self.SA = False
        self.LT = None
        self.LTw = None
        self.ST = None
        self.STw = None
        self.longUp30 = False
        self.longInRange = False
        self.shortUp70 = False
        self.shortInRange = False
        self.longGreenConfirm = False
        self.shortRedConfirm = False
        self.longYellowGreenConfirm_Y = False
        self.shortYellowRedConfirm_Y = False
        self.longVol = False
        self.shortVol = False
        self.longFrom50 = False
        self.shortFrom50 = False
        self.longReArm = False
        self.shortReArm = False
        self.longGate = False
        self.shortGate = False
        self.longGateWasVol = False
        self.shortGateWasVol = False
        self.long50AfterOk_Y = False
        self.short50AfterOk_Y = False
        self.longSeen50 = False
        self.longWatch = False
        self.shortSeen50 = False
        self.shortWatch = False

STATES = {s: State() for s in SYMBOLS}

def save_states():
    pass

def load_states():
    pass

def get_klines(sym):
    try:
        url = f"https://api.binance.com/api/v3/klines?symbol={sym}&interval=15m&limit=500"
        r = requests.get(url, timeout=15)
        data = r.json()
        df = pd.DataFrame(data, columns=["time","open","high","low","close","volume","close_time","qav","trades","taker_base","taker_quote","ignore"])
        for c in ["open","high","low","close","volume"]:
            df[c] = pd.to_numeric(df[c])
        df["time"] = pd.to_numeric(df["time"])
        return df
    except Exception as e:
        print(f"[KLINES HATA] {sym}: {e}", flush=True)
        return None

def rsi_calc(series, period=7):
    delta = series.diff()
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    avg_gain = gain.ewm(alpha=1/period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, adjust=False).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def heikin_ashi(df):
    ha = pd.DataFrame()
    ha["time"] = df["time"]
    ha["close"] = (df["open"] + df["high"] + df["low"] + df["close"]) / 4
    ha_open = [0.0] * len(df)
    for i in range(len(df)):
        if i == 0:
            ha_open[i] = (df["open"].iloc[i] + df["close"].iloc[i]) / 2
        else:
            ha_open[i] = (ha_open[i-1] + ha["close"].iloc[i-1]) / 2
    ha["open"] = ha_open
    ha["high"] = pd.concat([df["high"], ha["open"], ha["close"]], axis=1).max(axis=1)
    ha["low"] = pd.concat([df["low"], ha["open"], ha["close"]], axis=1).min(axis=1)
    ha["volume"] = df["volume"]
    ha["open_time"] = df["time"]
    return ha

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
    hi = row["high"] > max(row["open"], row["close"])
    lo = row["low"] < min(row["open"], row["close"])
    return hi and lo

def is_single(row):
    hi = row["high"] > max(row["open"], row["close"])
    lo = row["low"] < min(row["open"], row["close"])
    return hi != lo

def is_single_down(row):
    lo = row["low"] < min(row["open"], row["close"])
    hi = row["high"] > max(row["open"], row["close"])
    return lo and (not hi)

def is_single_up(row):
    hi = row["high"] > max(row["open"], row["close"])
    lo = row["low"] < min(row["open"], row["close"])
    return hi and (not lo)

def do_send(st, key, msg, send):
    if not send:
        return
    if key in st.sent:
        return
    st.sent.add(key)
    send_tg(msg)

def bar_key(ha, idx):
    return str(int(ha["time"].iloc[idx]))

# PART1-BITTI
# BURAYA 2. PARCAYI YAPISTIR# PART2-BASLANGIC
def process_bar(ha, idx, st, sym, send=True):
    if idx < 2:
        return
    row = ha.iloc[idx]
    prev = ha.iloc[idx-1]
    rsi = float(row["rsi"])
    rsi_prev = float(prev["rsi"])
    vol = float(row["volume"])
    if pd.isna(row["vSma"]):
        vSma = 0
    else:
        vSma = float(row["vSma"])
    isVol = vol > vSma
    if pd.isna(prev["vSma"]):
        prevVol = False
    else:
        prevVol = float(prev["volume"]) > float(prev["vSma"])
    prevDouble = is_double(prev)
    prevSingle = is_single(prev)
    prevSingleDown = is_single_down(prev)
    prevSingleUp = is_single_up(prev)
    if idx >= 2:
        rsi_prev2 = float(ha.iloc[idx-2]["rsi"])
    else:
        rsi_prev2 = rsi
    cU30 = rsi_prev2 <= 30 and rsi > 30
    cD30 = rsi_prev2 >= 30 and rsi < 30
    cU50 = rsi_prev2 <= 50 and rsi > 50
    cD50 = rsi_prev2 >= 50 and rsi < 50
    cU70 = rsi_prev2 <= 70 and rsi > 70
    longRange = 30 < rsi < 80
    shortRange = 20 < rsi < 70
    prevLongConfirm = st.longGreenConfirm
    prevShortConfirm = st.shortRedConfirm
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
        st.longGateWasVol = isVol and (not is_double(row))
    if cU50:
        st.longGate = False
        st.longGateWasVol = False
    if cU50:
        st.shortGate = is_double(row) or isVol
        st.shortGateWasVol = isVol and (not is_double(row))
    if cD50:
        st.shortGate = False
        st.shortGateWasVol = False
    if cD50:
        st.long50AfterOk_Y = is_single(row) and (vol <= vSma)
    if cU50:
        st.short50AfterOk_Y = is_single(row) and (vol <= vSma)
    cond_al = cD30 and (st.longFrom50 or st.longReArm)
    cond_al2 = cond_al and st.longGate and prevDouble
    cond_al3 = cond_al2 and (30 < rsi_prev < 50)
    cond_al4 = cond_al3 and (not st.longGateWasVol or prevVol == False)
    if cond_al4:
        st.LT = max(float(prev["open"]), float(prev["close"]))
        st.LTw = float(prev["high"])
        st.LA = True
        st.longUp30 = False
        st.longInRange = False
        st.longFrom50 = False
        st.longReArm = False
        st.longVol = False
        st.longGreenConfirm = False
    if st.LA and cU30:
        st.longUp30 = True
    if st.LA and longRange:
        st.longInRange = True
    if st.LA and st.longInRange and (rsi <= 30 or rsi >= 80):
        st.LA = False
        st.longUp30 = False
        st.longInRange = False
        st.longReArm = True
    if st.LA and float(row["high"]) >= (st.LTw or 999999):
        if float(row["close"]) < (st.LT or -999999):
            st.LA = False
            st.longUp30 = False
            st.longInRange = False
            st.longReArm = True
    if st.LA and st.longInRange and longRange:
        if row["close"] > row["open"]:
            if isVol or (is_double(row) and vol <= vSma):
                st.longGreenConfirm = True
    if st.LA and rsi > 50:
        st.longSeen50 = True
    if st.LA and st.longSeen50 and cD50:
        st.longWatch = True
    if st.LA and st.longWatch and isVol:
        st.LA = False
        st.longUp30 = False
        st.longInRange = False
        st.longSeen50 = False
        st.longWatch = False
        st.longFrom50 = False
        st.longReArm = False
        st.longGate = False
    if st.LA and st.longWatch and cU50:
        st.longWatch = False
        st.longSeen50 = False
    if not st.LA:
        st.longSeen50 = False
        st.longWatch = False
    if st.LA and st.longInRange:
        bad1 = row["close"] < row["open"] and is_double(row)
        bad2 = row["close"] < row["open"] and is_single(row) and isVol
        if bad1 or bad2:
            st.LA = False
            st.longUp30 = False
            st.longInRange = False
            st.longReArm = True
    if st.LA and float(row["high"]) >= (st.LTw or 999999):
        if float(row["close"]) >= (st.LT or -999999):
            if not prevLongConfirm:
                st.LA = False
                st.longUp30 = False
                st.longInRange = False
                st.longReArm = True
                st.longGreenConfirm = False
    cond_as = cU70 and (st.shortFrom50 or st.shortReArm)
    cond_as2 = cond_as and st.shortGate and prevDouble
    cond_as3 = cond_as2 and (50 < rsi_prev < 70)
    cond_as4 = cond_as3 and (not st.shortGateWasVol or prevVol == False)
    if cond_as4:
        st.ST = min(float(prev["open"]), float(prev["close"]))
        st.STw = float(prev["low"])
        st.SA = True
        st.shortUp70 = False
        st.shortInRange = False
        st.shortFrom50 = False
        st.shortReArm = False
        st.shortVol = False
        st.shortRedConfirm = False
    if st.SA and cD50:
        st.shortUp70 = True
    if st.SA and shortRange:
        st.shortInRange = True
    if st.SA and st.shortInRange and (rsi <= 20 or rsi >= 70):
        st.SA = False
        st.shortUp70 = False
        st.shortInRange = False
        st.shortReArm = True
    if st.SA and float(row["low"]) <= (st.STw or -999999):
        if float(row["close"]) > (st.ST or 999999):
            st.SA = False
            st.shortUp70 = False
            st.shortInRange = False
            st.shortReArm = True
    if st.SA and st.shortInRange and shortRange:
        if row["close"] < row["open"]:
            if isVol or (is_double(row) and vol <= vSma):
                st.shortRedConfirm = True
    if st.SA and rsi < 50:
        st.shortSeen50 = True
    if st.SA and st.shortSeen50 and cU50:
        st.shortWatch = True
    if st.SA and st.shortWatch and isVol:
        st.SA = False
        st.shortUp70 = False
        st.shortInRange = False
        st.shortSeen50 = False
        st.shortWatch = False
        st.shortFrom50 = False
        st.shortReArm = False
        st.shortGate = False
    if st.SA and st.shortWatch and cD50:
        st.shortWatch = False
        st.shortSeen50 = False
    if not st.SA:
        st.shortSeen50 = False
        st.shortWatch = False
    if st.SA and st.shortInRange:
        bad1 = row["close"] > row["open"] and is_double(row)
        bad2 = row["close"] > row["open"] and is_single(row) and isVol
        if bad1 or bad2:
            st.SA = False
            st.shortUp70 = False
            st.shortInRange = False
            st.shortReArm = True
    if st.SA and float(row["low"]) <= (st.STw or -999999):
        if float(row["close"]) <= (st.ST or 999999):
            if not prevShortConfirm:
                st.SA = False
                st.shortUp70 = False
                st.shortInRange = False
                st.shortReArm = True
                st.shortRedConfirm = False
    if st.LA and st.longUp30 and (st.longGreenConfirm or prevLongConfirm):
        if isVol and cU30:
            if rsi_prev < 30:
                bk = bar_key(ha, idx)
                do_send(st, "L:"+bk, f"🟢 LONG {sym} | RSI {rsi:.1f} | {row['close']:.2f}", send)
                st.LA = False
                st.longUp30 = False
                st.longInRange = False
                st.longGreenConfirm = False
                st.longReArm = False
    if st.SA and st.shortUp70 and (st.shortRedConfirm or prevShortConfirm):
        if isVol and cD50:
            if rsi_prev > 70:
                bk = bar_key(ha, idx)
                do_send(st, "S:"+bk, f"🔴 SHORT {sym} | RSI {rsi:.1f} | {row['close']:.2f}", send)
                st.SA = False
                st.shortUp70 = False
                st.shortInRange = False
                st.shortRedConfirm = False
                st.shortReArm = False
    if st.LA and st.longInRange and isVol and cU30:
        if rsi_prev < 30 and is_double(row):
            bk = bar_key(ha, idx)
            do_send(st, "L2:"+bk, f"🟢 LONG {sym} | RSI {rsi:.1f} | {row['close']:.2f}", send)
            st.LA = False
            st.longUp30 = False
            st.longInRange = False
            st.longGreenConfirm = False
            st.longReArm = False
    if st.SA and st.shortInRange and isVol and cD50:
        if rsi_prev > 70 and is_double(row):
            bk = bar_key(ha, idx)
            do_send(st, "S2:"+bk, f"🔴 SHORT {sym} | RSI {rsi:.1f} | {row['close']:.2f}", send)
            st.SA = False
            st.shortUp70 = False
            st.shortInRange = False
            st.shortRedConfirm = False
            st.shortReArm = False
    if st.LA and st.longUp30 and (st.longGreenConfirm or prevLongConfirm):
        if cD30 and prevSingleDown:
            bk = bar_key(ha, idx)
            do_send(st, "LY:"+bk, f"🟡 LONG {sym} | RSI {rsi:.1f} | {row['close']:.2f}", send)
            st.LA = False
            st.longUp30 = False
            st.longInRange = False
            st.longGreenConfirm = False
            st.longReArm = False
    if st.SA and st.shortUp70 and (st.shortRedConfirm or prevShortConfirm):
        if cU70 and prevSingleUp:
            bk = bar_key(ha, idx)
            do_send(st, "SY:"+bk, f"🟡 SHORT {sym} | RSI {rsi:.1f} | {row['close']:.2f}", send)
            st.SA = False
            st.shortUp70 = False
            st.shortInRange = False
            st.shortRedConfirm = False
            st.shortReArm = False
    if st.LA and st.longUp30 and (st.longGreenConfirm or prevLongConfirm):
        if cD30 and prevSingleDown and prevVol:
            bk = bar_key(ha, idx)
            do_send(st, "LY2:"+bk, f"🟡 LONG {sym} | RSI {rsi:.1f} | {row['close']:.2f}", send)
            st.LA = False
            st.longUp30 = False
            st.longInRange = False
            st.longGreenConfirm = False
            st.longReArm = False
    if st.SA and st.shortUp70 and (st.shortRedConfirm or prevShortConfirm):
        if cU70 and prevSingleUp and prevVol:
            bk = bar_key(ha, idx)
            do_send(st, "SY2:"+bk, f"🟡 SHORT {sym} | RSI {rsi:.1f} | {row['close']:.2f}", send)
            st.SA = False
            st.shortUp70 = False
            st.shortInRange = False
            st.shortRedConfirm = False
            st.shortReArm = False

def main():
    load_states()
    send_tg("🤖 Bot başlatıldı - İzlenen coinler: " + ", ".join(SYMBOLS))
    while True:
        try:
            for sym in SYMBOLS:
                try:
                    check_symbol(sym)
                except Exception as e:
                    print(f"[HATA] {sym}: {e}", flush=True)
            save_states()
            time.sleep(60)
        except Exception as e:
            print(f"[HATA] main: {e}", flush=True)
            time.sleep(10)

if __name__ == "__main__":
    main()


from flask import Flask
app = Flask(__name__)

@app.route("/")
def home():
    return "Bot calisiyor"

import threading
threading.Thread(target=main, daemon=True).start()
