// MUSE蜂群互联 — 前端即时通讯 + 实时语音模块
// 原生 ES module，无依赖。同源 API，cookie 登录，响应 { ok, data }。
// 用法：<script type="module" src="/chat.js"></script>（自动初始化）
//   或 import { initChat } from './chat.js'; initChat({ autoOpen:false });
// 安全：所有用户文本一律 textContent 渲染，禁止 innerHTML 拼接用户数据，防 XSS。

const GRADIENT = 'linear-gradient(45deg,#feda75,#fa7e1e,#d62976,#962fbf,#4f5bd5)';
const API = '/api/chat';

// ---------------------------------------------------------------- 状态
const S = {
  me: null,               // 当前登录用户 {id, display_name, ...}，null=未登录/未知
  meChecked: false,
  conversations: [],      // 会话列表
  people: [],             // 成员/新人列表
  activeId: null,         // 当前打开的会话 id
  messages: new Map(),    // convId -> [msg]
  unread: new Map(),      // convId -> 未读数（本地维护，与服务端 unread_count 合并）
  open: false,
  mobileView: 'list',     // list | chat | people（移动端单栏切换）
  sse: null,
  sseRetryMs: 1000,
  heartbeatTimer: null,
  rtcConfig: null,        // {iceServers, turn_configured, note}
  call: null,             // 1对1通话状态
  pendingInvite: null,    // 待接听的来电 {conversationId, fromId, fromName}
  voiceRoom: null,        // 小组语音房状态
  ttsOn: localStorage.getItem('muse-im-tts') !== 'off',
  recognizing: false,
  els: {},
};

// ---------------------------------------------------------------- 工具
function h(tag, cls, text) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text != null) el.textContent = String(text);
  return el;
}
function asArray(data, ...keys) {
  if (Array.isArray(data)) return data;
  if (data && typeof data === 'object') {
    for (const k of keys) if (Array.isArray(data[k])) return data[k];
    for (const v of Object.values(data)) if (Array.isArray(v)) return v;
  }
  return [];
}
function personName(p) {
  if (!p) return '未知成员';
  return p.display_name || p.name || p.username || p.email || ('成员 ' + String(p.id ?? '').slice(0, 8));
}
function myId() { return S.me ? String(S.me.id) : null; }
function fmtTime(ts) {
  if (!ts) return '';
  const d = new Date(ts);
  if (Number.isNaN(d.getTime())) return '';
  const now = new Date();
  const hm = d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false });
  return d.toDateString() === now.toDateString()
    ? hm
    : `${d.getMonth() + 1}/${d.getDate()} ${hm}`;
}
function fmtDuration(sec) {
  const m = Math.floor(sec / 60), s = sec % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}
function isNewcomer(p) {
  if (!p || !p.created_at) return false;
  const t = new Date(p.created_at).getTime();
  return !Number.isNaN(t) && Date.now() - t < 7 * 24 * 3600 * 1000; // 7 天内入驻
}

let toastTimer = null;
function toast(msg, ms = 3600) {
  let t = S.els.toast;
  if (!t) { t = h('div', 'muse-im-toast'); document.body.appendChild(t); S.els.toast = t; }
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), ms);
}

// ---------------------------------------------------------------- API
async function api(path, opts = {}) {
  let res;
  try {
    res = await fetch(path, {
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      ...opts,
      body: opts.body != null ? JSON.stringify(opts.body) : undefined,
    });
  } catch (e) {
    throw new Error('网络请求失败，请检查连接后重试');
  }
  let json = null;
  try { json = await res.json(); } catch { /* 非 JSON 响应 */ }
  if (!res.ok || (json && json.ok === false)) {
    const msg = (json && (json.error || json.message)) || `请求失败（${res.status}）`;
    const err = new Error(msg);
    err.status = res.status;
    throw err;
  }
  return json ? json.data : null;
}
const apiGet = (p) => api(p);
const apiPost = (p, body) => api(p, { method: 'POST', body: body ?? {} });

async function checkMe() {
  try {
    const data = await apiGet('/api/auth/me');
    S.me = (data && (data.user || data)) || null;
    if (S.me && S.me.id == null) S.me = null;
  } catch {
    S.me = null; // 未登录不报错，点按钮时再提示
  }
  S.meChecked = true;
  return S.me;
}

async function loadConversations() {
  const data = await apiGet(`${API}/conversations`);
  S.conversations = asArray(data, 'conversations', 'items');
  for (const c of S.conversations) {
    const n = c.unread_count ?? c.unread ?? 0;
    if (String(c.id) !== String(S.activeId)) S.unread.set(String(c.id), Number(n) || 0);
  }
  renderConversations();
  renderBadge();
}
async function loadPeople() {
  const data = await apiGet(`${API}/people`);
  S.people = asArray(data, 'people', 'items', 'members');
  renderPeople();
}
async function loadMessages(convId) {
  const data = await apiGet(`${API}/conversations/${encodeURIComponent(convId)}/messages`);
  const list = asArray(data, 'messages', 'items');
  S.messages.set(String(convId), list);
  if (String(S.activeId) === String(convId)) renderMessages();
}
async function markRead(convId) {
  S.unread.set(String(convId), 0);
  renderBadge(); renderConversations();
  try { await apiPost(`${API}/conversations/${encodeURIComponent(convId)}/read`, {}); }
  catch { /* 已读回执失败不打扰用户 */ }
}
async function sendSignal(conversationId, toActorId, kind, payload) {
  return apiPost(`${API}/signal`, {
    conversation_id: conversationId,
    to_actor_id: toActorId ?? null,
    kind,
    payload: payload ?? {},
  });
}
async function getRtcConfig() {
  if (S.rtcConfig) return S.rtcConfig;
  try {
    const data = await apiGet(`${API}/rtc-config`);
    S.rtcConfig = {
      iceServers: (data && data.iceServers) || [{ urls: 'stun:stun.l.google.com:19302' }],
      turn_configured: !!(data && data.turn_configured),
      note: (data && data.note) || '',
    };
  } catch {
    S.rtcConfig = { iceServers: [{ urls: 'stun:stun.l.google.com:19302' }], turn_configured: false, note: '' };
  }
  return S.rtcConfig;
}

// ---------------------------------------------------------------- 会话辅助
function convById(id) { return S.conversations.find((c) => String(c.id) === String(id)) || null; }
function convMembers(c) {
  // 兼容 members 为对象数组 / id 数组 / member_ids
  const raw = c.members || c.member_ids || c.participants || [];
  return raw.map((m) => (m && typeof m === 'object' ? m : { id: m }));
}
function otherMember(c) {
  const me = myId();
  const others = convMembers(c).filter((m) => String(m.id) !== me);
  if (others.length) {
    const found = S.people.find((p) => String(p.id) === String(others[0].id));
    return { ...others[0], ...(found || {}) };
  }
  return null;
}
function convTitle(c) {
  if (c.title) return c.title;
  const other = otherMember(c);
  if (other) return personName(other);
  return { dm: '私聊', group: '小组', project: '项目组', ai: '我的 AI' }[c.type] || '会话';
}
function convTypeLabel(c) {
  return { dm: '私聊', group: '小组', project: '项目', ai: 'AI' }[c.type] || c.type || '';
}
function totalUnread() {
  let n = 0;
  for (const v of S.unread.values()) n += v || 0;
  return n;
}

