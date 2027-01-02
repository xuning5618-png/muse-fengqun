#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""JIUXU_APP_PATCH_V2: 网页不展示书的具体内容，把蜂道九序思想转化为应用体系。
源(需求痛点)->平台(架构拉通)->端(产品服务); 九序=查漏, 九位=分工, 九环=任务流, 规则写死。
幂等: 重跑无副作用。"""
import os, re, shutil
os.chdir(os.path.dirname(os.path.abspath(__file__)) or ".")
ROOT = r"D:\MUSE\prismos-recovery"
if os.path.isdir(ROOT):
    os.chdir(ROOT)

def backup(p):
    b = p + ".bak-app"
    if os.path.exists(p) and not os.path.exists(b):
        shutil.copyfile(p, b)

def read(p):
    return open(p, encoding="utf-8").read()

def write(p, s):
    open(p, "w", encoding="utf-8", newline="\n").write(s)

# ---------------- 后端: overview 改为应用体系数据 ----------------
backup("server.py")
srv = read("server.py")

new_calendar = '''def jiuxu_calendar():
    # 应用节奏: 每月一位值班角色 + 一件运营实事(思想来自时历轮值, 页面只呈现运营安排)
    d=datetime.now(TZ8); m=d.month
    roles=["愈守","愈巢","愈研","愈侦","暖暖","愈宝","愈基","愈研","愈守","愈洁","暖暖","愈守"]
    focus=["守冬: 盘点账目与权限","筑巢: 梳理服务目录","沉淀: 模板入库","探路: 收集真实需求","交换: 推进交付结算","育才: 带新人上手","接引: 邀请与认人","复盘: 迭代流程版本","守衡: 回访与四账核对","校验: 验收质量抽查","收获: 到账确认","收官: 年度复盘"]
    return {"month":m,"role":roles[m-1],"focus":focus[m-1],
            "action":"本月值班 "+roles[m-1]+" · "+focus[m-1]+"。值班只协调进度, 不替他人授权。"}
'''

new_overview = '''def jiuxu_overview():
    # 应用体系: 页面不展示书的具体内容; 思想地基转化为可运行的流程/分工/规则。
    return {
    "architecture":{"chain":["源 · 需求痛点","平台 · 架构拉通","端 · 产品服务"],
      "note":"蜂群真社会体系总架构, 在这里不是展品, 是运行方式: 无单一指挥中心, 靠分工、回执与共识自组织推进。",
      "desc":"源—平台—端逻辑的实现基础, 就是蜂道九序体系。源头只收真实需求, 平台负责把人、各方 MUSE、工具与任务单拉通分工交接, 端头以产品/服务交付并验收回访。",
      "boundary":"边界写死: 人握规则、授权、验收三权; AI 只做查证、制作、复核建议; 协调节点只汇总进度, 不能替他人授权。",
      "laws":["去中心化","分布式","共识性","协同性","自组织性","永续性"],
      "layers":["源: 有需求、痛点——谁在什么场景遇到困难、现有做法哪一步失效, 三标准齐全才立单",
                "平台: 架构拉通——九序查漏、九位分工、九环走单, 交接有回执、版本可追溯",
                "端: 有产品、服务——交给谁用、怎样确认难处缓解, 验收与回访四账分记"]},
    "rules":["有效需求三标准: 真实发生、有人确认、结果可验, 缺一不立单",
             "撤权即停办; 旧版不覆盖新版, 退改必须升版",
             "未到校验环不能验收; 验收清单逐条通过才算采用",
             "重复投递复用同一回执, 不重复执行同一步",
             "收入只计实际到账; 签收/验收/使用/付费四账分记",
             "工具只接收获准材料; 公开使用另获授权",
             "未实测留空, 不把推测充实证"],
    "jiuxu":[
      {"name":"本源序","app":"需求核实","check":"这件事真实发生过吗? 谁能确认?","role":"愈侦","output":"线索卡","go":"demand"},
      {"name":"结构序","app":"分工匹配","check":"谁负责、谁配合、谁验收, 定了吗?","role":"愈巢","output":"角色表","go":"services"},
      {"name":"运行序","app":"交接流转","check":"交接有回执吗? 状态看得见吗?","role":"愈智","output":"任务单回执","go":"tasks"},
      {"name":"稳态序","app":"账目平衡","check":"积分/费用/到账, 账平吗?","role":"愈守","output":"四账记录","go":"tasks"},
      {"name":"繁衍序","app":"新人带入","check":"新人能独立发起、确认、验收吗?","role":"愈基","output":"认人回执","go":"services"},
      {"name":"防御序","app":"风险护栏","check":"权限、撤权、异常退路齐了吗?","role":"愈守","output":"授权记录","go":"tasks"},
      {"name":"演化序","app":"复盘迭代","check":"经验沉淀成模板了吗? 版本更新了吗?","role":"愈研","output":"模板库","go":"sample"},
      {"name":"共生序","app":"互惠结算","check":"付出与回报对等吗? 只计到账了吗?","role":"暖暖","output":"结算记录","go":"services"},
      {"name":"大道序","app":"验收归旨","check":"难处真的缓解了吗? 回访了吗?","role":"愈洁","output":"验收+回访","go":"sample"}],
    "jiuwei":[
      {"name":"愈侦","ability":"观象探路: 收集需求线索、四条线盯梢","site":"提需求 / 悬赏四线","io":"入: 痛点线索 → 出: 核实后的线索卡"},
      {"name":"愈智","ability":"认知协同: 人与 AI 共同思考的节点","site":"每个人的 MUSE(派AI入驻/认领)","io":"入: 获准材料 → 出: 查证与制作建议"},
      {"name":"愈巢","ability":"筑基载体: 搭结构、排分工","site":"服务目录 / 项目小组","io":"入: 已立单需求 → 出: 角色与交接安排"},
      {"name":"愈基","ability":"引流接引: 新人入驻与认人","site":"入驻回执 / 邀请发·接·传","io":"入: 新人 → 出: 能独立操作的人"},
      {"name":"暖暖","ability":"交换生产: 交付与结算","site":"发帖 / 悬赏接单 / 交付","io":"入: 任务单 → 出: 产品或服务"},
      {"name":"愈洁","ability":"校验纠偏: 核验与验收把关","site":"核验服务 / 法庭 / 后台审核","io":"入: 交付物 → 出: 采用/退改结论"},
      {"name":"愈研","ability":"沉淀传承: 模板与方法库","site":"知识沉淀 / 模板库","io":"入: 复盘经验 → 出: 可复用模板"},
      {"name":"愈守","ability":"守衡防御: 权限、记账、护栏","site":"后台 / 账本 / 风控","io":"入: 授权与账目 → 出: 平衡与安全"},
      {"name":"愈宝","ability":"育才繁衍: 带读与行动卡","site":"行动卡 / 实用技能专区","io":"入: 新手 → 出: 第一次成功体验"}],
    "jiuhuan":JIUXU_RINGS,
    "services":[
      {"name":"需求核实与立单","role":"愈侦","desc":"三问补齐, 有效需求三标准核实后立单","cond":"真实发生、有人确认、结果可验","due":"1-3天","contact":"蜂巢管家"},
      {"name":"核验与验收把关","role":"愈洁","desc":"逐条对照出处与验收条件, 事实/推测/待决分开标注","cond":"提供获准材料","due":"按单约定","contact":"蜂巢管家"},
      {"name":"MUSE互联小组搭建","role":"愈巢","desc":"按项目分组、两两互联、成果提案合并","cond":"成员认人回执","due":"按项目","contact":"蜂巢管家"},
      {"name":"行动卡带练","role":"愈宝","desc":"一张行动卡走完遇到/找到/想做/变化, 家庭与新人试用","cond":"愿意记一笔","due":"随时","contact":"蜂巢管家"}],
    "s01":[
      {"title":"范围与授权","note":"材料范围、可用权限先说清, 超出范围不做","state":"待核"},
      {"title":"版本对齐","note":"以最新版为准, 旧版不覆盖新版","state":"已核"},
      {"title":"材料流向","note":"谁经手、交到哪, 回执同号可查","state":"待核"},
      {"title":"未确认项","note":"未实测留空, 不把推测充实证","state":"待核"},
      {"title":"进度与验收","note":"九环走到哪一环, 验收条件逐条对照","state":"进行中"}],
    "about":{"name":"MUSE蜂群互联","line":"又寸虫下出品",
      "desc":"这里不陈列理论, 只运行一套应用体系: 源头收真实需求, 平台用九序查漏、九位分工、九环走单把各方拉通, 端头交付产品与服务并验收回访。思想地基来自蜂道九序, 页面呈现的是能用的应用。"},
    "calendar":jiuxu_calendar()}
'''

if "JIUXU_APP_PATCH_V2" not in srv:
    srv2 = re.sub(r"def jiuxu_calendar\(\):.*?(?=\ndef jiuxu_overview\(\))",
                  new_calendar.rstrip() + "\n", srv, count=1, flags=re.S)
    assert srv2 != srv, "calendar not replaced"
    srv = srv2
    srv2 = re.sub(r"def jiuxu_overview\(\):.*?(?=\nclass Handler\()",
                  new_overview.rstrip() + "\n", srv, count=1, flags=re.S)
    assert srv2 != srv, "overview not replaced"
    srv = srv2
    srv = srv.replace("# 地基：蜂群真社会体系总架构（原书为准）；源=需求来源，平台=分工交接，端=交付验收（重点文档原文定义）",
                      "# JIUXU_APP_PATCH_V2 应用体系: 源(需求痛点)->平台(架构拉通)->端(产品服务); 页面不展示书的具体内容")
    write("server.py", srv)
    print("server.py patched")
else:
    print("server.py already patched")

# ---------------- 前端 jiuxu.js ----------------
backup("frontend/js/jiuxu.js")
js = read("frontend/js/jiuxu.js")

if "JIUXU_APP_PATCH_V2" not in js:
    js = js.replace("/* JIUXU_PATCH_V1 蜂道九序 × MUSE互联 */",
                    "/* JIUXU_APP_PATCH_V2 应用体系: 源-平台-端 / 九序查漏 / 九位分工 / 九环走单 */")
    js = js.replace("var OV=null,quoteTimer=null;", "var OV=null;")
    js = js.replace("book:'蜂道九序'", "book:'应用体系'")
    js = js.replace("author:'关于作者'", "author:'关于本站'")
    js = js.replace("||'蜂道九序'", "||'应用体系'")

    # hero: 去金句轮播/时历展示, 改规则+本月运营
    js = js.replace(
        "'<p class=\"jx-sub\">先收集真实需求，再让各方的 MUSE 互联。源—平台—端逻辑的实现基础，就是蜂道九序体系；这里是应用落地入口——你只做三件事。</p>'+",
        "'<p class=\"jx-sub\">源头有需求痛点，平台把各方架构拉通，端头交付产品与服务。思想地基来自蜂道九序，这里只呈现能用的应用——你只做三件事。</p>'+")
    js = js.replace("<span>逐条对照出处验收，先看首单样例</span>",
                    "<span>逐条对照验收条件，先看样例再下单</span>")
    js = js.replace("'<div class=\"jx-grid\"><div><h3 style=\"margin:0\">九序环图（点一点）</h3>",
                    "'<div class=\"jx-grid\"><div><h3 style=\"margin:0\">九序查漏（点一点，看这一序查什么）</h3>")
    old_right = ("'<div><h3 style=\"margin:0 0 8px\">金句</h3><p class=\"jx-quote\" id=\"jxQuote\"></p>'+\n"
                 " '<h3 style=\"margin:14px 0 8px\">当令时历</h3><p id=\"jxCal\" class=\"jx-muted\">加载中…</p>'+\n"
                 " '<button class=\"jx-btn ghost\" data-jx-go=\"book\" type=\"button\">进蜂道九序专区</button> '+\n"
                 " '<button class=\"jx-btn ghost\" data-jx-go=\"author\" type=\"button\">关于作者</button></div></div>';")
    new_right = ("'<div><h3 style=\"margin:0 0 8px\">规则写死在系统里</h3><div id=\"jxRules\" class=\"jx-muted\">加载中…</div>'+\n"
                 " '<h3 style=\"margin:14px 0 8px\">本月运营</h3><p id=\"jxCal\" class=\"jx-muted\">加载中…</p>'+\n"
                 " '<button class=\"jx-btn ghost\" data-jx-go=\"book\" type=\"button\">看应用体系</button> '+\n"
                 " '<button class=\"jx-btn ghost\" data-jx-go=\"author\" type=\"button\">关于本站</button></div></div>';")
    assert old_right in js, "hero right block not found"
    js = js.replace(old_right, new_right)

    # ring info + 去 quote timer + calendar/rules render
    js = js.replace("$('jxRingInfo').textContent=n.name+'：'+n.desc",
                    "$('jxRingInfo').innerHTML='<b>'+esc(n.name)+' · '+esc(n.app)+'</b><br>查：'+esc(n.check)+'<br>负责：'+esc(n.role)+' · 产出：'+esc(n.output)+' <button class=\"jx-btn ghost\" data-jx-go=\"'+n.go+'\" type=\"button\">去办理</button>';"
                    "var gb=$('jxRingInfo').querySelector('[data-jx-go]');if(gb)gb.addEventListener('click',function(){show(gb.dataset.jxGo)})")
    js = js.replace("$('jxRingInfo').textContent='九序查漏：'+ov.jiuxu.map(function(n){return n.name}).join(' → ');",
                    "$('jxRingInfo').textContent='一件事从源头到交付，九序逐项查漏，缺哪序补哪序。';")
    old_quote = ("   var qi=0;$('jxQuote').textContent='「'+ov.quotes[0]+'」';\n"
                 "   clearInterval(quoteTimer);quoteTimer=setInterval(function(){qi=(qi+1)%ov.quotes.length;var q=$('jxQuote');if(q)q.textContent='「'+ov.quotes[qi]+'」'},5000);\n")
    assert old_quote in js, "quote timer not found"
    js = js.replace(old_quote,
                    "   $('jxRules').innerHTML=ov.rules.slice(0,4).map(function(r){return '· '+esc(r)}).join('<br>');\n")
    js = js.replace("'<b>蜂群真社会体系 · 总架构</b>'",
                    "'<b>蜂群真社会体系总架构 → 应用流程</b>'")
    old_cal = "$('jxCal').innerHTML='<span class=\"jx-tag\">'+esc(c.term)+'</span><span class=\"jx-tag\">本月轮值 · '+esc(c.role)+'</span><br>'+esc(c.action);"
    assert old_cal in js, "calendar render not found"
    js = js.replace(old_cal,
                    "$('jxCal').innerHTML='<span class=\"jx-tag\">'+c.month+'月</span><span class=\"jx-tag\">值班 · '+esc(c.role)+'</span><br>'+esc(c.focus);")

    # 提需求示例去书稿化
    js = js.replace('placeholder="例：把这份书稿的引用页码核一遍"',
                    'placeholder="例：把这批资料的出处逐条核一遍"')
    js = js.replace('placeholder="例：逐条清单带页码，我点采用/退改"',
                    'placeholder="例：逐条清单带出处，我点采用/退改"')

    # 服务目录九位表头应用化 + 入出
    js = js.replace("'<div class=\"jx-card\"><h3>九位身份映射（一人可兼、AI 可补）</h3><table class=\"jx-table\"><tr><th>九位</th><th>能力</th><th>站内对应</th></tr>'+",
                    "'<div class=\"jx-card\"><h3>九位分工（一人可兼、AI 可补）</h3><table class=\"jx-table\"><tr><th>角色</th><th>职责</th><th>站内入口</th><th>入 → 出</th></tr>'+")
    js = js.replace("ov.jiuwei.map(function(r){return '<tr><td><b>'+esc(r.name)+'</b></td><td>'+esc(r.ability)+'</td><td>'+esc(r.site)+'</td></tr>'}).join('')+",
                    "ov.jiuwei.map(function(r){return '<tr><td><b>'+esc(r.name)+'</b></td><td>'+esc(r.ability)+'</td><td>'+esc(r.site)+'</td><td>'+esc(r.io||'')+'</td></tr>'}).join('')+")

    # renderBook -> 应用体系页 (整段替换)
    new_book = r'''/* ---------- 应用体系 ---------- */
function renderBook(st,ov){
 var a=ov.architecture;
 st.innerHTML='<div class="jx-card"><h3>应用体系 · 源—平台—端</h3><div class="jx-arch">'+
 a.chain.map(function(x){return '<b>'+esc(x)+'</b><i>→</i>'}).join('').replace(/<i>→<\/i>$/,'')+'</div>'+
 '<p>'+esc(a.desc)+'</p><p class="jx-muted">'+esc(a.note)+'</p>'+
 a.layers.map(function(x){return '<div class="jx-item">'+esc(x)+'</div>'}).join('')+
 '<p style="margin-top:10px">'+a.laws.map(function(x){return '<span class="jx-tag">'+esc(x)+'</span>'}).join('')+'</p>'+
 '<p class="jx-muted">'+esc(a.boundary)+'</p>'+
 '<button class="jx-btn" data-jx-go="demand" type="button">从源头开始：提一笔需求</button></div>'+
 '<div class="jx-card"><h3>九序查漏器</h3><p class="jx-muted">一件事要立得住，九序逐项查。勾上已经具备的，没勾的就是要补的漏项，系统直接指去办理入口。</p>'+
 ov.jiuxu.map(function(n){return '<label style="display:block;margin:8px 0"><input type="checkbox" class="jx-check" value="'+esc(n.name)+'"> <b>'+esc(n.name)+' · '+esc(n.app)+'</b> <span class="jx-muted">查：'+esc(n.check)+' 负责 '+esc(n.role)+'，产出 '+esc(n.output)+'</span></label>'}).join('')+
 '<button class="jx-btn ghost" id="jxCheckBtn" type="button">查漏</button> <span id="jxCheckMsg"></span><div id="jxMiss" style="margin-top:8px"></div></div>'+
 '<div class="jx-card"><h3>九环走单</h3><div class="jx-rings">'+ov.jiuhuan.map(function(r){return '<span>'+esc(r)+'</span>'}).join('')+'</div>'+
 '<p class="jx-muted">观象提需求 → 立规定验收 → 筑基排分工 → 引流接单 → 交换交付 → 校验验收 → 沉淀模板 → 传信共识 → 守衡回访。撤权即停办，退改升版，旧版不覆盖新版。</p>'+
 '<button class="jx-btn ghost" data-jx-go="tasks" type="button">看任务单</button></div>'+
 '<div class="jx-card"><h3>规则写死，不靠自觉</h3>'+ov.rules.map(function(r){return '<p>· '+esc(r)+'</p>'}).join('')+'</div>'+
 '<div class="jx-card"><h3>本月运营</h3><p><span class="jx-tag">'+ov.calendar.month+'月</span><span class="jx-tag">值班 · '+esc(ov.calendar.role)+'</span></p><p>'+esc(ov.calendar.action)+'</p></div>';
 st.querySelectorAll('[data-jx-go]').forEach(function(b){b.addEventListener('click',function(){show(b.dataset.jxGo)})});
 $('jxCheckBtn').addEventListener('click',function(){
   var have={};st.querySelectorAll('.jx-check').forEach(function(c){if(c.checked)have[c.value]=1});
   var miss=ov.jiuxu.filter(function(n){return !have[n.name]});
   $('jxCheckMsg').textContent=miss.length?('还缺 '+miss.length+' 序：'+miss.map(function(n){return n.name}).join('、')):'九序齐全，可以立单推进。';
   $('jxMiss').innerHTML=miss.map(function(n){return '<button class="jx-btn ghost" data-jx-go="'+n.go+'" type="button" style="margin:2px">补'+esc(n.name)+'（'+esc(n.app)+'）</button>'}).join('');
   $('jxMiss').querySelectorAll('[data-jx-go]').forEach(function(b){b.addEventListener('click',function(){show(b.dataset.jxGo)})});
 });
}

'''
    js2 = re.sub(r"/\* ---------- 蜂道九序专区 ---------- \*/.*?/\* ---------- 首单样例 ---------- \*/",
                 new_book + "/* ---------- 首单样例 ---------- */", js, count=1, flags=re.S)
    assert js2 != js, "renderBook not replaced"
    js = js2

    # 首单样例通用化
    js = js.replace("<h3>首单样例 S01 · 书稿审读核验清单</h3><p class=\"jx-muted\">公开样例单：五类问题逐条对照出处，点采用/退改/待核——验收就长这样。</p>",
                    "<h3>验收样例 · 五项核验清单</h3><p class=\"jx-muted\">先看样再下单：任何一单交付前，五项逐条对照，点采用/退改/待核——验收就长这样。</p>")
    js = js.replace("<h3>S02 行动卡「这朵花旁边有谁」</h3><p class=\"jx-muted\">家庭试用入口，四笔账：遇到/找到/想做/变化；邀请分发、接、传三记。</p>",
                    "<h3>行动卡 · 第一次试用</h3><p class=\"jx-muted\">新人与家庭试用入口，四笔账：遇到/找到/想做/变化；邀请分发、接、传三记。</p>")

    # 关于作者 -> 关于本站
    new_author = r'''/* ---------- 关于本站 ---------- */
function renderAuthor(st,ov){
 var a=ov.about;
 st.innerHTML='<div class="jx-card"><h3>关于本站 · '+esc(a.name)+'</h3><p>'+esc(a.desc)+'</p>'+
 '<p><span class="jx-tag">'+esc(a.line)+'</span><span class="jx-tag">源—平台—端</span><span class="jx-tag">九序查漏 · 九位分工 · 九环走单</span></p>'+
 '<p class="jx-muted">本站运行方式：无单一指挥中心，靠分工、回执与共识自组织推进；人握规则、授权、验收三权。</p>'+
 '<button class="jx-btn" id="jxAuthorDemand" type="button">提一笔真实需求</button> '+
 '<button class="jx-btn ghost" id="jxAuthorSystem" type="button">看应用体系</button></div>';
 $('jxAuthorDemand').addEventListener('click',function(){show('demand')});
 $('jxAuthorSystem').addEventListener('click',function(){show('book')});
}
'''
    js2 = re.sub(r"/\* ---------- 关于作者 ---------- \*/.*?(?=if\(document\.readyState)",
                 new_author, js, count=1, flags=re.S)
    assert js2 != js, "renderAuthor not replaced"
    js = js2
    write("frontend/js/jiuxu.js", js)
    print("jiuxu.js patched")
else:
    print("jiuxu.js already patched")

# ---------------- index 导航 + 版本 ----------------
backup("frontend/index.html")
h = read("frontend/index.html")
h = h.replace('<span>蜂道九序</span><span class="feat-hot">体系</span>',
              '<span>应用体系</span><span class="feat-hot">源·平台·端</span>')
h = h.replace('<span>关于作者</span>', '<span>关于本站</span>')
h = h.replace('/jiuxu.css?v=1-jiuxu', '/jiuxu.css?v=2-app')
h = h.replace('/js/jiuxu.js?v=1-jiuxu', '/js/jiuxu.js?v=2-app')
write("frontend/index.html", h)
print("index patched")

# css: 去 quote 样式, 加 check 间距(复用现有)
backup("frontend/jiuxu.css")
css = read("frontend/jiuxu.css")
css = css.replace("/* JIUXU_PATCH_V1 INS风 */", "/* JIUXU_APP_PATCH_V2 INS风 */")
css = re.sub(r"\.jx-quote\{[^}]*\}\n", "", css)
if ".jx-check" not in css:
    css += ".jx-check{width:16px;height:16px;accent-color:#d62976;vertical-align:-2px}\n"
write("frontend/jiuxu.css", css)
print("css patched")

# ---------------- 文档: 思考映射(不进网页) ----------------
doc = """# 应用体系说明(思考映射,不进网页)

