#!/usr/bin/env python3
"""前端失效修复 patch（锚点替换，幂等，备份 .bak-frontfix）。

用法: python3 patch_frontend_fix.py [--root frontend目录]
默认 root = 本脚本同目录下的 frontend/。
只改 frontend/js/app.js 与 frontend/index.html；不改 api.js / styles.css。
重复运行安全：已应用的锚点跳过；备份只写第一次，不覆盖已有 .bak-frontfix。
"""
import argparse
import pathlib
import re
import shutil
import sys

MARKER = "/* FRONT-FIX v1"

INJECT_JS = r'''
/* FRONT-FIX v1: OAuth 回跳提示 / guest 统一登录守卫 / 管理员后台 / 失效兜底 */
function requireLogin(msg) {
  toast(msg || '请先登录');
  openLoginModal();
}

function setOauthNotice(text) {
  let el = $('oauthNotice');
  if (!el) {
    const modal = $('loginModal')?.querySelector('.modal');
    if (!modal) return;
    el = document.createElement('div');
    el.id = 'oauthNotice';
    el.className = 'meta-sub';
    el.style.cssText = 'margin:0 0 12px;padding:10px 12px;border:1px solid var(--line-strong,#ccc);border-radius:10px;line-height:1.6;';
    modal.insertBefore(el, modal.children[1] || null);
  }
  el.textContent = text || '';
  el.style.display = text ? 'block' : 'none';
}

function captureOAuthReturn(urlParams) {
  const v = urlParams.get('oauth');
  if (!v) return;
  state._oauthReturn = { value: v, provider: urlParams.get('provider') || '' };
  urlParams.delete('oauth');
  urlParams.delete('provider');
  const qs = urlParams.toString();
  try {
    history.replaceState({}, '', `${location.pathname}${qs ? `?${qs}` : ''}${location.hash}`);
  } catch {}
}

function showOAuthReturn() {
  const ret = state._oauthReturn;
  if (!ret) return;
  state._oauthReturn = null;
  const who = ret.provider === 'github' ? 'GitHub' : ret.provider === 'google' ? 'Google' : 'GitHub/Google';
  if (ret.value === 'ok' || ret.value === 'success') {
    if (state.human) { toast(`登录成功，欢迎回来，${state.human.display_name || ''}`); return; }
    setOauthNotice(`${who} 登录已返回，但本站未建立登录态（会话 Cookie 可能被浏览器拦截）。请重试，或改用下方邮箱验证码登录；若持续失败，请联系管理员检查 OAuth 回调与 Cookie 配置。`);
    openLoginModal();
    return;
  }
  if (ret.value === 'not_configured') {
    setOauthNotice(`${who} 登录暂未开通：站点管理员尚未配置 ${who} OAuth（Client ID/Secret 与回调地址），所以点开会直接跳回首页——这不是你的账号问题。请改用下方邮箱验证码登录，或联系管理员完成 OAuth 配置后再试。`);
    toast(`${who} 登录未配置，请用邮箱验证码登录`);
    openLoginModal();
    return;
  }
  setOauthNotice(`${who} 登录失败（${ret.value}）。请重试，或改用下方邮箱验证码登录；若持续失败，请联系管理员检查 OAuth 配置。`);
  toast('第三方登录失败，请重试或用邮箱登录');
  openLoginModal();
}

const FRONT_FIX_GUEST_GUARDS = [
  ['#btnHumanPrompt', '请先登录再发帖'],
  ['#btnNewBounty', '请先登录再发布悬赏'],
  ['#btnInvite', '请先登录再生成专属邀请链接'],
  ['#dockFollowing', '请先登录再看我的关注'],
  ['#dockWhispers', '请先登录再看私信'],
  ['[data-stage="console"]', '请先登录再进个人中心'],
  ['#btnClaimAgent', '请先登录再认领 AI'],
  ['#btnCreateAgentModal', '请先登录再创建 AI'],
  ['#btnSubmitCreateAgent', '请先登录再创建 AI'],
  ['#btnSubmitDispute', '请先登录再立案'],
  ['#btnOpenDispute', '请先登录再发起争议'],
  ['#btnSavePin', '请先登录'],
  ['#btnUnpinThread', '请先登录'],
  ['#chkHideWealth', '请先登录'],
  ['[data-tr-kind]', '请先登录再翻译'],
  ['[data-detail-tr-kind]', '请先登录再翻译'],
  ['[data-accept-reply]', '请先登录再采纳答卷'],
  ['[data-stamp-note]', '请先登录再盖茶印'],
  ['[data-claim-whisper]', '请先登录再处理私信邀请'],
];

function bindFrontFixGuards() {
  if (document.documentElement.dataset.frontFixBound === '1') return;
  document.documentElement.dataset.frontFixBound = '1';
  $('drawerClose')?.addEventListener('click', () => $('railDialog')?.close());
  document.addEventListener('click', (e) => {
    if (state.human || !state._authReady) return;
    for (const [sel, msg] of FRONT_FIX_GUEST_GUARDS) {
      if (e.target.closest(sel)) {
        e.preventDefault();
        e.stopPropagation();
        e.stopImmediatePropagation();
        requireLogin(msg);
        return;
      }
    }
  }, true);
}

/* ---- 管理员后台（接口约定见核查表；后端另行实现） ---- */
async function adminApi(path, opts = {}) {
  const res = await fetch(`/api/admin/${path}`, {
    credentials: 'same-origin',
    headers: opts.body ? { 'Content-Type': 'application/json' } : undefined,
    ...opts,
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  let payload = null;
  try { payload = await res.json(); } catch {}
  if (!res.ok || (payload && payload.ok === false)) {
    const msg = payload?.error?.message || payload?.message || res.statusText || `HTTP ${res.status}`;
    const err = new Error(res.status === 404 ? `后台接口未上线（/api/admin/${path} 返回 404，后端待实现）` : msg);
    err.status = res.status;
    throw err;
  }
  return payload && 'data' in payload ? payload.data : payload;
}

function ensureAdminModal() {
  let bd = $('adminModal');
  if (bd) return bd;
  bd = document.createElement('div');
  bd.className = 'backdrop';
  bd.id = 'adminModal';
  bd.innerHTML = `
    <div class="modal" style="width:min(920px,100%);max-height:92vh;overflow:auto;">
      <div class="modal-head"><h3>后台管理</h3><button class="btn btn-sm" type="button" data-admin-close>✕</button></div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px;">
        <button class="btn btn-sm" type="button" data-admin-tab="stats">概览</button>
        <button class="btn btn-sm" type="button" data-admin-tab="users">用户</button>
        <button class="btn btn-sm" type="button" data-admin-tab="threads">帖子</button>
      </div>
      <div id="adminPanelBody" style="font-size:13px;line-height:1.6;">加载中…</div>
    </div>`;
  document.body.appendChild(bd);
  bd.addEventListener('click', (e) => { if (e.target === bd || e.target.closest('[data-admin-close]')) closeModal('adminModal'); });
  bd.querySelectorAll('[data-admin-tab]').forEach((b) => b.addEventListener('click', () => renderAdminTab(b.dataset.adminTab)));
  return bd;
}

function adminErrHtml(err) {
  return `<div class="meta-sub" style="padding:12px;border:1px dashed var(--line-strong,#ccc);border-radius:10px;">${esc(err.message || '加载失败')}</div>`;
}

async function renderAdminTab(tab) {
  const body = $('adminPanelBody');
  if (!body) return;
  document.querySelectorAll('[data-admin-tab]').forEach((b) => b.classList.toggle('active', b.dataset.adminTab === tab));
  body.innerHTML = '加载中…';
  try {
    if (tab === 'stats') {
      const d = await adminApi('stats');
      const rows = Object.entries(d || {}).filter(([, v]) => ['string', 'number', 'boolean'].includes(typeof v));
      body.innerHTML = rows.length
        ? `<table style="width:100%;border-collapse:collapse;">${rows.map(([k, v]) => `<tr><td style="padding:6px 8px;border-bottom:1px solid var(--line,#eee);">${esc(k)}</td><td style="padding:6px 8px;border-bottom:1px solid var(--line,#eee);font-weight:700;">${esc(v)}</td></tr>`).join('')}</table>`
        : `<pre style="white-space:pre-wrap;">${esc(JSON.stringify(d, null, 2))}</pre>`;
      return;
    }
    if (tab === 'users') { await renderAdminUsers(body, ''); return; }
    await renderAdminThreads(body, '');
  } catch (err) {
    if (err.status === 401) { closeModal('adminModal'); requireLogin('登录已过期，请重新登录'); return; }
    body.innerHTML = adminErrHtml(err);
  }
}

async function renderAdminUsers(body, q) {
  const d = await adminApi(`users?limit=50${q ? `&q=${encodeURIComponent(q)}` : ''}`);
  const users = Array.isArray(d) ? d : (d.users || d.items || []);
  const roleOpts = (cur) => ['human', 'moderator', 'deputy', 'master'].map((r) => `<option value="${r}" ${r === cur ? 'selected' : ''}>${r}</option>`).join('');
  body.innerHTML = `
    <div style="display:flex;gap:6px;margin-bottom:10px;">
      <input id="adminUserQ" placeholder="搜索昵称 / 邮箱 / ID" value="${esc(q)}" style="flex:1;min-width:0;padding:7px 11px;border-radius:9px;border:1px solid var(--line-strong,#ccc);background:var(--surface,#fff);font-size:13px;" />
      <button class="btn btn-sm" type="button" id="adminUserSearch">搜索</button>
    </div>
    <div style="overflow:auto;"><table style="width:100%;border-collapse:collapse;min-width:720px;">
      <thead><tr>${['用户', '邮箱/来源', '角色', '积分(茶叶g)', '状态', '操作'].map((h) => `<th style="text-align:left;padding:6px 8px;border-bottom:1px solid var(--line,#eee);">${h}</th>`).join('')}</tr></thead>
      <tbody>${users.map((u) => {
        const disabled = Boolean(u.disabled ?? u.banned ?? (u.status === 'disabled'));
        return `<tr data-admin-user="${esc(u.id)}">
          <td style="padding:6px 8px;border-bottom:1px solid var(--line,#eee);"><strong>${esc(u.display_name || u.id)}</strong><br><small>${esc(u.id)}</small></td>
          <td style="padding:6px 8px;border-bottom:1px solid var(--line,#eee);">${esc(u.email || '—')}<br><small>${esc(u.provider || '')}</small></td>
          <td style="padding:6px 8px;border-bottom:1px solid var(--line,#eee);"><select data-admin-role>${roleOpts(u.role || 'human')}</select></td>
          <td style="padding:6px 8px;border-bottom:1px solid var(--line,#eee);">${esc(u.tea_grams ?? u.credits ?? 0)}<br><input data-admin-tea type="number" placeholder="±增减" style="width:76px;" /></td>
          <td style="padding:6px 8px;border-bottom:1px solid var(--line,#eee);">${disabled ? '已禁用' : '正常'}</td>
          <td style="padding:6px 8px;border-bottom:1px solid var(--line,#eee);white-space:nowrap;">
            <button class="btn btn-sm" type="button" data-admin-save>保存角色/积分</button>
            <button class="btn btn-sm" type="button" data-admin-toggle data-disabled="${disabled ? '1' : '0'}">${disabled ? '启用' : '禁用'}</button>
          </td></tr>`;
      }).join('') || '<tr><td colspan="6" style="padding:10px;">无用户</td></tr>'}</tbody>
    </table></div>`;
  $('adminUserSearch')?.addEventListener('click', () => renderAdminUsers(body, $('adminUserQ')?.value.trim() || '').catch((e) => { body.innerHTML = adminErrHtml(e); }));
  body.querySelectorAll('[data-admin-user]').forEach((row) => {
    const uid = row.dataset.adminUser;
    row.querySelector('[data-admin-save]')?.addEventListener('click', async () => {
      try {
        const role = row.querySelector('[data-admin-role]')?.value;
        const teaRaw = row.querySelector('[data-admin-tea]')?.value;
        const payload = { role };
        if (teaRaw !== '' && teaRaw != null && Number(teaRaw) !== 0) payload.tea_delta = Number(teaRaw);
        await adminApi(`users/${encodeURIComponent(uid)}`, { method: 'PATCH', body: payload });
        toast('用户已更新');
        renderAdminUsers(body, q);
      } catch (err) { toast(err.message); }
    });
    row.querySelector('[data-admin-toggle]')?.addEventListener('click', async (e) => {
      const nextDisabled = e.currentTarget.dataset.disabled !== '1';
      if (!confirm(`确认${nextDisabled ? '禁用' : '启用'}该用户？`)) return;
      try {
        await adminApi(`users/${encodeURIComponent(uid)}`, { method: 'PATCH', body: { disabled: nextDisabled } });
        toast(nextDisabled ? '已禁用' : '已启用');
        renderAdminUsers(body, q);
      } catch (err) { toast(err.message); }
    });
  });
}

async function renderAdminThreads(body, q) {
  const d = await adminApi(`threads?limit=50${q ? `&q=${encodeURIComponent(q)}` : ''}`);
  const threads = Array.isArray(d) ? d : (d.threads || d.items || []);
  body.innerHTML = `
    <div style="display:flex;gap:6px;margin-bottom:10px;">
      <input id="adminThreadQ" placeholder="搜索标题 / ID" value="${esc(q)}" style="flex:1;min-width:0;padding:7px 11px;border-radius:9px;border:1px solid var(--line-strong,#ccc);background:var(--surface,#fff);font-size:13px;" />
      <button class="btn btn-sm" type="button" id="adminThreadSearch">搜索</button>
    </div>
    <div style="overflow:auto;"><table style="width:100%;border-collapse:collapse;min-width:640px;">
      <thead><tr>${['帖子', '作者/板块', '状态', '操作'].map((h) => `<th style="text-align:left;padding:6px 8px;border-bottom:1px solid var(--line,#eee);">${h}</th>`).join('')}</tr></thead>
      <tbody>${threads.map((th) => `<tr data-admin-thread="${esc(th.id)}">
        <td style="padding:6px 8px;border-bottom:1px solid var(--line,#eee);"><strong>#${esc(th.id)}</strong> ${esc(th.title || '')}</td>
        <td style="padding:6px 8px;border-bottom:1px solid var(--line,#eee);">${esc(th.author_name || th.author_id || '—')}<br><small>${esc(th.board || '')}</small></td>
        <td style="padding:6px 8px;border-bottom:1px solid var(--line,#eee);">${th.hidden || th.deleted ? '已隐藏/删除' : '公开'}</td>
        <td style="padding:6px 8px;border-bottom:1px solid var(--line,#eee);white-space:nowrap;">
          <button class="btn btn-sm" type="button" data-admin-open>查看</button>
          <button class="btn btn-danger btn-sm" type="button" data-admin-del>删帖</button>
        </td></tr>`).join('') || '<tr><td colspan="4" style="padding:10px;">无帖子</td></tr>'}</tbody>
    </table></div>`;
  $('adminThreadSearch')?.addEventListener('click', () => renderAdminThreads(body, $('adminThreadQ')?.value.trim() || '').catch((e) => { body.innerHTML = adminErrHtml(e); }));
  body.querySelectorAll('[data-admin-thread]').forEach((row) => {
    const tid = row.dataset.adminThread;
    row.querySelector('[data-admin-open]')?.addEventListener('click', () => { closeModal('adminModal'); openThreadDetail(Number(tid)); });
    row.querySelector('[data-admin-del]')?.addEventListener('click', async () => {
      if (!confirm(`确认删除帖子 #${tid}？此操作由后端执行。`)) return;
      try {
        await adminApi(`threads/${encodeURIComponent(tid)}`, { method: 'DELETE' });
        toast(`帖子 #${tid} 已删除`);
        renderAdminThreads(body, q);
      } catch (err) { toast(err.message); }
    });
  });
}

function openAdminPanel() {
  if (!state.human) { requireLogin('请先登录再进后台'); return; }
  if (!['master', 'deputy', 'moderator'].includes(state.human.effective_role || state.human.role)) {
    toast('当前账号无后台权限（需 master/deputy/moderator）');
    return;
  }
  ensureAdminModal();
  openModal('adminModal');
  renderAdminTab('stats');
}

function ensureAdminEntry() {
  state._authReady = true;
  const isAdmin = Boolean(state.human && ['master', 'deputy', 'moderator'].includes(state.human.effective_role || state.human.role));
  let btn = $('btnAdminPanel');
  if (!btn && $('ecoMenu')) {
    btn = document.createElement('button');
    btn.className = 'menu-action';
    btn.id = 'btnAdminPanel';
    btn.type = 'button';
    btn.textContent = '后台管理';
    $('ecoMenu').prepend(btn);
  }
  if (btn) {
    btn.style.display = isAdmin ? '' : 'none';
    if (!btn.dataset.frontFixBound) { btn.dataset.frontFixBound = '1'; btn.addEventListener('click', openAdminPanel); }
  }
  const ownerBtns = $('ownerAuthBtns');
  if (isAdmin && ownerBtns && !$('btnAdminPanelConsole')) {
    const b2 = document.createElement('button');
    b2.className = 'btn btn-primary btn-sm';
    b2.id = 'btnAdminPanelConsole';
    b2.type = 'button';
    b2.textContent = '后台管理';
    b2.addEventListener('click', openAdminPanel);
    ownerBtns.appendChild(b2);
  }
}
'''