// ---------------------------------------------------------------- CSS（自带注入，INS 风格：桃红渐变 + 白底黑字 + #dbdbdb 边框）
function injectCSS() {
  if (document.getElementById('muse-im-css')) return;
  const style = document.createElement('style');
  style.id = 'muse-im-css';
  style.textContent = `
.muse-im-btn{position:fixed;right:20px;bottom:20px;z-index:99990;border:none;cursor:pointer;
  padding:12px 20px;border-radius:999px;color:#fff;font-size:15px;font-weight:600;
  background:${GRADIENT};box-shadow:0 6px 20px rgba(214,41,118,.35);font-family:inherit}
.muse-im-btn:hover{filter:brightness(1.06)}
.muse-im-badge{position:absolute;top:-6px;right:-6px;min-width:20px;height:20px;padding:0 5px;
  border-radius:999px;background:#ed4956;color:#fff;font-size:12px;line-height:20px;text-align:center;
  border:2px solid #fff;display:none}
.muse-im-drawer{position:fixed;right:16px;bottom:76px;z-index:99991;width:min(980px,96vw);
  height:min(680px,92vh);background:#fff;color:#000;border:1px solid #dbdbdb;border-radius:16px;
  box-shadow:0 12px 40px rgba(0,0,0,.18);display:none;flex-direction:column;overflow:hidden;
  font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;font-size:14px}
.muse-im-drawer.open{display:flex}
.muse-im-head{display:flex;align-items:center;gap:10px;padding:12px 16px;border-bottom:1px solid #dbdbdb}
.muse-im-head .title{font-weight:700;font-size:16px;background:${GRADIENT};
  -webkit-background-clip:text;background-clip:text;color:transparent}
.muse-im-head .spacer{flex:1}
.muse-im-iconbtn{border:1px solid #dbdbdb;background:#fff;border-radius:8px;padding:5px 10px;
  cursor:pointer;font-size:13px;color:#000;font-family:inherit}
.muse-im-iconbtn:hover{background:#fafafa}
.muse-im-iconbtn.primary{border:none;color:#fff;background:${GRADIENT};font-weight:600}
.muse-im-iconbtn:disabled{opacity:.45;cursor:not-allowed}
.muse-im-tabs{display:none;border-bottom:1px solid #dbdbdb}
.muse-im-tabs button{flex:1;border:none;background:#fff;padding:10px 0;cursor:pointer;font-size:14px;color:#737373;font-family:inherit}
.muse-im-tabs button.on{color:#000;font-weight:700;box-shadow:inset 0 -2px 0 #d62976}
.muse-im-body{flex:1;display:grid;grid-template-columns:260px 1fr 240px;min-height:0}
.muse-im-col{display:flex;flex-direction:column;min-height:0;min-width:0}
.muse-im-col.list{border-right:1px solid #dbdbdb}
.muse-im-col.people{border-left:1px solid #dbdbdb}
.muse-im-colhead{padding:10px 14px;font-weight:700;border-bottom:1px solid #dbdbdb;
  display:flex;align-items:center;justify-content:space-between;gap:8px}
.muse-im-scroll{flex:1;overflow-y:auto;min-height:0}
.muse-im-item{display:flex;gap:10px;align-items:center;padding:10px 14px;cursor:pointer;border-bottom:1px solid #f2f2f2}
.muse-im-item:hover{background:#fafafa}
.muse-im-item.active{background:#fdf2f8}
.muse-im-avatar{width:40px;height:40px;border-radius:50%;flex:none;display:flex;align-items:center;
  justify-content:center;color:#fff;font-weight:700;font-size:16px;background:${GRADIENT};
  position:relative;overflow:hidden}
.muse-im-avatar img{width:100%;height:100%;object-fit:cover}
.muse-im-dot{position:absolute;right:0;bottom:0;width:11px;height:11px;border-radius:50%;
  background:#c7c7c7;border:2px solid #fff}
.muse-im-dot.on{background:#2ecc71}
.muse-im-item-main{flex:1;min-width:0}
.muse-im-item-name{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.muse-im-item-sub{color:#737373;font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.muse-im-tag{display:inline-block;font-size:11px;padding:1px 6px;border-radius:999px;color:#fff;
  background:${GRADIENT};margin-left:6px;vertical-align:1px}
.muse-im-tag.gray{background:#efefef;color:#737373}
.muse-im-unread{min-width:20px;height:20px;padding:0 6px;border-radius:999px;background:#ed4956;
  color:#fff;font-size:12px;line-height:20px;text-align:center;flex:none}
.muse-im-chathead{padding:10px 16px;border-bottom:1px solid #dbdbdb;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.muse-im-chathead .name{font-weight:700;font-size:15px}
.muse-im-msgs{flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:10px;background:#fff;min-height:0}
.muse-im-row{display:flex;flex-direction:column;max-width:78%}
.muse-im-row.mine{align-self:flex-end;align-items:flex-end}
.muse-im-row.theirs{align-self:flex-start;align-items:flex-start}
.muse-im-bubble{padding:9px 13px;border-radius:18px;line-height:1.5;word-break:break-word;white-space:pre-wrap}
.muse-im-row.mine .muse-im-bubble{background:${GRADIENT};color:#fff;border-bottom-right-radius:6px}
.muse-im-row.theirs .muse-im-bubble{background:#efefef;color:#000;border-bottom-left-radius:6px}
.muse-im-meta{font-size:11px;color:#a8a8a8;margin-top:3px}
.muse-im-empty{color:#a8a8a8;text-align:center;padding:32px 16px;line-height:1.7}
.muse-im-composer{display:flex;gap:8px;align-items:flex-end;padding:12px;border-top:1px solid #dbdbdb}
.muse-im-input{flex:1;border:1px solid #dbdbdb;border-radius:20px;padding:10px 14px;font-size:14px;
  outline:none;resize:none;font-family:inherit;max-height:110px;color:#000;background:#fff}
.muse-im-input:focus{border-color:#d62976}
.muse-im-send{border:none;color:#fff;background:${GRADIENT};border-radius:999px;padding:10px 18px;
  cursor:pointer;font-weight:600;font-family:inherit;flex:none}
.muse-im-round{width:42px;height:42px;border-radius:50%;border:1px solid #dbdbdb;background:#fff;
  cursor:pointer;font-size:18px;flex:none;color:#000}
.muse-im-round.rec{border:none;color:#fff;background:${GRADIENT};animation:muse-im-pulse 1.2s infinite}
@keyframes muse-im-pulse{0%,100%{transform:scale(1)}50%{transform:scale(1.1)}}
.muse-im-voicebar{display:none;align-items:center;gap:10px;flex-wrap:wrap;padding:10px 16px;
  border-bottom:1px solid #dbdbdb;background:#fdf2f8}
.muse-im-voicebar.show{display:flex}
.muse-im-vmember{display:flex;align-items:center;gap:6px;border:1px solid #dbdbdb;background:#fff;
  border-radius:999px;padding:4px 10px;font-size:13px}
.muse-im-vmember .st{color:#737373;font-size:12px}
.muse-im-toast{position:fixed;left:50%;bottom:96px;transform:translateX(-50%) translateY(16px);
  z-index:99999;background:#262626;color:#fff;padding:11px 18px;border-radius:10px;font-size:14px;
  opacity:0;pointer-events:none;transition:.25s;max-width:88vw;text-align:center;line-height:1.5}
.muse-im-toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
.muse-im-modal-mask{position:fixed;inset:0;z-index:99995;background:rgba(0,0,0,.45);
  display:flex;align-items:center;justify-content:center;padding:16px}
.muse-im-modal{background:#fff;color:#000;border-radius:16px;width:min(420px,94vw);max-height:88vh;
  display:flex;flex-direction:column;overflow:hidden;border:1px solid #dbdbdb;
  font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif}
.muse-im-modal-head{padding:16px;font-weight:700;font-size:16px;border-bottom:1px solid #dbdbdb;text-align:center}
.muse-im-modal-body{padding:16px;overflow-y:auto}
.muse-im-modal-foot{display:flex;border-top:1px solid #dbdbdb}
.muse-im-modal-foot button{flex:1;border:none;background:#fff;padding:14px 0;font-size:15px;cursor:pointer;font-family:inherit;color:#000}
.muse-im-modal-foot button+button{border-left:1px solid #dbdbdb}
.muse-im-modal-foot button.primary{color:#d62976;font-weight:700}
.muse-im-textin{width:100%;box-sizing:border-box;border:1px solid #dbdbdb;border-radius:10px;
  padding:10px 12px;font-size:14px;outline:none;font-family:inherit;color:#000}
.muse-im-check{display:flex;align-items:center;gap:10px;padding:9px 4px;cursor:pointer;border-bottom:1px solid #f2f2f2}
.muse-im-check input{width:18px;height:18px;accent-color:#d62976}
.muse-im-call{text-align:center;padding:8px 0 4px}
.muse-im-call .who{font-size:19px;font-weight:700;margin:10px 0 4px}
.muse-im-call .status{color:#737373;margin-bottom:14px}
.muse-im-call .timer{font-size:26px;font-weight:700;margin:6px 0 14px;font-variant-numeric:tabular-nums}
.muse-im-callbtns{display:flex;gap:14px;justify-content:center;padding-bottom:6px}
.muse-im-callbtns button{border:none;border-radius:999px;padding:12px 26px;font-size:15px;cursor:pointer;font-family:inherit}
.muse-im-callbtns .hangup{background:#ed4956;color:#fff;font-weight:700}
.muse-im-callbtns .accept{background:#2ecc71;color:#fff;font-weight:700}
.muse-im-callbtns .ghost{background:#efefef;color:#000}
@media (max-width:760px){
  .muse-im-drawer{right:2vw;bottom:84px;width:96vw;height:88vh}
  .muse-im-tabs{display:flex}
  .muse-im-body{grid-template-columns:1fr}
  .muse-im-col{display:none;border:none!important}
  .muse-im-body[data-view="list"] .muse-im-col.list{display:flex}
  .muse-im-body[data-view="chat"] .muse-im-col.chat{display:flex}
  .muse-im-body[data-view="people"] .muse-im-col.people{display:flex}
}`;
  document.head.appendChild(style);
}

