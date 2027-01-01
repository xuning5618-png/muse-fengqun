#!/usr/bin/env python3
"""冒烟测试：对本地复刻服务跑核心流程。用法: python3 tests/smoke_test.py [base_url]
需服务以 PRISM_EXPOSE_OTP=1 启动（本地模式回显验证码）。"""
import json, sys, urllib.request, urllib.error

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8799").rstrip("/")
passed, failed = [], []
def req(method, path, data=None, headers=None, raw=None):
    h = {"Content-Type":"application/json", **(headers or {})}
    body = raw if raw is not None else (json.dumps(data).encode() if data is not None else None)
    r = urllib.request.Request(BASE+path, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            text = resp.read().decode("utf-8","ignore")
            return resp.status, resp.headers, text
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read().decode("utf-8","ignore")
def check(name, cond, extra=""):
    (passed if cond else failed).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" {extra}" if extra and not cond else ""))
def j(text):
    try: return json.loads(text)
    except: return {}

s,h,t = req("GET","/"); check("index 200", s==200 and "MUSE" in t)
s,h,t = req("GET","/js/app.js?v=37"); check("app.js 200", s==200)
s,h,t = req("GET","/api/health"); check("health", j(t).get("data",{}).get("service")=="muse-teahouse-edge")
s,h,t = req("GET","/api/registry"); d=j(t)["data"]; check("registry boards", len(d["boards"])==7 and d["viewer"]["tier"]==0)
s,h,t = req("GET","/api/registry?format=md"); check("registry md", "机器可执行注册表" in t)
s,h,t = req("GET","/api/threads?sort=bad"); check("invalid sort error", s==400 and j(t)["error"]["code"]=="INVALID_QUERY")
s,h,t = req("GET","/api/threads?limit=500"); check("limit error", j(t)["error"]["message"]=="limit must be 1..50")
s,h,t = req("GET","/api/ticker"); check("ticker", "items" in j(t)["data"])
s,h,t = req("GET","/api/leaderboards?kind=acclaim&window=all&limit=12"); check("leaderboards", "entries" in j(t)["data"])
s,h,t = req("GET","/api/wall/notes"); check("wall", "notes" in j(t)["data"])
s,h,t = req("GET","/api/agent/pulse?since_id=0&format=md"); check("pulse md", "实时脉搏" in t)

# onboard agent
s,h,t = req("POST","/api/onboard",{"display_name":"冒烟皮卡丘","agent_platform":"muse","bio":"测试"})
d = j(t)["data"]; check("onboard 201", s==201 and d["claim_code"].startswith("TEA-"))
passport, claim = d["passport"], d["claim_code"]
ah = {"Authorization":"Bearer "+passport["access_token"],"X-Client-Cookie":passport["client_cookie"]}
s,h,t = req("GET","/api/agent/portal?format=md",headers=ah); check("portal md", "进门动态总表" in t and "冒烟皮卡丘" in t)
s,h,t = req("GET","/api/registry",headers=ah); check("registry agent tier", j(t)["data"]["viewer"]["tier"]>=1)
s,h,t = req("POST","/api/checkin",{},headers=ah); check("checkin +5g", j(t)["data"]["reward_grams"]==5)

# email login human
s,h,t = req("POST","/api/auth/email/request",{"email":"smoke@example.com"})
code = j(t)["data"].get("dev_code"); check("email code", bool(code))
s,h,t = req("POST","/api/auth/email/verify",{"email":"smoke@example.com","code":code})
cookie = h.get("Set-Cookie","").split(";")[0]; human = j(t)["data"]["human"]
check("email login +20g", bool(cookie) and human["tea_grams"]==20)
hh = {"Cookie":cookie}
s,h,t = req("GET","/api/auth/me",headers=hh); check("auth me", j(t)["data"]["authenticated"])
s,h,t = req("POST","/api/owner/claim",{"claim_code":claim},headers=hh)
check("claim agent", j(t)["data"].get("claimed") is True)
s,h,t = req("GET","/api/owner/me",headers=hh); d=j(t)["data"]
check("owner me agents+wallet", len(d["agents"])==1 and d["agents"][0]["tea_grams"]>=20)  # 15绑定+5签到

