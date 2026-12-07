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

def rsi_calc(closes, period=7):
    rsi = [50]*len(closes)
    for i in range(1, len(closes)):
        gains = [max(closes[j]-closes[j-1],0) for j in range(max(1,i-period+1), i+1)]
        losses = [max(-(closes[j]-closes[j-1]),0) for j in range(max(1,i-period+1), i+1)]
        avg_gain = sum(gains)/period if gains else 0
        avg_loss = sum(losses)/period if losses else 0
        if avg_loss == 0:
            rsi[i]=100
        else:
            rs = avg_gain/avg_loss
            rsi[i]=100-(100/(1+rs))
    return rsi

def new_state():
    return {
        # ESKI
        "longFrom50": False, "shortFrom50": False, "longReArm": False, "shortReArm": False,
        "longVol": False, "shortVol": False,
        "longGate": False, "shortGate": False, "longGateWasVol": False, "shortGateWasVol": False,
        "LA": False, "LT": 0, "LTw": 0, "LTbar": -1, "longUp30": False, "longInRange": False,
        "longSeen50": False, "longWatch": False, "longGreenConfirm": False,
        "SA": False, "SD": 0, "SDw": 0, "SDbar": -1, "shortInRange": False,
        "shortSeen50": False, "shortWatch": False, "shortRedConfirm": False,
        # SARI
        "long50AfterOk_Y": False, "short50AfterOk_Y": False,
        "LA_Y": False, "LT_Y": 0, "LTw_Y": 0, "LTbar_Y": -1, "longUp30_Y": False, "longInRange_Y": False,
        "longYellowVolSeen_Y": False, "longYellowReArm_Y": False, "longYellowGreenConfirm_Y": False, "longYellowBelow30Vol_Y": False,
        "SA_Y": False, "SD_Y": 0, "SDw_Y": 0, "SDbar_Y": -1, "shortInRange_Y": False,
        "shortYellowVolSeen_Y": False, "shortYellowReArm_Y": False, "shortYellowRedConfirm_Y": False, "shortYellowAbove70Vol_Y": False,
        # YENI LONG / SHORT
        "newLongArmed": False, "newLongBar1": -1, "newLongLow1": 0, "newLongVol1": 0, "newLongHasBlue": False,
        "newLongReady": False, "newLongBar2": -1, "newLongLow2": 0, "newLongReadyBar": -1,
        "newShortArmed": False, "newShortBar1": -1, "newShortHigh1": 0, "newShortVol1": 0, "newShortHasRed": False,
        "newShortReady": False, "newShortBar2": -1, "newShortHigh2": 0, "newShortReadyBar": -1,
        "last_bar": -1, "last_bar_Y": -1, "last_bar_new": -1,
    }

states = {s: new_state() for s in SYMBOLS}