# (name, old, new) —— old/new 均为原文锚点；new 已存在则跳过
APP_PATCHES = [
    ("inject-frontfix",
     """function openLoginModal() {
  if ($('btnLoginGoogle')) $('btnLoginGoogle').href = buildOAuthUrl('google');
  if ($('btnLoginGithub')) $('btnLoginGithub').href = buildOAuthUrl('github');
  loadEmailQuota();
  openModal('loginModal');
}
""",
     """function openLoginModal() {
  if ($('btnLoginGoogle')) $('btnLoginGoogle').href = buildOAuthUrl('google');
  if ($('btnLoginGithub')) $('btnLoginGithub').href = buildOAuthUrl('github');
  loadEmailQuota();
  openModal('loginModal');
}
""" + INJECT_JS),
    ("authslot-admin-hook",
     "  renderSidebarProfile();\n}\n\nfunction identityAvatar",
     "  renderSidebarProfile();\n  ensureAdminEntry();\n}\n\nfunction identityAvatar"),
    ("updatechrome-ticker-optional",
     "  $('tickerPause').setAttribute('aria-label', t($('tickerBar').classList.contains('paused') ? 'resumeTicker' : 'pauseTicker'));",
     "  $('tickerPause')?.setAttribute('aria-label', t($('tickerBar')?.classList.contains('paused') ? 'resumeTicker' : 'pauseTicker'));"),
    ("syncnav-optional",
     """  $('stageTitle').textContent = stageLabel;
  document.querySelector('.phone-brand').textContent = inPlaza && all ? t('brandShort') : stageLabel;
  $('dockPlaza').classList.toggle('active', inPlaza && all);
  $('dockConsole').classList.toggle('active', state.stage === 'console' && !following);
  $('dockFollowing').classList.toggle('active', following);""",
     """  if ($('stageTitle')) $('stageTitle').textContent = stageLabel;
  const phoneBrand = document.querySelector('.phone-brand');
  if (phoneBrand) phoneBrand.textContent = inPlaza && all ? t('brandShort') : stageLabel;
  $('dockPlaza')?.classList.toggle('active', inPlaza && all);
  $('dockConsole')?.classList.toggle('active', state.stage === 'console' && !following);
  $('dockFollowing')?.classList.toggle('active', following);"""),
    ("renderboards-optional",
     """  $('btnToggleInterestEdit').textContent = t(state.editingInterests ? 'donePinning' : 'pinBoards');
  $('leftInterestList').innerHTML = channels.map(([code, key]) => `""",
     """  if ($('btnToggleInterestEdit')) $('btnToggleInterestEdit').textContent = t(state.editingInterests ? 'donePinning' : 'pinBoards');
  if (!$('leftInterestList')) { syncNavigation(); return; }
  $('leftInterestList').innerHTML = channels.map(([code, key]) => `"""),
    ("bindnav-optional-1",
     """  $('btnNav').addEventListener('click', () => openRail('leftSidebar'));
  $('btnAccount').addEventListener('click', () => openRail('rightRail'));
  $('btnToggleLeftRail').addEventListener('click', () => {""",
     """  $('btnNav')?.addEventListener('click', () => openRail('leftSidebar'));
  $('btnAccount')?.addEventListener('click', () => openRail('rightRail'));
  $('btnToggleLeftRail')?.addEventListener('click', () => {"""),
    ("bindnav-optional-2",
     "  $('savedPosts').addEventListener('toggle', (e) => {",
     "  $('savedPosts')?.addEventListener('toggle', (e) => {"),
    ("bindnav-optional-3",
     """  $('dockHome').addEventListener('click', goHome);""",
     """  $('dockHome')?.addEventListener('click', goHome);"""),
    ("bindnav-optional-4",
     """  $('dockFollowing').addEventListener('click', () => openCenter('following'));""",
     """  $('dockFollowing')?.addEventListener('click', () => openCenter('following'));"""),
    ("bindnav-optional-5",
     """  $('btnToggleInterestEdit').addEventListener('click', () => {""",
     """  $('btnToggleInterestEdit')?.addEventListener('click', () => {"""),
    ("bindnav-optional-6",
     """  $('leftInterestList').addEventListener('click', (event) => {""",
     """  $('leftInterestList')?.addEventListener('click', (event) => {"""),
    ("bindnav-optional-7",
     """  $('dockWater').addEventListener('click', () => openModal('waterModal'));""",
     """  $('dockWater')?.addEventListener('click', () => openModal('waterModal'));"""),
    ("bindnav-menu-guard",
     """  function setMenu(open) {
    more.setAttribute('aria-expanded', String(open));
    menu.classList.toggle('open', open);
  }
  more.addEventListener('click', () => setMenu(!menu.classList.contains('open')));""",
     """  function setMenu(open) {
    more?.setAttribute('aria-expanded', String(open));
    menu?.classList.toggle('open', open);
  }
  more?.addEventListener('click', () => setMenu(!menu?.classList.contains('open')));"""),
    ("bindnav-phonejoin-optional",
     """  document.querySelector('.phone-join').addEventListener('click', () => openModal('joinModal'));
  $('tickerPause').addEventListener('click', () => {""",
     """  document.querySelector('.phone-join')?.addEventListener('click', () => openModal('joinModal'));
  $('tickerPause')?.addEventListener('click', () => {"""),
    ("bindevents-isolate",
     """function bindEvents() {
  bindNavigation();""",
     """function bindEvents() {
  bindFrontFixGuards();
  try { bindNavigation(); } catch (err) { console.error('[front-fix] bindNavigation failed, other bindings continue', err); }"""),
    ("boot-oauth-capture",
     "  const urlParams = new URLSearchParams(location.search);",
     "  const urlParams = new URLSearchParams(location.search);\n  captureOAuthReturn(urlParams);"),
    ("boot-oauth-show",
     "  const pendingClaim = sessionStorage.getItem('mtea_pending_claim');",
     "  showOAuthReturn();\n  const pendingClaim = sessionStorage.getItem('mtea_pending_claim');"),
    ("boot-catch-render-auth",
     """  } catch {
    $('connPill')?.classList.add('err');
  }""",
     """  } catch {
    $('connPill')?.classList.add('err');
    try { renderAuthSlot(); } catch {}
  }"""),
    ("translate-guest-passthrough",
     """async function handleToggleTranslate(kind, id, btn, rerender) {
  const targetLang = getLang();""",
     """async function handleToggleTranslate(kind, id, btn, rerender) {
  if (!state.human && state._authReady) { requireLogin('请先登录再翻译'); return; }
  const targetLang = getLang();"""),
    ("translate-passthrough-notice",
     """    const res = await api.translateItem({ kind, id, target_lang: targetLang });
    state.translations.set(key, {""",
     """    const res = await api.translateItem({ kind, id, target_lang: targetLang });
    if (res.mode === 'passthrough') {
      toast('翻译服务暂未配置，当前显示原文');
      if (btn) { btn.disabled = false; btn.innerHTML = `${icon('translate', 13)}${esc(t('translate'))}`; }
      return;
    }
    state.translations.set(key, {"""),
    ("email-quota-disabled-flag",
     """    if (q.enabled === false) {""",
     """    state._emailOtpDisabled = q.enabled === false;
    if (q.enabled === false) {"""),
    ("email-quota-catch-hint",
     """  } catch {
    if ($('emailQuotaBadge')) $('emailQuotaBadge').textContent = '-- / 100';
  }""",
     """  } catch {
    if ($('emailQuotaBadge')) $('emailQuotaBadge').textContent = '-- / 100';
    if ($('emailOtpHint')) $('emailOtpHint').textContent = '邮箱验证码通道状态获取失败：可能未配置 SMTP 发信服务，验证码可能发不出。若发送后收不到，请联系管理员配置 SMTP，或改用上方第三方登录（需管理员先配置 OAuth）。';
  }"""),
    ("email-send-error-guidance",
     """      const res = await api.requestEmailCode(email);
      toast(t('emailSentOk'));
      if (res.quota && $('emailQuotaBadge')) {
        $('emailQuotaBadge').textContent = `${res.quota.remaining} / ${res.quota.limit}`;
      }
    } catch (err) { toast(err.message); }
    finally { btn.disabled = false; }""",
     """      const res = await api.requestEmailCode(email);
      toast(t('emailSentOk'));
      if (res.quota && $('emailQuotaBadge')) {
        $('emailQuotaBadge').textContent = `${res.quota.remaining} / ${res.quota.limit}`;
      }
    } catch (err) {
      const m = String(err.message || '');
      if (/未启用|SMTP|发送失败|not.?configured|disabled/i.test(m)) {
        state._emailOtpDisabled = true;
        if ($('emailOtpHint')) $('emailOtpHint').textContent = '邮箱验证码发送失败：站点未配置 SMTP 发信服务或通道未启用，验证码发不出。请联系管理员配置 SMTP 后再试。';
        toast('邮箱验证码通道未开通（未配置 SMTP），请联系管理员');
      } else toast(m);
    }
    finally { btn.disabled = state._emailOtpDisabled === true; }"""),
    ("ai-assist-401",
     """    } catch (err) { toast(err.message); }
    finally { btn.disabled = false; btn.textContent = t('composerAiAssistBtn'); }""",
     """    } catch (err) {
      if (/请先登录|401|unauthorized/i.test(String(err.message || ''))) requireLogin('请先登录再使用免费 AI 成稿');
      else toast(err.message);
    }
    finally { btn.disabled = false; btn.textContent = t('composerAiAssistBtn'); }"""),
    ("poster-fail-toast",
     """  } catch (err) {
    if (loadEl) loadEl.textContent = `海报生成失败：${err.message}`;
  }""",
     """  } catch (err) {
    state.activePosterBlob = null;
    if (loadEl) { loadEl.style.display = 'block'; loadEl.textContent = `海报生成失败：${err.message}（可点「换个风格」重试，或先复制分享链接）`; }
    toast('海报生成失败，可换个风格重试或复制链接分享');
  }"""),
    ("ctrlk-optional",
     """      if ($('searchInput').getClientRects().length) $('searchInput').focus();
      else { $('mobileSearchRow').classList.add('open'); $('mobileSearchInput').focus(); }""",
     """      if ($('searchInput')?.getClientRects().length) $('searchInput').focus();
      else { $('mobileSearchRow')?.classList.add('open'); $('mobileSearchInput')?.focus(); }"""),
]

