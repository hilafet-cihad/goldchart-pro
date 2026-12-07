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
    states[s]={
        # ESKI ortak
        "longFrom50":False,"shortFrom50":False,"longReArm":False,"shortReArm":False,
        "longVol":False,"shortVol":False,"longGate":False,"shortGate":False,
        "longGateWasVol":False,"shortGateWasVol":False,
        # ESKI LONG
        "LA":False,"LT":0,"LTw":0,"longUp30":False,"longSeen50":False,"longWatch":False,"longGreenConfirm":False,
        # ESKI SHORT
        "SA":False,"SD":0,"SDw":0,"shortDown70":False,"shortSeen50":False,"shortWatch":False,"shortRedConfirm":False,
        # SARI 50
        "long50AfterOk_Y":False,"short50AfterOk_Y":False,
        # SARI LONG
        "LA_Y":False,"LT_Y":0,"LTw_Y":0,"longUp30_Y":False,"longYellowVolSeen_Y":False,"longYellowReArm_Y":False,"longYellowGreenConfirm_Y":False,"longYellowBelow30Vol_Y":False,
        # SARI SHORT
        "SA_Y":False,"SD_Y":0,"SDw_Y":0,"shortDown70_Y":False,"shortYellowVolSeen_Y":False,"shortYellowReArm_Y":False,"shortYellowRedConfirm_Y":False,"shortYellowAbove70Vol_Y":False,
        "last_bar":-1,"last_bar_Y":-1,
    }

def crossover(a_prev,a_now,level): return a_prev is not None and a_now is not None and a_prev<=level and a_now>level
def crossunder(a_prev,a_now,level): return a_prev is not None and a_now is not None and a_prev>=level and a_now<level

