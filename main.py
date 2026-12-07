import os,time,threading,requests
from http.server import BaseHTTPRequestHandler,HTTPServer
TOKEN=os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID=os.getenv("CHAT_ID")
SYMBOLS=["XAU_USDT","XAG_USDT","BTC_USDT","SOL_USDT","ETH_USDT","DOGE_USDT","XRP_USDT","BNB_USDT","LINK_USDT","PEPE_USDT","ADA_USDT","AVAX_USDT","SUI_USDT"]
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200);self.end_headers();self.wfile.write(b"YAK Bot calisiyor")
    def log_message(self,*a): pass
def run_web():
    HTTPServer(("0.0.0.0",int(os.environ.get("PORT",10000))),H).serve_forever()
threading.Thread(target=run_web,daemon=True).start()
def send(m):
    try: requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",json={"chat_id":CHAT_ID,"text":m},timeout=10)
    except Exception as e: print("send hata",e)
def get_k(s):
    r=requests.get(f"https://contract.mexc.com/api/v1/contract/kline/{s}",params={"interval":"Min1","limit":200},timeout=10).json()
    d=r["data"]
    O0=[float(x) for x in d["open"]];H0=[float(x) for x in d["high"]];L0=[float(x) for x in d["low"]];C0=[float(x) for x in d["close"]];Vv=[float(x) for x in d["vol"]]
    T=d.get("time",[])
    if not T or len(T)!=len(C0): T=list(range(len(C0)))
    # --- HEIKIN ASHI ---
    O=[];Hh=[];Ll=[];Cc=[]
    for i in range(len(C0)):
        ha_close=(O0[i]+H0[i]+L0[i]+C0[i])/4
        if i==0:
            ha_open=(O0[i]+C0[i])/2
        else:
            ha_open=(O[i-1]+Cc[i-1])/2
        ha_high=max(H0[i],ha_open,ha_close)
        ha_low=min(L0[i],ha_open,ha_close)
        O.append(ha_open);Hh.append(ha_high);Ll.append(ha_low);Cc.append(ha_close)
    return O,Hh,Ll,Cc,Vv,T
def rsi_w(c,p=7):
    r=[50.0]*len(c)
    if len(c)<=p: return r
    g=[0.0]*len(c);l=[0.0]*len(c)
    for i in range(1,len(c)):
        df=c[i]-c[i-1];g[i]=max(df,0);l[i]=max(-df,0)
    ag=sum(g[1:p+1])/p;al=sum(l[1:p+1])/p
    r[p]=100.0 if al==0 else 100-(100/(1+ag/al))
    for i in range(p+1,len(c)):
        ag=(ag*(p-1)+g[i])/p;al=(al*(p-1)+l[i])/p
        r[i]=100.0 if al==0 else 100-(100/(1+ag/al))
    return r
def ns():
    return {"lf50":False,"sf50":False,"lr":False,"sr":False,"lv":False,"sv":False,"lg":False,"sg":False,"lgv":False,"sgv":False,"LA":False,"LT":0,"LTw":0,"lu":False,"li":False,"ls50":False,"lw":False,"lgc":False,"SA":False,"SD":0,"SDw":0,"si":False,"ss50":False,"sw":False,"src":False,"l50y":False,"s50y":False,"LAY":False,"LTY":0,"LTwY":0,"luY":False,"liY":False,"lvy":False,"lry":False,"lgcY":False,"lb30y":False,"SAY":False,"SDY":0,"SDwY":0,"siY":False,"svy":False,"sry":False,"srcY":False,"sa70y":False,"nla":False,"nlb1":-1,"nll1":0,"nlv1":0,"nlb":False,"nlr":False,"nlb2":-1,"nll2":0,"nlrb":-1,"nsa":False,"nsb1":-1,"nsh1":0,"nsv1":0,"nsr":False,"nsrdy":False,"nsb2":-1,"nsh2":0,"nsrb":-1,"last_time":-1,"init":False}