def check_symbol(symbol):
    st = states[symbol]
    try:
        opens, highs, lows, closes, vols = get_klines(symbol)
        rsi = rsi_calc(closes, 7)
        vSma = sum(vols[-41:-1])/40 if len(vols) > 41 else sum(vols)/len(vols)
        i = len(closes)-2  # kapanmis son mum
        p = i-1
        if i == st["last_bar"]:
            return
        # --- su anki mum degerleri ---
        o, h, l, c, v = opens[i], highs[i], lows[i], closes[i], vols[i]
        po, ph, pl, pc, pv = opens[p], highs[p], lows[p], closes[p], vols[p]
        rsi_now, rsi_prev = rsi[i], rsi[i-1]
        rsi_p_prev = rsi[p-1] if p > 0 else rsi[p]
        rsi_p = rsi[p]
        display = symbol.replace("_USDT", "") + "USDT.P"

        # yardimci fonksiyonlar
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
            return vols[idx] > vSma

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

        # ============ ESKI SISTEM ============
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
            st["longGateWasVol"] = is_vol(i) and not is_double(i)
        if cU50:
            st["longGate"] = False; st["longGateWasVol"] = False
        if cU50:
            st["shortGate"] = is_double(i) or is_vol(i)
            st["shortGateWasVol"] = is_vol(i) and not is_double(i)
        if cD50:
            st["shortGate"] = False; st["shortGateWasVol"] = False
        if cD50:
            st["long50AfterOk_Y"] = is_single(i) and (not is_vol(i))
        if cU50:
            st["short50AfterOk_Y"] = is_single(i) and (not is_vol(i))

        # ESKI LONG kurulum
        if cD30 and (st["longFrom50"] or st["longReArm"]) and st["longGate"] and is_double(p) and 30 < rsi_p_prev < 50 and (not st["longGateWasVol"] or not is_vol(p)):
            st["LT"] = max(po, pc); st["LTw"] = ph; st["LTbar"] = p; st["LA"] = True
            st["longUp30"] = False; st["longInRange"] = False; st["longFrom50"] = False; st["longReArm"] = False; st["longVol"] = False; st["longGreenConfirm"] = False
        if st["LA"] and cU30:
            st["longUp30"] = True
        if st["LA"] and longRange:
            st["longInRange"] = True
        if st["LA"] and st["longInRange"] and (rsi_now <= 30 or rsi_now >= 80):
            st["LA"] = False; st["longUp30"] = False; st["longInRange"] = False; st["longReArm"] = True
        if st["LA"] and h >= st["LTw"] and c < st["LT"]:
            st["LA"] = False; st["longUp30"] = False; st["longInRange"] = False; st["longReArm"] = True
        if st["LA"] and st["longInRange"] and longRange and c > o and (v > vSma or (is_double(i) and v <= vSma)):
            st["longGreenConfirm"] = True
        if st["LA"] and rsi_now > 50:
            st["longSeen50"] = True
        if st["LA"] and st["longSeen50"] and cD50:
            st["longWatch"] = True
        if st["LA"] and st["longWatch"] and is_vol(i):
            st["LA"] = False; st["longUp30"] = False; st["longInRange"] = False; st["longSeen50"] = False; st["longWatch"] = False; st["longFrom50"] = False; st["longReArm"] = False; st["longGate"] = False
        if st["LA"] and st["longWatch"] and cU50:
            st["longWatch"] = False; st["longSeen50"] = False
        if not st["LA"]:
            st["longSeen50"] = False; st["longWatch"] = False
        if st["LA"] and st["longInRange"] and ((c < o and is_double(i)) or (c < o and is_single(i) and is_vol(i))):
            st["LA"] = False; st["longUp30"] = False; st["longInRange"] = False; st["longReArm"] = True
        if st["LA"] and h >= st["LTw"] and c >= st["LT"] and not prevLongConfirm:
            st["LA"] = False; st["longUp30"] = False; st["longInRange"] = False; st["longReArm"] = True; st["longGreenConfirm"] = False

        # ESKI SHORT kurulum
        if cU70 and (st["shortFrom50"] or st["shortReArm"]) and st["shortGate"] and is_double(p) and 50 < rsi_p_prev < 70 and (not st["shortGateWasVol"] or not is_vol(p)):
            st["SD"] = min(po, pc); st["SDw"] = pl; st["SDbar"] = p; st["SA"] = True
            st["shortInRange"] = False; st["shortFrom50"] = False; st["shortReArm"] = False; st["shortVol"] = False; st["shortRedConfirm"] = False
        if st["SA"] and shortRange:
            st["shortInRange"] = True
        if st["SA"] and st["shortInRange"] and (rsi_now >= 70 or rsi_now <= 20):
            st["SA"] = False; st["shortInRange"] = False; st["shortReArm"] = True
        if st["SA"] and l <= st["SDw"] and c > st["SD"]:
            st["SA"] = False; st["shortInRange"] = False; st["shortReArm"] = True
        if st["SA"] and st["shortInRange"] and shortRange and c < o and (v > vSma or (is_double(i) and v <= vSma)):
            st["shortRedConfirm"] = True
        if st["SA"] and rsi_now < 50:
            st["shortSeen50"] = True
        if st["SA"] and st["shortSeen50"] and cU50:
            st["shortWatch"] = True
        if st["SA"] and st["shortWatch"] and is_vol(i):
            st["SA"] = False; st["shortInRange"] = False; st["shortSeen50"] = False; st["shortWatch"] = False; st["shortFrom50"] = False; st["shortReArm"] = False; st["shortGate"] = False
        if st["SA"] and st["shortWatch"] and cD50:
            st["shortWatch"] = False; st["shortSeen50"] = False
        if not st["SA"]:
            st["shortSeen50"] = False; st["shortWatch"] = False
        if st["SA"] and st["shortInRange"] and ((c > o and is_double(i)) or (c > o and is_single(i) and is_vol(i))):
            st["SA"] = False; st["shortInRange"] = False; st["shortReArm"] = True
        if st["SA"] and l <= st["SDw"] and c <= st["SD"] and not prevShortConfirm:
            st["SA"] = False; st["shortInRange"] = False; st["shortReArm"] = True; st["shortRedConfirm"] = False

        # ESKI TETIK
        if st["LA"] and c > o and h >= st["LTw"] and c >= st["LT"] and st["longVol"] and prevLongConfirm:
            send(f"🟢 YAK AL Geldi!\n{display} 1m\nFiyat: {c}\nKırılan Seviye: {st['LTw']}")
            st["LA"] = False; st["longUp30"] = False; st["longInRange"] = False
        if st["SA"] and c < o and l <= st["SDw"] and c <= st["SD"] and st["shortVol"] and prevShortConfirm:
            send(f"🔴 YAK SAT Geldi!\n{display} 1m\nFiyat: {c}\nKırılan Seviye: {st['SDw']}")
            st["SA"] = False; st["shortInRange"] = False

        # ============ SARI SISTEM ============
        if cD30 and st["long50AfterOk_Y"] and is_single(p) and is_single_down(p) and not is_vol(p) and 30 < rsi_p_prev < 50:
            st["LT_Y"] = max(po, pc); st["LTw_Y"] = ph; st["LTbar_Y"] = p; st["LA_Y"] = True
            st["longYellowVolSeen_Y"] = False; st["longYellowReArm_Y"] = False; st["longUp30_Y"] = False; st["longInRange_Y"] = False; st["longYellowGreenConfirm_Y"] = False; st["longYellowBelow30Vol_Y"] = False
        if st["LA_Y"] and cU30:
            st["longUp30_Y"] = True
        if st["LA_Y"] and longRange:
            st["longInRange_Y"] = True
        if st["LA_Y"] and rsi_now < 30 and c < o and v > vSma:
            st["longYellowVolSeen_Y"] = True
        if st["LA_Y"] and rsi_now < 30 and v > vSma:
            st["longYellowBelow30Vol_Y"] = True
        if st["LA_Y"] and st["longInRange_Y"] and longRange and c > o and (v > vSma or (is_double(i) and v <= vSma)):
            st["longYellowGreenConfirm_Y"] = True
        if st["LA_Y"] and rsi_now > 80:
            st["LA_Y"] = False; st["longYellowVolSeen_Y"] = False; st["longYellowReArm_Y"] = True
        if st["LA_Y"] and st["longInRange_Y"] and ((c < o and is_double(i)) or (c < o and is_single(i) and is_vol(i))):
            st["LA_Y"] = False; st["longUp30_Y"] = False; st["longInRange_Y"] = False; st["longYellowVolSeen_Y"] = False; st["longYellowReArm_Y"] = True
        if st["LA_Y"] and h >= st["LTw_Y"] and c < st["LT_Y"]:
            st["LA_Y"] = False; st["longUp30_Y"] = False; st["longInRange_Y"] = False; st["longYellowVolSeen_Y"] = False; st["longYellowReArm_Y"] = True
        if st["LA_Y"] and c >= st["LT_Y"] and not prevLongConfirm_Y:
            st["LA_Y"] = False; st["longUp30_Y"] = False; st["longInRange_Y"] = False; st["longYellowVolSeen_Y"] = False; st["longYellowReArm_Y"] = True; st["longYellowGreenConfirm_Y"] = False

        if cU70 and st["short50AfterOk_Y"] and is_single(p) and is_single_up(p) and not is_vol(p) and 50 < rsi_p_prev < 70:
            st["SD_Y"] = min(po, pc); st["SDw_Y"] = pl; st["SDbar_Y"] = p; st["SA_Y"] = True
            st["shortYellowVolSeen_Y"] = False; st["shortYellowReArm_Y"] = False; st["shortInRange_Y"] = False; st["shortYellowRedConfirm_Y"] = False; st["shortYellowAbove70Vol_Y"] = False
        if st["SA_Y"] and shortRange:
            st["shortInRange_Y"] = True
        if st["SA_Y"] and rsi_now > 70 and c > o and v > vSma:
            st["shortYellowVolSeen_Y"] = True
        if st["SA_Y"] and rsi_now > 70 and v > vSma:
            st["shortYellowAbove70Vol_Y"] = True
        if st["SA_Y"] and st["shortInRange_Y"] and shortRange and c < o and (v > vSma or (is_double(i) and v <= vSma)):
            st["shortYellowRedConfirm_Y"] = True
        if st["SA_Y"] and rsi_now < 20:
            st["SA_Y"] = False; st["shortYellowVolSeen_Y"] = False; st["shortYellowReArm_Y"] = True
        if st["SA_Y"] and st["shortInRange_Y"] and ((c > o and is_double(i)) or (c > o and is_single(i) and is_vol(i))):
            st["SA_Y"] = False; st["shortInRange_Y"] = False; st["shortYellowVolSeen_Y"] = False; st["shortYellowReArm_Y"] = True
        if st["SA_Y"] and l <= st["SDw_Y"] and c > st["SD_Y"]:
            st["SA_Y"] = False; st["shortInRange_Y"] = False; st["shortYellowVolSeen_Y"] = False; st["shortYellowReArm_Y"] = True
        if st["SA_Y"] and c <= st["SD_Y"] and not prevShortConfirm_Y:
            st["SA_Y"] = False; st["shortInRange_Y"] = False; st["shortYellowVolSeen_Y"] = False; st["shortYellowReArm_Y"] = True; st["shortYellowRedConfirm_Y"] = False

        if st["LA_Y"] and c > o and c >= st["LT_Y"] and st["longYellowVolSeen_Y"] and st["longYellowBelow30Vol_Y"] and prevLongConfirm_Y:
            send(f"🟡 YAK AL SARI Geldi!\n{display} 1m\nFiyat: {c}\nKırılan Seviye: {st['LTw_Y']}")
            st["LA_Y"] = False; st["longYellowVolSeen_Y"] = False
        if st["SA_Y"] and c < o and c <= st["SD_Y"] and st["shortYellowVolSeen_Y"] and st["shortYellowAbove70Vol_Y"] and prevShortConfirm_Y:
            send(f"🟡 YAK SAT SARI Geldi!\n{display} 1m\nFiyat: {c}\nKırılan Seviye: {st['SDw_Y']}")
            st["SA_Y"] = False; st["shortYellowVolSeen_Y"] = False

        # ============ YENI SISTEM - LONG / SHORT ============
        # LONG Mum 1: tek kirmizi hacimli
        if not st["newLongArmed"] and not st["newLongReady"]:
            if c < o and is_single(i) and is_vol(i):
                st["newLongArmed"] = True; st["newLongBar1"] = i; st["newLongLow1"] = l; st["newLongVol1"] = v; st["newLongHasBlue"] = False
        # LONG Mum 2 + arada kontrol
        if st["newLongArmed"] and not st["newLongReady"] and i > st["newLongBar1"]:
            if i - st["newLongBar1"] > 20:
                st["newLongArmed"] = False
            else:
                isMum2Long = c < o and is_double(i) and is_vol(i) and st["newLongHasBlue"] and l > st["newLongLow1"] and v < st["newLongVol1"]
                if isMum2Long:
                    st["newLongReady"] = True; st["newLongBar2"] = i; st["newLongLow2"] = l; st["newLongReadyBar"] = i; st["newLongArmed"] = False
                else:
                    if c < o and is_vol(i):
                        st["newLongArmed"] = False
                    else:
                        # En az 1 tane hacimsiz cift fitilli yesil - fazlasi serbest, hacimli yesil serbest ama sayilmiyor
                        if c > o and is_double(i) and not is_vol(i):
                            st["newLongHasBlue"] = True
        # LONG Tetik
        if st["newLongReady"] and i > st["newLongReadyBar"]:
            if c < o and is_vol(i):
                st["newLongReady"] = False
            elif c > o and is_vol(i):
                send(f"🔵 YENI LONG Geldi!\n{display} 1m\nFiyat: {c}\nMum1 Dibi: {st['newLongLow1']} | Mum2 Dibi: {st['newLongLow2']}")
                st["newLongReady"] = False

        # SHORT Mum 1: tek yesil hacimli
        if not st["newShortArmed"] and not st["newShortReady"]:
            if c > o and is_single(i) and is_vol(i):
                st["newShortArmed"] = True; st["newShortBar1"] = i; st["newShortHigh1"] = h; st["newShortVol1"] = v; st["newShortHasRed"] = False
        # SHORT Mum 2 + arada kontrol
        if st["newShortArmed"] and not st["newShortReady"] and i > st["newShortBar1"]:
            if i - st["newShortBar1"] > 20:
                st["newShortArmed"] = False
            else:
                isMum2Short = c > o and is_double(i) and is_vol(i) and st["newShortHasRed"] and h < st["newShortHigh1"] and v > st["newShortVol1"]
                if isMum2Short:
                    st["newShortReady"] = True; st["newShortBar2"] = i; st["newShortHigh2"] = h; st["newShortReadyBar"] = i; st["newShortArmed"] = False
                else:
                    if c > o and is_vol(i):
                        st["newShortArmed"] = False
                    else:
                        # En az 1 tane hacimsiz cift fitilli kirmizi - fazlasi serbest, hacimli kirmizi serbest ama sayilmiyor
                        if c < o and is_double(i) and not is_vol(i):
                            st["newShortHasRed"] = True
        # SHORT Tetik
        if st["newShortReady"] and i > st["newShortReadyBar"]:
            if c > o and is_vol(i):
                st["newShortReady"] = False
            elif c < o and is_vol(i):
                send(f"🔵 YENI SHORT Geldi!\n{display} 1m\nFiyat: {c}\nMum1 Tepesi: {st['newShortHigh1']} | Mum2 Tepesi: {st['newShortHigh2']}")
                st["newShortReady"] = False

        st["last_bar"] = i
    except Exception as e:
        print(symbol, "hata", e)

send("✅ YAK Bot başladı - MEXC 1m - 13 coin - ESKI + SARI + YENI LONG/SHORT")
while True:
    for s in SYMBOLS:
        check_symbol(s)
    time.sleep(30)
