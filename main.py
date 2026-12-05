import os, time, threading, requests
from http.server import BaseHTTPRequestHandler, HTTPServer
TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")
INTERVAL = "Min1"
SYMBOLS = ["XAU_USDT", "SILVER_USDT", "BTC_USDT", "SOL_USDT", "ETH_USDT", "DOGE_USDT", "XRP_USDT", "BNB_USDT", "LINK_USDT", "PEPE_USDT", "ADA_USDT", "AVAX_USDT", "SUI_USDT"]

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"YAK v123 calisiyor")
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

def calc_rsi(closes, length=7):
    # TradingView ta.rsi - Wilder birebir
    gains=[0]*len(closes); losses=[0]*len(closes)
    for i in range(1,len(closes)):
        diff=closes[i]-closes[i-1]
        gains[i]=max(diff,0); losses[i]=max(-diff,0)
    avg_gain=sum(gains[1:length+1])/length
    avg_loss=sum(losses[1:length+1])/length
    rsi=[None]*len(closes)
    rsi[length]=100.0 if avg_loss==0 else 100-(100/(1+avg_gain/avg_loss))
    for i in range(length+1,len(closes)):
        avg_gain=(avg_gain*(length-1)+gains[i])/length
        avg_loss=(avg_loss*(length-1)+losses[i])/length
        rsi[i]=100.0 if avg_loss==0 else 100-(100/(1+avg_gain/avg_loss))
    return rsi

states={}
for s in SYMBOLS:
    states[s]={"longFrom50":False,"shortFrom50":False,"longReArm":False,"shortReArm":False,"longVol":False,"shortVol":False,"longGate":False,"shortGate":False,"LA":False,"SA":False,"LT":0,"LTw":0,"SD":0,"SDw":0,"longUp30":False,"shortDown70":False,"longSeen50":False,"longWatch":False,"shortSeen50":False,"shortWatch":False,"last_bar":-1}

def crossover(a_prev,a_now,level): return a_prev is not None and a_now is not None and a_prev<=level and a_now>level
def crossunder(a_prev,a_now,level): return a_prev is not None and a_now is not None and a_prev>=level and a_now<level

