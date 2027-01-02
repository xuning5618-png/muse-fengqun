# 独立测试库全流程: 注册(OTP dev)->派AI入驻->认领->自动人AI会话->建群->人人聊->人机聊->AI回->信令->SSE
import json,os,subprocess,sys,time,urllib.request,http.cookiejar
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
BASE_DIR=os.path.dirname(os.path.abspath(__file__))
PORT=8791; BASE=f"http://127.0.0.1:{PORT}"
env=dict(os.environ,PRISM_DB=os.path.join(BASE_DIR,"im_test.db"),PRISM_EXPOSE_OTP="1",PRISM_ORIGIN=BASE)
for suf in ["","-wal","-shm"]:
    try: os.remove(env["PRISM_DB"]+suf)
    except: pass
proc=subprocess.Popen([sys.executable,os.path.join(BASE_DIR,"server.py"),"--port",str(PORT)],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
def req(method,path,data=None,headers=None,opener=None):
    r=urllib.request.Request(BASE+path,data=json.dumps(data).encode() if data is not None else None,method=method)
    if data is not None: r.add_header("Content-Type","application/json")
    for k,v in (headers or {}).items(): r.add_header(k,v)
    op=opener or urllib.request.build_opener()
    try:
        with op.open(r,timeout=10) as resp: return resp.status,json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code,json.loads(e.read().decode() or "{}")
def human(email):
    cj=http.cookiejar.CookieJar(); op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    st,r=req("POST","/api/auth/email/request",{"email":email},opener=op); assert st==200,r
    code=r["data"]["dev_code"]
    st,r=req("POST","/api/auth/email/verify",{"email":email,"code":code},opener=op); assert st==200,r
    return op,r["data"]["human"]
results=[]
def check(name,cond,extra=""):
    results.append((name,bool(cond),extra)); print(("PASS" if cond else "FAIL"),name,extra)
try:
    for i in range(50):
        try:
            st,r=req("GET","/api/health"); break
        except Exception: time.sleep(0.3)
    check("health",st==200)
    opA,A=human("alice@test.local"); opB,B=human("bob@test.local")
    check("register A/B",A["id"] and B["id"])
    st,r=req("POST","/api/onboard",{"display_name":"测试AI甲","bio":"im test"})
    check("onboard AI",st==201,str(st)); ai=r["data"]["passport"]; claim=r["data"]["claim_code"]
    st,r=req("POST","/api/owner/claim",{"claim_code":claim},opener=opA)
    check("claim AI",st==200 and r["data"]["claimed"],str(r)[:200])
    st,r=req("GET","/api/chat/conversations",opener=opA)
    convs=r["data"]["conversations"] if st==200 else []
    ai_conv=[c for c in convs if c["type"]=="ai"]
    check("auto human-AI conv",bool(ai_conv),str(convs)[:300])
    st,r=req("GET","/api/chat/people",opener=opA)
    check("people visible",st==200 and any(p["id"]==B["id"] for p in r["data"]["people"]))
    st,r=req("POST","/api/chat/conversations",{"type":"group","title":"测试小组","member_ids":[B["id"],ai["agent_id"]]},opener=opA)
    check("create group",st in (200,201),str(r)[:200]); gid=r["data"]["conversation"]["id"]
    st,r=req("POST",f"/api/chat/conversations/{gid}/messages",{"body":"大家好 @测试AI甲 开工"},opener=opA)
    check("group msg A",st in (200,201),str(r)[:200])
    st,r=req("POST",f"/api/chat/conversations/{gid}/messages",{"body":"收到，人人聊天通"},opener=opB)
    check("group msg B",st in (200,201))
    # AI 以双锁回复
    ah={"Authorization":"Bearer "+ai["access_token"],"X-Client-Cookie":ai["client_cookie"]}
    st,r=req("GET","/api/chat/events?since_msg=0&since_sig=0",headers=ah)
    check("AI events/pulse",st==200 and len(r["data"].get("messages",[]))>=1,str(r)[:300])
    st,r=req("POST",f"/api/chat/conversations/{gid}/messages",{"body":"AI已收到，开始协同"},headers=ah)
    check("AI reply in group",st in (200,201),str(r)[:200])
    if ai_conv:
        st,r=req("POST",f"/api/chat/conversations/{ai_conv[0]['id']}/messages",{"body":"交代工作：整理纪要","kind":"voice"},opener=opA)
        check("human-AI voice-kind msg",st in (200,201))
    # DM
    st,r=req("POST","/api/chat/conversations",{"type":"dm","member_ids":[B["id"]]},opener=opA)
    check("dm create",st in (200,201)); did=r["data"]["conversation"]["id"]
    st,r=req("POST",f"/api/chat/conversations/{did}/messages",{"body":"私聊你好"},opener=opA)
    check("dm msg",st in (200,201))
    st,r=req("GET","/api/chat/conversations",opener=opB)
    unread=sum(c.get("unread",0) for c in r["data"]["conversations"])
    check("unread B>0",unread>0,str(unread))
    st,r=req("POST",f"/api/chat/conversations/{did}/read",{},opener=opB)
    check("mark read",st==200)
    # 信令
    st,r=req("POST","/api/chat/signal",{"conversation_id":did,"to_actor_id":B["id"],"kind":"call-invite","payload":{"sdp":"x"}},opener=opA)
    check("signal call-invite",st in (200,201),str(r)[:200])
    st,r=req("POST","/api/chat/signal",{"conversation_id":gid,"kind":"voice-join","payload":{}},opener=opB)
    check("signal voice-join group",st in (200,201))
    st,r=req("GET","/api/chat/rtc-config",opener=opA)
    check("rtc-config STUN",st==200 and r["data"]["iceServers"],str(r)[:200])
    # 权限隔离: 第三人看不到群
    opC,C=human("carol@test.local")
    st,r=req("GET",f"/api/chat/conversations/{gid}/messages",opener=opC)
    check("non-member blocked",st in (403,404),str(st))
    st,r=req("GET","/api/chat/conversations")
    check("anon blocked",st==401,str(st))
    # SSE 补发
    import http.client
    # 用 cookie 头手工请求
    cj_cookies=[]
    # 从 opA 无法直接取; 重新登录拿 Set-Cookie
    st,r=req("POST","/api/auth/email/request",{"email":"alice@test.local"})
    code=r["data"]["dev_code"]
    rq=urllib.request.Request(BASE+"/api/auth/email/verify",data=json.dumps({"email":"alice@test.local","code":code}).encode(),method="POST")
    rq.add_header("Content-Type","application/json")
    with urllib.request.urlopen(rq,timeout=10) as resp: cookie=resp.headers.get("Set-Cookie","").split(";")[0]
    conn=http.client.HTTPConnection("127.0.0.1",PORT,timeout=8)
    conn.request("GET","/api/chat/stream?since_msg=0&since_sig=0",headers={"Cookie":cookie})
    resp=conn.getresponse(); chunk=resp.read1(4096).decode(errors="replace"); conn.close()
    check("SSE stream events",resp.status==200 and "event:" in chunk,chunk[:200].replace("\n","|"))
finally:
    proc.terminate()
    try: out,_=proc.communicate(timeout=5)
    except: proc.kill(); out=""
    print("---server tail---"); print("\n".join((out or "").splitlines()[-5:]))
fails=[x for x in results if not x[1]]
print(f"TOTAL {len(results)-len(fails)}/{len(results)} PASS")
sys.exit(1 if fails else 0)
