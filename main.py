import os, time, threading, requests
from http.server import BaseHTTPRequestHandler, HTTPServer

TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")
INTERVAL = "Min1"
SYMBOLS = ["XAU_USDT", "XAG_USDT", "BTC_USDT", "SOL_USDT", "ETH_USDT", "DOGE_USDT", "XRP_USDT", "BNB_USDT", "LINK_USDT", "PEPE_USDT", "ADA_USDT", "AVAX_USDT", "SUI_USDT"]

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"YAK Bot calisiyor")
    def log_message(self, *args): pass

def run_web():
    port = int(os.environ.get("PORT", 10000))
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()
threading.Thread(target=run_web, daemon=True).start()

def send(msg):
    try:
        requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", json={"chat_id": CHAT_ID, "text": msg}, timeout=10)
    except Exception as e:
        print("send hata", e)

def get_klines(symbol):
    url = f"https://contract.mexc.com/api/v1/contract/kline/{symbol}"
    r = requests.get(url, params={"interval": INTERVAL, "limit": 200}, timeout=10).json()
    d = r["data"]
    return d["open"], d["high"], d["low"], d["close"], d["vol"]

def rsi_wilder(closes, period=7):
    # Pine ta.rsi ile birebir ayni - Wilder
    rsi = [50.0]*len(closes)
    if len(closes) <= period:
        return rsi
    gains = [0.0]*len(closes)
    losses = [0.0]*len(closes)
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i-1]
        gains[i] = max(diff, 0)
        losses[i] = max(-diff, 0)
    avg_gain = sum(gains[1:period+1]) / period
    avg_loss = sum(losses[1:period+1]) / period
    if avg_loss == 0:
        rsi[period] = 100.0
    else:
        rs = avg_gain / avg_loss
        rsi[period] = 100 - (100/(1+rs))
    for i in range(period+1, len(closes)):
        avg_gain = (avg_gain*(period-1) + gains[i]) / period
        avg_loss = (avg_loss*(period-1) + losses[i]) / period
        if avg_loss == 0:
            rsi[i] = 100.0
        else:
            rs = avg_gain / avg_loss
            rsi[i] = 100 - (100/(1+rs))
    return rsi

def new_state():
    return {
        "longFrom50": False, "shortFrom50": False, "longReArm": False, "shortReArm": False,
        "longVol": False, "shortVol": False,
        "longGate": False, "shortGate": False, "longGateWasVol": False, "shortGateWasVol": False,
        "LA": False, "LT": 0, "LTw": 0, "LTbar": -1, "longUp30": False, "longInRange": False,
        "longSeen50": False, "longWatch": False, "longGreenConfirm": False,
        "SA": False, "SD": 0, "SDw": 0, "SDbar": -1, "shortInRange": False,
        "shortSeen50": False, "shortWatch": False, "shortRedConfirm": False,
        "long50AfterOk_Y": False, "short50AfterOk_Y": False,
        "LA_Y": False, "LT_Y": 0, "LTw_Y": 0, "LTbar_Y": -1, "longUp30_Y": False, "longInRange_Y": False,
        "longYellowVolSeen_Y": False, "longYellowReArm_Y": False, "longYellowGreenConfirm_Y": False, "longYellowBelow30Vol_Y": False,
        "SA_Y": False, "SD_Y": 0, "SDw_Y": 0, "SDbar_Y": -1, "shortInRange_Y": False,
        "shortYellowVolSeen_Y": False, "shortYellowReArm_Y": False, "shortYellowRedConfirm_Y": False, "shortYellowAbove70Vol_Y": False,
        "newLongArmed": False, "newLongBar1": -1, "newLongLow1": 0, "newLongVol1": 0, "newLongHasBlue": False,
        "newLongReady": False, "newLongBar2": -1, "newLongLow2": 0, "newLongReadyBar": -1,
        "newShortArmed": False, "newShortBar1": -1, "newShortHigh1": 0, "newShortVol1": 0, "newShortHasRed": False,
        "newShortReady": False, "newShortBar2": -1, "newShortHigh2": 0, "newShortReadyBar": -1,
        "last_bar": -1, "inited": False,
    }

states = {s: new_state() for s in SYMBOLS}

def process_bar(st, opens, highs, lows, closes, vols, rsi, vSma_list, i, display, allow_send):
    p = i-1
    if p < 1:
        return
    o, h, l, c, v = opens[i], highs[i], lows[i], closes[i], vols[i]
    po, ph, pl, pc = opens[p], highs[p], lows[p], closes[p]
    rsi_now, rsi_prev = rsi[i], rsi[i-1]
    rsi_p_prev = rsi[p-1] if p > 0 else rsi[p]
    vSma = vSma_list[i]

    def is_double(idx):
        return highs[idx] > max(opens[idx], closes[idx]) and lows[idx] < min(opens[idx], closes[idx])
    def is_single(idx):
        up = highs[idx] > max(opens[idx], closes[idx])
        dn = lows[idx] < min(opens[idx], closes[idx])
        return up != dn
    def is_single_down(idx):
        return lows[idx] < min(opens[idx], closes[idx]) and not (highs[idx] > max(opens[idx], closes[idx]))
    def is_single_up(idx):
        return highs[idx] > max(opens[idx], closes[idx]) and not (lows[idx] < min(opens[idx], closes[idx]))
    def is_vol(idx):
        return vols[idx] > vSma_list[idx]

    cU30 = rsi_prev <= 30 and rsi_now > 30
    cD30 = rsi_prev >= 30 and rsi_now < 30
    cU50 = rsi_prev <= 50 and rsi_now > 50
    cD50 = rsi_prev >= 50 and rsi_now < 50
    cU70 = rsi_prev <= 70 and rsi_now > 70
    cD70 = rsi_prev >= 70 and rsi_now < 70
    longRange = 30 < rsi_now < 80
    shortRange = 20 < rsi_now < 70
    prevLongConfirm = st["longGreenConfirm"]
    prevShortConfirm = st["shortRedConfirm"]
    prevLongConfirm_Y = st["longYellowGreenConfirm_Y"]
    prevShortConfirm_Y = st["shortYellowRedConfirm_Y"]

    # --- ESKI ---
    if rsi_now < 30 and c < o and v > vSma:
        st["longVol"] = True
    if rsi_now > 70 and c > o and v > vSma:
        st["shortVol"] = True
    if rsi_now > 50:
        st["longFrom50"] = True
    if rsi_now < 50:
        st["shortFrom50"] = True
    if cD50:
        st["longGate"] = is_double(i) or is_vol(i)
        st["longGateWasVol"] = is_vol(i)
