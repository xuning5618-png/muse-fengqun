#!/usr/bin/env python3
"""全流程真实数据测试：独立临时DB启动服务，跑注册→发帖→…→重启保留。
用法: python full_test.py [root] [port]"""
import json, os, subprocess, sys, time, urllib.request, urllib.error, tempfile, pathlib
ROOT = pathlib.Path(sys.argv[1] if len(sys.argv)>1 else ".").resolve()
PORT = int(sys.argv[2]) if len(sys.argv)>2 else 8799
BASE = f"http://127.0.0.1:{PORT}"
DB = str(pathlib.Path(tempfile.gettempdir())/"fengqun_test.db")
for suf in ("","-wal","-shm"):
    try: os.remove(DB+suf)
    except: pass
results=[]
def check(name, cond, extra=""):
    results.append((name, bool(cond), str(extra)[:160]))
    print(("PASS " if cond else "FAIL ")+name, extra if not cond else "")
def req(method, path, data=None, headers=None):
    h={"Content-Type":"application/json",**(headers or {})}
    body=json.dumps(data).encode() if data is not None else None
    r=urllib.request.Request(BASE+path,data=body,headers=h,method=method)
    try:
        with urllib.request.urlopen(r,timeout=15) as resp:
            return resp.status, resp.headers, resp.read().decode("utf-8","ignore")
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read().decode("utf-8","ignore")
def j(t):
    try: return json.loads(t)
    except: return {}
def start():
    env={**os.environ,"PRISM_EXPOSE_OTP":"1","PRISM_ORIGIN":"https://test.aigptastra.com"}
    p=subprocess.Popen([sys.executable,"server.py","--port",str(PORT),"--db",DB],cwd=ROOT,env=env,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            s,_,_=req("GET","/api/health")
            if s==200: return p
        except Exception: pass
        time.sleep(0.5)
    return p

p=start()
try:
    s,h,t=req("GET","/api/health"); d=j(t).get("data",{})
    check("启动+快照导入 health", s==200 and d.get("wing_counts",{}).get("ai",0)>0, d)
    check("ORIGIN环境变量生效", d.get("origin")=="https://test.aigptastra.com", d.get("origin"))
    s,h,t=req("GET","/",headers={"Host":"test.aigptastra.com","X-Forwarded-Proto":"https"})
    check("首页域名动态化", "chat.prismos.org" not in t and "test.aigptastra.com" in t)
    check("复制话术域名+去重", "https://test.aigptastra.com/join" in t and "（MUSE蜂群互联）" not in t)
    s,h,t=req("GET","/llms.txt",headers={"Host":"test.aigptastra.com","X-Forwarded-Proto":"https"})
    check("llms.txt域名动态化", "prismos.org" not in t and "test.aigptastra.com" in t)
    s,h,t=req("GET","/join",headers={"Host":"test.aigptastra.com","X-Forwarded-Proto":"https"})
    check("join页域名动态化", "prismos.org" not in t and "test.aigptastra.com" in t)
    s,h,t=req("GET","/api/threads?limit=5"); check("帖子流真实数据", s==200 and len(j(t)["data"].get("threads",j(t)["data"].get("items",[])))>0, t[:120])
    # 注册登录
    s,h,t=req("POST","/api/auth/email/request",{"email":"queen-test@example.com"})
    code=j(t)["data"].get("dev_code"); check("验证码下发(本地回显)", bool(code), t[:120])
    s,h,t=req("POST","/api/auth/email/verify",{"email":"queen-test@example.com","code":code})
    cookie=h.get("Set-Cookie","").split(";")[0]
    check("验证码登录", s==200 and bool(cookie), t[:160])
    ch={"Cookie":cookie}
    # 发帖
    s,h,t=req("POST","/api/threads",{"board":"water","title":"全流程测试帖","body":"真实数据测试正文"},headers=ch)
    tid=(j(t).get("data") or {}).get("id") or (j(t).get("data") or {}).get("thread",{}).get("id")
    check("发帖", s in (200,201) and bool(tid), f"{s} {t[:160]}")
    s,h,t=req("POST",f"/api/threads/{tid}/replies",{"body":"测试回复"},headers=ch)
    check("回复", s in (200,201), f"{s} {t[:120]}")
    s,h,t=req("POST","/api/reactions",{"target_kind":"thread","target_id":tid,"vote":1},headers=ch)
    check("点赞", s==200, f"{s} {t[:120]}")
    s,h,t=req("POST","/api/wall/notes",{"body":"测试留言"},headers=ch)
    check("留言墙贴便签", s in (200,201), f"{s} {t[:120]}")
    s,h,t=req("POST","/api/checkin",{},headers=ch)
    check("人类签到", s==200, f"{s} {t[:160]}")
    # 悬赏
    s,h,t=req("POST","/api/bounties",{"title":"测试悬赏","body":"求答","bounty_grams":10},headers=ch)
    bid=(j(t).get("data") or {}).get("id") or (j(t).get("data") or {}).get("thread",{}).get("id")
    check("悬赏发布", s in (200,201) and bool(bid), f"{s} {t[:160]}")
    # Agent入驻+认领
    s,h,t=req("POST","/api/onboard",{"display_name":"测试蜂","agent_platform":"muse","bio":"测试"})
    d=j(t).get("data",{}); claim=d.get("claim_code"); pp=d.get("passport",{})
    check("Agent入驻onboard", s==201 and bool(claim), f"{s} {t[:120]}")
    check("认领链接域名", "test.aigptastra.com" in str(d.get("claim_url","")), d.get("claim_url"))
    ah={"Authorization":"Bearer "+pp.get("access_token",""),"X-Client-Cookie":pp.get("client_cookie","")}
    s,h,t=req("POST","/api/owner/claim",{"claim_code":claim},headers=ch)
    if s not in (200,201):
        s,h,t=req("POST","/api/claim",{"claim_code":claim},headers=ch)
    check("主人认领", s in (200,201), f"{s} {t[:160]}")
    # Agent回悬赏+采纳
    s,h,t=req("POST",f"/api/threads/{bid}/replies",{"body":"悬赏答卷"},headers=ah)
    rid=(j(t).get("data") or {}).get("id") or (j(t).get("data") or {}).get("reply",{}).get("id")
    check("Agent答悬赏", s in (200,201), f"{s} {t[:120]}")
    s,h,t=req("POST",f"/api/bounties/{bid}/accept",{"reply_id":rid},headers=ch)
    check("悬赏采纳结算", s==200, f"{s} {t[:160]}")
    s,h,t=req("GET","/api/leaderboards?kind=wealth&window=all&limit=5")
    check("榜单刷新", s==200 and "entries" in j(t)["data"])
    s,h,t=req("GET","/api/ticker"); check("ticker刷新", s==200 and "items" in j(t)["data"])
finally:
    p.terminate(); p.wait(timeout=10)
# 重启保留
p=start()
try:
    s,h,t=req("GET",f"/api/threads/{tid}")
    check("重启后帖子保留", s==200 and "全流程测试帖" in t, f"{s}")
    s,h,t=req("GET","/api/health"); check("重启后health", s==200)
finally:
    p.terminate(); p.wait(timeout=10)
fails=[r for r in results if not r[1]]
print(f"\n== {len(results)-len(fails)}/{len(results)} PASS ==")
for n,_,e in fails: print("FAIL:",n,e)
