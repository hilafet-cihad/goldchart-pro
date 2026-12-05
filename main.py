import os, time, threading, requests
from http.server import BaseHTTPRequestHandler, HTTPServer
TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")
INTERVAL = "Min1"
SYMBOLS = ["XAU_USDT", "XAG_USDT", "BTC_USDT", "SOL_USDT", "ETH_USDT", "DOGE_USDT", "XRP_USDT", "BNB_USDT", "LINK_USDT", "PEPE_USDT", "ADA_USDT", "AVAX_USDT", "SUI_USDT"]
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"YAK Bot calisiyor v123")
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
        if avg_loss == 0: rsi[i]=100
        else:
            rs = avg_gain/avg_loss
            rsi[i]=100-(100/(1+rs))
    return rsi
states = {}
for s in SYMBOLS:
    states[s] = {"longFrom50":False,"shortFrom50":False,"longReArm":False,"shortReArm":False,"longVol":False,"shortVol":False,"LA":False,"SA":False,"LT":0,"LTw":0,"SD":0,"SDw":0,"longUp30":False,"shortDown70":False,"last_bar":-1}
def check_symbol(symbol):
    st = states[symbol]
    try:
        opens, highs, lows, closes, vols = get_klines(symbol)
        rsi = rsi_calc(closes, 7)
        vSma = sum(vols[-41:-1])/40 if len(vols)>41 else sum(vols)/len(vols)
        i = len(closes)-2
        r, p = i, i-1
        rsi_now, rsi_prev = rsi[i], rsi[i-1]
        o, h, l, c, v = opens[i], highs[i], lows[i], closes[i], vols[i]
        po, ph, pl, pc = opens[p], highs[p], lows[p], closes[p]
        rsi_p_prev = rsi[p-1] if p>0 else rsi[p]
        display = symbol.replace("_USDT","") + "USDT.P"
        if rsi_now > 50: st["longFrom50"]=True
        if rsi_now < 50: st["shortFrom50"]=True
        if rsi_now < 30 and c < o and v > vSma: st["longVol"]=True
        if rsi_now > 70 and c > o and v > vSma: st["shortVol"]=True
        cD30 = rsi_prev >= 30 and rsi_now < 30
        cU30 = rsi_prev <= 30 and rsi_now > 30
        cU70 = rsi_prev <= 70 and rsi_now > 70
        cD70 = rsi_prev >= 70 and rsi_now < 70
        if cD30 and (st["longFrom50"] or st["longReArm"]):
            if ph > max(po,pc) and pl < min(po,pc) and 30 < rsi_p_prev < 50:
                st["LT"]=max(po,pc); st["LTw"]=ph; st["LA"]=True
                st["longUp30"]=False; st["longFrom50"]=False; st["longReArm"]=False; st["longVol"]=False
        if cU70 and (st["shortFrom50"] or st["shortReArm"]):
            if ph > max(po,pc) and pl < min(po,pc) and 50 < rsi_p_prev < 70:
                st["SD"]=min(po,pc); st["SDw"]=pl; st["SA"]=True
                st["shortDown70"]=False; st["shortFrom50"]=False; st["shortReArm"]=False; st["shortVol"]=False
        # --- v123 IPTAL KURALI ---
        # AL kuruluyken RSI tekrar 50 ustune cikarsa sinyal bayatlamistir, iptal et
        if st["LA"] and rsi_now > 50:
            st["LA"]=False; st["longUp30"]=False; st["longVol"]=False; st["longReArm"]=True
        # SAT kuruluyken RSI tekrar 50 altina inerse sinyal bayatlamistir, iptal et
        if st["SA"] and rsi_now < 50:
            st["SA"]=False; st["shortDown70"]=False; st["shortVol"]=False; st["shortReArm"]=True
        if st["LA"] and cU30: st["longUp30"]=True
        if st["SA"] and cD70: st["shortDown70"]=True
        if st["LA"] and c > o and h >= st["LTw"] and c >= st["LT"] and st["longVol"] and i != st["last_bar"]:
            send(f"🟢 YAK AL Geldi! v123\n{display} 1m\nFiyat: {c}\nKırılan Seviye: {st['LTw']}")
            st["last_bar"]=i; st["LA"]=False; st["longUp30"]=False
        if st["SA"] and c < o and l <= st["SDw"] and c <= st["SD"] and st["shortVol"] and i != st["last_bar"]:
            send(f"🔴 YAK SAT Geldi! v123\n{display} 1m\nFiyat: {c}\nKırılan Seviye: {st['SDw']}")
            st["last_bar"]=i; st["SA"]=False; st["shortDown70"]=False
    except Exception as e:
        print(symbol, "hata", e)
send("✅ YAK Bot başladı - MEXC 1m - 13 coin - v123")
while True:
    for s in SYMBOLS:
        check_symbol(s)
    time.sleep(30)
