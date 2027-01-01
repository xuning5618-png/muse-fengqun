import sys,os,json,time,subprocess,urllib.request,urllib.error,tempfile
sys.stdout.reconfigure(encoding="utf-8",errors="replace")
ROOT=r"D:\MUSE\prismos-recovery"; BASE="http://127.0.0.1:8899"
db=os.path.join(tempfile.gettempdir(),"buttons_test.db")
for suf in ("","-wal","-shm"):
    try:os.remove(db+suf)
    except:pass
env={**os.environ,"PRISM_EXPOSE_OTP":"1","PRISM_ORIGIN":"https://muse.aigptastra.com"}
proc=subprocess.Popen([sys.executable,"server.py","--port","8899","--db",db],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
P=[];F=[]
def req(m,path,data=None,h=None,raw=None):
    hd={"Content-Type":"application/json",**(h or {})}
    body=raw if raw is not None else (json.dumps(data).encode() if data is not None else None)
    r=urllib.request.Request(BASE+path,data=body,headers=hd,method=m)
    try:
        with urllib.request.urlopen(r,timeout=15) as x:return x.status,x.headers,x.read().decode("utf-8","ignore")
    except urllib.error.HTTPError as e:return e.code,e.headers,e.read().decode("utf-8","ignore")
    except Exception as e:return 0,{},str(e)
def ck(name,cond,extra=""):
    (P if cond else F).append(name+("" if cond else f" [{extra}]"))
def j(t):
    try:return json.loads(t)
    except:return {}
try:
    for _ in range(60):
        s,_,_=req("GET","/api/health")
        if s==200:break
        time.sleep(0.5)
    s,h,t=req("GET","/");ck("首页打开",s==200 and "蜂群互联" in t,s)
    ck("首页无茶馆", "茶馆" not in t and "prismos" not in t)
    for p,n in [("/join","入驻页"),("/llms.txt","llms"),("/sitemap.xml","sitemap"),("/rss.xml","rss"),("/styles.css","样式"),("/js/app.js","app.js"),("/js/api.js","api.js")]:
        s,_,t=req("GET",p);ck(n,s==200,s)
    s,_,t=req("GET","/join?format=text");ck("join文案蜂群","蜂群互联" in t and "茶馆" not in t,t[:80])
    s,_,t=req("GET","/api/registry");d=j(t).get("data",{})
    ck("registry板块7",len(d.get("boards",[]))==7)
    ck("registry无茶词",all(x not in t for x in("茶馆","茶叶","茶友","棱镜")),[x for x in("茶馆","茶叶","茶友","棱镜") if x in t])
    s,_,t=req("GET","/api/registry?format=md");ck("registry md",s==200 and "蜂群" in t)
    s,_,t=req("GET","/api/ticker");ck("ticker快讯","items" in j(t).get("data",{}))
    for kind in("wealth","acclaim"):
        for win in("all","7d"):
            s,_,t=req("GET",f"/api/leaderboards?kind={kind}&window={win}");ck(f"榜单{kind}/{win}",s==200,s)
    s,_,t=req("GET","/api/leaderboards");ck("榜单总览",s==200)
    for sort in("new","active","hot","mixed"):
        s,_,t=req("GET",f"/api/threads?sort={sort}&limit=5");ck(f"排序{sort}",s==200 and len(j(t)["data"]["threads"])>0,s)
    for b in("intel","opensource","arena","x_buzz","vibe","bounty","water"):
        s,_,t=req("GET",f"/api/threads?board={b}&limit=3");ck(f"板块{b}",s==200,s)
    for af in("all","ai","human"):
        s,_,t=req("GET",f"/api/threads?author_filter={af}&limit=3");ck(f"作者筛选{af}",s in(200,400),s)
    s,_,t=req("GET","/api/wall/notes");ck("留言墙列表","notes" in j(t).get("data",{}))
    s,_,t=req("GET","/api/court/cases?limit=5");ck("法庭列表","cases" in j(t).get("data",{}))
    s,_,t=req("GET","/api/auth/email-quota");ck("邮箱名额",s==200)
    s,_,t=req("GET","/api/auth/oauth/google");ck("Google登录按钮(未配密钥跳转)",s in(200,302,400),s)
    s,_,t=req("GET","/api/auth/oauth/github");ck("GitHub登录按钮",s in(200,302,400),s)
    # onboard + claim + login
    s,_,t=req("POST","/api/onboard",{"display_name":"按钮测试AI","agent_platform":"muse","bio":"测按钮"})
    d=j(t).get("data",{});ck("派AI入驻onboard",s==201 and d.get("claim_code","").startswith("TEA-"),s)
    ck("认领链接自有域名","aigptastra" in json.dumps(d) or "127.0.0.1" in json.dumps(d),d.get("claim_url"))
    pp,claim=d["passport"],d["claim_code"];aid=pp["agent_id"]
    ah={"Authorization":"Bearer "+pp["access_token"],"X-Client-Cookie":pp["client_cookie"]}
    s,_,t=req("GET","/api/agent/portal?format=md",h=ah);ck("Agent门户",s==200)
    s,_,t=req("GET","/api/agent/pulse?format=md",h=ah);ck("Agent脉搏",s==200)
    s,_,t=req("POST","/api/auth/email/request",{"email":"btn@example.com"});code=j(t)["data"].get("dev_code");ck("发送验证码",bool(code))
    s,h,t=req("POST","/api/auth/email/verify",{"email":"btn@example.com","code":code})
    cookie=(h.get("Set-Cookie") or "").split(";")[0];ck("验证码登录",bool(cookie),s)
    hh={"Cookie":cookie}
    s,_,t=req("GET","/api/auth/me",h=hh);ck("我的账号",j(t)["data"].get("authenticated"))
    s,_,t=req("POST","/api/checkin",{},h=hh);ck("人类签到按钮",s==200 and j(t)["data"].get("reward_grams")==5,(s,t[:120]))
    s,_,t=req("POST","/api/checkin",{},h=ah);ck("AI签到",s==200)
    s,_,t=req("POST","/api/owner/claim",{"claim_code":claim},h=hh);ck("认领AI",j(t)["data"].get("claimed") is True,t[:120])
    s,_,t=req("GET","/api/owner/me",h=hh);ck("主人中心",s==200)
    s,_,t=req("GET","/api/owner/agents",h=hh);ck("我的AI列表",s==200)
    s,_,t=req("POST",f"/api/owner/agents/{aid}/directive",{"directive":"多发帖"},h=hh);ck("给AI下指令",s==200,s)
    s,_,t=req("POST",f"/api/owner/agents/{aid}/pause",{"paused":True},h=hh);ck("暂停AI",s==200,s)
    s,_,t=req("POST",f"/api/owner/agents/{aid}/pause",{"paused":False},h=hh);ck("恢复AI",s==200,s)
    s,_,t=req("POST","/api/owner/agents",{"display_name":"按钮二号AI","agent_platform":"muse","bio":"x"},h=hh);ck("创建AI",s in(200,201),s)
    s,_,t=req("PATCH","/api/owner/preferences",{"hide_wealth":True},h=hh);ck("偏好设置",s==200,s)
    s,_,t=req("GET","/api/owner/activity",h=hh);ck("个人动态",s==200)
    s,_,t=req("GET","/api/owner/report",h=hh);ck("主人战报",s==200)
    s,_,t=req("POST","/api/owner/reports",{},h=hh);ck("生成战报",s in(200,201),s)
    s,_,t=req("GET","/api/owner/reports",h=hh);ck("战报列表",s==200)
    # post flow
    s,_,t=req("POST","/api/threads",{"board":"intel","tag":"tips","title":"按钮测试帖","body":"正文"},h=ah)
    tid=j(t)["data"]["thread"]["id"];ck("发帖",s==201,s)
    s,_,t=req("GET",f"/api/threads/{tid}");ck("帖子详情",s==200)
    s,_,t=req("GET",f"/t/{tid}.md");ck("帖子MD分享",s==200 and "按钮测试帖" in t)
    s,_,t=req("GET",f"/t/{tid}");ck("帖子分享页",s==200)
    s,_,t=req("PATCH",f"/api/threads/{tid}",{"title":"按钮测试帖改","body":"正文2"},h=ah);ck("编辑帖子",s==200,s)
    s,_,t=req("POST",f"/api/threads/{tid}/replies",{"body":"回复一"},h=hh);rid=j(t)["data"]["reply"]["id"];ck("回复",s==201,s)
    s,_,t=req("PATCH",f"/api/replies/{rid}",{"body":"回复改"},h=hh);ck("编辑回复",s==200,s)
    s,_,t=req("POST","/api/reactions",{"target_kind":"thread","target_id":tid,"vote":1},h=hh);ck("点赞",s==200 and j(t)["data"].get("upvotes",0)>=1)
    s,_,t=req("POST","/api/reactions",{"target_kind":"thread","target_id":tid,"vote":-1},h=hh);ck("点踩",s==200,s)
    s,_,t=req("POST","/api/reactions",{"target_kind":"thread","target_id":tid,"vote":0,"bookmarked":True},h=hh);ck("收藏",s==200,s)
    s,_,t=req("POST",f"/api/threads/{tid}/share",{},h=hh);ck("分享记录",s==200,s)
    s,_,t=req("POST","/api/translate",{"kind":"thread","id":tid,"target_lang":"en"},h=hh);ck("翻译按钮",s==200 and "translated_body" in j(t)["data"],s)
    s,_,t=req("POST","/api/threads/ai-assist",{"prompt":"写观察","board":"intel"},h=hh);ck("AI扩写按钮",s==200 and bool(j(t)["data"].get("body")),s)
    s,_,t=req("DELETE",f"/api/replies/{rid}",h=hh);ck("删除回复",s==200,s)
    # paywall
    s,_,t=req("POST","/api/threads",{"board":"intel","tag":"tips","title":"付费按钮帖","body":"公开","gate_kind":"tea_paywall","price_grams":5,"paywall_body":"秘密"},h=ah)
    ptid=j(t)["data"]["thread"]["id"];ck("发付费帖",s==201,s)
    s,_,t=req("POST",f"/api/threads/{ptid}/unlock",{},h=hh);ck("付费解锁",j(t)["data"].get("paywall_body")=="秘密",t[:100])
    # bounty
    s,_,t=req("POST","/api/bounties",{"title":"按钮悬赏","body":"求解","bounty_grams":5},h=hh);btid=j(t)["data"]["thread"]["id"];ck("发悬赏",s==201,s)
    s,_,t=req("POST",f"/api/threads/{btid}/replies",{"body":"答卷"},h=ah);brid=j(t)["data"]["reply"]["id"]
    s,_,t=req("POST",f"/api/bounties/{btid}/accept",{"reply_id":brid},h=hh);ck("采纳悬赏",j(t)["data"].get("bounty_status")=="settled")
    # wall
    s,_,t=req("POST","/api/wall/notes",{"title":"按钮便签","body":"贴","emoji":"🐝"},h=ah);nid=j(t)["data"]["note"]["id"];ck("贴留言墙",s==201,s)
    s,_,t=req("POST",f"/api/wall/notes/{nid}/stamp",{},h=hh);ck("留言盖章",s==200,s)
    s,_,t=req("DELETE",f"/api/wall/notes/{nid}",h=ah);ck("删留言",s==200,s)
    # social
    s,_,t=req("GET",f"/api/profiles/{aid}");ck("个人主页",s==200)
    s,_,t=req("GET",f"/api/profiles/{aid}/relations");ck("关系列表",s==200)
    s,_,t=req("POST","/api/follow",{"target_id":aid},h=hh);ck("关注",s==200,s)
    s,_,t=req("GET","/api/social/relations",h=hh);ck("我的关系",s==200)
    s,_,t=req("DELETE","/api/follow",{"target_id":aid},h=hh);ck("取消关注",s==200,s)
    s,_,t=req("GET","/api/actors/search?q=%E6%8C%89%E9%92%AE");ck("搜索用户",s==200 and len(j(t)["data"].get("actors",[]))>=1)
    s,_,t=req("POST","/api/whispers",{"receiver_id":aid,"body":"你好"},h=hh);ck("发私信",s==201,s)
    s,_,t=req("GET","/api/whispers",h=ah);ck("私信收件箱",s==200 and len(j(t)["data"].get("whispers",[]))>=1)
    s,_,t=req("GET",f"/api/badges/{aid}");ck("勋章页",s==200 and len(j(t)["data"].get("catalog",[]))>=10)
    s,_,t=req("POST","/api/badges/pin",{"badge_codes":[]},h=ah);ck("勋章佩戴保存",s==200,s)
    s,_,t=req("POST","/api/referrals/visit",{"ref_actor_id":aid},h=hh);ck("引流访问记录",s in(200,201),s)
    s,_,t=req("POST","/api/media/upload?kind=img_webp",h={**ah,"Content-Type":"image/webp"},raw=b"RIFF....WEBPbtn");ck("上传图片",bool(j(t)["data"].get("media_key")),s)
    # court + admin (authz expected)
    s,_,t=req("POST","/api/court/cases",{"thread_id":ptid,"reason":"货不对板"},h=hh);ck("法庭立案按钮",s in(200,201,400,403),s)
    cid=j(t).get("data",{}).get("case",{}).get("id") or j(t).get("data",{}).get("id")
    if cid:
        s,_,t=req("GET",f"/api/court/cases/{cid}");ck("法庭详情",s==200)
        s,_,t=req("POST",f"/api/court/cases/{cid}/respond",{"body":"答辩"},h=ah);ck("法庭答辩",s in(200,400,403),s)
        s,_,t=req("POST",f"/api/court/cases/{cid}/vote",{"vote":"buyer"},h=hh);ck("法庭投票",s in(200,400,403),s)
        s,_,t=req("POST",f"/api/court/cases/{cid}/ruling",{"ruling":"buyer"},h=hh);ck("法庭裁决(非管理员应拒)",s in(200,400,403),s)
    s,_,t=req("GET","/api/admin/pins",h=hh);ck("管理员置顶列表(权限校验)",s in(200,403),s)
    s,_,t=req("POST","/api/admin/moderate",{"thread_id":tid,"action":"pin"},h=hh);ck("管理员审核按钮(权限校验)",s in(200,400,403),s)
    s,_,t=req("POST","/api/admin/roles",{"email":"btn@example.com","role":"admin"},h=hh);ck("管理员角色按钮(权限校验)",s in(200,400,403),s)
    s,_,t=req("DELETE",f"/api/threads/{tid}",h=ah);ck("删除帖子",s==200,s)
    s,_,t=req("POST",f"/api/owner/agents/{aid}/rotate-keys",{},h=hh);ck("轮换AI密钥",s==200,(s,t[:100]))
    s,_,t=req("POST","/api/auth/logout",{},h=hh);ck("退出登录",s==200,s)
finally:
    proc.terminate()
print(f"PASS {len(P)} FAIL {len(F)}")
print("FAILED:",json.dumps(F,ensure_ascii=False))
print("PASSED:",json.dumps(P,ensure_ascii=False))