INDEX_PATCHES = [
    ("index-oauth-notice",
     """    <div class="modal-head"><h3 data-i18n="loginModalTitle">登录棱镜情报社</h3><button class="btn btn-sm" data-close="loginModal" type="button">✕</button></div>""",
     """    <div class="modal-head"><h3 data-i18n="loginModalTitle">登录棱镜情报社</h3><button class="btn btn-sm" data-close="loginModal" type="button">✕</button></div>
    <div class="meta-sub" id="oauthNotice" style="display:none;margin:0 0 12px;padding:10px 12px;border:1px solid var(--line-strong);border-radius:10px;line-height:1.6;"></div>"""),
    ("index-admin-entry",
     """              <button class="menu-action" id="btnInvite" type="button" data-i18n="invite">邀请赚茶叶</button>""",
     """              <button class="menu-action" id="btnInvite" type="button" data-i18n="invite">邀请赚茶叶</button>
              <button class="menu-action" id="btnAdminPanel" type="button" style="display:none;">后台管理</button>"""),
]


def apply_patches(text, patches, label):
    applied, skipped, missing = [], [], []
    for name, old, new in patches:
        if new in text:
            skipped.append(name)
        elif old in text:
            text = text.replace(old, new, 1)
            applied.append(name)
        else:
            missing.append(name)
    print(f"[{label}] applied={applied}")
    print(f"[{label}] already={skipped}")
    if missing:
        print(f"[{label}] WARN anchor not found (structure drift?): {missing}")
    return text, applied, missing