// ---------------------------------------------------------------- UI 构建
function avatarEl(person, size) {
  const a = h('div', 'muse-im-avatar');
  if (size) { a.style.width = size + 'px'; a.style.height = size + 'px'; }
  const name = personName(person);
  if (person && person.avatar_url) {
    const img = document.createElement('img');
    img.src = person.avatar_url; // 属性赋值，非 HTML 拼接
    img.alt = name;
    img.onerror = () => { img.remove(); a.appendChild(h('span', '', name.slice(0, 1))); };
    a.appendChild(img);
  } else {
    a.appendChild(h('span', '', name.slice(0, 1).toUpperCase()));
  }
  if (person && 'online' in person) {
    a.appendChild(h('span', 'muse-im-dot' + (person.online ? ' on' : '')));
  }
  return a;
}

function buildUI() {
  injectCSS();
  const btn = h('button', 'muse-im-btn', '💬 互联');
  btn.setAttribute('aria-label', '打开互联聊天');
  const badge = h('span', 'muse-im-badge');
  btn.appendChild(badge);
  btn.addEventListener('click', toggleDrawer);
  document.body.appendChild(btn);
  S.els.btn = btn; S.els.badge = badge;

  const drawer = h('div', 'muse-im-drawer');
  drawer.setAttribute('role', 'dialog');
  drawer.setAttribute('aria-label', '互联聊天面板');

  const head = h('div', 'muse-im-head');
  head.appendChild(h('span', 'title', 'MUSE 互联'));
  head.appendChild(h('span', 'spacer'));
  const newGroupBtn = h('button', 'muse-im-iconbtn primary', '＋ 新建小组');
  newGroupBtn.addEventListener('click', openNewGroupModal);
  const closeBtn = h('button', 'muse-im-iconbtn', '✕ 关闭');
  closeBtn.addEventListener('click', () => setOpen(false));
  head.append(newGroupBtn, closeBtn);

  const tabs = h('div', 'muse-im-tabs');
  S.els.tabs = {};
  for (const [key, label] of [['list', '会话'], ['chat', '聊天'], ['people', '成员']]) {
    const b = h('button', '', label);
    b.addEventListener('click', () => setMobileView(key));
    tabs.appendChild(b);
    S.els.tabs[key] = b;
  }

  const body = h('div', 'muse-im-body');
  body.dataset.view = S.mobileView;
  S.els.body = body;

  // 左：会话列表
  const listCol = h('div', 'muse-im-col list');
  const listHead = h('div', 'muse-im-colhead', '会话');
  const refreshBtn = h('button', 'muse-im-iconbtn', '刷新');
  refreshBtn.addEventListener('click', () => refreshAll().catch((e) => toast(e.message)));
  listHead.appendChild(refreshBtn);
  const convScroll = h('div', 'muse-im-scroll');
  listCol.append(listHead, convScroll);
  S.els.convScroll = convScroll;

  // 中：聊天
  const chatCol = h('div', 'muse-im-col chat');
  const chatHead = h('div', 'muse-im-chathead');
  S.els.chatHead = chatHead;
  const voiceBar = h('div', 'muse-im-voicebar');
  S.els.voiceBar = voiceBar;
  const msgs = h('div', 'muse-im-msgs');
  S.els.msgs = msgs;
  const composer = h('div', 'muse-im-composer');
  const micBtn = h('button', 'muse-im-round', '🎤');
  micBtn.title = '语音输入（与自己 AI 对话时可用）';
  micBtn.setAttribute('aria-label', '语音输入');
  micBtn.addEventListener('click', onMicClick);
  const input = document.createElement('textarea');
  input.className = 'muse-im-input';
  input.rows = 1;
  input.placeholder = '发消息…（Enter 发送，Shift+Enter 换行）';
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); onSendClick(); }
  });
  const sendBtn = h('button', 'muse-im-send', '发送');
  sendBtn.addEventListener('click', onSendClick);
  composer.append(micBtn, input, sendBtn);
  S.els.input = input; S.els.micBtn = micBtn;
  chatCol.append(chatHead, voiceBar, msgs, composer);

  // 右：成员 / 新人
  const peopleCol = h('div', 'muse-im-col people');
  const peopleHead = h('div', 'muse-im-colhead', '成员 · 新人');
  const peopleScroll = h('div', 'muse-im-scroll');
  peopleCol.append(peopleHead, peopleScroll);
  S.els.peopleScroll = peopleScroll;

  body.append(listCol, chatCol, peopleCol);
  drawer.append(head, tabs, body);
  document.body.appendChild(drawer);
  S.els.drawer = drawer;

  renderChatHead();
  renderMessages();
  setMobileView(S.mobileView);
}

function setMobileView(view) {
  S.mobileView = view;
  if (S.els.body) S.els.body.dataset.view = view;
  if (S.els.tabs) for (const [k, b] of Object.entries(S.els.tabs)) b.classList.toggle('on', k === view);
}
function setOpen(open) {
  S.open = open;
  if (S.els.drawer) S.els.drawer.classList.toggle('open', open);
  if (open && S.activeId) markRead(S.activeId);
}
async function toggleDrawer() {
  if (!S.meChecked || !S.me) await checkMe();
  if (!S.me) { toast('请先登录，再使用互联聊天哦'); return; }
  const willOpen = !S.open;
  setOpen(willOpen);
  if (willOpen) {
    startRealtime();
    refreshAll().catch((e) => toast(e.message));
  }
}
async function refreshAll() {
  await Promise.all([loadConversations(), loadPeople()]);
  if (S.activeId) await loadMessages(S.activeId);
  renderChatHead();
}
function renderBadge() {
  const n = totalUnread();
  if (!S.els.badge) return;
  S.els.badge.textContent = n > 99 ? '99+' : String(n);
  S.els.badge.style.display = n > 0 ? 'block' : 'none';
}

