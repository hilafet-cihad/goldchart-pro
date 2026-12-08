import threading
from flask import Flask
import os, time, requests
import pandas as pd
import numpy as np

app = Flask(__name__)
@app.route('/')
def home():
    return "Bot calisiyor"
def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, use_reloader=False)
threading.Thread(target=run_web, daemon=True).start()

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

COINS_MEXC = ["BTC_USDT","ETH_USDT","SOL_USDT","SUI_USDT","XRP_USDT","DOGE_USDT","BNB_USDT","ADA_USDT","AVAX_USDT","LINK_USDT","PEPE_USDT","NEAR_USDT","ARB_USDT"]
# Telegramda gostermek icin
def disp(s): return s.replace("_USDT","USDT")

def send_telegram(msg):
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": CHAT_ID, "text": msg}, timeout=10)
    except Exception as e:
        print("Telegram hatasi:", e, flush=True)

# --- MEXC 1m ---
def get_klines_mex(symbol):
    url = f"https://contract.mexc.com/api/v1/contract/kline/{symbol}?interval=Min1"
    r = requests.get(url, timeout=10).json()
    d = r["data"]
    df = pd.DataFrame({
        "time": d["time"],
        "open": [float(x) for x in d["open"]],
        "high": [float(x) for x in d["high"]],
        "low": [float(x) for x in d["low"]],
        "close": [float(x) for x in d["close"]],
        "volume": [float(x) for x in d["vol"]],
    })
    return df

def heikin_ashi(df):
    ha_close = (df["open"]+df["high"]+df["low"]+df["close"])/4
    ha_open = [df["open"].iloc[0]]
    for i in range(1, len(df)):
        ha_open.append((ha_open[-1]+ha_close.iloc[i-1])/2)
    df["ha_open"] = ha_open
    df["ha_close"] = ha_close
    df["ha_high"] = df[["high","ha_open","ha_close"]].max(axis=1)
    df["ha_low"] = df[["low","ha_open","ha_close"]].min(axis=1)
    # Artik butun hesap HA mumu ile: open=ha_open, high=ha_high, low=ha_low, close=ha_close
    df["o"] = df["ha_open"]; df["h"] = df["ha_high"]; df["l"] = df["ha_low"]; df["c"] = df["ha_close"]
    return df

def rsi_calc(series, length=7):
    delta = series.diff()
    gain = delta.where(delta>0, 0)
    loss = -delta.where(delta<0, 0)
    avg_gain = gain.ewm(alpha=1/length, min_periods=length, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/length, min_periods=length, adjust=False).mean()
    rs = avg_gain / avg_loss
    return 100 - (100/(1+rs))

class State:
    def __init__(self):
        # ESKI
        self.longFrom50=False; self.shortFrom50=False; self.longReArm=False; self.shortReArm=False
        self.longVol=False; self.shortVol=False; self.longGate=False; self.shortGate=False
        self.longGateWasVol=False; self.shortGateWasVol=False
        self.LA=False; self.LT=0; self.LTw=0; self.LTbar=0
        self.longUp30=False; self.longInRange=False; self.longSeen50=False; self.longWatch=False; self.longGreenConfirm=False
        self.SA=False; self.SD=0; self.SDw=0; self.SDbar=0
        self.shortInRange=False; self.shortSeen50=False; self.shortWatch=False; self.shortRedConfirm=False
        # SARI
        self.long50AfterOk_Y=False; self.short50AfterOk_Y=False
        self.LA_Y=False; self.LT_Y=0; self.LTw_Y=0; self.LTbar_Y=0
        self.longUp30_Y=False; self.longInRange_Y=False; self.longYellowVolSeen_Y=False; self.longYellowReArm_Y=False
        self.longYellowGreenConfirm_Y=False; self.longYellowBelow30Vol_Y=False
        self.SA_Y=False; self.SD_Y=0; self.SDw_Y=0; self.SDbar_Y=0
        self.shortInRange_Y=False; self.shortYellowVolSeen_Y=False; self.shortYellowReArm_Y=False
        self.shortYellowRedConfirm_Y=False; self.shortYellowAbove70Vol_Y=False
        # YENI
        self.newLongArmed=False; self.newLongBar1=0; self.newLongLow1=0; self.newLongVol1=0; self.newLongHasBlue=False; self.newLongReady=False; self.newLongBar2=0; self.newLongLow2=0; self.newLongReadyBar=0
        self.newShortArmed=False; self.newShortBar1=0; self.newShortHigh1=0; self.newShortVol1=0; self.newShortHasRed=False; self.newShortReady=False; self.newShortBar2=0; self.newShortHigh2=0; self.newShortReadyBar=0

