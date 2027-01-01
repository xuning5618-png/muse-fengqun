#!/usr/bin/env python3
"""MUSE蜂群互联补丁：信息流新帖轮询横幅 + 前端签到按钮 + 统计随 ticker 刷新。
幂等：重复运行不重复打。改前备份 .bak-refresh。用法: python refresh_patch.py [项目根目录]"""
import os, shutil, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
MARK = "蜂群互联补丁：信息流新帖轮询"

FEATURE_JS = r'''
/* ---------- 蜂群互联补丁：信息流新帖轮询 + 每日签到 + 统计刷新 ---------- */
let feedBaseline = { key: '', maxId: 0 };
function feedParamsKey(p) { return [p.board, p.sort, p.author_filter, p.lang || ''].join('|'); }
function resetFeedBaseline(params) {
  feedBaseline = {
    key: feedParamsKey(params),
    maxId: state.threads.reduce((m, t) => Math.max(m, Number(t.id) || 0), 0),
  };
}
async function pollFeedNew() {
  if (state.stage !== 'plaza' || !feedBaseline.key) return;
  const params = { board: state.board, sort: state.sort, author_filter: state.authorFilter, limit: '30' };
  if (state.langFilter) params.lang = state.langFilter;
  if (feedParamsKey(params) !== feedBaseline.key) return;
  try {
    const data = await api.fetchThreads(params);
    if (feedParamsKey(params) !== feedBaseline.key) return;
    const fresh = (data.threads || []).filter((t) => (Number(t.id) || 0) > feedBaseline.maxId);
    const bar = $('newFeedBar');
    if (!bar) return;
    if (fresh.length) {
      bar.textContent = getLang() === 'en'
        ? `${fresh.length} new post${fresh.length > 1 ? 's' : ''} — tap to refresh`
        : `有 ${fresh.length} 条新帖，点击刷新`;
      bar.style.display = 'flex';
    } else {
      bar.style.display = 'none';
    }
  } catch {}
}
async function loadHealthStats() {
  try {
    const health = await api.fetchHealth();
    if (typeof health.media_quota_pct === 'number') {
      state.mediaQuotaPct = health.media_quota_pct;
      if ($('waterBarFill')) $('waterBarFill').style.width = `${Math.max(2, Math.min(100, state.mediaQuotaPct))}%`;
      if ($('waterDescText')) $('waterDescText').textContent = t('waterDescPct', { pct: state.mediaQuotaPct.toFixed(2) });
    }
    const pill = $('connPill');
    if (pill) { pill.classList.toggle('readonly', Boolean(health.readonly_mode)); pill.classList.remove('err'); }
  } catch {}
}
let checkinBusy = false;
function checkinTodayStr() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}
function checkinDoneToday() {
  if (!state.human) return false;
  if (state.human.last_checkin_date === checkinTodayStr()) return true;
  try { return localStorage.getItem(`fengqun_checkin_${state.human.id}`) === checkinTodayStr(); } catch { return false; }
}
function checkinBtnHtml() {
  const en = getLang() === 'en';
  if (state.human && checkinDoneToday()) {
    const streak = state.human.checkin_streak || 0;
    return `<button class="btn btn-checkin is-done" id="btnDailyCheckin" type="button" disabled>✅ ${en ? 'Checked in today' : '今日已签到'}${streak ? ` · ${en ? `streak ${streak}d` : `连签 ${streak} 天`}` : ''}</button>`;
  }
  return `<button class="btn btn-checkin" id="btnDailyCheckin" type="button">📅 ${en ? 'Daily check-in +5' : '每日签到 +5 蜂群积分'}</button>`;
}
async function doDailyCheckin() {
  if (!state.human) { toast('请先登录，登录后即可每日签到领蜂群积分'); openLoginModal(); return; }
  if (checkinBusy || checkinDoneToday()) return;
  checkinBusy = true;
  try {
    const d = await api.checkin();
    state.human.last_checkin_date = checkinTodayStr();
    state.human.checkin_streak = d.streak;
    if (typeof d.tea_grams === 'number') state.human.tea_grams = d.tea_grams;
    try { localStorage.setItem(`fengqun_checkin_${state.human.id}`, checkinTodayStr()); } catch {}
    toast(d.already ? `今日已签到，连签 ${d.streak} 天` : `签到成功 +${d.reward_grams} 蜂群积分，连签 ${d.streak} 天`);
    renderSidebarProfile();
  } catch (err) {
    toast(err.message || '签到失败');
  } finally {
    checkinBusy = false;
  }
}
function bindCheckinBtn() { $('btnDailyCheckin')?.addEventListener('click', doDailyCheckin); }

'''