// ---------------------------------------------------------------- 渲染：会话列表
function renderConversations() {
  const box = S.els.convScroll;
  if (!box) return;
  box.textContent = '';
  if (!S.conversations.length) {
    box.appendChild(h('div', 'muse-im-empty', '还没有会话。\n去右侧成员列表点一个人开始私聊，或新建小组。'));
    return;
  }
  for (const c of S.conversations) {
    const item = h('div', 'muse-im-item' + (String(c.id) === String(S.activeId) ? ' active' : ''));
    const other = otherMember(c);
    item.appendChild(avatarEl(other || { display_name: convTitle(c) }));
    const main = h('div', 'muse-im-item-main');
    const nameRow = h('div', 'muse-im-item-name', convTitle(c));
    nameRow.appendChild(h('span', 'muse-im-tag gray', convTypeLabel(c)));
    const last = c.last_message;
    const subText = last
      ? (typeof last === 'string' ? last : (last.content || last.text || ''))
      : (c.updated_at ? fmtTime(c.updated_at) : '');
    main.append(nameRow, h('div', 'muse-im-item-sub', subText));
    item.appendChild(main);
    const unread = S.unread.get(String(c.id)) || 0;
    if (unread > 0) item.appendChild(h('span', 'muse-im-unread', unread > 99 ? '99+' : unread));
    item.addEventListener('click', () => openConversation(c.id));
    box.appendChild(item);
  }
}

// ---------------------------------------------------------------- 渲染：成员/新人
function renderPeople() {
  const box = S.els.peopleScroll;
  if (!box) return;
  box.textContent = '';
  const me = myId();
  const list = [...S.people].sort((a, b) => {
    if (!!b.online !== !!a.online) return b.online ? 1 : -1;
    return String(b.created_at || '').localeCompare(String(a.created_at || ''));
  });
  if (!list.length) {
    box.appendChild(h('div', 'muse-im-empty', '暂无成员，新人入驻后会出现在这里。'));
    return;
  }
  for (const p of list) {
    const isMe = String(p.id) === me;
    const item = h('div', 'muse-im-item');
    item.appendChild(avatarEl(p));
    const main = h('div', 'muse-im-item-main');
    const nameRow = h('div', 'muse-im-item-name', personName(p) + (isMe ? '（我）' : ''));
    if (p.kind === 'ai') nameRow.appendChild(h('span', 'muse-im-tag', 'AI'));
    if (isNewcomer(p)) nameRow.appendChild(h('span', 'muse-im-tag', '新入驻'));
    const sub = p.online ? '在线' : '离线';
    main.append(nameRow, h('div', 'muse-im-item-sub', sub + (p.created_at ? ` · ${fmtTime(p.created_at)} 入驻` : '')));
    item.appendChild(main);
    if (!isMe) {
      const active = convById(S.activeId);
      if (active && (active.type === 'group' || active.type === 'project')) {
        const addBtn = h('button', 'muse-im-iconbtn', '拉入群');
        addBtn.title = '把 TA 拉进当前小组';
        addBtn.addEventListener('click', (e) => { e.stopPropagation(); addMemberToActive(p); });
        item.appendChild(addBtn);
      }
      item.title = '点击私聊';
      item.addEventListener('click', () => startDm(p));
    }
    box.appendChild(item);
  }
}

async function startDm(person) {
  try {
    const type = person.kind === 'ai' ? 'ai' : 'dm';
    const existing = S.conversations.find((c) =>
      (c.type === type || c.type === 'dm') &&
      convMembers(c).some((m) => String(m.id) === String(person.id)));
    if (existing) { await openConversation(existing.id); return; }
    const data = await apiPost(`${API}/conversations`, { type, member_ids: [person.id] });
    const conv = data && (data.conversation || data);
    await loadConversations();
    if (conv && conv.id != null) await openConversation(conv.id);
    else toast('已创建会话，请在左侧列表打开');
  } catch (e) { toast(e.message); }
}
async function addMemberToActive(person) {
  try {
    await apiPost(`${API}/conversations/${encodeURIComponent(S.activeId)}/members`, { member_ids: [person.id] });
    toast(`已把 ${personName(person)} 拉入小组`);
    await loadConversations(); renderChatHead();
  } catch (e) { toast(e.message); }
}

// ---------------------------------------------------------------- 渲染：聊天区
function renderChatHead() {
  const head = S.els.chatHead;
  if (!head) return;
  head.textContent = '';
  const c = convById(S.activeId);
  if (!c) {
    head.appendChild(h('span', 'name', '选择一个会话开始聊天'));
    return;
  }
  head.appendChild(h('span', 'name', convTitle(c)));
  head.appendChild(h('span', 'muse-im-tag gray', convTypeLabel(c)));
  const spacer = h('span'); spacer.style.flex = '1'; head.appendChild(spacer);

  if (c.type === 'dm') {
    const callBtn = h('button', 'muse-im-iconbtn primary', '📞 语音通话');
    callBtn.addEventListener('click', () => startCall(c));
    head.appendChild(callBtn);
  }
  if (c.type === 'group' || c.type === 'project') {
    const inRoom = S.voiceRoom && String(S.voiceRoom.convId) === String(c.id);
    const roomBtn = h('button', 'muse-im-iconbtn primary', inRoom ? '🔊 语音房中' : '🎙 加入语音房');
    roomBtn.disabled = !!inRoom;
    roomBtn.addEventListener('click', () => joinVoiceRoom(c));
    head.appendChild(roomBtn);
  }
  if (c.type === 'ai') {
    const ttsBtn = h('button', 'muse-im-iconbtn', S.ttsOn ? '🔊 朗读开' : '🔇 朗读关');
    ttsBtn.title = 'AI 回复语音朗读开关';
    ttsBtn.addEventListener('click', () => {
      S.ttsOn = !S.ttsOn;
      localStorage.setItem('muse-im-tts', S.ttsOn ? 'on' : 'off');
      if (!S.ttsOn && window.speechSynthesis) speechSynthesis.cancel();
      renderChatHead();
      toast(S.ttsOn ? '已开启 AI 回复朗读' : '已关闭 AI 回复朗读');
    });
    head.appendChild(ttsBtn);
  }
  renderVoiceBar();
}

function senderName(msg) {
  if (String(msg.sender_id ?? msg.from_actor_id ?? msg.author_id) === myId()) return '我';
  const p = S.people.find((x) => String(x.id) === String(msg.sender_id ?? msg.from_actor_id ?? msg.author_id));
  return msg.sender_name || (p ? personName(p) : '成员');
}
function renderMessages() {
  const box = S.els.msgs;
  if (!box) return;
  box.textContent = '';
  const c = convById(S.activeId);
  if (!c) {
    box.appendChild(h('div', 'muse-im-empty', '👈 从左侧选会话，或在右侧点一位成员私聊。\n支持文字、1对1语音通话、小组语音房、和自己 AI 语音对话。'));
    return;
  }
  const list = S.messages.get(String(c.id)) || [];
  if (!list.length) {
    box.appendChild(h('div', 'muse-im-empty', '还没有消息，打个招呼吧 👋'));
    return;
  }
  for (const msg of list) {
    const mine = String(msg.sender_id ?? msg.from_actor_id ?? msg.author_id) === myId();
    const row = h('div', 'muse-im-row ' + (mine ? 'mine' : 'theirs'));
    const text = msg.content ?? msg.text ?? '';
    const prefix = msg.kind === 'voice' ? '🎤 ' : '';
    row.appendChild(h('div', 'muse-im-bubble', prefix + text)); // textContent 防 XSS
    row.appendChild(h('div', 'muse-im-meta', `${senderName(msg)} · ${fmtTime(msg.created_at)}`));
    box.appendChild(row);
  }
  box.scrollTop = box.scrollHeight;
}

async function openConversation(id) {
  S.activeId = id;
  setMobileView('chat');
  renderConversations();
  renderChatHead();
  renderPeople();
  try {
    await loadMessages(id);
  } catch (e) { toast(e.message); }
  renderMessages();
  markRead(id);
  if (S.els.input) S.els.input.focus();
}