states = {s: State() for s in COINS_MEXC}

def process_coin(symbol, df):
    st = states[symbol]
    # Son kapanan mum ile calis - Pine'daki gibi bar kapaninca
    df = df.iloc[:-1].copy()  # son acik mumu at
    if len(df) < 50: return
    df["rsi"] = rsi_calc(df["c"], 7)
    df["vSma"] = df["volume"].rolling(40).mean()
    # Her mum icin hesapla, sadece son mumu isle - ama state icin tum gecmisi 1 kez islemek lazim
    # Basitlestirme: son 60 mumu bastan isleyip state'i guncelle
    # Burada son mumu isliyoruz, onceki mum degerleri df'den alinir
    i = len(df)-1
    # Son 2 mumun ozellikleri
    def feats(idx):
        o,h,l,c,v = df["o"].iloc[idx], df["h"].iloc[idx], df["l"].iloc[idx], df["c"].iloc[idx], df["volume"].iloc[idx]
        vsma = df["vSma"].iloc[idx]
        isDouble = h > max(o,c) and l < min(o,c)
        isSingle = (h > max(o,c)) != (l < min(o,c))
        isSingleDown = l < min(o,c) and not (h > max(o,c))
        isSingleUp = h > max(o,c) and not (l < min(o,c))
        isGreenDouble = c>o and isDouble
        isRedDouble = c<o and isDouble
        isGreenSingle = c>o and isSingle
        isRedSingle = c<o and isSingle
        isVol = v > vsma
        return dict(o=o,h=h,l=l,c=c,v=v,vsma=vsma,isDouble=isDouble,isSingle=isSingle,isSingleDown=isSingleDown,isSingleUp=isSingleUp,isGreenDouble=isGreenDouble,isRedDouble=isRedDouble,isGreenSingle=isGreenSingle,isRedSingle=isRedSingle,isVol=isVol, rsi=df["rsi"].iloc[idx])
    cur = feats(i); prev = feats(i-1); prev2 = feats(i-2)
    rsi = cur["rsi"]; rsi_prev = prev["rsi"]
    # crossover / crossunder
    cU30 = rsi_prev < 30 and rsi >= 30
    cD30 = rsi_prev > 30 and rsi <= 30
    cU50 = rsi_prev < 50 and rsi >= 50
    cD50 = rsi_prev > 50 and rsi <= 50
    cU70 = rsi_prev < 70 and rsi >= 70
    cD70 = rsi_prev > 70 and rsi <= 70
    # Pine'daki prev degerler - bir onceki barin confirm'i icin prev'i kullaniyoruz
    # --- ESKI SISTEM BASLANGIC ---
    if rsi < 30 and cur["c"] < cur["o"] and cur["isVol"]: st.longVol=True
    if rsi > 70 and cur["c"] > cur["o"] and cur["isVol"]: st.shortVol=True
    if rsi > 50: st.longFrom50=True
    if rsi < 50: st.shortFrom50=True
    if cD50:
        st.longGate = cur["isDouble"] or cur["isVol"]
        st.longGateWasVol = cur["isVol"] and not cur["isDouble"]
    if cU50:
        st.longGate=False; st.longGateWasVol=False
    if cU50:
        st.shortGate = cur["isDouble"] or cur["isVol"]
        st.shortGateWasVol = cur["isVol"] and not cur["isDouble"]
    if cD50:
        st.shortGate=False; st.shortGateWasVol=False
    if cD50: st.long50AfterOk_Y = cur["isSingle"] and (cur["v"] <= cur["vsma"])
    if cU50: st.short50AfterOk_Y = cur["isSingle"] and (cur["v"] <= cur["vsma"])
    # LA kurulum - Pine: cD30 and (longFrom50 or longReArm) and longGate and prevDouble and rsi[1] 30-50
    # Burada prevDouble = bir onceki mumun isDouble'u, rsi[1]=prev rsi
    if cD30 and (st.longFrom50 or st.longReArm) and st.longGate and prev["isDouble"] and 30 < rsi_prev < 50 and (not st.longGateWasVol or prev["isVol"]==False):
        st.LT = max(prev["o"], prev["c"]); st.LTw = prev["h"]; st.LTbar = i-1
        st.LA=True; st.longUp30=False; st.longInRange=False; st.longFrom50=False; st.longReArm=False; st.longVol=False; st.longGreenConfirm=False
    if st.LA and cU30: st.longUp30=True
    longRange = 30 < rsi < 80; shortRange = 20 < rsi < 70
    if st.LA and longRange: st.longInRange=True
    if st.LA and st.longInRange and (rsi <=30 or rsi >=80):
        st.LA=False; st.longUp30=False; st.longInRange=False; st.longReArm=True
    if st.LA and cur["h"] >= st.LTw and cur["c"] < st.LT:
        st.LA=False; st.longUp30=False; st.longInRange=False; st.longReArm=True
    if st.LA and st.longInRange and longRange and cur["c"]>cur["o"] and (cur["isVol"] or (cur["isDouble"] and cur["v"]<=cur["vsma"])):
        st.longGreenConfirm=True
    if st.LA and rsi>50: st.longSeen50=True
    if st.LA and st.longSeen50 and cD50: st.longWatch=True
    if st.LA and st.longWatch and cur["isVol"]:
        st.LA=False; st.longUp30=False; st.longInRange=False; st.longSeen50=False; st.longWatch=False; st.longFrom50=False; st.longReArm=False; st.longGate=False
    if st.LA and st.longWatch and cU50: st.longWatch=False; st.longSeen50=False
    if not st.LA: st.longSeen50=False; st.longWatch=False
    if st.LA and st.longInRange and (cur["isRedDouble"] or (cur["isRedSingle"] and cur["isVol"])):
        st.LA=False; st.longUp30=False; st.longInRange=False; st.longReArm=True
    if st.LA and cur["h"]>=st.LTw and cur["c"]>=st.LT and not prev["isGreenSingle"]:
        # Pine'daki prevLongConfirm yerine basitlestirme: confirm zaten varsa iptal etme
        pass
    # SA kurulum
    if cU70 and (st.shortFrom50 or st.shortReArm) and st.shortGate and prev["isDouble"] and 50 < rsi_prev < 70 and (not st.shortGateWasVol or prev["isVol"]==False):
        st.SD = min(prev["o"], prev["c"]); st.SDw = prev["l"]; st.SDbar=i-1
        st.SA=True; st.shortInRange=False; st.shortFrom50=False; st.shortReArm=False; st.shortVol=False; st.shortRedConfirm=False
    if st.SA and shortRange: st.shortInRange=True
    if st.SA and st.shortInRange and (rsi>=70 or rsi<=20):
        st.SA=False; st.shortInRange=False; st.shortReArm=True
    if st.SA and cur["l"]<=st.SDw and cur["c"]>st.SD:
        st.SA=False; st.shortInRange=False; st.shortReArm=True
    if st.SA and st.shortInRange and shortRange and cur["c"]<cur["o"] and (cur["isVol"] or (cur["isDouble"] and cur["v"]<=cur["vsma"])):
        st.shortRedConfirm=True
    if st.SA and rsi<50: st.shortSeen50=True
    if st.SA and st.shortSeen50 and cU50: st.shortWatch=True
    if st.SA and st.shortWatch and cur["isVol"]:
        st.SA=False; st.shortInRange=False; st.shortSeen50=False; st.shortWatch=False; st.shortFrom50=False; st.shortReArm=False; st.shortGate=False
    if st.SA and st.shortWatch and cD50: st.shortWatch=False; st.shortSeen50=False
    if not st.SA: st.shortSeen50=False; st.shortWatch=False
    if st.SA and st.shortInRange and (cur["isGreenDouble"] or (cur["isGreenSingle"] and cur["isVol"])):
        st.SA=False; st.shortInRange=False; st.shortReArm=True
    # --- AL / SAT TETIK ---
    # Pine: LA and close>open and high>=LTw and close>=LT and longVol and prevLongConfirm
    if st.LA and cur["c"]>cur["o"] and cur["h"]>=st.LTw and cur["c"]>=st.LT and st.longVol and st.longGreenConfirm:
        msg = f"🟢 YAK AL Geldi!\n{disp(symbol)}.P 1m\nFiyat: {cur['c']:.4f}\nKirilan Seviye: {st.LTw:.4f}\nHeikin Ashi ✅"
        send_telegram(msg); print(msg, flush=True)
        st.LA=False; st.longUp30=False; st.longInRange=False
        return
    if st.SA and cur["c"]<cur["o"] and cur["l"]<=st.SDw and cur["c"]<=st.SD and st.shortVol and st.shortRedConfirm:
        msg = f"🔴 YAK SAT Geldi!\n{disp(symbol)}.P 1m\nFiyat: {cur['c']:.4f}\nKirilan Seviye: {st.SDw:.4f}\nHeikin Ashi ✅"
        send_telegram(msg); print(msg, flush=True)
        st.SA=False; st.shortInRange=False
        return
    # --- SARI SISTEM ---
    if cD30 and st.long50AfterOk_Y and prev["isSingle"] and prev["isSingleDown"] and prev["isVol"]==False and 30 < rsi_prev < 50:
        st.LT_Y = max(prev["o"], prev["c"]); st.LTw_Y = prev["h"]; st.LTbar_Y=i-1
        st.LA_Y=True; st.longYellowVolSeen_Y=False; st.longYellowReArm_Y=False; st.longUp30_Y=False; st.longInRange_Y=False; st.longYellowGreenConfirm_Y=False; st.longYellowBelow30Vol_Y=False
    if st.LA_Y and cU30: st.longUp30_Y=True
    if st.LA_Y and longRange: st.longInRange_Y=True
    if st.LA_Y and rsi<30 and cur["c"]<cur["o"] and cur["isVol"]: st.longYellowVolSeen_Y=True
    if st.LA_Y and rsi<30 and cur["isVol"]: st.longYellowBelow30Vol_Y=True
    if st.LA_Y and st.longInRange_Y and longRange and cur["c"]>cur["o"] and (cur["isVol"] or (cur["isDouble"] and cur["v"]<=cur["vsma"])):
        st.longYellowGreenConfirm_Y=True
    if st.LA_Y and rsi>80:
        st.LA_Y=False; st.longYellowVolSeen_Y=False; st.longYellowReArm_Y=True
    if st.LA_Y and st.longInRange_Y and (cur["isRedDouble"] or (cur["isRedSingle"] and cur["isVol"])):
        st.LA_Y=False; st.longUp30_Y=False; st.longInRange_Y=False; st.longYellowVolSeen_Y=False; st.longYellowReArm_Y=True
    if st.LA_Y and cur["h"]>=st.LTw_Y and cur["c"]<st.LT_Y:
        st.LA_Y=False; st.longUp30_Y=False; st.longInRange_Y=False; st.longYellowVolSeen_Y=False; st.longYellowReArm_Y=True
    if cU70 and st.short50AfterOk_Y and prev["isSingle"] and prev["isSingleUp"] and prev["isVol"]==False and 50 < rsi_prev < 70:
        st.SD_Y = min(prev["o"], prev["c"]); st.SDw_Y = prev["l"]; st.SDbar_Y=i-1
        st.SA_Y=True; st.shortYellowVolSeen_Y=False; st.shortYellowReArm_Y=False; st.shortInRange_Y=False; st.shortYellowRedConfirm_Y=False; st.shortYellowAbove70Vol_Y=False
    if st.SA_Y and shortRange: st.shortInRange_Y=True
    if st.SA_Y and rsi>70 and cur["c"]>cur["o"] and cur["isVol"]: st.shortYellowVolSeen_Y=True
    if st.SA_Y and rsi>70 and cur["isVol"]: st.shortYellowAbove70Vol_Y=True
    if st.SA_Y and st.shortInRange_Y and shortRange and cur["c"]<cur["o"] and (cur["isVol"] or (cur["isDouble"] and cur["v"]<=cur["vsma"])):
        st.shortYellowRedConfirm_Y=True
    if st.SA_Y and rsi<20:
        st.SA_Y=False; st.shortYellowVolSeen_Y=False; st.shortYellowReArm_Y=True
    if st.SA_Y and st.shortInRange_Y and (cur["isGreenDouble"] or (cur["isGreenSingle"] and cur["isVol"])):
        st.SA_Y=False; st.shortInRange_Y=False; st.shortYellowVolSeen_Y=False; st.shortYellowReArm_Y=True
    if st.SA_Y and cur["l"]<=st.SDw_Y and cur["c"]>st.SD_Y:
        st.SA_Y=False; st.shortInRange_Y=False; st.shortYellowVolSeen_Y=False; st.shortYellowReArm_Y=True
    if st.LA_Y and cur["c"]>cur["o"] and cur["c"]>=st.LT_Y and st.longYellowVolSeen_Y and st.longYellowBelow30Vol_Y and st.longYellowGreenConfirm_Y:
        msg = f"🟡 YAK AL SARI Geldi!\n{disp(symbol)}.P 1m\nFiyat: {cur['c']:.4f}\nKirilan Seviye: {st.LTw_Y:.4f}\nHeikin Ashi ✅"
        send_telegram(msg); print(msg, flush=True)
        st.LA_Y=False; st.longYellowVolSeen_Y=False
        return
    if st.SA_Y and cur["c"]<cur["o"] and cur["c"]<=st.SD_Y and st.shortYellowVolSeen_Y and st.shortYellowAbove70Vol_Y and st.shortYellowRedConfirm_Y:
        msg = f"🟡 YAK SAT SARI Geldi!\n{disp(symbol)}.P 1m\nFiyat: {cur['c']:.4f}\nKirilan Seviye: {st.SDw_Y:.4f}\nHeikin Ashi ✅"
        send_telegram(msg); print(msg, flush=True)
        st.SA_Y=False; st.shortYellowVolSeen_Y=False
        return
    # --- YENI SISTEM LONG ---
    if not st.newLongArmed and not st.newLongReady:
        if cur["c"]<cur["o"] and cur["isSingle"] and cur["isVol"]:
            st.newLongArmed=True; st.newLongBar1=i; st.newLongLow1=cur["l"]; st.newLongVol1=cur["v"]; st.newLongHasBlue=False
    if st.newLongArmed and not st.newLongReady and i > st.newLongBar1:
        if i - st.newLongBar1 > 20:
            st.newLongArmed=False
        else:
            isMum2 = cur["c"]<cur["o"] and cur["isDouble"] and cur["isVol"] and st.newLongHasBlue and cur["l"]>st.newLongLow1 and cur["v"]<st.newLongVol1
            if isMum2:
                st.newLongReady=True; st.newLongBar2=i; st.newLongLow2=cur["l"]; st.newLongReadyBar=i; st.newLongArmed=False
            else:
                if cur["c"]<cur["o"] and cur["isVol"]:
                    st.newLongArmed=False
                else:
                    if cur["c"]>cur["o"] and cur["isDouble"] and not cur["isVol"]:
                        st.newLongHasBlue=True
    if st.newLongReady and i > st.newLongReadyBar:
        if cur["c"]<cur["o"] and cur["isVol"]:
            st.newLongReady=False
        elif cur["c"]>cur["o"] and cur["isVol"]:
            msg = f"🔵 YAK LONG Geldi!\n{disp(symbol)}.P 1m\nFiyat: {cur['c']:.4f}\nKirilan Seviye: {st.newLongLow2:.4f}\nHeikin Ashi ✅"
            send_telegram(msg); print(msg, flush=True)
            st.newLongReady=False
            return
    # --- YENI SISTEM SHORT ---
    if not st.newShortArmed and not st.newShortReady:
        if cur["c"]>cur["o"] and cur["isSingle"] and cur["isVol"]:
            st.newShortArmed=True; st.newShortBar1=i; st.newShortHigh1=cur["h"]; st.newShortVol1=cur["v"]; st.newShortHasRed=False
    if st.newShortArmed and not st.newShortReady and i > st.newShortBar1:
        if i - st.newShortBar1 > 20:
            st.newShortArmed=False
        else:
            isMum2S = cur["c"]>cur["o"] and cur["isDouble"] and cur["isVol"] and st.newShortHasRed and cur["h"]<st.newShortHigh1 and cur["v"]>st.newShortVol1
            if isMum2S:
                st.newShortReady=True; st.newShortBar2=i; st.newShortHigh2=cur["h"]; st.newShortReadyBar=i; st.newShortArmed=False
            else:
                if cur["c"]>cur["o"] and cur["isVol"]:
                    st.newShortArmed=False
                else:
                    if cur["c"]<cur["o"] and cur["isDouble"] and not cur["isVol"]:
                        st.newShortHasRed=True
    if st.newShortReady and i > st.newShortReadyBar:
        if cur["c"]>cur["o"] and cur["isVol"]:
            st.newShortReady=False
        elif cur["c"]<cur["o"] and cur["isVol"]:
            msg = f"🔵 YAK SHORT Geldi!\n{disp(symbol)}.P 1m\nFiyat: {cur['c']:.4f}\nKirilan Seviye: {st.newShortHigh2:.4f}\nHeikin Ashi ✅"
            send_telegram(msg); print(msg, flush=True)
            st.newShortReady=False
            return

print("Bot basladi...", flush=True)
send_telegram("✅ YAK Bot basladi - MEXC 1m - 13 coin - ESKI + SARI + YENI LONG/SHORT\nHeikin Ashi mumu ile - YAK v123")

seen = {}
while True:
    try:
        for sym in COINS_MEXC:
            try:
                df = get_klines_mex(sym)
                df = heikin_ashi(df)
                key = int(df["time"].iloc[-2])  # kapanan mum
                if seen.get(sym) == key:
                    continue
                seen[sym] = key
                process_coin(sym, df)
            except Exception as e:
                print(f"{sym} hatasi: {e}", flush=True)
            time.sleep(0.3)
        time.sleep(10)
    except Exception as e:
        print("Dongu hatasi:", e, flush=True)
        time.sleep(10)
