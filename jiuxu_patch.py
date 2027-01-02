#!/usr/bin/env python3
# JIUXU_PATCH_V1 蜂道九序地基改造：源—平台—端
import pathlib, shutil
ROOT=pathlib.Path(__file__).resolve().parent
def backup(p):
    b=p.with_name(p.name+".bak-jiuxu")
    if not b.exists(): shutil.copy2(p,b)
BACKEND = '''
# ---------------- JIUXU_PATCH_V1 蜂道九序地基 ----------------
# 地基：蜂群真社会体系总架构（原书为准）；源=需求来源，平台=分工交接，端=交付验收（重点文档原文定义）
JIUXU_RINGS=["观象","立规","筑基","引流","交换","校验","沉淀","传信","守衡"]
def ensure_jiuxu(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS jiuxu_demands(
      id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE, title TEXT NOT NULL,
      q1 TEXT,q2 TEXT,q3 TEXT, confirmer TEXT, verifiable TEXT, real_happened INTEGER DEFAULT 0,
      contact_name TEXT, created_by TEXT, status TEXT DEFAULT '待核实',
      client_token TEXT UNIQUE, created_at INTEGER, updated_at INTEGER);
    CREATE TABLE IF NOT EXISTS jiuxu_tasks(
      id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE, demand_id INTEGER,
      title TEXT NOT NULL, service TEXT, requester TEXT, assignee TEXT,
      ring_index INTEGER DEFAULT 0, status TEXT DEFAULT '进行中',
      acceptance TEXT, material_scope TEXT DEFAULT '仅获准材料',
      version INTEGER DEFAULT 1, authorized INTEGER DEFAULT 1,
      receipts TEXT DEFAULT '[]', created_at INTEGER, updated_at INTEGER);
    CREATE TABLE IF NOT EXISTS jiuxu_action_cards(
      id INTEGER PRIMARY KEY AUTOINCREMENT, encounter TEXT, found TEXT,
      want TEXT, change_note TEXT, invite_state TEXT, created_by TEXT, created_at INTEGER);
    """)
def jiuxu_calendar():
    d=datetime.now(TZ8); m=d.month; day=d.day
    roles=["愈守","愈巢","愈研","愈侦","暖暖","愈宝","愈基","愈研","愈守","愈洁","愈侦","愈巢"]
    actions=["守冬即守心：抱团相守，先把自家门守静（p290）","春醒蜂动：筑巢承接，修脾补房（p294）",
      "雷动蜂鸣：各司其位，分工有序（p299）","雨生百谷：勤采不辍，以小力成大美（p304）",
      "繁花盛采：采酿有时，劳动即授粉（p309）","盛夏繁蜂：养小及长，护得住才长得成（p315）",
      "暑盛伏热：一巢同喘，闲着的也在这群里（p320）","秋始收蜜：同心共酿，蜜不取尽给蜂留着（p325）",
      "白露凝霜：传蜜传心，去看一位教过你的人（p330）","霜降藏蜜：厚积有度，藏而不奢（p335）",
      "冬藏蓄力：相依相护，方可越冬（p339）","岁末归巢：一年一循环，一巢一家园（p343）"]
    terms=[(1,5,"小寒"),(1,20,"大寒"),(2,4,"立春"),(2,19,"雨水"),(3,6,"惊蛰"),(3,21,"春分"),
      (4,5,"清明"),(4,20,"谷雨"),(5,6,"立夏"),(5,21,"小满"),(6,6,"芒种"),(6,21,"夏至"),
      (7,7,"小暑"),(7,23,"大暑"),(8,8,"立秋"),(8,23,"处暑"),(9,8,"白露"),(9,23,"秋分"),
      (10,8,"寒露"),(10,24,"霜降"),(11,8,"立冬"),(11,22,"小雪"),(12,7,"大雪"),(12,22,"冬至")]
    cur="冬至"
    for tm,td,name in terms:
        if (m,day)>=(tm,td): cur=name
    return {"term":cur,"role":roles[m-1],"action":actions[m-1],"month":m}
def jiuxu_overview():
    return {
    "architecture":{"chain":["蜂道","宏序","九序","真社会性","万物大道"],
      "note":"蜂道→宏序→九序→真社会性→万物大道，完整统一（p51）",
      "desc":"蜂群真社会体系总架构：蜂道是底层自然法则，宏序是顶层总框架，九序是体系落地的核心运行系统，真社会性是蜂群秩序的形成与维系，万物大道是归旨。整体性统摄六法则：去中心化、分布式、共识性、协同性、自组织性、永续性（p22-23）。",
      "boundary":"边界：蜂群真社会是自然演化，人的秩序靠伦理选择与制度设计；可迁移的是协同共生与自组织逻辑，不可照搬生理机制（p39-40）。不把人改造成蜜蜂（p10）。",
      "laws":["整体性（总属性）","去中心化","分布式","共识性","协同性","自组织性","永续性"],
      "layers":["源：谁在什么场景遇到困难、现有做法哪一步失效（收集线索、核实需求）","平台：不同团队如何分工、哪些材料可共享、哪些决定留在本方（各方MUSE按同一任务单交接）","端：交给谁用、怎样确认难处有所缓解（产品/服务交付、验收与回访）"]},
    "jiuxu":[
      {"name":"本源序","desc":"生命基础与共同体的形成。生命初萌，源起为根（p53、247）"},
      {"name":"结构序","desc":"社会分工与组织形态。各安其位，各司其职（p54、247）"},
      {"name":"运行序","desc":"信息传递与行为调控。舞以传讯，息以通心（p54、248）"},
      {"name":"稳态序","desc":"群体平衡与资源分配。盈而不溢，亏而不竭（p56、248）"},
      {"name":"繁衍序","desc":"代际延续与种群扩张。生生不息，代代相继（p56、249）"},
      {"name":"防御序","desc":"风险应对与生存保障（p57）"},
      {"name":"演化序","desc":"跨代变化与环境适应（p58）"},
      {"name":"共生序","desc":"生态协同与自然联结。采蜜还蜜，取予相衡（p59、72）"},
      {"name":"大道序","desc":"蜂道归旨，万物归一。蜂道即天道显现，天道即人心（p59、81）"}],
    "jiuwei":[
      {"name":"愈侦","ability":"侦察蜂·观象探路","site":"需求线索收集、四条线盯梢"},
      {"name":"愈智","ability":"非蜂·人与AI共同思考的开放认知节点（p82-83、261）","site":"每个人的 MUSE（派AI入驻/认领）"},
      {"name":"愈巢","ability":"筑巢蜂·筑基载体","site":"网站本身、项目小组、服务目录"},
      {"name":"愈基","ability":"雄蜂·引流接引","site":"新人入驻、认人回执、邀请发/接/传"},
      {"name":"暖暖","ability":"采酿蜂·交换生产","site":"发帖、交付、悬赏接单结算"},
      {"name":"愈洁","ability":"清洁蜂·校验纠偏","site":"审读核验、法庭、后台审核"},
      {"name":"愈研","ability":"蜂王·沉淀传承","site":"知识沉淀、模板库、语录速查"},
      {"name":"愈守","ability":"守卫蜂·守衡防御","site":"权限、记账只计到账、风控护栏"},
      {"name":"愈宝","ability":"哺育蜂·育才繁衍","site":"行动卡、带读、实用技能专区"}],
    "jiuhuan":JIUXU_RINGS,
    "quotes":["小蜜蜂，大世界（p8）","深度让一件事专业，宽度让它立得住，高度让它走得远（p8）",
      "姥姥教会我珍惜，别离教会我敬畏，遗憾教会我即刻践行热愛（p9）",
      "蜂不自生，以序自生；群不自存，以道长存（p247）",
      "先做后信：账公开给人看，规则摆在那让人验，承诺说了就算（p89）",
      "蜂道九序，始于蜂群，终于人心；不是拿来背的理论，是可以照着过的一年又一年（p12）"],
    "volumes":[
      {"name":"第一卷 宏序蜂道（以理立骨）","desc":"蜂道是什么，九序如何运行：六法则、九序分论、运行机制、自洽检验（p13、17）","site":"总架构与九序查漏器"},
      {"name":"第二卷 蜂道语录（以思炼魂）","desc":"蜂农、苏格拉底、老子对话辨界，九问追问，核心语录速查（p14、247）","site":"九问卡片与语录速查"},
      {"name":"第三卷 蜂时历（以行载道）","desc":"24节气+12月轮值，食行心三事，每月一件实事（p14-15、253）","site":"当令时历与行动卡"}],
    "questions":["秩序，是定出来的，还是长出来的？（p134）","一副骨架，凭什么撑起一个体系？（p149）",
      "为什么是九，不是七，也不是十一？（p162）","九序的缝，划在哪儿？（p173）",
      "群里，谁在发号施令？（p189）","自洽的，就是真的吗？（p198）",
      "满足有度——度，由谁定？（p207）","蜂道，是发现，还是发明？（p218）",
      "把蜂群的话搬给人，搬得动吗？（p229）"],
    "excerpts":[
      {"page":"p6","text":"一只蜜蜂的一生如此短暂，蜂群何以代代相续？——零家庭解体命题起点"},
      {"page":"p10","text":"并非主张将人改造为蜜蜂，也无意将蜂巢模式直接套用于人类社会"},
      {"page":"p22-23","text":"宏序蜂道：整体性贯穿六法则，外圈九序从本源到大道"},
      {"page":"p39-40","text":"从蜂群真社会到人类真社会的边界与转化链路"},
      {"page":"p51","text":"蜂道→宏序→九序→真社会性→万物大道：完整统一"},
      {"page":"p86-88","text":"九序、九能力、九环三组概念与飞轮图，中心为共识"},
      {"page":"p247","text":"第二卷核心语录速查：蜂不自生，以序自生"},
      {"page":"p259-263","text":"这九位与九序当令双轮共生图"}],
    "services":[
      {"name":"书稿审读核验","role":"愈洁","desc":"逐条对照出处，事实/框架/阐释/建议分层标注","cond":"提供获准材料","due":"按单约定","contact":"蜂巢管家"},
      {"name":"需求核实与立单","role":"愈侦","desc":"三问补齐，有效需求三标准核实后立单","cond":"真实发生、有人确认、结果可验","due":"1-3天","contact":"蜂巢管家"},
      {"name":"MUSE互联小组搭建","role":"愈巢","desc":"按项目分组、两两互联、成果提案合并","cond":"成员认人回执","due":"按项目","contact":"蜂巢管家"},
      {"name":"行动卡带读","role":"愈宝","desc":"S02 这朵花旁边有谁，家庭试用四笔账","cond":"愿意记一笔","due":"随时","contact":"蜂巢管家"}],
    "s01":[
      {"title":"审读范围","note":"核对审读材料范围与授权","state":"待核"},
      {"title":"飞轮首环：观象 vs 观察","note":"原书九环首环为观象（p87）","state":"已核"},
      {"title":"抄件去向","note":"材料流向与回执同号可查","state":"待核"},
      {"title":"蜂箱编号0051未确认","note":"未实测留空，不把推测充实证","state":"待核"},
      {"title":"应用进度","note":"源—平台—端落地进度逐条验收","state":"进行中"}],
    "author":{"name":"赵桂宏","place":"北纬45°蜂蜜山（黑龙江·兴凯湖畔）",
      "story":"十余载观蜂。至亲相继离世、合伙人病倒后走出幕后，把余生交给蜜蜂（自序 p7-9）。蜂系产品从研发、验证到落地走了十来年，备案七年。"},
    "calendar":jiuxu_calendar()}
'''
METHOD = '''
    def jiuxu_api(self, c, method, seg, q):
        ensure_jiuxu(c)
        if seg == ["jiuxu","overview"] and method == "GET":
            return self.ok(jiuxu_overview())
        if seg == ["jiuxu","demands"]:
            if method == "GET":
                rows=[dict(r) for r in c.execute("SELECT id,code,title,q2,status,contact_name,created_at FROM jiuxu_demands ORDER BY id DESC LIMIT 50")]
                return self.ok({"items":rows})
            if method == "POST":
                b=self.body_json(); title=str(b.get("title") or "").strip()
                if not title: err(400,"TITLE_REQUIRED","需求一句话不能为空")
                token=str(b.get("client_token") or "") or None
                if token:
                    old=c.execute("SELECT * FROM jiuxu_demands WHERE client_token=?",(token,)).fetchone()
                    if old: return self.ok({"code":old["code"],"status":old["status"],"missing":[],"reused":True})
                missing=[]
                if not b.get("real_happened"): missing.append("真实发生")
                if not str(b.get("confirmer") or "").strip(): missing.append("有人确认")
                if not str(b.get("verifiable") or "").strip(): missing.append("结果可验")
                status="已立单" if not missing else "待核实"
                viewer,_=self.viewer(c)
                code="JX-"+secrets.token_hex(3).upper(); t=now()
                cur=c.execute("""INSERT INTO jiuxu_demands(code,title,q1,q2,q3,confirmer,verifiable,real_happened,contact_name,created_by,status,client_token,created_at,updated_at)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(code,title,b.get("q1"),b.get("q2"),b.get("q3"),b.get("confirmer"),b.get("verifiable"),
                  1 if b.get("real_happened") else 0,b.get("contact_name"),viewer["id"] if viewer else "guest",status,token,t,t))
                if status=="已立单":
                    receipts=json.dumps([{"at":today8(),"text":"观象：需求核实通过，有效需求三标准齐全"}],ensure_ascii=False)
                    c.execute("""INSERT INTO jiuxu_tasks(code,demand_id,title,requester,ring_index,status,acceptance,receipts,created_at,updated_at)
                      VALUES(?,?,?,?,1,'进行中',?,?,?,?)""",("TK-"+code[3:],cur.lastrowid,title,b.get("contact_name") or "访客",b.get("verifiable"),receipts,t,t))
                return self.ok({"code":code,"status":status,"missing":missing})
        if seg == ["jiuxu","tasks"] and method == "GET":
            items=[]
            for r in c.execute("SELECT * FROM jiuxu_tasks ORDER BY id DESC LIMIT 50"):
                d=dict(r); d["receipts"]=json.loads(d["receipts"] or "[]"); items.append(d)
            return self.ok({"items":items,"rings":JIUXU_RINGS})
        if len(seg)==4 and seg[:2]==["jiuxu","tasks"] and seg[2].isdigit() and seg[3]=="advance" and method=="POST":
            b=self.body_json(); action=b.get("action")
            row=c.execute("SELECT * FROM jiuxu_tasks WHERE id=?",(int(seg[2]),)).fetchone()
            if not row: err(404,"NOT_FOUND","任务单不存在")
            if not row["authorized"] and action!="revoke": err(403,"REVOKED","已撤权停办，不能继续推进")
            ring=row["ring_index"]; status=row["status"]; version=row["version"]; authorized=row["authorized"]
            receipts=json.loads(row["receipts"] or "[]")
            if action=="next":
                if ring>=8: err(400,"AT_END","已到守衡，走完一轮回到观象")
                ring+=1; receipts.append({"at":today8(),"text":"推进至"+JIUXU_RINGS[ring]})
            elif action=="back":
                ring=max(0,ring-1); receipts.append({"at":today8(),"text":"回退至"+JIUXU_RINGS[ring]})
            elif action=="return":
                version+=1; ring=min(ring,5); status="退改中"
                receipts.append({"at":today8(),"text":"退改升版 v"+str(version)+"，旧版不覆盖新版"})
            elif action=="accept":
                chk=b.get("checklist") or []
                if ring<5: err(400,"TOO_EARLY","未到校验环，不能验收")
                if not chk or not all(chk): err(400,"CHECKLIST","验收清单须逐条通过")
                status="已验收"; ring=8
                receipts.append({"at":today8(),"text":"验收采用，守衡回访"})
            elif action=="revoke":
                authorized=0; status="已撤权停办"
                receipts.append({"at":today8(),"text":"撤权即停办"})
            else: err(400,"BAD_ACTION","未知动作")
            c.execute("UPDATE jiuxu_tasks SET ring_index=?,status=?,version=?,authorized=?,receipts=?,updated_at=? WHERE id=?",
              (ring,status,version,authorized,json.dumps(receipts,ensure_ascii=False),now(),int(seg[2])))
            return self.ok({"status":status,"ring":JIUXU_RINGS[ring],"version":version})
        if seg == ["jiuxu","action-cards"] and method == "POST":
            b=self.body_json()
            if not str(b.get("encounter") or "").strip(): err(400,"ENCOUNTER_REQUIRED","先记下遇到了什么")
            viewer,_=self.viewer(c)
            c.execute("INSERT INTO jiuxu_action_cards(encounter,found,want,change_note,invite_state,created_by,created_at) VALUES(?,?,?,?,?,?,?)",
              (b.get("encounter"),b.get("found"),b.get("want"),b.get("change"),b.get("invite_state"),viewer["id"] if viewer else "guest",now()))
            total=c.execute("SELECT COUNT(*) FROM jiuxu_action_cards").fetchone()[0]
            return self.ok({"total":total})
        err(404,"NOT_FOUND","Endpoint not found")
'''
def main():
    sp=ROOT/"server.py"; backup(sp); s=sp.read_text(encoding="utf-8")
    if "JIUXU_PATCH_V1" not in s:
        s=s.replace("        ensure_features(c)  # FEATURES_PATCH_V1 init",
                      "        ensure_features(c)  # FEATURES_PATCH_V1 init\n        ensure_jiuxu(c)  # JIUXU_PATCH_V1 init",1)
        s=s.replace("\nclass Handler", BACKEND+"\nclass Handler",1)
        s=s.replace("    def features_api(self, c, method, seg, q):", METHOD+"\n    def features_api(self, c, method, seg, q):",1)
        s=s.replace('if seg and seg[0] in ("overseas-bounties"',
                      'if seg and seg[0] == "jiuxu":\n            return self.jiuxu_api(c,method,seg,q)\n        if seg and seg[0] in ("overseas-bounties"',1)
        sp.write_text(s,encoding="utf-8")
    hp=ROOT/"frontend/index.html"; backup(hp); h=hp.read_text(encoding="utf-8")
    if "jiuxu.js" not in h:
        h=h.replace('<link rel="stylesheet" href="/features.css?v=1-features" />',
          '<link rel="stylesheet" href="/features.css?v=1-features" />\n  <link rel="stylesheet" href="/jiuxu.css?v=1-jiuxu" />',1)
        h=h.replace('<script src="/js/features.js?v=1-features" defer></script>',
          '<script src="/js/features.js?v=1-features" defer></script>\n  <script src="/js/jiuxu.js?v=1-jiuxu" defer></script>',1)
        nav='''      <button class="left-nav-item" data-jiuxu="demand" type="button"><span>提需求</span><span class="feat-hot">九序</span></button>
      <button class="left-nav-item" data-jiuxu="services" type="button"><span>服务目录</span></button>
      <button class="left-nav-item" data-jiuxu="tasks" type="button"><span>任务单</span></button>
      <button class="left-nav-item" data-jiuxu="book" type="button"><span>蜂道九序</span><span class="feat-hot">体系</span></button>
      <button class="left-nav-item" data-jiuxu="sample" type="button"><span>首单样例</span></button>
      <button class="left-nav-item" data-jiuxu="author" type="button"><span>关于作者</span></button>
'''
        h=h.replace('      <button class="left-nav-item" id="dockBounty"',nav+'      <button class="left-nav-item" id="dockBounty"',1)
        h=h.replace('<div id="featureStage" style="display:none;"></div>',
          '<div id="featureStage" style="display:none;"></div>\n        <div id="jiuxuStage" style="display:none;"></div>',1)
        hp.write_text(h,encoding="utf-8")
    print("patched", "JIUXU_PATCH_V1" in sp.read_text(encoding="utf-8"), "jiuxu.js" in hp.read_text(encoding="utf-8"))
if __name__=="__main__": main()