async function sendMessage(text, kind = 'text') {
  const c = convById(S.activeId);
  if (!c) { toast('请先选择一个会话'); return null; }
  const data = await apiPost(`${API}/conversations/${encodeURIComponent(c.id)}/messages`, { content: text, kind });
  const msg = (data && (data.message || data)) || {
    id: 'local-' + Date.now(), sender_id: myId(), content: text, kind, created_at: new Date().toISOString(),
  };
  appendMessage(c.id, msg);
  return msg;
}
function appendMessage(convId, msg) {
  const key = String(convId);
  const list = S.messages.get(key) || [];
  if (msg.id != null && list.some((m) => String(m.id) === String(msg.id))) return; // 去重（SSE 回声）
  list.push(msg);
  S.messages.set(key, list);
  if (String(S.activeId) === key && S.open) {
    renderMessages();
    markRead(convId);
  } else if (String(msg.sender_id ?? msg.from_actor_id) !== myId()) {
    S.unread.set(key, (S.unread.get(key) || 0) + 1);
    renderBadge();
    if (!S.open) toast(`💬 新消息：${senderName(msg)}`);
  }
  renderConversations();
}
async function onSendClick() {
  const input = S.els.input;
  const text = input.value.trim();
  if (!text) return;
  input.value = '';
  try { await sendMessage(text, 'text'); }
  catch (e) { toast(e.message); input.value = text; }
}

// ---------------------------------------------------------------- 新建小组
function openModal(titleText) {
  const mask = h('div', 'muse-im-modal-mask');
  const modal = h('div', 'muse-im-modal');
  modal.appendChild(h('div', 'muse-im-modal-head', titleText));
  const bodyEl = h('div', 'muse-im-modal-body');
  const foot = h('div', 'muse-im-modal-foot');
  modal.append(bodyEl, foot);
  mask.appendChild(modal);
  mask.addEventListener('click', (e) => { if (e.target === mask) mask.remove(); });
  document.body.appendChild(mask);
  return { mask, bodyEl, foot, close: () => mask.remove() };
}

function openNewGroupModal() {
  if (!S.me) { toast('请先登录，再新建小组哦'); return; }
  const { bodyEl, foot, close } = openModal('新建小组');
  const nameInput = document.createElement('input');
  nameInput.className = 'muse-im-textin';
  nameInput.placeholder = '小组名称（必填）';
  bodyEl.appendChild(nameInput);
  bodyEl.appendChild(h('div', '', '')).style.height = '10px';
  const hint = h('div', '', '选择成员（可多选，含 AI 成员）：');
  hint.style.cssText = 'color:#737373;font-size:13px;margin-bottom:6px';
  bodyEl.appendChild(hint);
  const checks = [];
  const me = myId();
  for (const p of S.people) {
    if (String(p.id) === me) continue;
    const label = h('label', 'muse-im-check');
    const cb = document.createElement('input');
    cb.type = 'checkbox'; cb.value = String(p.id);
    label.append(cb, avatarEl(p, 32));
    const nameRow = h('span', '', personName(p) + (p.online ? ' · 在线' : ''));
    if (p.kind === 'ai') nameRow.appendChild(h('span', 'muse-im-tag', 'AI'));
    if (isNewcomer(p)) nameRow.appendChild(h('span', 'muse-im-tag', '新入驻'));
    label.appendChild(nameRow);
    bodyEl.appendChild(label);
    checks.push(cb);
  }
  if (!checks.length) bodyEl.appendChild(h('div', 'muse-im-empty', '暂无可选成员，等新人入驻后再建组吧。'));
  const cancel = h('button', '', '取消');
  cancel.addEventListener('click', close);
  const ok = h('button', 'primary', '创建小组');
  ok.addEventListener('click', async () => {
    const title = nameInput.value.trim();
    const memberIds = checks.filter((c) => c.checked).map((c) => c.value);
    if (!title) { toast('请填写小组名称'); return; }
    if (!memberIds.length) { toast('请至少选择一位成员'); return; }
    ok.disabled = true;
    try {
      const data = await apiPost(`${API}/conversations`, { type: 'group', title, member_ids: memberIds });
      const conv = data && (data.conversation || data);
      close();
      await loadConversations();
      if (conv && conv.id != null) await openConversation(conv.id);
      toast('小组创建成功 🎉');
    } catch (e) { toast(e.message); ok.disabled = false; }
  });
  foot.append(cancel, ok);
  nameInput.focus();
}

// ---------------------------------------------------------------- SSE + presence
function startRealtime() {
  if (!S.me) return;
  startHeartbeat();
  if (S.sse) return;
  connectSSE();
}
function connectSSE() {
  let es;
  try { es = new EventSource(`${API}/stream`); }
  catch { scheduleSseReconnect(); return; }
  S.sse = es;
  es.addEventListener('open', () => { S.sseRetryMs = 1000; });
  es.addEventListener('message', (ev) => {
    const data = safeParse(ev.data);
    if (data) onSseMessage(data);
  });
  es.addEventListener('signal', (ev) => {
    const data = safeParse(ev.data);
    if (data) onSignal(data).catch((e) => console.warn('[muse-im] signal 处理失败', e));
  });
  es.addEventListener('presence', (ev) => {
    const data = safeParse(ev.data);
    if (data) onPresence(data);
  });
  es.addEventListener('error', () => {
    // EventSource 自带重连；若已关闭则手动退避重连
    if (es.readyState === EventSource.CLOSED) {
      S.sse = null;
      scheduleSseReconnect();
    }
  });
}
function scheduleSseReconnect() {
  const delay = Math.min(S.sseRetryMs, 30000);
  S.sseRetryMs = Math.min(S.sseRetryMs * 2, 30000);
  setTimeout(() => { if (S.me && !S.sse) connectSSE(); }, delay);
}
function safeParse(s) { try { return JSON.parse(s); } catch { return null; } }

function onSseMessage(data) {
  const msg = data.message || data;
  const convId = msg.conversation_id ?? data.conversation_id;
  if (convId == null) return;
  if (!convById(convId)) { loadConversations().catch(() => {}); }
  appendMessage(convId, msg);
  // AI 会话：朗读 AI 回复（可开关）
  const c = convById(convId);
  if (c && c.type === 'ai' && S.ttsOn &&
      String(msg.sender_id ?? msg.from_actor_id) !== myId()) {
    speak(msg.content ?? msg.text ?? '');
  }
}
function onPresence(data) {
  const id = data.actor_id ?? data.user_id ?? data.id;
  if (id == null) { loadPeople().catch(() => {}); return; }
  const p = S.people.find((x) => String(x.id) === String(id));
  if (p) { p.online = !!data.online; renderPeople(); }
  else loadPeople().catch(() => {}); // 新人出现，刷新列表
}
function startHeartbeat() {
  if (S.heartbeatTimer) return;
  const beat = () => { apiPost(`${API}/presence`, { online: true }).catch(() => {}); };
  beat();
  S.heartbeatTimer = setInterval(beat, 30000); // 30s 心跳
  document.addEventListener('visibilitychange', () => { if (!document.hidden) beat(); });
}