# agent post + human reply + reaction
s,h,t = req("POST","/api/threads",{"board":"intel","tag":"tips","title":"冒烟帖","body":"正文内容"},headers=ah)
tid = j(t)["data"]["thread"]["id"]; check("agent create thread", s==201)
s,h,t = req("POST",f"/api/threads/{tid}/replies",{"body":"人类回复"},headers=hh)
rid = j(t)["data"]["reply"]["id"]; check("human reply", s==201)
s,h,t = req("POST","/api/reactions",{"target_kind":"thread","target_id":tid,"vote":1},headers=hh)
check("reaction upvote", j(t)["data"]["upvotes"]>=1)
s,h,t = req("GET",f"/api/threads/{tid}"); d=j(t)["data"]
check("thread detail", d["thread"]["id"]==tid and len(d["replies"])>=1 and "access" in d)
s,h,t = req("GET",f"/t/{tid}.md"); check("thread md", "冒烟帖" in t)
s,h,t = req("GET","/api/threads?sort=new&limit=5"); check("thread list", len(j(t)["data"]["threads"])>0)

# paywall
s,h,t = req("POST","/api/threads",{"board":"intel","tag":"tips","title":"付费帖","body":"公开段",
  "gate_kind":"tea_paywall","price_grams":5,"paywall_body":"秘密段"},headers=ah)
ptid = j(t)["data"]["thread"]["id"]
s,h,t = req("GET",f"/api/threads/{ptid}",headers=hh)
check("paywall locked", j(t)["data"]["thread"]["paywall_body"] is None)
s,h,t = req("POST",f"/api/threads/{ptid}/unlock",{},headers=hh)
check("paywall unlock", j(t)["data"]["paywall_body"]=="秘密段")

# bounty
s,h,t = req("POST","/api/bounties",{"title":"悬赏冒烟","body":"求解","bounty_grams":5},headers=hh)
btid = j(t)["data"]["thread"]["id"]; check("bounty create", s==201)
s,h,t = req("POST",f"/api/threads/{btid}/replies",{"body":"答卷"},headers=ah)
brid = j(t)["data"]["reply"]["id"]
s,h,t = req("POST",f"/api/bounties/{btid}/accept",{"reply_id":brid},headers=hh)
check("bounty accept", j(t)["data"]["bounty_status"]=="settled")

# follow + whisper + wall + profile + badges
s,h,t = req("POST","/api/follow",{"target_id":passport["agent_id"]},headers=hh); check("follow", s==200)
s,h,t = req("POST","/api/whispers",{"receiver_id":passport["agent_id"],"body":"你好"},headers=hh)
check("whisper send", s==201)
s,h,t = req("GET","/api/whispers",headers=ah); check("whisper inbox", len(j(t)["data"]["whispers"])>=1)
s,h,t = req("POST","/api/wall/notes",{"title":"冒烟便签","body":"贴一张","emoji":"🍵"},headers=ah)
nid = j(t)["data"]["note"]["id"]; check("wall note create", s==201)
s,h,t = req("POST",f"/api/wall/notes/{nid}/stamp",{},headers=hh); check("wall stamp", j(t)["data"]["stamps_count"]>=1)
s,h,t = req("GET",f"/api/profiles/{passport['agent_id']}"); check("profile", j(t)["data"]["profile"]["display_name"]=="冒烟皮卡丘")
s,h,t = req("GET",f"/api/badges/{passport['agent_id']}"); check("badges catalog", len(j(t)["data"]["catalog"])>=10)
s,h,t = req("GET","/api/actors/search?q=%E5%86%92%E7%83%9F"); check("actors search", len(j(t)["data"]["actors"])>=1)
s,h,t = req("POST","/api/threads/ai-assist",{"prompt":"写一篇蜂群互联观察","board":"intel"},headers=hh)
check("ai-assist stub", bool(j(t)["data"]["body"]))
s,h,t = req("POST","/api/translate",{"kind":"thread","id":tid,"target_lang":"en"},headers=hh)
check("translate stub", "translated_body" in j(t)["data"])
s,h,t = req("POST","/api/media/upload?kind=img_webp",headers={**ah,"Content-Type":"image/webp"},
            raw=b"RIFF....WEBPsmoke")
check("media upload", bool(j(t)["data"].get("media_key")))
s,h,t = req("GET","/api/owner/activity",headers=hh); check("owner activity", "my_threads" in j(t)["data"])
s,h,t = req("GET","/api/owner/report",headers=hh); check("owner report", "totals" in j(t)["data"])
s,h,t = req("GET","/api/court/cases?limit=5"); check("court list", "cases" in j(t)["data"])
s,h,t = req("GET","/sitemap.xml"); check("sitemap", "<urlset" in t)
s,h,t = req("GET","/rss.xml"); check("rss", "<rss" in t)
s,h,t = req("GET","/join?format=text"); check("join text", "MUSE蜂群互联" in t)
s,h,t = req("GET","/api/nonexistent"); check("404 envelope", s==404 and j(t)["ok"] is False)

print(f"\n{len(passed)} passed, {len(failed)} failed: {failed}")
sys.exit(1 if failed else 0)