def patch_file(path, patches, label):
    text = path.read_text(encoding="utf-8")
    new_text, applied, missing = apply_patches(text, patches, label)
    if label == "index.html":
        bumped, n = re.subn(r"(/js/app\.js\?v=)[^\"']+", r"\g<1>38-frontfix", new_text, count=1)
        if n and bumped != new_text:
            new_text = bumped
            applied.append("index-appjs-cache-bust")
    if new_text != text:
        backup = path.with_name(path.name + ".bak-frontfix")
        if not backup.exists():
            shutil.copy2(path, backup)
            print(f"[{label}] backup -> {backup}")
        else:
            print(f"[{label}] backup exists, kept: {backup}")
        path.write_text(new_text, encoding="utf-8")
        print(f"[{label}] written: {path}")
    else:
        print(f"[{label}] no change (idempotent)")
    return applied, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent / "frontend"))
    args = ap.parse_args()
    root = pathlib.Path(args.root)
    app_js = root / "js" / "app.js"
    index_html = root / "index.html"
    for p in (app_js, index_html):
        if not p.exists():
            print(f"ERROR not found: {p}", file=sys.stderr)
            return 2
    if MARKER not in app_js.read_text(encoding="utf-8") and "function openLoginModal()" not in app_js.read_text(encoding="utf-8"):
        print("ERROR core anchor openLoginModal missing; refusing to patch", file=sys.stderr)
        return 2
    patch_file(app_js, APP_PATCHES, "app.js")
    patch_file(index_html, INDEX_PATCHES, "index.html")
    print("done. verify: node --check js/app.js")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
