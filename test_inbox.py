import sys,os,json,urllib.request,urllib.error,pathlib,subprocess,time
sys.stdout.reconfigure(encoding="utf-8",errors="replace")
root=pathlib.Path(r"D:\MUSE\prismos-recovery")
env=dict(os.environ); env["PRISM_DB"]=str(root/"data"/"test_inbox.db"); env["PRISM_EXPOSE_OTP"]="1"; env["ADMIN_EMAIL"]="boss@test.local"
try: os.remove(env["PRISM_DB"])
except: pass
proc=subprocess.Popen([sys.executable,"server.py","--port","8798"],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
def req(method,path,body=None,cookie=None):
    data=json.dumps(body).encode() if body is not None else None
    h={"Content-Type":"application/json"}
    if cookie: h["Cookie"]=cookie
    r=urllib.request.Request("http://127.0.0.1:8798"+path,data=data,method=method,headers=h)
    try:
        with urllib.request.urlopen(r,timeout=10) as resp:
            return resp.status,json.loads(resp.read()),resp.headers.get("Set-Cookie","")
    except urllib.error.HTTPError as e:
        return e.code,json.loads(e.read()),""
def login(email):
    s,d,_=req("POST","/api/auth/email/request",{"email":email})
    code=d["data"]["dev_code"]
    s,d,ck=req("POST","/api/auth/email/verify",{"email":email,"code":code})
    return ck.split(";")[0],d["data"]["human"]
checks=[]
def ck(name,cond):
    checks.append((name,bool(cond))); print(name,"PASS" if cond else "FAIL")
try:
    for _ in range(50):
        try:
            s,d,_=req("GET","/api/health"); break
        except Exception: time.sleep(.3)
    # seed submissions as guest + user
    user_ck,user=login("user@test.local")
    s,d,_=req("POST","/api/jiuxu/demands",{"title":"待核需求","q1":"a1","q2":"痛点X","q3":"c3","contact_name":"小明","client_token":"i1"})
    ck("demand-pending",d["data"]["status"]=="待核实")
    s,d,_=req("POST","/api/jiuxu/demands",{"title":"用户需求","q1":"a","q2":"b","q3":"c","real_happened":True,"confirmer":"主编","verifiable":"逐条清单","contact_name":"用户甲","client_token":"i2"},user_ck)
    ck("demand立单",d["data"]["status"]=="已立单")
    s,d,_=req("POST","/api/jiuxu/action-cards",{"encounter":"一朵花","found":"邻居","want":"种花","change":"开心","invite_state":"发"},user_ck)
    ck("card",d["data"]["total"]==1)
    s,d,_=req("POST","/api/wall/notes",{"title":"留言题","body":"留言内容Y"},user_ck)
    ck("wall-post",s in (200,201))
    # public desensitize
    s,d,_=req("GET","/api/jiuxu/demands")
    ck("public-demands-desensitized",all("q2" not in x and "contact_name" not in x for x in d["data"]["items"]))
    s,d,_=req("GET","/api/jiuxu/tasks"); tid=d["data"]["items"][0]["id"]
    ck("public-tasks-desensitized",all(k not in d["data"]["items"][0] for k in ("requester","assignee","acceptance","material_scope","created_by")))
    # advance permission
    s,d,_=req("POST",f"/api/jiuxu/tasks/{tid}/advance",{"action":"next"})
    ck("advance-anon-401",s==401)
    other_ck,other=login("other@test.local")
    s,d,_=req("POST",f"/api/jiuxu/tasks/{tid}/advance",{"action":"next"},other_ck)
    ck("advance-nonparty-403",s==403)
    s,d,_=req("POST",f"/api/jiuxu/tasks/{tid}/advance",{"action":"next"},user_ck)
    ck("advance-party-ok",s==200)
    # admin inbox auth
    s,d,_=req("GET","/api/admin/inbox/summary")
    ck("inbox-anon-401",s==401)
    s,d,_=req("GET","/api/admin/inbox/summary",cookie=user_ck)
    ck("inbox-nonadmin-403",s==403)
    boss_ck,boss=login("boss@test.local")
    ck("boss-master",boss.get("role")=="master" or boss.get("effective_role")=="master")
    s,d,_=req("GET","/api/admin/inbox/summary",cookie=boss_ck)
    ck("summary",s==200 and d["data"]["demands_pending"]==1 and d["data"]["tasks_open"]>=1 and d["data"]["pending_total"]>=2)
    s,d,_=req("GET","/api/admin/stats",cookie=boss_ck)
    ck("stats-inbox","inbox" in d["data"] and d["data"]["inbox"]["demands_pending"]==1)
    s,d,_=req("GET","/api/admin/inbox/demands?q=%E7%97%9B%E7%82%B9X",cookie=boss_ck)
    # search is on title/code/contact/confirmer; full list instead
    s,d,_=req("GET","/api/admin/inbox/demands?limit=1&offset=0",cookie=boss_ck)
    ck("demands-page",d["data"]["total"]==2 and len(d["data"]["items"])==1)
    s,d,_=req("GET","/api/admin/inbox/demands?status=%E5%BE%85%E6%A0%B8%E5%AE%9E",cookie=boss_ck)
    item=d["data"]["items"][0]
    ck("demand-full-fields",item["q1"]=="a1" and item["q2"]=="痛点X" and item["contact_name"]=="小明" and "client_token" not in item)
    did=item["id"]
    s,d,_=req("PATCH",f"/api/admin/inbox/demands/{did}",{"status":"已指派","assignee":"某人"},boss_ck)
    ck("bad-transition",s==400)
    s,d,_=req("PATCH",f"/api/admin/inbox/demands/{did}",{"status":"已立单"},boss_ck)
    ck("demand-立单-creates-task",s==200 and d["data"]["demand"]["task_id"])
    s,d,_=req("PATCH",f"/api/admin/inbox/demands/{did}",{"status":"已指派"},boss_ck)
    ck("assign-needs-assignee",s==400)
    s,d,_=req("PATCH",f"/api/admin/inbox/demands/{did}",{"status":"已指派","assignee":"承接甲"},boss_ck)
    ck("assign-ok",s==200 and d["data"]["demand"]["assignee"]=="承接甲")
    s,d,_=req("GET","/api/admin/inbox/tasks?q=%E5%BE%85%E6%A0%B8%E9%9C%80%E6%B1%82",cookie=boss_ck)
    ck("admin-tasks-full",d["data"]["total"]==1 and "acceptance" in d["data"]["items"][0])
    s,d,_=req("GET","/api/admin/inbox/action-cards?q=%E4%B8%80%E6%9C%B5%E8%8A%B1",cookie=boss_ck)
    ck("cards-list",d["data"]["total"]==1 and d["data"]["items"][0]["found"]=="邻居")
    cid=d["data"]["items"][0]["id"]
    s,d,_=req("GET","/api/admin/inbox/wall?q=%E7%95%99%E8%A8%80%E5%86%85%E5%AE%B9Y",cookie=boss_ck)
    ck("wall-list-search",d["data"]["total"]==1)
    wid=d["data"]["items"][0]["id"]
    s,d,_=req("DELETE",f"/api/admin/inbox/wall/{wid}",{},boss_ck); ck("wall-del",s==200)
    s,d,_=req("GET","/api/admin/inbox/wall?q=%E7%95%99%E8%A8%80%E5%86%85%E5%AE%B9Y",cookie=boss_ck); ck("wall-del-hidden",d["data"]["total"]==0)
    s,d,_=req("POST",f"/api/admin/inbox/wall/{wid}/restore",{},boss_ck); ck("wall-restore",s==200)
    s,d,_=req("DELETE",f"/api/admin/inbox/action-cards/{cid}",{},boss_ck); ck("card-del",s==200)
    s,d,_=req("PATCH",f"/api/admin/inbox/demands/{did}",{"status":"已关闭"},boss_ck); ck("demand-close",s==200)
    s,d,_=req("DELETE",f"/api/admin/inbox/demands/{did}",{},boss_ck); ck("demand-del",s==200)
    # admin can advance any task + revoke
    s,d,_=req("POST",f"/api/jiuxu/tasks/{tid}/advance",{"action":"revoke"},boss_ck)
    ck("admin-revoke",s==200 and d["data"]["status"]=="已撤权停办")
    # frontend presence
    html=urllib.request.urlopen("http://127.0.0.1:8798/").read().decode()
    ck("index-versions","app.js?v=41-inbox" in html and "jiuxu.js?v=4-inbox" in html)
    js=urllib.request.urlopen("http://127.0.0.1:8798/js/app.js").read().decode()
    ck("inbox-ui","收件箱" in js and "renderAdminInbox" in js and "inbox/summary" in js)
    print(f"TOTAL {sum(c for _,c in checks)}/{len(checks)}")
finally:
    proc.terminate()