states={s:ns() for s in SYMBOLS}
def proc(st,O,H,L,C,V,rsi,vs,i,disp,allow):
    p=i-1
    if p<1: return
    o,h,l,c,v=O[i],H[i],L[i],C[i],V[i]
    po,ph,pl,pc=O[p],H[p],L[p],C[p]
    rn,rp=rsi[i],rsi[i-1];rpp=rsi[p-1] if p>0 else rsi[p];vsm=vs[i]
    def dbl(x): return H[x]>max(O[x],C[x]) and L[x]<min(O[x],C[x])
    def sng(x):
        up=H[x]>max(O[x],C[x]);dn=L[x]<min(O[x],C[x]);return up!=dn
    def sdn(x): return L[x]<min(O[x],C[x]) and not (H[x]>max(O[x],C[x]))
    def sup(x): return H[x]>max(O[x],C[x]) and not (L[x]<min(O[x],C[x]))
    def iv(x): return V[x]>vs[x]
    cU30=rp<=30 and rn>30;cD30=rp>=30 and rn<30;cU50=rp<=50 and rn>50;cD50=rp>=50 and rn<50;cU70=rp<=70 and rn>70
    lr=30<rn<80;sr=20<rn<70;plc=st["lgc"];psc=st["src"];plcy=st["lgcY"];pscy=st["srcY"]
    if rn<30 and c<o and v>vsm: st["lv"]=True
    if rn>70 and c>o and v>vsm: st["sv"]=True
    if rn>50: st["lf50"]=True
    if rn<50: st["sf50"]=True
    if cD50: st["lg"]=dbl(i) or iv(i);st["lgv"]=iv(i) and not dbl(i)
    if cU50: st["lg"]=False;st["lgv"]=False
    if cU50: st["sg"]=dbl(i) or iv(i);st["sgv"]=iv(i) and not dbl(i)
    if cD50: st["sg"]=False;st["sgv"]=False
    if cD50: st["l50y"]=sng(i) and not iv(i)
    if cU50: st["s50y"]=sng(i) and not iv(i)
    if cD30 and (st["lf50"] or st["lr"]) and st["lg"] and dbl(p) and 30<rpp<50 and (not st["lgv"] or not iv(p)):
        st["LT"]=max(po,pc);st["LTw"]=ph;st["LA"]=True;st["lu"]=False;st["li"]=False;st["lf50"]=False;st["lr"]=False;st["lv"]=False;st["lgc"]=False
    if st["LA"] and cU30: st["lu"]=True
    if st["LA"] and lr: st["li"]=True
    if st["LA"] and st["li"] and (rn<=30 or rn>=80): st["LA"]=False;st["lu"]=False;st["li"]=False;st["lr"]=True
    if st["LA"] and h>=st["LTw"] and c<st["LT"]: st["LA"]=False;st["lu"]=False;st["li"]=False;st["lr"]=True
    if st["LA"] and st["li"] and lr and c>o and (v>vsm or (dbl(i) and v<=vsm)): st["lgc"]=True
    if st["LA"] and rn>50: st["ls50"]=True
    if st["LA"] and st["ls50"] and cD50: st["lw"]=True
    if st["LA"] and st["lw"] and iv(i): st["LA"]=False;st["lu"]=False;st["li"]=False;st["ls50"]=False;st["lw"]=False;st["lf50"]=False;st["lr"]=False;st["lg"]=False
    if st["LA"] and st["lw"] and cU50: st["lw"]=False;st["ls50"]=False
    if not st["LA"]: st["ls50"]=False;st["lw"]=False
    if st["LA"] and st["li"] and ((c<o and dbl(i)) or (c<o and sng(i) and iv(i))): st["LA"]=False;st["lu"]=False;st["li"]=False;st["lr"]=True
    if st["LA"] and h>=st["LTw"] and c>=st["LT"] and not plc: st["LA"]=False;st["lu"]=False;st["li"]=False;st["lr"]=True;st["lgc"]=False
    if cU70 and (st["sf50"] or st["sr"]) and st["sg"] and dbl(p) and 50<rpp<70 and (not st["sgv"] or not iv(p)):
        st["SD"]=min(po,pc);st["SDw"]=pl;st["SA"]=True;st["si"]=False;st["sf50"]=False;st["sr"]=False;st["sv"]=False;st["src"]=False
    if st["SA"] and sr: st["si"]=True
    if st["SA"] and st["si"] and (rn>=70 or rn<=20): st["SA"]=False;st["si"]=False;st["sr"]=True
    if st["SA"] and l<=st["SDw"] and c>st["SD"]: st["SA"]=False;st["si"]=False;st["sr"]=True
    if st["SA"] and st["si"] and sr and c<o and (v>vsm or (dbl(i) and v<=vsm)): st["src"]=True
    if st["SA"] and rn<50: st["ss50"]=True
    if st["SA"] and st["ss50"] and cU50: st["sw"]=True
    if st["SA"] and st["sw"] and iv(i): st["SA"]=False;st["si"]=False;st["ss50"]=False;st["sw"]=False;st["sf50"]=False;st["sr"]=False;st["sg"]=False
    if st["SA"] and st["sw"] and cD50: st["sw"]=False;st["ss50"]=False
    if not st["SA"]: st["ss50"]=False;st["sw"]=False
    if st["SA"] and st["si"] and ((c>o and dbl(i)) or (c>o and sng(i) and iv(i))): st["SA"]=False;st["si"]=False;st["sr"]=True
    if st["SA"] and l<=st["SDw"] and c<=st["SD"] and not psc: st["SA"]=False;st["si"]=False;st["sr"]=True;st["src"]=False
    if allow and st["LA"] and c>o and h>=st["LTw"] and c>=st["LT"] and st["lv"] and plc:
        send(f"🟢 YAK AL Geldi!\n{disp} 1m\nFiyat: {c}\nKırılan Seviye: {st['LTw']}");st["LA"]=False;st["lu"]=False;st["li"]=False
    if allow and st["SA"] and c<o and l<=st["SDw"] and c<=st["SD"] and st["sv"] and psc:
        send(f"🔴 YAK SAT Geldi!\n{disp} 1m\nFiyat: {c}\nKırılan Seviye: {st['SDw']}");st["SA"]=False;st["si"]=False
    # --- SARI ESKI AL ---
    if cD30 and st["l50y"] and sng(p) and sdn(p) and not iv(p) and 30<rpp<50:
        st["LTY"]=max(po,pc);st["LTwY"]=ph;st["LAY"]=True;st["lvy"]=False;st["lry"]=False;st["luY"]=False;st["liY"]=False;st["lgcY"]=False;st["lb30y"]=False
    if st["LAY"] and cU30: st["luY"]=True
    if st["LAY"] and lr: st["liY"]=True
    if st["LAY"] and rn<30 and c<o and v>vsm: st["lvy"]=True
    if st["LAY"] and rn<30 and v>vsm: st["lb30y"]=True
    if st["LAY"] and st["liY"] and lr and c>o and (v>vsm or (dbl(i) and v<=vsm)): st["lgcY"]=True
    if st["LAY"] and h>=st["LTwY"] and c<st["LTY"]: st["LAY"]=False;st["luY"]=False;st["liY"]=False;st["lry"]=True
    if st["LAY"] and st["liY"] and ((c<o and dbl(i)) or (c<o and sng(i) and iv(i))): st["LAY"]=False;st["luY"]=False;st["liY"]=False;st["lry"]=True
    if allow and st["LAY"] and c>o and h>=st["LTwY"] and c>=st["LTY"] and st["lvy"] and plcy:
        send(f"🟡 SARI AL Geldi!\n{disp} 1m\nFiyat: {c}\nKırılan Seviye: {st['LTwY']}");st["LAY"]=False;st["luY"]=False;st["liY"]=False
    # --- SARI ESKI SAT ---
    if cU70 and st["s50y"] and sng(p) and sup(p) and not iv(p) and 50<rpp<70:
        st["SDY"]=min(po,pc);st["SDwY"]=pl;st["SAY"]=True;st["svy"]=False;st["sry"]=False;st["siY"]=False;st["srcY"]=False;st["sa70y"]=False
    if st["SAY"] and sr: st["siY"]=True
    if st["SAY"] and rn>70 and c>o and v>vsm: st["svy"]=True
    if st["SAY"] and rn>70 and v>vsm: st["sa70y"]=True
    if st["SAY"] and st["siY"] and sr and c<o and (v>vsm or (dbl(i) and v<=vsm)): st["srcY"]=True
    if st["SAY"] and l<=st["SDwY"] and c>st["SDY"]: st["SAY"]=False;st["siY"]=False;st["sry"]=True
    if st["SAY"] and st["siY"] and ((c>o and dbl(i)) or (c>o and sng(i) and iv(i))): st["SAY"]=False;st["siY"]=False;st["sry"]=True
    if allow and st["SAY"] and c<o and l<=st["SDwY"] and c<=st["SDY"] and st["svy"] and pscy:
        send(f"🟡 SARI SAT Geldi!\n{disp} 1m\nFiyat: {c}\nKırılan Seviye: {st['SDwY']}");st["SAY"]=False;st["siY"]=False
    # --- YENI LONG ---
    if c>o and sng(i) and not iv(i) and not st["nla"]:
        st["nla"]=True;st["nlb1"]=i;st["nll1"]=l;st["nlv1"]=v;st["nlb"]=False;st["nlr"]=False
    if st["nla"] and not st["nlb"] and c<o and dbl(i) and not iv(i):
        st["nlb"]=True
    if st["nla"] and st["nlb"] and not st["nlr"] and c>o and dbl(i) and iv(i) and h>max(O[st["nlb1"]],C[st["nlb1"]]) and v>st["nlv1"]:
        st["nlr"]=True;st["nlb2"]=i;st["nll2"]=l
    if allow and st["nla"] and st["nlr"] and c<o and iv(i) and l<=st["nll2"]:
        send(f"🟢 YENI LONG Geldi!\n{disp} 1m\nFiyat: {c}");st["nla"]=False;st["nlb"]=False;st["nlr"]=False
    if st["nla"] and ((c<o and iv(i) and not st["nlb"]) or (rn>80)):
        st["nla"]=False;st["nlb"]=False;st["nlr"]=False
    # --- YENI SHORT ---
    if c<o and sng(i) and not iv(i) and not st["nsa"]:
        st["nsa"]=True;st["nsb1"]=i;st["nsh1"]=h;st["nsv1"]=v;st["nsr"]=False;st["nsrdy"]=False
    if st["nsa"] and not st["nsr"] and c>o and dbl(i) and not iv(i):
        st["nsr"]=True
    if st["nsa"] and st["nsr"] and not st["nsrdy"] and c<o and dbl(i) and iv(i) and l<min(O[st["nsb1"]],C[st["nsb1"]]) and v>st["nsv1"]:
        st["nsrdy"]=True;st["nsb2"]=i;st["nsh2"]=h
    if allow and st["nsa"] and st["nsrdy"] and c>o and iv(i) and h>=st["nsh2"]:
        send(f"🔴 YENI SHORT Geldi!\n{disp} 1m\nFiyat: {c}");st["nsa"]=False;st["nsr"]=False;st["nsrdy"]=False
    if st["nsa"] and ((c>o and iv(i) and not st["nsr"]) or (rn<20)):
        st["nsa"]=False;st["nsr"]=False;st["nsrdy"]=False
def loop():
    while True:
        for s in SYMBOLS:
            try:
                O,H,L,C,V,T=get_k(s)
                if len(C)<50: continue
                rsi=rsi_w(C,7)
                vs=[]
                for i in range(len(V)):
                    a=V[max(0,i-19):i+1];vs.append(sum(a)/len(a))
                st=states[s];disp=s.replace("_USDT","")
                # ilk calismada gecmisi isle ama sinyal atma
                start=1 if not st["init"] else max(1, st["last_time"]+1 if st["last_time"]>=0 else 1)
                if not st["init"]:
                    for i in range(1,len(C)-1):
                        proc(st,O,H,L,C,V,rsi,vs,i,disp,False)
                    st["init"]=True;st["last_time"]=len(C)-2
                else:
                    # yeni mumlar
                    for i in range(max(1,len(C)-3),len(C)):
                        if i<=st["last_time"]: continue
                        proc(st,O,H,L,C,V,rsi,vs,i,disp,True)
                    st["last_time"]=len(C)-1
            except Exception as e:
                print("hata",s,e)
        time.sleep(5)
threading.Thread(target=loop,daemon=True).start()
while True: time.sleep(3600)