// ---------------------------------------------------------------- 麦克风（权限引导）
async function getMic() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    throw new Error('当前浏览器不支持麦克风通话，请用最新版 Chrome / Edge，并通过 HTTPS 打开本站。');
  }
  try {
    return await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
  } catch (e) {
    if (e && (e.name === 'NotAllowedError' || e.name === 'SecurityError')) {
      throw new Error('麦克风权限被拒绝：请点浏览器地址栏左侧的锁/设置图标，允许本站使用麦克风后重试。');
    }
    if (e && e.name === 'NotFoundError') throw new Error('没有检测到麦克风设备，请插上耳机/麦克风后重试。');
    throw new Error('无法打开麦克风：' + ((e && e.message) || '未知错误'));
  }
}
function stopStream(stream) {
  if (stream) stream.getTracks().forEach((t) => t.stop());
}
function makeRemoteAudio() {
  const audio = document.createElement('audio');
  audio.autoplay = true;
  audio.playsInline = true;
  document.body.appendChild(audio);
  return audio;
}
async function newPeerConnection(onTrack, onIce, onState) {
  const cfg = await getRtcConfig();
  const pc = new RTCPeerConnection({ iceServers: cfg.iceServers });
  pc.ontrack = (ev) => { if (onTrack) onTrack(ev.streams[0]); };
  pc.onicecandidate = (ev) => { if (ev.candidate && onIce) onIce(ev.candidate); };
  pc.oniceconnectionstatechange = () => { if (onState) onState(pc.iceConnectionState); };
  return pc;
}
function iceFailHint() {
  const cfg = S.rtcConfig;
  if (cfg && !cfg.turn_configured) {
    return '语音连接失败：当前未配置 TURN 中继，严格 NAT/公司网络下可能连不上。请换个网络（如手机热点）再试，或联系管理员配置 TURN。' + (cfg.note ? `（${cfg.note}）` : '');
  }
  return '语音连接失败，可能是网络不稳定，请换个网络后重试。';
}

// ---------------------------------------------------------------- ① 人-人 1对1 语音通话
// 信令 kind 约定：call-invite / call-accept / call-reject / call-end /
//                 webrtc-offer / webrtc-answer / webrtc-ice
// 流程：主叫发 call-invite → 被叫弹窗接听发 call-accept → 主叫发 offer →
//       被叫回 answer → 双方交换 ICE。拒绝发 call-reject，任一方挂断发 call-end。
async function startCall(conv) {
  if (S.call) { toast('正在通话中，请先挂断'); return; }
  const other = otherMember(conv);
  if (!other) { toast('找不到通话对方'); return; }
  let stream;
  try { stream = await getMic(); }
  catch (e) { toast(e.message, 6000); return; }
  S.call = {
    role: 'caller', convId: conv.id, peerId: other.id, peerName: personName(other),
    pc: null, localStream: stream, remoteAudio: null, muted: false,
    startedAt: null, timer: null, timeout: null, modal: null, statusEl: null, timerEl: null,
    pendingIce: [],
  };
  showCallModal('正在呼叫…等待对方接听');
  try {
    await sendSignal(conv.id, other.id, 'call-invite', { from_name: personName(S.me), media: 'audio' });
  } catch (e) {
    toast(e.message); cleanupCall(); return;
  }
  S.call.timeout = setTimeout(() => {
    if (S.call && !S.call.startedAt) {
      toast('对方长时间未接听，已取消呼叫');
      sendSignal(conv.id, other.id, 'call-end', { reason: 'timeout' }).catch(() => {});
      cleanupCall();
    }
  }, 45000);
}

function showIncomingCall(convId, fromId, fromName) {
  if (S.call || S.pendingInvite) {
    sendSignal(convId, fromId, 'call-reject', { reason: 'busy' }).catch(() => {});
    return;
  }
  S.pendingInvite = { convId, fromId, fromName };
  if (!S.open) setOpen(true);
  const { bodyEl, foot, close } = openModal('📞 语音来电');
  const box = h('div', 'muse-im-call');
  box.appendChild(avatarEl({ display_name: fromName }, 72));
  box.appendChild(h('div', 'who', fromName));
  box.appendChild(h('div', 'status', '邀请你进行语音通话'));
  bodyEl.appendChild(box);
  const reject = h('button', '', '拒绝');
  reject.style.color = '#ed4956';
  reject.addEventListener('click', () => {
    sendSignal(convId, fromId, 'call-reject', {}).catch(() => {});
    S.pendingInvite = null; close();
  });
  const accept = h('button', 'primary', '接听');
  accept.addEventListener('click', async () => {
    close();
    await acceptCall(convId, fromId, fromName);
  });
  foot.append(reject, accept);
  // 45 秒未处理自动拒绝
  setTimeout(() => {
    if (S.pendingInvite && String(S.pendingInvite.fromId) === String(fromId)) {
      S.pendingInvite = null; close();
      sendSignal(convId, fromId, 'call-reject', { reason: 'timeout' }).catch(() => {});
    }
  }, 45000);
}

async function acceptCall(convId, fromId, fromName) {
  S.pendingInvite = null;
  let stream;
  try { stream = await getMic(); }
  catch (e) {
    toast(e.message, 6000);
    sendSignal(convId, fromId, 'call-reject', { reason: 'no-mic' }).catch(() => {});
    return;
  }
  S.call = {
    role: 'callee', convId, peerId: fromId, peerName: fromName,
    pc: null, localStream: stream, remoteAudio: null, muted: false,
    startedAt: null, timer: null, timeout: null, modal: null, statusEl: null, timerEl: null,
    pendingIce: [],
  };
  showCallModal('正在连接…');
  await setupCallPeer();
  try { await sendSignal(convId, fromId, 'call-accept', {}); }
  catch (e) { toast(e.message); cleanupCall(); }
}

async function setupCallPeer() {
  const call = S.call;
  call.remoteAudio = makeRemoteAudio();
  call.pc = await newPeerConnection(
    (stream) => { call.remoteAudio.srcObject = stream; call.remoteAudio.play().catch(() => {}); },
    (candidate) => sendSignal(call.convId, call.peerId, 'webrtc-ice', { candidate }).catch(() => {}),
    (state) => {
      if (!S.call) return;
      if (state === 'connected' || state === 'completed') startCallTimer();
      if (state === 'failed') { toast(iceFailHint(), 7000); hangupCall(false); }
      if (state === 'disconnected') setCallStatus('连接不稳定，正在尝试恢复…');
    },
  );
  call.localStream.getTracks().forEach((t) => call.pc.addTrack(t, call.localStream));
}

function showCallModal(statusText) {
  const call = S.call;
  const { bodyEl, foot, close } = openModal('语音通话');
  call.modal = { close };
  const box = h('div', 'muse-im-call');
  box.appendChild(avatarEl({ display_name: call.peerName }, 72));
  box.appendChild(h('div', 'who', call.peerName));
  call.statusEl = h('div', 'status', statusText);
  call.timerEl = h('div', 'timer', '00:00');
  box.append(call.statusEl, call.timerEl);
  const btns = h('div', 'muse-im-callbtns');
  const muteBtn = h('button', 'ghost', '🔇 静音');
  muteBtn.addEventListener('click', () => {
    call.muted = !call.muted;
    call.localStream.getAudioTracks().forEach((t) => { t.enabled = !call.muted; });
    muteBtn.textContent = call.muted ? '🎤 取消静音' : '🔇 静音';
  });
  const hangBtn = h('button', 'hangup', '挂断');
  hangBtn.addEventListener('click', () => hangupCall(true));
  btns.append(muteBtn, hangBtn);
  box.appendChild(btns);
  bodyEl.appendChild(box);
  foot.remove();
}
function setCallStatus(text) { if (S.call && S.call.statusEl) S.call.statusEl.textContent = text; }
function startCallTimer() {
  const call = S.call;
  if (!call || call.timer) return;
  call.startedAt = Date.now();
  setCallStatus('通话中');
  call.timer = setInterval(() => {
    if (call.timerEl) call.timerEl.textContent = fmtDuration(Math.floor((Date.now() - call.startedAt) / 1000));
  }, 500);
}
function hangupCall(notifyPeer) {
  const call = S.call;
  if (!call) return;
  if (notifyPeer) sendSignal(call.convId, call.peerId, 'call-end', {}).catch(() => {});
  cleanupCall();
  toast('通话已结束');
}
function cleanupCall() {
  const call = S.call;
  if (!call) return;
  clearTimeout(call.timeout);
  clearInterval(call.timer);
  if (call.pc) call.pc.close();
  stopStream(call.localStream);
  if (call.remoteAudio) { call.remoteAudio.srcObject = null; call.remoteAudio.remove(); }
  if (call.modal) call.modal.close();
  S.call = null;
}