def check_symbol(symbol):
    st=states[symbol]
    try:
        opens,highs,lows,closes,vols=get_klines(symbol)
        opens=[float(x) for x in opens]; highs=[float(x) for x in highs]; lows=[float(x) for x in lows]; closes=[float(x) for x in closes]; vols=[float(x) for x in vols]
        rsi=calc_rsi(closes,7)
        # Son kapanmis mum = -2 (son eleman acik mum)
        i=len(closes)-2; p=i-1
        if i<50: return
        rsi_now=rsi[i]; rsi_prev=rsi[i-1]
        vSma=sum(vols[i-40:i])/40
        o,h,l,c,v=opens[i],highs[i],lows[i],closes[i],vols[i]
        po,ph,pl,pc=opens[p],highs[p],lows[p],closes[p]
        display=symbol.replace("_USDT","")+"USDT.P"
        cU30=crossover(rsi_prev,rsi_now,30); cD30=crossunder(rsi_prev,rsi_now,30)
        cU70=crossover(rsi_prev,rsi_now,70); cD70=crossunder(rsi_prev,rsi_now,70)
        cU50=crossover(rsi_prev,rsi_now,50); cD50=crossunder(rsi_prev,rsi_now,50)
        if rsi_now<30 and c<o and v>vSma: st["longVol"]=True
        if rsi_now>70 and c>o and v>vSma: st["shortVol"]=True
        if rsi_now>50: st["longFrom50"]=True
        if rsi_now<50: st["shortFrom50"]=True
        isWicky=h>max(o,c) and l<min(o,c); isVol=v>vSma
        if cD50: st["longGate"]=isWicky or isVol
        if cU50: st["longGate"]=False
        if cU50: st["shortGate"]=isWicky or isVol
        if cD50: st["shortGate"]=False
        # LONG SETUP - v123 birebir
        if cD30 and (st["longFrom50"] or st["longReArm"]) and st["longGate"] and ph>max(po,pc) and pl<min(po,pc) and 30<rsi_prev<50:
            st["LT"]=max(po,pc); st["LTw"]=ph; st["LA"]=True; st["longUp30"]=False; st["longFrom50"]=False; st["longReArm"]=False; st["longVol"]=False
        if st["LA"] and cU30: st["longUp30"]=True
        if st["LA"] and st["longUp30"] and rsi_now<30: st["LA"]=False; st["longUp30"]=False; st["longReArm"]=True
        if st["LA"] and h>=st["LTw"] and c<st["LT"]: st["LA"]=False; st["longUp30"]=False; st["longReArm"]=True
        # LONG IPTAL v123
        if st["LA"] and rsi_now>50: st["longSeen50"]=True
        if st["LA"] and st["longSeen50"] and cD50: st["longWatch"]=True
        if st["LA"] and st["longWatch"] and isVol: st["LA"]=False; st["longUp30"]=False; st["longSeen50"]=False; st["longWatch"]=False; st["longFrom50"]=False; st["longReArm"]=False; st["longGate"]=False
        if st["LA"] and st["longWatch"] and cU50: st["longWatch"]=False; st["longSeen50"]=False
        if not st["LA"]: st["longSeen50"]=False; st["longWatch"]=False
        # SHORT SETUP - v123 birebir
        if cU70 and (st["shortFrom50"] or st["shortReArm"]) and st["shortGate"] and ph>max(po,pc) and pl<min(po,pc) and 50<rsi_prev<70:
            st["SD"]=min(po,pc); st["SDw"]=pl; st["SA"]=True; st["shortDown70"]=False; st["shortFrom50"]=False; st["shortReArm"]=False; st["shortVol"]=False
        if st["SA"] and cD70: st["shortDown70"]=True
        if st["SA"] and st["shortDown70"] and rsi_now>70: st["SA"]=False; st["shortDown70"]=False; st["shortReArm"]=True
        if st["SA"] and l<=st["SDw"] and c>st["SD"]: st["SA"]=False; st["shortDown70"]=False; st["shortReArm"]=True
        # SHORT IPTAL v123
        if st["SA"] and rsi_now<50: st["shortSeen50"]=True
        if st["SA"] and st["shortSeen50"] and cU50: st["shortWatch"]=True
        if st["SA"] and st["shortWatch"] and isVol: st["SA"]=False; st["shortDown70"]=False; st["shortSeen50"]=False; st["shortWatch"]=False; st["shortFrom50"]=False; st["shortReArm"]=False; st["shortGate"]=False
        if st["SA"] and st["shortWatch"] and cD50: st["shortWatch"]=False; st["shortSeen50"]=False
        if not st["SA"]: st["shortSeen50"]=False; st["shortWatch"]=False
        # KIRAN MUM
        if st["LA"] and c>o and h>=st["LTw"] and c>=st["LT"] and st["longVol"] and i!=st["last_bar"]:
            send(f"🟢 YAK AL Geldi!\n{display} 1m\nFiyat: {c}\nKırılan Seviye: {st['LTw']}")
            st["last_bar"]=i; st["LA"]=False; st["longUp30"]=False
        if st["SA"] and c<o and l<=st["SDw"] and c<=st["SD"] and st["shortVol"] and i!=st["last_bar"]:
            send(f"🔴 YAK SAT Geldi!\n{display} 1m\nFiyat: {c}\nKırılan Seviye: {st['SDw']}")
            st["last_bar"]=i; st["SA"]=False; st["shortDown70"]=False
    except Exception as e:
        print(symbol, "hata", e)

send("✅ YAK v123 Bot başladı - MEXC 1m - Render")
while True:
    for s in SYMBOLS:
        check_symbol(s)
    time.sleep(20)
