/* JIUXU_APP_PATCH_V2 应用体系: 源-平台-端 / 九序查漏 / 九位分工 / 九环走单 */
(function(){
'use strict';
var $=function(id){return document.getElementById(id)};
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function api(path,payload){var o={credentials:'same-origin'};if(payload!==undefined){o.method='POST';o.headers={'Content-Type':'application/json'};o.body=JSON.stringify(payload)}return fetch('/api/'+path,o).then(function(r){return r.json().then(function(j){if(!r.ok||!j.ok)throw new Error((j.error&&j.error.message)||r.statusText);return j.data})})}
var OV=null;
function toast(m){var e=$('featToast');if(!e){e=document.createElement('div');e.id='featToast';e.className='feat-toast';document.body.appendChild(e)}e.textContent=m;e.style.display='block';clearTimeout(e._t);e._t=setTimeout(function(){e.style.display='none'},3400)}
function overview(){if(OV)return Promise.resolve(OV);return api('jiuxu/overview').then(function(d){OV=d;return d})}
var TITLES={demand:'提需求',services:'服务目录',tasks:'任务单',book:'应用体系',sample:'首单样例',author:'关于本站'};
function show(name){
 ['plazaStage','bountyStage','courtStage','consoleStage','featureStage'].forEach(function(id){if($(id))$(id).style.display='none'});
 var st=$('jiuxuStage');if(!st)return;st.style.display='block';
 if($('stageTitle'))$('stageTitle').textContent=TITLES[name]||'应用体系';
 document.querySelectorAll('[data-jiuxu]').forEach(function(b){b.classList.toggle('active',b.dataset.jiuxu===name)});
 document.querySelectorAll('[data-stage],[data-feature]').forEach(function(b){b.classList.remove('active')});
 window.scrollTo(0,0);
 overview().then(function(ov){
   if(name==='demand')renderDemand(st,ov);
   else if(name==='services')renderServices(st,ov);
   else if(name==='tasks')renderTasks(st,ov);
   else if(name==='book')renderBook(st,ov);
   else if(name==='sample')renderSample(st,ov);
   else renderAuthor(st,ov);
 }).catch(function(e){st.innerHTML='<div class="jx-card">加载失败：'+esc(e.message)+'</div>'});
}
function hide(){if($('jiuxuStage'))$('jiuxuStage').style.display='none';document.querySelectorAll('[data-jiuxu]').forEach(function(b){b.classList.remove('active')})}
document.querySelectorAll('[data-jiuxu]').forEach(function(b){b.addEventListener('click',function(){show(b.dataset.jiuxu)})});
document.querySelectorAll('[data-stage],[data-feature]').forEach(function(b){b.addEventListener('click',hide)});
if($('dockWhispers'))$('dockWhispers').addEventListener('click',hide);
if($('dockHome'))$('dockHome').addEventListener('click',hide);

/* ---------- 首页 hero ---------- */
function hero(){
 var plaza=$('plazaStage');if(!plaza||$('jxHero'))return;
 var d=document.createElement('section');d.id='jxHero';d.className='jx-hero';
 d.innerHTML='<h2><em>蜂道九序</em> × MUSE 互联</h2>'+
 '<p class="jx-sub">源头有需求痛点，平台把各方架构拉通，端头交付产品与服务。思想地基来自蜂道九序，这里只呈现能用的应用——你只做三件事。</p>'+
 '<div class="jx-steps">'+
 '<button class="jx-step" data-jx-go="demand" type="button"><b>① 提需求</b><span>说一笔真实需求，三问补齐，九序查漏</span></button>'+
 '<button class="jx-step" data-jx-go="tasks" type="button"><b>② 看交接</b><span>任务单九环进度，谁接、怎样交接一目了然</span></button>'+
 '<button class="jx-step" data-jx-go="sample" type="button"><b>③ 验结果</b><span>逐条对照验收条件，先看样例再下单</span></button></div>'+
 '<div class="jx-arch" id="jxArch"></div>'+'<div class="jx-grid"><div><h3 style="margin:0">九序查漏（点一点，看这一序查什么）</h3><div class="jx-ring" id="jxRing"></div><p id="jxRingInfo" class="jx-muted"></p></div>'+
 '<div><h3 style="margin:0 0 8px">规则写死在系统里</h3><div id="jxRules" class="jx-muted">加载中…</div>'+
 '<h3 style="margin:14px 0 8px">本月运营</h3><p id="jxCal" class="jx-muted">加载中…</p>'+
 '<button class="jx-btn ghost" data-jx-go="book" type="button">看应用体系</button> '+
 '<button class="jx-btn ghost" data-jx-go="author" type="button">关于本站</button></div></div>';
 plaza.insertBefore(d,plaza.firstChild);
 d.querySelectorAll('[data-jx-go]').forEach(function(b){b.addEventListener('click',function(){show(b.dataset.jxGo)})});
 overview().then(function(ov){
   var ring=$('jxRing');
   ov.jiuxu.forEach(function(n,i){
     var a=(i/9)*Math.PI*2-Math.PI/2,b=document.createElement('button');
     b.className='jx-node';b.type='button';b.textContent=n.name;
     b.style.left=(130+Math.cos(a)*98)+'px';b.style.top=(130+Math.sin(a)*98)+'px';
     b.addEventListener('click',function(){ring.querySelectorAll('.jx-node').forEach(function(x){x.classList.remove('on')});b.classList.add('on');$('jxRingInfo').innerHTML='<b>'+esc(n.name)+' · '+esc(n.app)+'</b><br>查：'+esc(n.check)+'<br>负责：'+esc(n.role)+' · 产出：'+esc(n.output)+' <button class="jx-btn ghost" data-jx-go="'+n.go+'" type="button">去办理</button>';var gb=$('jxRingInfo').querySelector('[data-jx-go]');if(gb)gb.addEventListener('click',function(){show(gb.dataset.jxGo)})});
     ring.appendChild(b);
   });
   $('jxRingInfo').textContent='一件事从源头到交付，九序逐项查漏，缺哪序补哪序。';
   $('jxRules').innerHTML=ov.rules.slice(0,4).map(function(r){return '· '+esc(r)}).join('<br>');
   var a=ov.architecture;$('jxArch').innerHTML='<b>蜂群真社会体系总架构 → 应用流程</b>'+a.chain.map(function(x){return '<i>→</i><b>'+esc(x)+'</b>'}).join('')+'<span class="jx-muted">'+esc(a.note)+'</span><div style="flex-basis:100%">'+a.layers.map(function(x){return '<span class="jx-tag">'+esc(x)+'</span>'}).join('')+'</div>';var c=ov.calendar;
   $('jxCal').innerHTML='<span class="jx-tag">'+c.month+'月</span><span class="jx-tag">值班 · '+esc(c.role)+'</span><br>'+esc(c.focus);
 }).catch(function(){});
}

/* ---------- 提需求 ---------- */
function renderDemand(st,ov){
 st.innerHTML='<div class="jx-card"><h3>提一笔需求（观象三问）</h3>'+
 '<p class="jx-muted">有效需求三标准写死在系统里：<b>真实发生、有人确认、结果可验</b>。三条齐全自动立单；缺哪条，系统明说缺哪条。</p>'+
 '<label class="jx-label">需求一句话</label><input class="jx-input" id="jxTitle" placeholder="例：把这批资料的出处逐条核一遍">'+
 '<label class="jx-label">最近一次怎么做的？</label><textarea class="jx-area" id="jxQ1"></textarea>'+
 '<label class="jx-label">最耽误哪一步？</label><textarea class="jx-area" id="jxQ2"></textarea>'+
 '<label class="jx-label">交给你什么就能继续？</label><textarea class="jx-area" id="jxQ3"></textarea>'+
 '<label class="jx-label">确认人（有人确认）</label><input class="jx-input" id="jxConfirmer" placeholder="谁能确认这笔需求是真的">'+
 '<label class="jx-label">结果怎么验（结果可验）</label><input class="jx-input" id="jxVerifiable" placeholder="例：逐条清单带出处，我点采用/退改">'+
 '<label><input type="checkbox" id="jxReal"> 这件事真实发生过（真实发生）</label><br><br>'+
 '<label class="jx-label">你的称呼</label><input class="jx-input" id="jxName" placeholder="访客可填称呼，登录后自动记名">'+
 '<button class="jx-btn" id="jxSubmit" type="button">提交需求</button> <span id="jxMsg" class="jx-muted"></span></div>'+
 '<div class="jx-card"><h3>线索墙（状态公开）</h3><div class="jx-list" id="jxDemands">加载中…</div></div>';
 function load(){api('jiuxu/demands').then(function(d){
   $('jxDemands').innerHTML=d.items.length?d.items.map(function(x){
     return '<div class="jx-item"><b>'+esc(x.title)+'</b> <span class="jx-tag">'+esc(x.status)+'</span><span class="jx-tag">'+esc(x.code)+'</span><div class="jx-muted">'+esc(x.q2||'')+'</div></div>'}).join(''):'暂无线索，第一笔由你来提。';
 }).catch(function(e){$('jxDemands').textContent=e.message})}
 load();
 $('jxSubmit').addEventListener('click',function(){
   var payload={title:$('jxTitle').value,q1:$('jxQ1').value,q2:$('jxQ2').value,q3:$('jxQ3').value,
     confirmer:$('jxConfirmer').value,verifiable:$('jxVerifiable').value,real_happened:$('jxReal').checked,
     contact_name:$('jxName').value,client_token:'web-'+Date.now()+'-'+Math.random().toString(36).slice(2)};
   api('jiuxu/demands',payload).then(function(d){
     $('jxMsg').textContent=d.status==='已立单'?('已立单 '+d.code+'，任务单已生成，去「任务单」看交接。'):('已收下 '+d.code+'，还缺：'+d.missing.join('、'));
     toast($('jxMsg').textContent);load();
   }).catch(function(e){toast(e.message)});
 });
}

/* ---------- 服务目录 ---------- */
function renderServices(st,ov){
 st.innerHTML='<div class="jx-card"><h3>服务目录（平台只做交接与记录）</h3><p class="jx-muted">点开即发委托。规则、授权、验收三权归人；AI 只做查证、制作、复核建议。</p><div class="jx-list">'+
 ov.services.map(function(s){return '<div class="jx-item"><b>'+esc(s.name)+'</b> <span class="jx-tag">'+esc(s.role)+'</span><div>'+esc(s.desc)+'</div><div class="jx-muted">条件：'+esc(s.cond)+' · 交期：'+esc(s.due)+' · 联系人：'+esc(s.contact)+'</div><button class="jx-btn ghost" data-svc="'+esc(s.name)+'" type="button">发委托</button></div>'}).join('')+
 '</div></div><div class="jx-card"><h3>九位身份映射（一人可兼、AI 可补）</h3><table class="jx-table"><tr><th>九位</th><th>能力</th><th>站内对应</th></tr>'+
 ov.jiuwei.map(function(r){return '<tr><td><b>'+esc(r.name)+'</b></td><td>'+esc(r.ability)+'</td><td>'+esc(r.site)+'</td><td>'+esc(r.io||'')+'</td></tr>'}).join('')+
 '</table><p class="jx-muted">协调节点 M0 只汇总进度，不能替他人授权。</p></div>';
 st.querySelectorAll('[data-svc]').forEach(function(b){b.addEventListener('click',function(){show('demand');setTimeout(function(){if($('jxTitle'))$('jxTitle').value='委托：'+b.dataset.svc},60)})});
}

/* ---------- 任务单 ---------- */
function renderTasks(st,ov){
 st.innerHTML='<div class="jx-card"><h3>任务单 · 九环进度</h3><p class="jx-muted">观象→立规→筑基→引流→交换→校验→沉淀→传信→守衡。撤权即停办，旧版不覆盖新版，退改升版。</p><div class="jx-list" id="jxTasks">加载中…</div></div>';
 function load(){api('jiuxu/tasks').then(function(d){
   if(!d.items.length){$('jxTasks').innerHTML='暂无任务单。先去「提需求」，三标准齐全自动立单。';return}
   $('jxTasks').innerHTML=d.items.map(function(t){
     var rings=ov.jiuhuan.map(function(r,i){return '<span class="'+(i<t.ring_index?'done':i===t.ring_index?'cur':'')+'">'+esc(r)+'</span>'}).join('');
     return '<div class="jx-item"><b>'+esc(t.title)+'</b> <span class="jx-tag">'+esc(t.code)+'</span><span class="jx-tag">'+esc(t.status)+'</span><span class="jx-tag">v'+t.version+'</span>'+
     '<div class="jx-rings">'+rings+'</div><div class="jx-muted">验收条件：'+esc(t.acceptance||'—')+' · 材料范围：'+esc(t.material_scope||'获准材料')+'</div>'+
     '<div class="jx-muted">'+t.receipts.map(function(r){return esc(r.at)+' '+esc(r.text)}).join('<br>')+'</div>'+
     '<div style="margin-top:8px"><button class="jx-btn ghost" data-act="next" data-id="'+t.id+'" type="button">推进一环</button> '+
     '<button class="jx-btn ghost" data-act="return" data-id="'+t.id+'" type="button">退改升版</button> '+
     '<button class="jx-btn ghost" data-act="accept" data-id="'+t.id+'" type="button">验收采用</button> '+
     '<button class="jx-btn ghost" data-act="revoke" data-id="'+t.id+'" type="button">撤权停办</button></div></div>'}).join('');
   st.querySelectorAll('[data-act]').forEach(function(b){b.addEventListener('click',function(){
     var payload={action:b.dataset.act};
     if(b.dataset.act==='accept')payload.checklist=[true,true,true];
     api('jiuxu/tasks/'+b.dataset.id+'/advance',payload).then(function(r){toast(r.status+' · '+r.ring);load()}).catch(function(e){toast(e.message)});
   })});
 }).catch(function(e){$('jxTasks').textContent=e.message})}
 load();
}

/* ---------- 应用体系 ---------- */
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

/* ---------- 首单样例 ---------- */
function renderSample(st,ov){
 st.innerHTML='<div class="jx-card"><h3>验收样例 · 五项核验清单</h3><p class="jx-muted">先看样再下单：任何一单交付前，五项逐条对照，点采用/退改/待核——验收就长这样。</p>'+
 ov.s01.map(function(x,i){return '<div class="jx-item"><b>'+(i+1)+'. '+esc(x.title)+'</b><div class="jx-muted">'+esc(x.note)+'</div><span class="jx-tag">'+esc(x.state)+'</span></div>'}).join('')+'</div>'+
 '<div class="jx-card"><h3>行动卡 · 第一次试用</h3><p class="jx-muted">新人与家庭试用入口，四笔账：遇到/找到/想做/变化；邀请分发、接、传三记。</p>'+
 '<label class="jx-label">遇到</label><input class="jx-input" id="jxMeet"><label class="jx-label">找到</label><input class="jx-input" id="jxFound">'+
 '<label class="jx-label">想做</label><input class="jx-input" id="jxWant"><label class="jx-label">变化</label><input class="jx-input" id="jxChange">'+
 '<label class="jx-label">邀请状态</label><select class="jx-input" id="jxInvite"><option>发</option><option>接</option><option>传</option></select>'+
 '<button class="jx-btn" id="jxCardBtn" type="button">记下这张行动卡</button> <span id="jxCardMsg" class="jx-muted"></span></div>';
 $('jxCardBtn').addEventListener('click',function(){
   api('jiuxu/action-cards',{encounter:$('jxMeet').value,found:$('jxFound').value,want:$('jxWant').value,change:$('jxChange').value,invite_state:$('jxInvite').value})
   .then(function(d){$('jxCardMsg').textContent='已记下，第 '+d.total+' 张行动卡。';toast('行动卡已记下')})
   .catch(function(e){toast(e.message)});
 });
}

/* ---------- 关于本站 ---------- */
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
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',hero);else hero();
})();
