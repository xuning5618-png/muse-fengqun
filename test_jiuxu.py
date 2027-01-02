import sys,os,json,urllib.request,pathlib,subprocess,time,tempfile
sys.stdout.reconfigure(encoding="utf-8",errors="replace")
root=pathlib.Path(r"D:\MUSE\prismos-recovery")
env=dict(os.environ); env["PRISM_DB"]=str(root/"data"/"test_jiuxu.db"); env["PRISM_EXPOSE_OTP"]="1"; env["ADMIN_EMAIL"]="boss@test.local"  # INBOX_PATCH_V1
try: os.remove(env["PRISM_DB"])
except: pass
proc=subprocess.Popen([sys.executable,"server.py","--port","8797"],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
CK=[None]
def req(method,path,body=None):
    data=json.dumps(body).encode() if body is not None else None
    h={"Content-Type":"application/json"}
    if CK[0]: h["Cookie"]=CK[0]
    r=urllib.request.Request("http://127.0.0.1:8797"+path,data=data,method=method,headers=h)
    try:
        with urllib.request.urlopen(r,timeout=10) as resp:
            ck_=resp.headers.get("Set-Cookie","")
            if ck_.startswith("prism_session=") and len(ck_)>20: CK[0]=ck_.split(";")[0]
            return resp.status,json.loads(resp.read())
    except urllib.error.HTTPError as e: return e.code,json.loads(e.read())
def login_boss():
    s,d=req("POST","/api/auth/email/request",{"email":"boss@test.local"})
    req("POST","/api/auth/email/verify",{"email":"boss@test.local","code":d["data"]["dev_code"]})
try:
    for _ in range(50):
        try:
            s,d=req("GET","/api/health"); break
        except Exception: time.sleep(.3)
    checks=[]
    def ck(name,cond): checks.append((name,bool(cond))); print(name,"PASS" if cond else "FAIL")
    s,d=req("GET","/api/jiuxu/overview"); ck("overview",s==200 and d["data"]["architecture"]["chain"][0].startswith("源"))
    ck("source-def","有需求、痛点" in d["data"]["architecture"]["layers"][0])
    ck("calendar-role",d["data"]["calendar"]["role"]=="愈守")
    s,d=req("GET","/api/jiuxu/overview"); ov=d["data"]
    ck("no-book-data",not any(k in ov for k in ("quotes","volumes","questions","excerpts","author")))
    ck("rules-hardcoded",len(ov["rules"])>=6 and any("撤权即停办" in r for r in ov["rules"]))
    ck("jiuxu-app",all(x.get("app") and x.get("check") and x.get("go") for x in ov["jiuxu"]) and len(ov["jiuxu"])==9)
    ck("jiuwei-io",all(x.get("io") for x in ov["jiuwei"]) and len(ov["jiuwei"])==9)
    ck("chain-spd",ov["architecture"]["chain"][0].startswith("源") and "平台" in ov["architecture"]["chain"][1])
    s,d=req("POST","/api/jiuxu/demands",{"title":"核页码","real_happened":False,"client_token":"t1"})
    ck("missing-three",d["data"]["status"]=="待核实" and len(d["data"]["missing"])==3)
    s,d=req("POST","/api/jiuxu/demands",{"title":"核页码2","q1":"a","q2":"b","q3":"c","real_happened":True,"confirmer":"主编","verifiable":"逐条清单","contact_name":"女王","client_token":"t2"})
    ck("demand立单",d["data"]["status"]=="已立单")
    s,d2=req("POST","/api/jiuxu/demands",{"title":"dup","client_token":"t2"})
    ck("idempotent",d2["data"].get("reused")==True)
    s,d=req("GET","/api/jiuxu/tasks"); tid=d["data"]["items"][0]["id"]; ck("task-created",len(d["data"]["items"])==1)
    s,d=req("POST",f"/api/jiuxu/tasks/{tid}/advance",{"action":"next"}); ck("advance-anon-401",s==401)
    login_boss()
    s,d=req("POST",f"/api/jiuxu/tasks/{tid}/advance",{"action":"accept","checklist":[True]})
    ck("accept-too-early",s==400)
    for _ in range(4): s,d=req("POST",f"/api/jiuxu/tasks/{tid}/advance",{"action":"next"})
    ck("ring校验",d["data"]["ring"]=="校验")
    s,d=req("POST",f"/api/jiuxu/tasks/{tid}/advance",{"action":"return"}); ck("return-v2",d["data"]["version"]==2)
    s,d=req("POST",f"/api/jiuxu/tasks/{tid}/advance",{"action":"accept","checklist":[True,True,True]})
    ck("accept",d["data"]["status"]=="已验收")
    s,d=req("POST","/api/jiuxu/action-cards",{"encounter":"一朵花","invite_state":"发"}); ck("action-card",d["data"]["total"]==1)
    # revoke on new task
    req("POST","/api/jiuxu/demands",{"title":"x","real_happened":True,"confirmer":"a","verifiable":"b","client_token":"t3"})
    s,d=req("GET","/api/jiuxu/tasks"); tid2=d["data"]["items"][0]["id"]
    req("POST",f"/api/jiuxu/tasks/{tid2}/advance",{"action":"revoke"})
    s,d=req("POST",f"/api/jiuxu/tasks/{tid2}/advance",{"action":"next"}); ck("revoke-stop",s==403)
    html=urllib.request.urlopen("http://127.0.0.1:8797/").read().decode()
    ck("index-nav","data-jiuxu" in html and "jiuxu.js" in html and "又寸虫下出品" in html)
    js=urllib.request.urlopen("http://127.0.0.1:8797/js/jiuxu.js").read().decode()
    ck("hero-arch","蜂群真社会体系" in js and "提需求" in js)
    ck("no-book-ui",not any(w in js for w in ("金句","语录速查","精选页","申请试读","三卷导读","关于作者")))
    ck("app-ui","应用体系" in js and "九序查漏" in js and "规则写死" in js)
    ck("nav-app","应用体系" in html and "关于本站" in html and "jiuxu.js?v=4-inbox" in html)
    print(f"TOTAL {sum(c for _,c in checks)}/{len(checks)}")
finally:
    proc.terminate()