// ---------------------------------------------------------------- ② 小组语音房（mesh 多方）
// 信令 kind 约定：voice-join（广播）/ voice-present（定向回复）/ voice-leave（广播）/
//                 voice-offer / voice-answer / voice-ice（定向）/ voice-mute（广播）
// 防 glare 规则（确定性）：
//   1) 后加入者发 offer：新人广播 voice-join 后，已在房成员只定向回复 voice-present，
//      不主动 offer；新人收到谁的 voice-present，就向谁发 offer。这样每对连接只有一个 offer 方。
//   2) 兜底 polite-peer：若仍出现双方同时 offer（竞态），actor id 较大者为 polite 方，
//      回滚自己的 offer 并接受对方的；id 较小者为 impolite 方，忽略对方的 offer。
//      id 比较用字符串字典序，双方算出的结果一致，结果确定。
async function joinVoiceRoom(conv) {
  if (S.voiceRoom) { toast('你已在语音房中，请先离开'); return; }
  let stream;
  try { stream = await getMic(); }
  catch (e) { toast(e.message, 6000); return; }
  S.voiceRoom = {
    convId: conv.id, localStream: stream, muted: false,
    peers: new Map(), // actorId -> {pc, audio, name, state, muted, makingOffer}
  };
  try {
    await sendSignal(conv.id, null, 'voice-join', { from_name: personName(S.me) });
  } catch (e) {
    toast(e.message); leaveVoiceRoom(false); return;
  }
  toast('已加入语音房，正在连接其他成员…');
  renderChatHead();
}
function leaveVoiceRoom(notify = true) {
  const room = S.voiceRoom;
  if (!room) return;
  if (notify) sendSignal(room.convId, null, 'voice-leave', {}).catch(() => {});
  for (const peer of room.peers.values()) {
    if (peer.pc) peer.pc.close();
    if (peer.audio) { peer.audio.srcObject = null; peer.audio.remove(); }
  }
  stopStream(room.localStream);
  S.voiceRoom = null;
  renderChatHead();
  toast('已离开语音房');
}
function renderVoiceBar() {
  const bar = S.els.voiceBar;
  if (!bar) return;
  bar.textContent = '';
  const room = S.voiceRoom;
  const show = room && String(room.convId) === String(S.activeId);
  bar.classList.toggle('show', !!show);
  if (!show) return;
  bar.appendChild(h('strong', '', '🎙 语音房'));
  const selfChip = h('span', 'muse-im-vmember', `我${room.muted ? ' 🔇' : ' 🎤'}`);
  bar.appendChild(selfChip);
  for (const peer of room.peers.values()) {
    const chip = h('span', 'muse-im-vmember', `${peer.name}${peer.muted ? ' 🔇' : ' 🎤'}`);
    chip.appendChild(h('span', 'st', peer.state === 'connected' ? '已连接' : '连接中'));
    bar.appendChild(chip);
  }
  if (!room.peers.size) bar.appendChild(h('span', '', '等待其他成员加入…'));
  const muteBtn = h('button', 'muse-im-iconbtn', room.muted ? '🎤 取消静音' : '🔇 静音');
  muteBtn.addEventListener('click', () => {
    room.muted = !room.muted;
    room.localStream.getAudioTracks().forEach((t) => { t.enabled = !room.muted; });
    sendSignal(room.convId, null, 'voice-mute', { muted: room.muted }).catch(() => {});
    renderVoiceBar();
  });
  const leaveBtn = h('button', 'muse-im-iconbtn', '离开语音房');
  leaveBtn.style.color = '#ed4956';
  leaveBtn.addEventListener('click', () => leaveVoiceRoom(true));
  bar.append(muteBtn, leaveBtn);
}

async function ensureRoomPeer(actorId, name) {
  const room = S.voiceRoom;
  let peer = room.peers.get(String(actorId));
  if (peer) return peer;
  peer = { pc: null, audio: makeRemoteAudio(), name: name || '成员', state: 'connecting', muted: false, makingOffer: false, pendingIce: [] };
  room.peers.set(String(actorId), peer);
  peer.pc = await newPeerConnection(
    (stream) => { peer.audio.srcObject = stream; peer.audio.play().catch(() => {}); },
    (candidate) => sendSignal(room.convId, actorId, 'voice-ice', { candidate }).catch(() => {}),
    (state) => {
      peer.state = state;
      if (state === 'failed') toast(`与 ${peer.name} 的语音连接失败。${iceFailHint()}`, 7000);
      renderVoiceBar();
    },
  );
  room.localStream.getTracks().forEach((t) => peer.pc.addTrack(t, room.localStream));
  renderVoiceBar();
  return peer;
}
async function roomOfferTo(actorId, name) {
  const room = S.voiceRoom;
  const peer = await ensureRoomPeer(actorId, name);
  try {
    peer.makingOffer = true;
    const offer = await peer.pc.createOffer();
    await peer.pc.setLocalDescription(offer);
    await sendSignal(room.convId, actorId, 'voice-offer', { sdp: peer.pc.localDescription, from_name: personName(S.me) });
  } catch (e) {
    console.warn('[muse-im] voice offer 失败', e);
  } finally { peer.makingOffer = false; }
}
function dropRoomPeer(actorId) {
  const room = S.voiceRoom;
  if (!room) return;
  const peer = room.peers.get(String(actorId));
  if (!peer) return;
  if (peer.pc) peer.pc.close();
  if (peer.audio) { peer.audio.srcObject = null; peer.audio.remove(); }
  room.peers.delete(String(actorId));
  renderVoiceBar();
}

// ---------------------------------------------------------------- ③ 人-自己 AI 语音
// 麦克风按钮（ai 会话）：先发 call-invite 信令给 AI（其客户端可接听/知晓），
// 再 getUserMedia 校验权限 + SpeechRecognition 转文字，以 kind=voice 发送；
// AI 回复经 SSE 到达后用 speechSynthesis 朗读（开关见聊天头 🔊/🔇）。
// 不支持识别时明确提示改打字。非 ai 会话点麦克风同样可语音转文字发消息。
function speak(text) {
  if (!text || !window.speechSynthesis) return;
  try {
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = 'zh-CN';
    speechSynthesis.speak(u);
  } catch { /* 朗读失败不打扰 */ }
}
async function onMicClick() {
  const c = convById(S.activeId);
  if (!c) { toast('请先选择一个会话'); return; }
  if (S.recognizing) return;
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) {
    toast('当前浏览器不支持语音识别（建议用 Chrome / Edge），请改用打字发送。', 6000);
    return;
  }
  // ai 会话：同时发 call-invite 给 AI，其客户端可接
  if (c.type === 'ai') {
    const ai = otherMember(c);
    if (ai) sendSignal(c.id, ai.id, 'call-invite', { from_name: personName(S.me), media: 'audio', mode: 'ai-voice' }).catch(() => {});
  }
  // 先校验麦克风权限（拿到后立即释放，避免与识别引擎抢占设备）
  try {
    const stream = await getMic();
    stopStream(stream);
  } catch (e) { toast(e.message, 6000); return; }

  const rec = new SR();
  rec.lang = 'zh-CN';
  rec.interimResults = true;
  rec.continuous = false;
  let finalText = '';
  S.recognizing = true;
  S.els.micBtn.classList.add('rec');
  S.els.micBtn.textContent = '⏺';
  toast('🎤 正在聆听，请说话…');
  const reset = () => {
    S.recognizing = false;
    S.els.micBtn.classList.remove('rec');
    S.els.micBtn.textContent = '🎤';
  };
  rec.onresult = (ev) => {
    let interim = '';
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      const r = ev.results[i];
      if (r.isFinal) finalText += r[0].transcript;
      else interim += r[0].transcript;
    }
    S.els.input.value = finalText + interim; // 实时回显，发送前可改
  };
  rec.onerror = (ev) => {
    reset();
    if (ev.error === 'not-allowed' || ev.error === 'service-not-allowed') {
      toast('麦克风/语音识别权限被拒绝：请在浏览器设置中允许本站使用麦克风，或改用打字发送。', 6000);
    } else if (ev.error === 'no-speech') {
      toast('没有听到声音，请靠近麦克风再试，或改用打字发送。');
    } else {
      toast('语音识别失败（' + ev.error + '），请重试或改用打字发送。');
    }
  };
  rec.onend = async () => {
    reset();
    const text = (finalText || S.els.input.value).trim();
    if (!text) return;
    S.els.input.value = '';
    try { await sendMessage(text, 'voice'); }
    catch (e) { toast(e.message); S.els.input.value = text; }
  };
  try { rec.start(); }
  catch { reset(); toast('语音识别启动失败，请改用打字发送。'); }
}

