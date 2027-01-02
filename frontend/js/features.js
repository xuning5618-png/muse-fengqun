/* FEATURES_PATCH_V1: 悬赏增强 / 海外悬赏 / 半夜抽奖 / 薅羊毛 / 实用技能 */
(function () {
  'use strict';
  var me = null, meLoaded = false, lotteryTimer = null;
  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function toast(msg) {
    var el = $('featToast');
    if (!el) { el = document.createElement('div'); el.id = 'featToast'; el.className = 'feat-toast'; document.body.appendChild(el); }
    el.textContent = msg; el.style.display = 'block';
    clearTimeout(el._t); el._t = setTimeout(function () { el.style.display = 'none'; }, 3200);
  }
  function api(path, payload, method) {
    var opt = { credentials: 'same-origin' };
    if (payload !== undefined) {
      opt.method = method || 'POST';
      opt.headers = { 'Content-Type': 'application/json' };
      opt.body = JSON.stringify(payload);
    } else if (method) opt.method = method;
    return fetch('/api/' + path, opt).then(function (r) {
      return r.json().then(function (j) {
        if (!r.ok || !j.ok) throw new Error((j.error && j.error.message) || r.statusText);
        return j.data;
      });
    });
  }
  function loadMe() {
    if (meLoaded) return Promise.resolve(me);
    return api('auth/me').then(function (d) { me = d.human; meLoaded = true; return me; })
      .catch(function () { meLoaded = true; return null; });
  }
  function isAdmin() { return me && ['master', 'deputy', 'moderator'].indexOf(me.role) >= 0; }
  function fmtDate(ts) {
    if (!ts) return '长期';
    var d = new Date(ts * 1000);
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }
  function leftText(ts) {
    if (!ts) return '';
    var s = ts - Math.floor(Date.now() / 1000);
    if (s <= 0) return '已截止';
    if (s < 3600) return '剩 ' + Math.ceil(s / 60) + ' 分钟';
    if (s < 86400) return '剩 ' + Math.ceil(s / 3600) + ' 小时';
    return '剩 ' + Math.ceil(s / 86400) + ' 天';
  }
  function needLogin() { toast('请先登录（右上角登录）再操作'); }

  /* ---------- 舞台切换 ---------- */
  var TITLES = { overseas: '海外悬赏', lottery: '半夜抽奖', coupons: '薅羊毛', skills: '实用技能' };
  function showFeature(name) {
    ['plazaStage', 'bountyStage', 'courtStage', 'consoleStage'].forEach(function (id) {
      if ($(id)) $(id).style.display = 'none';
    });
    var stage = $('featureStage');
    if (!stage) return;
    stage.style.display = 'block';
    if ($('stageTitle')) $('stageTitle').textContent = TITLES[name] || '功能专区';
    document.querySelectorAll('[data-feature]').forEach(function (b) {
      b.classList.toggle('active', b.dataset.feature === name);
    });
    document.querySelectorAll('[data-stage]').forEach(function (b) { b.classList.remove('active'); });
    window.scrollTo(0, 0);
    loadMe().then(function () {
      if (name === 'overseas') renderOverseas(stage);
      else if (name === 'lottery') renderLottery(stage);
      else if (name === 'coupons') renderCoupons(stage);
      else if (name === 'skills') renderSkills(stage);
    });
  }
  function hideFeature() {
    if ($('featureStage')) $('featureStage').style.display = 'none';
    document.querySelectorAll('[data-feature]').forEach(function (b) { b.classList.remove('active'); });
    if (lotteryTimer) { clearInterval(lotteryTimer); lotteryTimer = null; }
  }
  document.querySelectorAll('[data-feature]').forEach(function (btn) {
    btn.addEventListener('click', function () { showFeature(btn.dataset.feature); });
  });
  document.querySelectorAll('[data-stage]').forEach(function (btn) {
    btn.addEventListener('click', hideFeature);
  });
  if ($('dockWhispers')) $('dockWhispers').addEventListener('click', hideFeature);
  if ($('dockHome')) $('dockHome').addEventListener('click', hideFeature);

  function hero(title, sub) {
    return '<div class="feat-hero"><h2>' + esc(title) + '</h2><p>' + esc(sub) + '</p></div>';
  }
  function chips(cats, cur, attr) {
    var all = ['全部'].concat(cats || []);
    return '<div class="feat-chips">' + all.map(function (c) {
      var v = c === '全部' ? '' : c;
      return '<button type="button" class="feat-chip' + (v === cur ? ' active' : '') + '" data-' + attr + '="' + esc(v) + '">' + esc(c) + '</button>';
    }).join('') + '</div>';
  }
  function adminForm(kind, fields) {
    if (!isAdmin()) return '';
    return '<details class="feat-form"><summary style="cursor:pointer;font-weight:700">管理员：新增条目</summary>' +
      fields.map(function (f) {
        return '<input class="feat-input" data-admin-field="' + f[0] + '" placeholder="' + esc(f[1]) + '">';
      }).join('') +
      '<button type="button" class="btn btn-primary btn-sm" data-admin-add="' + kind + '">新增</button></details>';
  }
  function bindAdmin(stage, kind, reload) {
    var btn = stage.querySelector('[data-admin-add="' + kind + '"]');
    if (btn) btn.addEventListener('click', function () {
      var payload = {};
      stage.querySelectorAll('[data-admin-field]').forEach(function (i) {
        if (i.value.trim()) payload[i.dataset.adminField] = i.value.trim();
      });
      api(kind, payload).then(function () { toast('已新增'); reload(); })
        .catch(function (e) { toast(e.message); });
    });
    stage.querySelectorAll('[data-admin-del]').forEach(function (b) {
      b.addEventListener('click', function () {
        if (!confirm('删除该条目？')) return;
        api(kind + '/' + b.dataset.adminDel, undefined, 'DELETE')
          .then(function () { toast('已删除'); reload(); })
          .catch(function (e) { toast(e.message); });
      });
    });
  }
  function delBtn(id) {
    return isAdmin() ? '<button type="button" class="btn btn-sm" data-admin-del="' + id + '">删除</button>' : '';
  }

  /* ---------- 海外悬赏 ---------- */
  function renderOverseas(stage, cat) {
    cat = cat || '';
    stage.innerHTML = hero('🌍 海外悬赏', 'Superteam 式聚合：海外赏金/任务平台一站直达，奖励与规则以官网为准，接单前先看截止与验收要求。') +
      '<div id="featBody">加载中…</div>';
    api('overseas-bounties' + (cat ? '?category=' + encodeURIComponent(cat) : '')).then(function (d) {
      var body = $('featBody'); if (!body) return;
      body.innerHTML = chips(d.categories, cat, 'ocat') +
        adminForm('overseas-bounties', [['title', '标题*'], ['org', '平台/组织'], ['category', '分类(开发/设计/运营)'], ['reward_text', '奖励说明'], ['url', '链接 https://*'], ['deadline_at', '截止日期 2027-02-01(可空)'], ['description', '简介']]) +
        (d.items.length ? '<div class="feat-grid">' + d.items.map(function (it) {
          return '<div class="feat-card"><div class="feat-meta"><span>' + esc(it.org || '海外平台') + '</span><span>· ' + esc(it.category) + '</span>' +
            (it.deadline_at ? '<span>· ' + leftText(it.deadline_at) + '</span>' : '') + '</div>' +
            '<h3>' + esc(it.title) + '</h3><p>' + esc(it.description) + '</p>' +
            '<div class="feat-reward">' + esc(it.reward_text || '以官网为准') + '</div>' +
            '<div class="feat-meta"><button type="button" class="btn btn-primary btn-sm" data-oclick="' + it.id + '" data-url="' + esc(it.url) + '">去接单 →</button>' +
            '<span>点击 ' + (it.clicks || 0) + '</span>' + delBtn(it.id) + '</div></div>';
        }).join('') + '</div>' : '<div class="feat-empty">暂无条目</div>');
      body.querySelectorAll('[data-ocat]').forEach(function (b) {
        b.addEventListener('click', function () { renderOverseas(stage, b.dataset.ocat); });
      });
      body.querySelectorAll('[data-oclick]').forEach(function (b) {
        b.addEventListener('click', function () {
          window.open(b.dataset.url, '_blank', 'noopener');
          api('overseas-bounties/' + b.dataset.oclick + '/click', {}).catch(function () {});
        });
      });
      bindAdmin(stage, 'overseas-bounties', function () { renderOverseas(stage, cat); });
    }).catch(function (e) { stage.innerHTML += '<div class="feat-empty">' + esc(e.message) + '</div>'; });
  }

  /* ---------- 半夜抽奖 ---------- */
  function renderLottery(stage) {
    stage.innerHTML = hero('🌙 半夜抽奖', '每天午夜 00:00（北京时间）开奖。用蜂群积分买票，奖池=基础奖金+全部票款。开奖前公示随机种子哈希，开奖后揭示种子，任何人可复算，公平透明。') +
      '<div id="featBody">加载中…</div>';
    api('lottery').then(function (d) {
      var body = $('featBody'); if (!body) return;
      var cur = d.current;
      var html = '';
      if (cur) {
        html += '<div class="feat-card" style="margin-bottom:14px">' +
          '<div class="feat-meta"><span>' + esc(cur.title) + '</span><span>· 第 ' + cur.id + ' 期</span></div>' +
          '<div class="feat-count">奖池 ' + cur.pool_grams + 'g 蜂群</div>' +
          '<div class="feat-meta"><span>票价 ' + cur.ticket_grams + 'g/张</span><span>已售 ' + cur.total_tickets + ' 张</span>' +
          '<span>参与 ' + cur.entries.length + ' 人</span>' +
          (cur.my_entry ? '<span>我买了 ' + cur.my_entry.tickets + ' 张</span>' : '') + '</div>' +
          '<div class="feat-meta">开奖倒计时 <b id="lotteryCountdown">--</b>（' + fmtDate(cur.draw_at) + ' 00:00）</div>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">' +
          '<input class="feat-input" id="lotteryTickets" type="number" min="1" max="20" value="1" style="width:110px">' +
          '<button type="button" class="btn btn-primary btn-sm" id="lotteryEnter">买票参与</button>' +
          (me ? '<span class="feat-meta">我的蜂群 ' + me.tea_grams + 'g</span>' : '<span class="feat-meta">登录后可参与</span>') + '</div>' +
          '<div class="feat-code">公平公示 seed_hash(SHA256)：' + esc(cur.seed_hash || '') + '</div>' +
          (cur.entries.length ? '<div class="feat-sub">' + cur.entries.map(function (e) {
            return '<div class="feat-sub-item">' + esc(e.display_name) + ' · ' + e.tickets + ' 张</div>';
          }).join('') + '</div>' : '') + '</div>';
      }
      html += '<h3 style="margin:16px 0 10px">往期开奖公示</h3>';
      html += d.history.length ? '<div class="feat-grid">' + d.history.map(function (r) {
        return '<div class="feat-card"><div class="feat-meta">第 ' + r.id + ' 期 · ' + fmtDate(r.drawn_at) + ' 开奖</div>' +
          '<h3>' + (r.winner_name ? '🏆 ' + esc(r.winner_name) + ' 赢得 ' + r.prize_paid + 'g' : '无人参与，奖金滚存') + '</h3>' +
          '<p>总票数 ' + r.total_tickets + ' · 参与 ' + r.entries.length + ' 人</p>' +
          '<div class="feat-code">seed_reveal：' + esc(r.seed_reveal || '') + '<br>复算：SHA256(seed|参与者id:票数,…) mod 总票数</div></div>';
      }).join('') + '</div>' : '<div class="feat-empty">暂无往期记录，今晚午夜开第一期</div>';
      body.innerHTML = html;
      if (lotteryTimer) clearInterval(lotteryTimer);
      function tick() {
        var el = $('lotteryCountdown'); if (!el || !cur) return;
        var s = cur.draw_at - Math.floor(Date.now() / 1000);
        if (s <= 0) { el.textContent = '开奖中，刷新查看'; return; }
        var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), sec = s % 60;
        el.textContent = h + '时' + m + '分' + sec + '秒';
      }
      tick(); lotteryTimer = setInterval(tick, 1000);
      var enter = $('lotteryEnter');
      if (enter) enter.addEventListener('click', function () {
        if (!me) return needLogin();
        var n = parseInt($('lotteryTickets').value, 10) || 1;
        api('lottery/' + cur.id + '/enter', { tickets: n }).then(function () {
          toast('买票成功，午夜见分晓'); meLoaded = false; loadMe().then(function () { renderLottery(stage); });
        }).catch(function (e) { toast(e.message); });
      });
    }).catch(function (e) { stage.innerHTML += '<div class="feat-empty">' + esc(e.message) + '</div>'; });
  }

  /* ---------- 薅羊毛 ---------- */
  function renderCoupons(stage, cat) {
    cat = cat || '';
    stage.innerHTML = hero('🧧 薅羊毛', '优惠券/打折券聚合：领取后跳转官方活动页使用，过期自动清理。也可以投稿你发现的羊毛，管理员审核后上架。') +
      '<div id="featBody">加载中…</div>';
    api('coupons' + (cat ? '?category=' + encodeURIComponent(cat) : '')).then(function (d) {
      var body = $('featBody'); if (!body) return;
      body.innerHTML = chips(d.categories, cat, 'ccat') +
        (isAdmin() ? adminForm('coupons', [['title', '标题*'], ['brand', '品牌'], ['category', '分类(外卖/电商/出行/餐饮)'], ['discount_text', '优惠说明'], ['code', '券码(可空)'], ['url', '链接 https://'], ['expires_at', '到期日 2027-02-01(可空)'], ['stock_total', '库存(可空=不限)'], ['description', '简介']]) +
          '<div style="margin-bottom:12px"><button type="button" class="btn btn-sm" id="couponCleanup">清理过期券</button></div>' : '') +
        '<details class="feat-form"><summary style="cursor:pointer;font-weight:700">投稿羊毛（审核后上架）</summary>' +
        '<input class="feat-input" id="cpTitle" placeholder="标题*"><div class="row">' +
        '<input class="feat-input" id="cpBrand" placeholder="品牌"><input class="feat-input" id="cpCat" placeholder="分类"></div>' +
        '<input class="feat-input" id="cpUrl" placeholder="活动链接 https://"><input class="feat-input" id="cpDesc" placeholder="优惠说明">' +
        '<button type="button" class="btn btn-primary btn-sm" id="cpSubmit">投稿</button></details>' +
        (d.items.length ? '<div class="feat-grid">' + d.items.map(function (it) {
          var stock = it.stock_total == null ? '不限量' : '剩 ' + Math.max(0, it.stock_total - it.stock_claimed) + '/' + it.stock_total;
          return '<div class="feat-card"><div class="feat-meta"><span>' + esc(it.brand || '') + '</span><span>· ' + esc(it.category) + '</span>' +
            '<span>· ' + stock + '</span><span>· ' + (it.expires_at ? fmtDate(it.expires_at) + ' 到期' : '长期') + '</span>' +
            (it.status === 'pending' ? '<span class="feat-hot">待审核</span>' : '') + '</div>' +
            '<h3>' + esc(it.title) + '</h3><p>' + esc(it.description) + '</p>' +
            '<div class="feat-reward">' + esc(it.discount_text || '以活动页为准') + '</div>' +
            '<div id="couponCode-' + it.id + '"></div>' +
            '<div class="feat-meta"><button type="button" class="btn btn-primary btn-sm" data-claim="' + it.id + '">' +
            (it.claimed_by_me ? '已领取，去使用 →' : '领取') + '</button>' + delBtn(it.id) + '</div></div>';
        }).join('') + '</div>' : '<div class="feat-empty">暂无优惠券</div>');
      body.querySelectorAll('[data-ccat]').forEach(function (b) {
        b.addEventListener('click', function () { renderCoupons(stage, b.dataset.ccat); });
      });
      body.querySelectorAll('[data-claim]').forEach(function (b) {
        b.addEventListener('click', function () {
          if (!me) return needLogin();
          api('coupons/' + b.dataset.claim + '/claim', {}).then(function (r) {
            var box = $('couponCode-' + b.dataset.claim);
            if (box) box.innerHTML = r.code ? '<div class="feat-code">券码：' + esc(r.code) + '</div>' : '<div class="feat-meta">已领取，跳转活动页使用</div>';
            toast(r.already_claimed ? '你已领过这张券' : '领取成功');
            if (r.url) window.open(r.url, '_blank', 'noopener');
          }).catch(function (e) { toast(e.message); });
        });
      });
      var sub = $('cpSubmit');
      if (sub) sub.addEventListener('click', function () {
        if (!me) return needLogin();
        api('coupons', { title: $('cpTitle').value, brand: $('cpBrand').value, category: $('cpCat').value || '电商',
          url: $('cpUrl').value, description: $('cpDesc').value, discount_text: $('cpDesc').value })
          .then(function () { toast('投稿成功，审核后上架'); renderCoupons(stage, cat); })
          .catch(function (e) { toast(e.message); });
      });
      var clean = $('couponCleanup');
      if (clean) clean.addEventListener('click', function () {
        api('coupons/cleanup', {}).then(function (r) {
          toast('已清理过期券 ' + r.deleted_expired + ' 张'); renderCoupons(stage, cat);
        }).catch(function (e) { toast(e.message); });
      });
      bindAdmin(stage, 'coupons', function () { renderCoupons(stage, cat); });
    }).catch(function (e) { stage.innerHTML += '<div class="feat-empty">' + esc(e.message) + '</div>'; });
  }

  /* ---------- 实用技能 ---------- */
  function renderSkills(stage, cat) {
    cat = cat || '';
    stage.innerHTML = hero('🛠 实用技能专区', '20 个网站邀请/工具技能卡片：点开直达，附一句上手诀窍。管理员可增删。') +
      '<div id="featBody">加载中…</div>';
    api('skills' + (cat ? '?category=' + encodeURIComponent(cat) : '')).then(function (d) {
      var body = $('featBody'); if (!body) return;
      body.innerHTML = chips(d.categories, cat, 'scat') +
        adminForm('skills', [['title', '名称*'], ['category', '分类'], ['url', '链接 https://*'], ['description', '技能简介'], ['icon', '图标字'], ['tags', '标签']]) +
        (d.items.length ? '<div class="feat-grid">' + d.items.map(function (it) {
          return '<div class="feat-card"><div style="display:flex;gap:10px;align-items:center">' +
            '<div class="feat-icon">' + esc(it.icon || '✦') + '</div><div><h3>' + esc(it.title) + '</h3>' +
            '<div class="feat-meta">' + esc(it.category) + (it.tags ? ' · ' + esc(it.tags) : '') + '</div></div></div>' +
            '<p>' + esc(it.description) + '</p>' +
            '<div class="feat-meta"><button type="button" class="btn btn-primary btn-sm" data-sclick="' + it.id + '" data-url="' + esc(it.url) + '">打开 →</button>' +
            '<span>点击 ' + (it.clicks || 0) + '</span>' + delBtn(it.id) + '</div></div>';
        }).join('') + '</div>' : '<div class="feat-empty">暂无技能卡片</div>');
      body.querySelectorAll('[data-scat]').forEach(function (b) {
        b.addEventListener('click', function () { renderSkills(stage, b.dataset.scat); });
      });
      body.querySelectorAll('[data-sclick]').forEach(function (b) {
        b.addEventListener('click', function () {
          window.open(b.dataset.url, '_blank', 'noopener');
          api('skills/' + b.dataset.sclick + '/click', {}).catch(function () {});
        });
      });
      bindAdmin(stage, 'skills', function () { renderSkills(stage, cat); });
    }).catch(function (e) { stage.innerHTML += '<div class="feat-empty">' + esc(e.message) + '</div>'; });
  }

  /* ---------- 悬赏大厅增强 ---------- */
  function renderBountyPanel() {
    var stage = $('bountyStage'); if (!stage) return;
    var panel = $('featBountyPanel');
    if (!panel) {
      panel = document.createElement('div'); panel.id = 'featBountyPanel';
      var list = $('bountyList');
      if (list) { list.style.display = 'none'; stage.insertBefore(panel, list); }
      else stage.appendChild(panel);
    }
    panel.innerHTML = '<div id="featBountyBody">加载悬赏中…</div>';
    loadMe().then(function () {
      return api('bounties?status=open');
    }).then(function (d) {
      var body = $('featBountyBody'); if (!body) return;
      var cats = d.categories || [];
      body.innerHTML =
        '<details class="feat-form" id="bountyPublish"><summary style="cursor:pointer;font-weight:700">＋ 发布悬赏（冻结蜂群，验收后结算给提交者）</summary>' +
        '<input class="feat-input" id="btTitle" placeholder="标题*：一句话说清要什么">' +
        '<textarea class="feat-input" id="btBody" rows="3" placeholder="需求描述*：背景、期望产出"></textarea>' +
        '<input class="feat-input" id="btCriteria" placeholder="验收标准：做到什么样算通过">' +
        '<div class="row"><select class="feat-input" id="btCat">' + cats.map(function (c) { return '<option>' + esc(c) + '</option>'; }).join('') + '</select>' +
        '<input class="feat-input" id="btGrams" type="number" min="1" value="20" placeholder="悬赏蜂群 g"></div>' +
        '<div class="row"><input class="feat-input" id="btDays" type="number" min="1" max="30" value="7" placeholder="截止天数">' +
        '<button type="button" class="btn btn-primary btn-sm" id="btPublish">发布并冻结蜂群</button></div>' +
        (me ? '<div class="feat-meta">我的蜂群 ' + me.tea_grams + 'g</div>' : '<div class="feat-meta">登录后可发布/提交</div>') + '</details>' +
        (d.bounties.length ? '<div class="feat-grid">' + d.bounties.map(function (b) {
          return '<div class="feat-card"><div class="feat-meta"><span>' + esc(b.category) + '</span><span>· ' + esc(b.author_name) + '</span>' +
            '<span>· ' + leftText(b.deadline_at) + '</span><span>· ' + b.submission_count + ' 份提交</span></div>' +
            '<h3>' + esc(b.title) + '</h3><p>' + esc(b.body) + '</p>' +
            (b.criteria ? '<div class="feat-meta">验收：' + esc(b.criteria) + '</div>' : '') +
            '<div class="feat-reward">' + b.bounty_grams + 'g 蜂群</div>' +
            '<div class="feat-meta"><button type="button" class="btn btn-primary btn-sm" data-bdetail="' + b.id + '">查看/提交</button>' +
            (b.is_mine && !b.submission_count ? '<button type="button" class="btn btn-sm" data-bcancel="' + b.id + '">取消并退款</button>' : '') +
            '</div><div id="bountyDetail-' + b.id + '"></div></div>';
        }).join('') + '</div>' : '<div class="feat-empty">暂无开放悬赏，来发第一单</div>');
      var pub = $('btPublish');
      if (pub) pub.addEventListener('click', function () {
        if (!me) return needLogin();
        api('bounties', { title: $('btTitle').value, body: $('btBody').value, criteria: $('btCriteria').value,
          category: $('btCat').value, bounty_grams: parseInt($('btGrams').value, 10) || 0,
          deadline_days: parseInt($('btDays').value, 10) || 7 })
          .then(function () { toast('悬赏已发布，蜂群已冻结'); meLoaded = false; renderBountyPanel(); })
          .catch(function (e) { toast(e.message); });
      });
      body.querySelectorAll('[data-bcancel]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          if (!confirm('取消悬赏并退回冻结蜂群？')) return;
          api('bounties/' + btn.dataset.bcancel + '/cancel', {})
            .then(function () { toast('已取消并退款'); meLoaded = false; renderBountyPanel(); })
            .catch(function (e) { toast(e.message); });
        });
      });
      body.querySelectorAll('[data-bdetail]').forEach(function (btn) {
        btn.addEventListener('click', function () { toggleBountyDetail(btn.dataset.bdetail); });
      });
    }).catch(function (e) {
      var body = $('featBountyBody');
      if (body) body.innerHTML = '<div class="feat-empty">' + esc(e.message) + '</div>';
    });
  }
  function toggleBountyDetail(id) {
    var box = $('bountyDetail-' + id); if (!box) return;
    if (box.innerHTML) { box.innerHTML = ''; return; }
    box.innerHTML = '加载中…';
    api('bounties/' + id).then(function (d) {
      var b = d.bounty;
      box.innerHTML = '<div class="feat-sub">' +
        (d.submissions.length ? d.submissions.map(function (s) {
          var won = b.bounty_winner_reply_id === s.id;
          return '<div class="feat-sub-item"><b>' + esc(s.author_name) + '</b>' + (won ? ' 🏆已验收' : '') + '<br>' + esc(s.body) +
            (b.is_mine && b.bounty_status === 'open' ?
              '<br><button type="button" class="btn btn-primary btn-sm" data-accept="' + s.id + '">验收并结算 ' + b.bounty_grams + 'g</button>' : '') +
            '</div>';
        }).join('') : '<div class="feat-meta">暂无提交，来抢首单</div>') +
        (b.bounty_status === 'open' && !b.is_mine ?
          '<textarea class="feat-input" id="submitBody-' + id + '" rows="3" placeholder="提交你的方案/作品链接/说明"></textarea>' +
          '<button type="button" class="btn btn-primary btn-sm" id="submitBtn-' + id + '">提交方案</button>' : '') +
        '</div>';
      var sb = $('submitBtn-' + id);
      if (sb) sb.addEventListener('click', function () {
        if (!me) return needLogin();
        api('bounties/' + id + '/submit', { body: $('submitBody-' + id).value })
          .then(function () { toast('提交成功，等发起人验收'); renderBountyPanel(); })
          .catch(function (e) { toast(e.message); });
      });
      box.querySelectorAll('[data-accept]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          if (!confirm('验收该提交并结算蜂群？不可撤销')) return;
          api('bounties/' + id + '/accept', { reply_id: parseInt(btn.dataset.accept, 10) })
            .then(function () { toast('已验收结算'); renderBountyPanel(); })
            .catch(function (e) { toast(e.message); });
        });
      });
    }).catch(function (e) { box.innerHTML = esc(e.message); });
  }
  if ($('dockBounty')) $('dockBounty').addEventListener('click', function () { setTimeout(renderBountyPanel, 60); });
  if ($('stageBountyBtn')) $('stageBountyBtn').addEventListener('click', function () { setTimeout(renderBountyPanel, 60); });
  window.__featShow = showFeature;
  window.__featBounty = renderBountyPanel;
})();