def check_symbol(symbol):
    st=states[symbol]
    try:
        opens,highs,lows,closes,vols=get_klines(symbol)
        opens=[float(x) for x in opens]; highs=[float(x) for x in highs]; lows=[float(x) for x in lows]; closes=[float(x) for x in closes]; vols=[float(x) for x in vols]
        rsi=calc_rsi(closes,7)
        i=len(closes)-2; p=i-1
        if i<50: return
        rsi_now=rsi[i]; rsi_prev=rsi[i-1]
        # vSma - su anki mum ve bir onceki mum icin ayri
        vSma=sum(vols[i-40:i])/40
        vSma_prev=sum(vols[p-40:p])/40
        o,h,l,c,v=opens[i],highs[i],lows[i],closes[i],vols[i]
        po,ph,pl,pc=opens[p],highs[p],lows[p],closes[p]
        pv=vols[p]
        display=symbol.replace("_USDT","")+"USDT.P"
        cU30=crossover(rsi_prev,rsi_now,30); cD30=crossunder(rsi_prev,rsi_now,30)
        cU70=crossover(rsi_prev,rsi_now,70); cD70=crossunder(rsi_prev,rsi_now,70)
        cU50=crossover(rsi_prev,rsi_now,50); cD50=crossunder(rsi_prev,rsi_now,50)

        # ---- Yardimci: su anki mum ----
        def is_double(oo,hh,ll,cc): return hh>max(oo,cc) and ll<min(oo,cc)
        def is_single(oo,hh,ll,cc): return (hh>max(oo,cc)) != (ll<min(oo,cc))
        def is_single_down(oo,hh,ll,cc): return ll<min(oo,cc) and not (hh>max(oo,cc))
        def is_single_up(oo,hh,ll,cc): return hh>max(oo,cc) and not (ll<min(oo,cc))
        isWicky=is_double(o,h,l,c); isVol=v>vSma
        isSingle=is_single(o,h,l,c)
        isGreenDouble=c>o and is_double(o,h,l,c)
        isRedDouble=c<o and is_double(o,h,l,c)
        isGreenSingle=c>o and isSingle
        isRedSingle=c<o and isSingle
        # Bir onceki mum
        prevDouble=is_double(po,ph,pl,pc)
        prevSingle=is_single(po,ph,pl,pc)
        prevSingleDown=is_single_down(po,ph,pl,pc)
        prevSingleUp=is_single_up(po,ph,pl,pc)

        # ---- ESKI: 70 / 30 ustu hacimli mum (kodda vardi, aynen) ----
        if rsi_now<30 and c<o and v>vSma: st["longVol"]=True
        if rsi_now>70 and c>o and v>vSma: st["shortVol"]=True
        if rsi_now>50: st["longFrom50"]=True
        if rsi_now<50: st["shortFrom50"]=True

        # ---- ESKI: 50 GATE ----
        if cD50:
            st["longGate"]=isWicky or isVol
            st["longGateWasVol"]=isVol and not isWicky
        if cU50:
            st["longGate"]=False; st["longGateWasVol"]=False
        if cU50:
            st["shortGate"]=isWicky or isVol
            st["shortGateWasVol"]=isVol and not isWicky
        if cD50:
            st["shortGate"]=False; st["shortGateWasVol"]=False

        # ---- SARI: 50'ye ILK degme ----
        # Pine'daki barssince mantigi: 50 kesildigi mumun ozelligini sakla, bir sonrakine kadar kalsin
        if cD50:
            st["long50AfterOk_Y"]=isSingle and (v<=vSma)
        if cU50:
            st["short50AfterOk_Y"]=isSingle and (v<=vSma)

        # ============ ESKI LONG ============
        if cD30 and (st["longFrom50"] or st["longReArm"]) and st["longGate"] and prevDouble and 30<rsi_prev<50 and (not st["longGateWasVol"] or pv<=vSma_prev):
            st["LT"]=max(po,pc); st["LTw"]=ph; st["LA"]=True; st["longUp30"]=False; st["longFrom50"]=False; st["longReArm"]=False; st["longVol"]=False; st["longGreenConfirm"]=False
        if st["LA"] and cU30: st["longUp30"]=True
        if st["LA"] and st["longUp30"] and rsi_now<30: st["LA"]=False; st["longUp30"]=False; st["longReArm"]=True
        if st["LA"] and h>=st["LTw"] and c<st["LT"]: st["LA"]=False; st["longUp30"]=False; st["longReArm"]=True
        # ESKI LONG emir oncesi onay: hacimli YESIL (fitil sarti yok) VEYA hacimsiz cift fitilli YESIL
        if st["LA"] and c>o and (v>vSma or (is_double(o,h,l,c) and v<=vSma)):
            st["longGreenConfirm"]=True
        # LONG IPTAL v123
        if st["LA"] and rsi_now>50: st["longSeen50"]=True
        if st["LA"] and st["longSeen50"] and cD50: st["longWatch"]=True
        if st["LA"] and st["longWatch"] and isVol: st["LA"]=False; st["longUp30"]=False; st["longSeen50"]=False; st["longWatch"]=False; st["longFrom50"]=False; st["longReArm"]=False; st["longGate"]=False
        if st["LA"] and st["longWatch"] and cU50: st["longWatch"]=False; st["longSeen50"]=False
        if not st["LA"]: st["longSeen50"]=False; st["longWatch"]=False
        # ESKI LONG iptal - renk net: KIRMIZI cift fitilli veya KIRMIZI tek fitilli + hacimli
        if st["LA"] and st["longUp30"] and (isRedDouble or (isRedSingle and isVol)):
            st["LA"]=False; st["longUp30"]=False; st["longReArm"]=True

        # ============ ESKI SHORT ============
        if cU70 and (st["shortFrom50"] or st["shortReArm"]) and st["shortGate"] and prevDouble and 50<rsi_prev<70 and (not st["shortGateWasVol"] or pv<=vSma_prev):
            st["SD"]=min(po,pc); st["SDw"]=pl; st["SA"]=True; st["shortDown70"]=False; st["shortFrom50"]=False; st["shortReArm"]=False; st["shortVol"]=False; st["shortRedConfirm"]=False
        if st["SA"] and cD70: st["shortDown70"]=True
        if st["SA"] and st["shortDown70"] and rsi_now>70: st["SA"]=False; st["shortDown70"]=False; st["shortReArm"]=True
        if st["SA"] and l<=st["SDw"] and c>st["SD"]: st["SA"]=False; st["shortDown70"]=False; st["shortReArm"]=True
        # ESKI SHORT emir oncesi onay: hacimli KIRMIZI (fitil sarti yok) VEYA hacimsiz cift fitilli KIRMIZI
        if st["SA"] and c<o and (v>vSma or (is_double(o,h,l,c) and v<=vSma)):
            st["shortRedConfirm"]=True
        # SHORT IPTAL v123
        if st["SA"] and rsi_now<50: st["shortSeen50"]=True
        if st["SA"] and st["shortSeen50"] and cU50: st["shortWatch"]=True
        if st["SA"] and st["shortWatch"] and isVol: st["SA"]=False; st["shortDown70"]=False; st["shortSeen50"]=False; st["shortWatch"]=False; st["shortFrom50"]=False; st["shortReArm"]=False; st["shortGate"]=False
        if st["SA"] and st["shortWatch"] and cD50: st["shortWatch"]=False; st["shortSeen50"]=False
        if not st["SA"]: st["shortSeen50"]=False; st["shortWatch"]=False
        # ESKI SHORT iptal - renk net: YESIL cift fitilli veya YESIL tek fitilli + hacimli
        if st["SA"] and st["shortDown70"] and (isGreenDouble or (isGreenSingle and isVol)):
            st["SA"]=False; st["shortDown70"]=False; st["shortReArm"]=True

        # ============ ESKI KIRAN MUM ============
        if st["LA"] and c>o and h>=st["LTw"] and c>=st["LT"] and st["longVol"] and st["longGreenConfirm"] and i!=st["last_bar"]:
            send(f"🟢 YAK AL Geldi!\n{display} 1m\nFiyat: {c}\nKırılan Seviye: {st['LTw']}")
            st["last_bar"]=i; st["LA"]=False; st["longUp30"]=False
        if st["SA"] and c<o and l<=st["SDw"] and c<=st["SD"] and st["shortVol"] and st["shortRedConfirm"] and i!=st["last_bar"]:
            send(f"🔴 YAK SAT Geldi!\n{display} 1m\nFiyat: {c}\nKırılan Seviye: {st['SDw']}")
            st["last_bar"]=i; st["SA"]=False; st["shortDown70"]=False

        # ============ SARI LONG ============
        if cD30 and st["long50AfterOk_Y"] and prevSingle and prevSingleDown and pv<=vSma_prev and 30<rsi_prev<50:
            st["LT_Y"]=max(po,pc); st["LTw_Y"]=ph; st["LA_Y"]=True; st["longYellowVolSeen_Y"]=False; st["longYellowReArm_Y"]=False; st["longUp30_Y"]=False; st["longYellowGreenConfirm_Y"]=False; st["longYellowBelow30Vol_Y"]=False
        if st["LA_Y"] and cU30: st["longUp30_Y"]=True
        if st["LA_Y"] and rsi_now<30 and c<o and v>vSma: st["longYellowVolSeen_Y"]=True
        if st["LA_Y"] and rsi_now<30 and v>vSma: st["longYellowBelow30Vol_Y"]=True
        if st["LA_Y"] and c>o and (v>vSma or (is_double(o,h,l,c) and v<=vSma)):
            st["longYellowGreenConfirm_Y"]=True
        if st["LA_Y"] and rsi_now>80: st["LA_Y"]=False; st["longYellowVolSeen_Y"]=False; st["longYellowReArm_Y"]=True
        # SARI LONG iptal - renk net
        if st["LA_Y"] and st["longUp30_Y"] and (isRedDouble or (isRedSingle and isVol)):
            st["LA_Y"]=False; st["longUp30_Y"]=False; st["longYellowVolSeen_Y"]=False; st["longYellowReArm_Y"]=True
        # SARI LONG fitille kirma iptali: fitil kirdi ama govde kirmadiysa iptal
        if st["LA_Y"] and h>=st["LTw_Y"] and c<st["LT_Y"]:
            st["LA_Y"]=False; st["longUp30_Y"]=False; st["longYellowVolSeen_Y"]=False; st["longYellowReArm_Y"]=True

        # ============ SARI SHORT ============
        if cU70 and st["short50AfterOk_Y"] and prevSingle and prevSingleUp and pv<=vSma_prev and 50<rsi_prev<70:
            st["SD_Y"]=min(po,pc); st["SDw_Y"]=pl; st["SA_Y"]=True; st["shortYellowVolSeen_Y"]=False; st["shortYellowReArm_Y"]=False; st["shortDown70_Y"]=False; st["shortYellowRedConfirm_Y"]=False; st["shortYellowAbove70Vol_Y"]=False
        if st["SA_Y"] and cD70: st["shortDown70_Y"]=True
        if st["SA_Y"] and rsi_now>70 and c>o and v>vSma: st["shortYellowVolSeen_Y"]=True
        if st["SA_Y"] and rsi_now>70 and v>vSma: st["shortYellowAbove70Vol_Y"]=True
        if st["SA_Y"] and c<o and (v>vSma or (is_double(o,h,l,c) and v<=vSma)):
            st["shortYellowRedConfirm_Y"]=True
        if st["SA_Y"] and rsi_now<20: st["SA_Y"]=False; st["shortYellowVolSeen_Y"]=False; st["shortYellowReArm_Y"]=True
        # SARI SHORT iptal - renk net
        if st["SA_Y"] and st["shortDown70_Y"] and (isGreenDouble or (isGreenSingle and isVol)):
            st["SA_Y"]=False; st["shortDown70_Y"]=False; st["shortYellowVolSeen_Y"]=False; st["shortYellowReArm_Y"]=True
        # SARI SHORT fitille kirma iptali: fitil kirdi ama govde kirmadiysa iptal
        if st["SA_Y"] and l<=st["SDw_Y"] and c>st["SD_Y"]:
            st["SA_Y"]=False; st["shortDown70_Y"]=False; st["shortYellowVolSeen_Y"]=False; st["shortYellowReArm_Y"]=True

        # ============ SARI KIRAN MUM - SADECE GOVDE ============
        if st["LA_Y"] and c>o and c>=st["LT_Y"] and st["longYellowVolSeen_Y"] and st["longYellowBelow30Vol_Y"] and st["longYellowGreenConfirm_Y"] and i!=st["last_bar_Y"]:
            send(f"🟢 YAK AL SARI Geldi!\n{display} 1m\nFiyat: {c}\nKırılan Seviye: {st['LTw_Y']}")
            st["last_bar_Y"]=i; st["LA_Y"]=False; st["longYellowVolSeen_Y"]=False
        if st["SA_Y"] and c<o and c<=st["SD_Y"] and st["shortYellowVolSeen_Y"] and st["shortYellowAbove70Vol_Y"] and st["shortYellowRedConfirm_Y"] and i!=st["last_bar_Y"]:
            send(f"🔴 YAK SAT SARI Geldi!\n{display} 1m\nFiyat: {c}\nKırılan Seviye: {st['SDw_Y']}")
            st["last_bar_Y"]=i; st["SA_Y"]=False; st["shortYellowVolSeen_Y"]=False
    except Exception as e:
        print(symbol, "hata", e)

send("✅ YAK v123 Bot başladı - MEXC 1m - Render")
while True:
    for s in SYMBOLS:
        check_symbol(s)
    time.sleep(20)