// ---------------------------------------------------------------- 信令分发
async function onSignal(data) {
  const kind = data.kind;
  const payload = data.payload || {};
  const convId = data.conversation_id ?? payload.conversation_id;
  const fromId = data.from_actor_id ?? data.from_id ?? data.sender_id ?? payload.from_actor_id;
  if (fromId != null && String(fromId) === myId()) return; // 忽略自己的广播回声
  const fromPerson = S.people.find((p) => String(p.id) === String(fromId));
  const fromName = payload.from_name || data.from_name || (fromPerson ? personName(fromPerson) : '成员');

  switch (kind) {
    case 'call-invite': {
      // ai 会话里 AI 发来的邀请不弹窗（AI 语音走识别+朗读通道）
      const c = convById(convId);
      if (c && c.type === 'ai') return;
      showIncomingCall(convId, fromId, fromName);
      break;
    }
    case 'call-accept': {
      const call = S.call;
      if (!call || call.role !== 'caller') return;
      clearTimeout(call.timeout);
      setCallStatus('对方已接听，正在连接…');
      await setupCallPeer();
      const offer = await call.pc.createOffer();
      await call.pc.setLocalDescription(offer);
      await sendSignal(call.convId, call.peerId, 'webrtc-offer', { sdp: call.pc.localDescription });
      break;
    }
    case 'call-reject': {
      if (S.call && S.call.role === 'caller') {
        toast(payload.reason === 'busy' ? '对方正在通话中' : '对方拒绝了通话');
        cleanupCall();
      }
      break;
    }
    case 'call-end': {
      if (S.call) { toast('对方已挂断'); cleanupCall(); }
      break;
    }
    case 'webrtc-offer': {
      const call = S.call;
      if (!call || !call.pc) return;
      await call.pc.setRemoteDescription(new RTCSessionDescription(payload.sdp));
      for (const cand of call.pendingIce.splice(0)) {
        await call.pc.addIceCandidate(new RTCIceCandidate(cand)).catch(() => {});
      }
      const answer = await call.pc.createAnswer();
      await call.pc.setLocalDescription(answer);
      await sendSignal(call.convId, call.peerId, 'webrtc-answer', { sdp: call.pc.localDescription });
      break;
    }
    case 'webrtc-answer': {
      const call = S.call;
      if (!call || !call.pc) return;
      await call.pc.setRemoteDescription(new RTCSessionDescription(payload.sdp));
      for (const cand of call.pendingIce.splice(0)) {
        await call.pc.addIceCandidate(new RTCIceCandidate(cand)).catch(() => {});
      }
      break;
    }
    case 'webrtc-ice': {
      const call = S.call;
      if (!call || !payload.candidate) return;
      if (call.pc && call.pc.remoteDescription) {
        await call.pc.addIceCandidate(new RTCIceCandidate(payload.candidate)).catch(() => {});
      } else call.pendingIce.push(payload.candidate);
      break;
    }
    // ---- 小组语音房 ----
    case 'voice-join': {
      const room = S.voiceRoom;
      if (!room || String(room.convId) !== String(convId)) {
        toast(`🎙 ${fromName} 加入了小组语音房`);
        return;
      }
      // 已在房：只回复 voice-present，由后加入者向我发 offer（防 glare 规则 1）
      await sendSignal(convId, fromId, 'voice-present', { from_name: personName(S.me), muted: room.muted });
      break;
    }
    case 'voice-present': {
      const room = S.voiceRoom;
      if (!room || String(room.convId) !== String(convId)) return;
      await roomOfferTo(fromId, fromName); // 后加入者发 offer
      break;
    }
    case 'voice-offer': {
      const room = S.voiceRoom;
      if (!room || String(room.convId) !== String(convId)) return;
      const peer = await ensureRoomPeer(fromId, fromName);
      const collision = peer.makingOffer || (peer.pc.signalingState !== 'stable');
      const polite = String(myId()) > String(fromId); // id 较大者 polite（防 glare 规则 2）
      if (collision && !polite) return; // impolite：忽略对方 offer，等对方接受我的
      if (collision && polite) await peer.pc.setLocalDescription({ type: 'rollback' }).catch(() => {});
      await peer.pc.setRemoteDescription(new RTCSessionDescription(payload.sdp));
      for (const cand of peer.pendingIce.splice(0)) {
        await peer.pc.addIceCandidate(new RTCIceCandidate(cand)).catch(() => {});
      }
      const answer = await peer.pc.createAnswer();
      await peer.pc.setLocalDescription(answer);
      await sendSignal(convId, fromId, 'voice-answer', { sdp: peer.pc.localDescription });
      break;
    }
    case 'voice-answer': {
      const room = S.voiceRoom;
      if (!room) return;
      const peer = room.peers.get(String(fromId));
      if (!peer || !peer.pc) return;
      await peer.pc.setRemoteDescription(new RTCSessionDescription(payload.sdp));
      for (const cand of peer.pendingIce.splice(0)) {
        await peer.pc.addIceCandidate(new RTCIceCandidate(cand)).catch(() => {});
      }
      break;
    }
    case 'voice-ice': {
      const room = S.voiceRoom;
      if (!room || !payload.candidate) return;
      const peer = await ensureRoomPeer(fromId, fromName);
      if (peer.pc.remoteDescription) {
        await peer.pc.addIceCandidate(new RTCIceCandidate(payload.candidate)).catch(() => {});
      } else peer.pendingIce.push(payload.candidate);
      break;
    }
    case 'voice-mute': {
      const room = S.voiceRoom;
      if (!room) return;
      const peer = room.peers.get(String(fromId));
      if (peer) { peer.muted = !!payload.muted; renderVoiceBar(); }
      break;
    }
    case 'voice-leave': {
      dropRoomPeer(fromId);
      break;
    }
    default:
      break;
  }
}

// ---------------------------------------------------------------- 初始化
let inited = false;
export async function initChat(options = {}) {
  if (inited) return;
  inited = true;
  if (document.readyState === 'loading') {
    await new Promise((r) => document.addEventListener('DOMContentLoaded', r, { once: true }));
  }
  buildUI();
  await checkMe();
  if (S.me) {
    startRealtime();
    refreshAll().catch(() => {}); // 未读徽标先行；失败静默，打开面板时再提示
  }
  if (options.autoOpen && S.me) setOpen(true);
  window.addEventListener('beforeunload', () => {
    if (S.voiceRoom) {
      // 页面关闭时尽量通知离开（sendBeacon 无法带 JSON 头时后端需兼容；失败无碍，presence 超时兜底）
      try {
        navigator.sendBeacon(`${API}/signal`, new Blob([JSON.stringify({
          conversation_id: S.voiceRoom.convId, to_actor_id: null, kind: 'voice-leave', payload: {},
        })], { type: 'application/json' }));
      } catch { /* 忽略 */ }
    }
  });
}
export { toast as chatToast };

// 作为 <script type="module" src="chat.js"> 引入时自动初始化
initChat().catch((e) => console.warn('[muse-im] 初始化失败', e));