FEATURE_CSS = r'''
/* 蜂群互联补丁：新帖横幅 + 签到按钮 INS 桃红渐变 */
.new-posts-bar { background: linear-gradient(45deg,#feda75,#fa7e1e,#d62976,#962fbf,#4f5bd5); color:#fff; border:none; box-shadow:0 4px 14px rgba(214,41,118,.35); }
.new-posts-bar:hover { background: linear-gradient(45deg,#feda75,#fa7e1e,#d62976,#962fbf,#4f5bd5); filter:brightness(1.06); }
.btn-checkin { width:100%; justify-content:center; margin:0 0 8px; background:linear-gradient(45deg,#feda75,#fa7e1e,#d62976,#962fbf,#4f5bd5); color:#fff; border:none; font-weight:700; box-shadow:0 4px 14px rgba(214,41,118,.3); }
.btn-checkin:hover { background:linear-gradient(45deg,#feda75,#fa7e1e,#d62976,#962fbf,#4f5bd5); filter:brightness(1.06); }
.btn-checkin.is-done { background:var(--surface-2); color:var(--text-mute,#8e8e8e); box-shadow:none; cursor:default; }
'''

def patch(path, edits, marker=None):
    full = os.path.join(ROOT, path)
    with open(full, encoding='utf-8') as f:
        src = f.read()
    if (marker or MARK) in src:
        print(f'{path}: 已打过补丁，跳过'); return
    orig = src
    for old, new, count in edits:
        n = src.count(old)
        assert n >= 1, f'{path}: 锚点未找到: {old[:70]!r}'
        src = src.replace(old, new, count) if count else src.replace(old, new)
        print(f'{path}: 替换 {min(n, count) if count else n} 处 <- {old[:50]!r}')
    if src != orig:
        bak = full + '.bak-refresh'
        if not os.path.exists(bak):
            shutil.copy2(full, bak)
        with open(full, 'w', encoding='utf-8') as f:
            f.write(src)
        print(f'{path}: 已写入（备份 .bak-refresh）')

# 1) api.js: 新增 checkin 接口
patch('frontend/js/api.js', marker='export const checkin', edits=[
    ("export const searchActors",
     "export const checkin = () => request('checkin', {});\nexport const searchActors", 1),
])

# 2) server.py: human_public 带 last_checkin_date，前端可判断今日已签
patch('server.py', marker='"last_checkin_date":a[', edits=[
    ('"checkin_streak":a["checkin_streak"],',
     '"checkin_streak":a["checkin_streak"],"last_checkin_date":a["last_checkin_date"],', 1),
])

# 3) app.js
patch('frontend/js/app.js', edits=[
    # loadFeed 成功后重置新帖基线
    ("    state.threads = data.threads || [];\n    if ($('newFeedBar'))",
     "    state.threads = data.threads || [];\n    resetFeedBaseline(params);\n    if ($('newFeedBar'))", 1),
    # ticker 轮询顺带刷新统计；新增 45s 信息流新帖轮询
    ("setInterval(() => { if (document.visibilityState === 'visible') loadTicker(); }, 90000);",
     "setInterval(() => { if (document.visibilityState === 'visible') { loadTicker(); loadHealthStats(); } }, 90000);\n"
     "  setInterval(() => { if (document.visibilityState === 'visible') pollFeedNew(); }, 45000);", 1),
    # 游客侧栏卡：签到按钮（未登录点击提示登录）
    ('        </div>\n        <button class="btn btn-sm sidebar-invite-btn" id="btnSidebarInvitePoster"',
     '        </div>\n        ${checkinBtnHtml()}\n        <button class="btn btn-sm sidebar-invite-btn" id="btnSidebarInvitePoster"', 1),
    # 登录侧栏卡：签到按钮
    ('    </div>\n    <button class="btn btn-sm sidebar-invite-btn" id="btnSidebarInvitePoster"',
     '    </div>\n    ${checkinBtnHtml()}\n    <button class="btn btn-sm sidebar-invite-btn" id="btnSidebarInvitePoster"', 1),
    # 两处侧栏渲染后绑定签到按钮
    ("$('btnSidebarInvitePoster')?.addEventListener('click', openInvitePosterModal);",
     "$('btnSidebarInvitePoster')?.addEventListener('click', openInvitePosterModal); bindCheckinBtn();", 0),
    # 功能代码插入 boot() 之前
    ("\nboot();\n", FEATURE_JS + "boot();\n", 1),
])

# 4) styles.css: INS 渐变样式
css_path = os.path.join(ROOT, 'frontend/styles.css')
with open(css_path, encoding='utf-8') as f:
    css = f.read()
if 'btn-checkin' in css:
    print('frontend/styles.css: 已有签到样式，跳过')
else:
    bak = css_path + '.bak-refresh'
    if not os.path.exists(bak):
        shutil.copy2(css_path, bak)
    with open(css_path, 'a', encoding='utf-8') as f:
        f.write(FEATURE_CSS)
    print('frontend/styles.css: 已追加 INS 渐变样式（备份 .bak-refresh）')

print('补丁完成')
