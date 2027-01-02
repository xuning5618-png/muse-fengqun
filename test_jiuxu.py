import sys,os,json,urllib.request,pathlib,subprocess,time,tempfile
sys.stdout.reconfigure(encoding="utf-8",errors="replace")
root=pathlib.Path(r"D:\MUSE\prismos-recovery")
env=dict(os.environ); env["PRISM_DB"]=str(root/"data"/"test_jiuxu.db"); env["PRISM_EXPOSE_OTP"]="1"
try: os.remove(env["PRISM_DB"])
except: pass
proc=subprocess.Popen([sys.executable,"server.py","--port","8797"],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
def req(method,path,body=None):
    data=json.dumps(body).encode() if body is not None else None
    r=urllib.request.Request("http://127.0.0.1:8797"+path,data=data,method=method,headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(r,timeout=10) as resp: return resp.status,json.loads(resp.read())
    except urllib.error.HTTPError as e: return e.code,json.loads(e.read())
try:
    for _ in range(50):
        try:
            s,d=req("GET","/api/health"); break
        except Exception: time.sleep(.3)
    checks=[]
    def ck(name,cond): checks.append((name,bool(cond))); print(name,"PASS" if cond else "FAIL")
    s,d=req("GET","/api/jiuxu/overview"); ck("overview",s==200 and d["data"]["architecture"]["chain"][0]=="蜂道")
    ck("source-def","有需求、痛点" in d["data"]["architecture"]["layers"][0])
    ck("calendar-role",d["data"]["calendar"]["role"]=="愈守")
    s,d=req("POST","/api/jiuxu/demands",{"title":"核页码","real_happened":False,"client_token":"t1"})
    ck("missing-three",d["data"]["status"]=="待核实" and len(d["data"]["missing"])==3)
    s,d=req("POST","/api/jiuxu/demands",{"title":"核页码2","q1":"a","q2":"b","q3":"c","real_happened":True,"confirmer":"主编","verifiable":"逐条清单","contact_name":"女王","client_token":"t2"})
    ck("demand立单",d["data"]["status"]=="已立单")
    s,d2=req("POST","/api/jiuxu/demands",{"title":"dup","client_token":"t2"})
    ck("idempotent",d2["data"].get("reused")==True)
    s,d=req("GET","/api/jiuxu/tasks"); tid=d["data"]["items"][0]["id"]; ck("task-created",len(d["data"]["items"])==1)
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
    print(f"TOTAL {sum(c for _,c in checks)}/{len(checks)}")
finally:
    proc.terminate()
