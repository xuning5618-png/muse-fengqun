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
  /* FEATURES_RULES_V2: 清单待确认->草稿->点头->提交/参加->到账记账(只计到账) */
  var TRACK_OPTS = [['pending_confirm','清单待确认'],['drafted','已做草稿'],['approved','已点头'],
    ['submitted','已提交'],['participated','已参加'],['received','已到账'],['skipped','跳过']];
  function trackSelect(kind, id, title, cur) {
    var st = cur && cur.status ? cur.status : 'pending_confirm';
    return '<div class="feat-meta"><select class="feat-input" style="width:auto;padding:4px 8px" data-track-status="' + kind + ':' + id + '">' +
      TRACK_OPTS.map(function (o) {
        return '<option value="' + o[0] + '"' + (o[0] === st ? ' selected' : '') + '>' + o[1] + '</option>';
      }).join('') + '</select>' +
      '<button type="button" class="btn btn-sm" data-track-btn="' + kind + ':' + id + '" data-track-title="' + esc(title) + '">记账</button>' +
      (cur && cur.status === 'received' ? '<span>已到账 ' + cur.actual_received + ' ' + esc(cur.currency || 'USD') + '</span>' : '') + '</div>';
  }
  function bindTracking(container, reload) {
    container.querySelectorAll('[data-track-btn]').forEach(function (b) {
      b.addEventListener('click', function () {
        if (!me) return needLogin();
        var parts = b.dataset.trackBtn.split(':');
        var sel = container.querySelector('[data-track-status="' + b.dataset.trackBtn + '"]');
        var status = sel ? sel.value : 'pending_confirm';
        var amount = 0;
        if (status === 'received') {
          amount = parseFloat(prompt('实际到账金额（收入只计到账）', '0') || '0') || 0;
        }
        api('tracking', { kind: parts[0], ref_id: parseInt(parts[1], 10), status: status,
          actual_received: amount, title: b.dataset.trackTitle })
          .then(function () { toast('已记账：' + status); if (reload) reload(); })
          .catch(function (e) { toast(e.message); });
      });
    });
  }
  function loadLedger() {
    var el = $('featLedger'); if (!el || !me) return;
    api('tracking').then(function (d) {
      el.innerHTML = '<div class="feat-meta" style="margin-bottom:10px">我的记账：已到账合计 <b>' +
        d.received_total + ' USD</b>（只计实际到账）· 清单 ' + d.items.length + ' 条</div>';
    }).catch(function () {});
  }

  /* ---------- 海外悬赏 ---------- */
  function renderOverseas(stage, cat, filter) {
    cat = cat || ''; filter = filter || '';
    stage.innerHTML = hero('🌍 海外悬赏', 'Superteam 为主，每天 09:53 盯新增；≥$50 才达标上报，最值得做的一个先做草稿、你点头才提交。Frantic/TaskMarket/DoraHacks 只报新增。要入场费、要绑卡的不参加，收入只计到账。') +
      '<div id="featLedger"></div><div id="featBody">加载中…</div>';
    loadLedger();
    var qs = [];
    if (cat) qs.push('category=' + encodeURIComponent(cat));
    if (filter) qs.push(filter);
    api('overseas-bounties' + (qs.length ? '?' + qs.join('&') : '')).then(function (d) {
      var body = $('featBody'); if (!body) return;
      var ofilters = [['', '全部'], ['min_reward_usd=50', '≥$50达标'], ['compliant=1', '免费+不绑卡'], ['is_new=1', '只看新增']];
      body.innerHTML = chips(d.categories, cat, 'ocat') +
        '<div class="feat-chips">' + ofilters.map(function (f) {
          return '<button type="button" class="feat-chip' + (f[0] === filter ? ' active' : '') + '" data-ofilter="' + f[0] + '">' + f[1] + '</button>';
        }).join('') + '</div>' +
        adminForm('overseas-bounties', [['title', '标题*'], ['org', '平台/组织'], ['category', '分类(机制/数据优先)'], ['reward_text', '奖励说明'], ['reward_usd', '奖励USD(≥50达标)'], ['entry_fee_usd', '入场费USD(0=免费)'], ['requires_card', '要绑卡?1/0'], ['is_new', '新增?1/0'], ['url', '链接 https://*'], ['deadline_at', '截止日期 2027-02-01(可空)'], ['description', '简介']]) +
        (d.items.length ? '<div class="feat-grid">' + d.items.map(function (it) {
          return '<div class="feat-card"><div class="feat-meta"><span>' + esc(it.org || '海外平台') + '</span><span>· ' + esc(it.category) + '</span>' +
            (it.deadline_at ? '<span>· ' + leftText(it.deadline_at) + '</span>' : '') + '</div>' +
            '<h3>' + esc(it.title) + '</h3><p>' + esc(it.description) + '</p>' +
            '<div class="feat-reward">' + esc(it.reward_text || '以官网为准') +
            (it.reward_usd ? ' · $' + it.reward_usd + (it.reward_usd >= 50 ? ' ✓达标' : ' 未达$50') : '') + '</div>' +
            '<div class="feat-meta">' + (it.is_new ? '<span class="feat-hot">新增</span>' : '') +
            '<span>' + (it.entry_fee_usd ? '入场费 $' + it.entry_fee_usd + '（不参加）' : '免费') + '</span>' +
            '<span>' + (it.requires_card ? '要绑卡（不参加）' : '不绑卡') + '</span></div>' +
            trackSelect('overseas', it.id, it.title, it.my_tracking) +
            '<div class="feat-meta"><button type="button" class="btn btn-primary btn-sm" data-oclick="' + it.id + '" data-url="' + esc(it.url) + '">去接单 →</button>' +
            '<span>点击 ' + (it.clicks || 0) + '</span>' + delBtn(it.id) + '</div></div>';
        }).join('') + '</div>' : '<div class="feat-empty">暂无条目</div>');
      body.querySelectorAll('[data-ocat]').forEach(function (b) {
        b.addEventListener('click', function () { renderOverseas(stage, b.dataset.ocat, filter); });
      });
      body.querySelectorAll('[data-ofilter]').forEach(function (b) {
        b.addEventListener('click', function () { renderOverseas(stage, cat, b.dataset.ofilter); });
      });
      bindTracking(body, function () { renderOverseas(stage, cat, filter); });
      body.querySelectorAll('[data-oclick]').forEach(function (b) {
        b.addEventListener('click', function () {
          window.open(b.dataset.url, '_blank', 'noopener');
          api('overseas-bounties/' + b.dataset.oclick + '/click', {}).catch(function () {});
        });
      });
      bindAdmin(stage, 'overseas-bounties', function () { renderOverseas(stage, cat, filter); });
    }).catch(function (e) { stage.innerHTML += '<div class="feat-empty">' + esc(e.message) + '</div>'; });
  }

  /* ---------- 半夜抽奖 ---------- */
  function renderLottery(stage) {
    stage.innerHTML = hero('🌙 半夜抽奖', '官方免费抽奖只报清单：核官方账号/奖品/开奖时间，你点头才参加；不自动参加写明禁止的、不花钱、不填证件、只用小号，参加/中奖逐条记账。站内午夜抽奖免费参与、每人1张，开奖种子公示可复算。') +
      '<div id="featLedger"></div><div id="featOfficial">加载官方清单…</div><div id="featBody">加载中…</div>';
    loadLedger(); renderOfficialLotteries(stage);
    api('lottery').then(function (d) {
      var body = $('featBody'); if (!body) return;
      var cur = d.current;
      var html = '';
      if (cur) {
        html += '<div class="feat-card" style="margin-bottom:14px">' +
          '<div class="feat-meta"><span>' + esc(cur.title) + '</span><span>· 第 ' + cur.id + ' 期</span></div>' +
          '<div class="feat-count">奖池 ' + cur.pool_grams + 'g 蜂群</div>' +
          '<div class="feat-meta"><span>' + (cur.ticket_grams ? '票价 ' + cur.ticket_grams + 'g/张' : '免费参与·每人1张·不花钱') + '</span><span>参与票 ' + cur.total_tickets + ' 张</span>' +
          '<span>参与 ' + cur.entries.length + ' 人</span>' +
          (cur.my_entry ? '<span>我买了 ' + cur.my_entry.tickets + ' 张</span>' : '') + '</div>' +
          '<div class="feat-meta">开奖倒计时 <b id="lotteryCountdown">--</b>（' + fmtDate(cur.draw_at) + ' 00:00）</div>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">' +
          (cur.ticket_grams ? '<input class="feat-input" id="lotteryTickets" type="number" min="1" max="20" value="1" style="width:110px">' : '') +
          '<button type="button" class="btn btn-primary btn-sm" id="lotteryEnter">' + (cur.ticket_grams ? '买票参与' : '免费参与') + '</button>' +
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
        var n = $('lotteryTickets') ? (parseInt($('lotteryTickets').value, 10) || 1) : 1;
        api('lottery/' + cur.id + '/enter', { tickets: n }).then(function () {
          toast('参与成功，午夜见分晓'); meLoaded = false; loadMe().then(function () { renderLottery(stage); });
        }).catch(function (e) { toast(e.message); });
      });
    }).catch(function (e) { stage.innerHTML += '<div class="feat-empty">' + esc(e.message) + '</div>'; });
  }

  function renderOfficialLotteries(stage) {
    var box = $('featOfficial'); if (!box) return;
    api('official-lotteries?compliant=1').then(function (d) {
      box.innerHTML = '<h3 style="margin:4px 0 10px">官方免费抽奖清单（待确认 · 核官方账号/奖品/开奖时间）</h3>' +
        '<details class="feat-form"><summary style="cursor:pointer;font-weight:700">投稿官方抽奖（审核后上架）</summary>' +
        '<input class="feat-input" id="olTitle" placeholder="标题*"><div class="row">' +
        '<input class="feat-input" id="olOrg" placeholder="主办方"><input class="feat-input" id="olAccount" placeholder="官方账号"></div>' +
        '<div class="row"><input class="feat-input" id="olPrize" placeholder="奖品"><input class="feat-input" id="olDraw" placeholder="开奖日期 2027-01-10"></div>' +
        '<input class="feat-input" id="olUrl" placeholder="官方链接 https://">' +
        '<button type="button" class="btn btn-primary btn-sm" id="olSubmit">投稿待核验</button></details>' +
        (d.items.length ? '<div class="feat-grid" style="margin-bottom:16px">' + d.items.map(function (it) {
          return '<div class="feat-card"><div class="feat-meta"><span>' + esc(it.organizer || '') + '</span>' +
            '<span>官方账号 ' + esc(it.official_account || '待核') + '</span>' +
            (it.verified ? '<span class="feat-hot">已核验官方</span>' : '<span>未核验</span>') +
            (it.status === 'pending' ? '<span class="feat-hot">待审核</span>' : '') + '</div>' +
            '<h3>' + esc(it.title) + '</h3><p>奖品：' + esc(it.prize || '以官方为准') + ' · 开奖：' +
            (it.draw_at ? fmtDate(it.draw_at) : '待公布') + '<br>' + esc(it.description || '') + '</p>' +
            '<div class="feat-meta"><span>' + (it.entry_fee ? '要花钱（不参加）' : '免费') + '</span>' +
            '<span>' + (it.requires_id ? '要证件（不参加）' : '不填证件') + '</span>' +
            '<span>' + (it.prohibited ? '写明禁止（不自动参加）' : '未见禁止') + '</span></div>' +
            trackSelect('lottery', it.id, it.title, it.my_tracking) +
            '<div class="feat-meta">' + (it.url ? '<a class="btn btn-sm" href="' + esc(it.url) + '" target="_blank" rel="noopener">官方页 →</a>' : '') +
            (isAdmin() && it.status === 'pending' ? '<button type="button" class="btn btn-primary btn-sm" data-oapprove="' + it.id + '">核验上架</button>' : '') +
            (isAdmin() ? '<button type="button" class="btn btn-sm" data-odel="' + it.id + '">删除</button>' : '') + '</div></div>';
        }).join('') + '</div>' : '<div class="feat-empty" style="margin-bottom:16px">暂无已核验的官方免费抽奖清单（不编造，核到再报）</div>');
      var sub = $('olSubmit');
      if (sub) sub.addEventListener('click', function () {
        if (!me) return needLogin();
        api('official-lotteries', { title: $('olTitle').value, organizer: $('olOrg').value,
          official_account: $('olAccount').value, prize: $('olPrize').value,
          draw_at: $('olDraw').value, url: $('olUrl').value })
          .then(function () { toast('已投稿，核验后上架'); renderOfficialLotteries(stage); })
          .catch(function (e) { toast(e.message); });
      });
      box.querySelectorAll('[data-oapprove]').forEach(function (b) {
        b.addEventListener('click', function () {
          api('official-lotteries/' + b.dataset.oapprove, { status: 'active', verified: 1 }, 'PATCH')
            .then(function () { toast('已核验上架'); renderOfficialLotteries(stage); })
            .catch(function (e) { toast(e.message); });
        });
      });
      box.querySelectorAll('[data-odel]').forEach(function (b) {
        b.addEventListener('click', function () {
          api('official-lotteries/' + b.dataset.odel, undefined, 'DELETE')
            .then(function () { renderOfficialLotteries(stage); })
            .catch(function (e) { toast(e.message); });
        });
      });
      bindTracking(box, function () { renderOfficialLotteries(stage); });
    }).catch(function () { box.innerHTML = ''; });
  }

  /* ---------- 薅羊毛 ---------- */
  function renderCoupons(stage, cat, kind) {
    cat = cat || ''; kind = kind || '';
    stage.innerHTML = hero('🧧 薅羊毛', '每天盯优惠线报/历史低价/补货提醒/AI免费额度，只报清单：不自动下单、不绑卡、不充值，实名你本人办。要入场费、要绑卡的不参加。') +
      '<div id="featLedger"></div><div id="featBody">加载中…</div>';
    loadLedger();
    var cqs = ['compliant=1'];
    if (cat) cqs.push('category=' + encodeURIComponent(cat));
    if (kind) cqs.push('kind=' + encodeURIComponent(kind));
    api('coupons?' + cqs.join('&')).then(function (d) {
      var body = $('featBody'); if (!body) return;
      var kinds = ['', '优惠券', '优惠线报', '历史低价', '补货提醒', 'AI免费额度'];
      body.innerHTML = chips(d.categories, cat, 'ccat') +
        '<div class="feat-chips">' + kinds.map(function (k) {
          return '<button type="button" class="feat-chip' + (k === kind ? ' active' : '') + '" data-ckind="' + esc(k) + '">' + (k || '全部类型') + '</button>';
        }).join('') + '</div>' +
        (isAdmin() ? adminForm('coupons', [['title', '标题*'], ['brand', '品牌'], ['category', '分类'], ['kind', '类型(优惠券/优惠线报/历史低价/补货提醒/AI免费额度)'], ['discount_text', '优惠说明'], ['code', '券码(可空)'], ['url', '链接 https://'], ['expires_at', '到期日(可空)'], ['stock_total', '库存(可空)'], ['entry_fee', '入场费(0=免费)'], ['requires_card', '要绑卡?1/0'], ['requires_realname', '要实名?1/0'], ['is_new', '新增?1/0'], ['description', '简介']]) +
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
            '<div class="feat-meta"><span>' + esc(it.kind || '优惠券') + '</span>' +
            (it.is_new ? '<span class="feat-hot">新增</span>' : '') +
            '<span>免费·不绑卡</span>' + (it.requires_realname ? '<span>实名本人办</span>' : '') + '</div>' +
            trackSelect('coupon', it.id, it.title, it.my_tracking) +
            '<div id="couponCode-' + it.id + '"></div>' +
            '<div class="feat-meta"><button type="button" class="btn btn-primary btn-sm" data-claim="' + it.id + '">' +
            (it.claimed_by_me ? '已领取，去使用 →' : '领取') + '</button>' + delBtn(it.id) + '</div></div>';
        }).join('') + '</div>' : '<div class="feat-empty">暂无优惠券</div>');
      body.querySelectorAll('[data-ccat]').forEach(function (b) {
        b.addEventListener('click', function () { renderCoupons(stage, b.dataset.ccat, kind); });
      });
      body.querySelectorAll('[data-ckind]').forEach(function (b) {
        b.addEventListener('click', function () { renderCoupons(stage, cat, b.dataset.ckind); });
      });
      bindTracking(body, function () { renderCoupons(stage, cat, kind); });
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
      bindAdmin(stage, 'coupons', function () { renderCoupons(stage, cat, kind); });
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
  function renderBountyPanel(cat) {
    cat = cat || '';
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
      return api('bounties?status=open' + (cat ? '&category=' + encodeURIComponent(cat) : ''));
    }).then(function (d) {
      var body = $('featBountyBody'); if (!body) return;
      var cats = d.categories || [];
      body.innerHTML =
        '<div class="feat-card" style="margin-bottom:12px"><b>悬赏线规矩（make.fun）</b>' +
        '<p>每天盯新悬赏，只挑免费、机制/数据类；开工先调研再做，首版拉满；提交后盯结果，收入只计实际到账。要入场费、要绑卡的不参加。</p>' +
        '<div id="featLedger"></div></div>' +
        '<div class="feat-chips">' + [''].concat(cats).map(function (c) {
          return '<button type="button" class="feat-chip' + (c === cat ? ' active' : '') + '" data-bcat="' + esc(c) + '">' + (c || '全部·免费') + '</button>';
        }).join('') + '</div>' +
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
            trackSelect('bounty', b.id, b.title, null) +
            '<div class="feat-meta"><button type="button" class="btn btn-primary btn-sm" data-bdetail="' + b.id + '">查看/提交</button>' +
            (b.is_mine && !b.submission_count ? '<button type="button" class="btn btn-sm" data-bcancel="' + b.id + '">取消并退款</button>' : '') +
            '</div><div id="bountyDetail-' + b.id + '"></div></div>';
        }).join('') + '</div>' : '<div class="feat-empty">暂无开放悬赏，来发第一单</div>');
      loadLedger();
      body.querySelectorAll('[data-bcat]').forEach(function (btn) {
        btn.addEventListener('click', function () { renderBountyPanel(btn.dataset.bcat); });
      });
      bindTracking(body, function () { renderBountyPanel(cat); });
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
          '<textarea class="feat-input" id="submitBody-' + id + '" rows="3" placeholder="先调研再做，首版拉满：提交方案/作品链接/说明"></textarea>' +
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