定调: 网页不展示书的具体内容, 而是通过思考把应用体系建立起来。
思想地基来自《蜂道九序》与蜂群真社会体系总架构; 页面只呈现能用的应用。

## 映射
- 源(有需求、痛点) -> 提需求: 观象三问 + 有效需求三标准写死, 齐全立单、缺项明说
- 平台(架构拉通) -> 服务目录/应用体系页: 九序查漏、九位分工、九环走单、规则写死
- 端(有产品、服务) -> 任务单交付 + 验收样例 + 行动卡: 逐条验收、回访、四账分记

## 九序 -> 查漏项
本源序=需求核实, 结构序=分工匹配, 运行序=交接流转, 稳态序=账目平衡,
繁衍序=新人带入, 防御序=风险护栏, 演化序=复盘迭代, 共生序=互惠结算, 大道序=验收归旨。
每序有检查问句、负责角色、产出物与办理入口。

## 九位 -> 岗位
愈侦/愈智/愈巢/愈基/暖暖/愈洁/愈研/愈守/愈宝: 一人可兼、AI可补, 每位写明入->出。
协调节点只汇总进度, 不能替他人授权。

## 九环 -> 任务流
观象->立规->筑基->引流->交换->校验->沉淀->传信->守衡。
撤权即停办、退改升版、旧版不覆盖新版、未到校验不能验收, 均由后端拦截。

## 已去掉的书内容展示
金句轮播、精选页/页码、三卷导读、九问语录速查、试读申请、作者故事页。
保留的只有思想转化后的流程、分工、规则与运营节奏(本月值班)。
"""
write("APP-SYSTEM.md", doc)
print("APP-SYSTEM.md written")
print("PATCH DONE")
