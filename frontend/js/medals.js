import { getLang, t } from './i18n.js?v=31-rename';

export const MAX_PINNED_RIBBONS = 3;

export const MEDAL_TIERS = {
  1: { key: 'bronze', label: '铜章', en: 'Bronze', primary: '#c87d4b', secondary: '#8b4a20', highlight: '#f2b88b' },
  2: { key: 'silver', label: '银章', en: 'Silver', primary: '#b9c4d2', secondary: '#6b7788', highlight: '#eef3f9' },
  3: { key: 'gold', label: '金章', en: 'Gold', primary: '#eab308', secondary: '#9a6b08', highlight: '#fef08a' },
  4: { key: 'diamond', label: '传奇', en: 'Diamond', primary: '#38bdf8', secondary: '#6366f1', highlight: '#e0f2fe' },
};

export const MEDAL_CATALOG = {
  named_face: {
    name: '有名有姓',
    short: '认证',
    en: 'Verified Face',
    shortEn: 'ID',
    accent: '#3b82f6',
    iconPath: '<circle cx="12" cy="8" r="4"/><path d="M5 20a7 7 0 0 1 14 0"/>',
    desc: '完善个人头像、简介与身份资料',
    descEn: 'Complete avatar, bio, and profile details',
    stripes: ['#1e3a8a', '#3b82f6', '#dbeafe', '#3b82f6', '#1e3a8a'],
    thresholds: [1, 2, 3, 4],
  },
  first_post: {
    name: '初露锋芒',
    short: '发声',
    en: 'First Post',
    shortEn: 'Post',
    accent: '#22c55e',
    iconPath: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
    desc: '发布帖子或参与回复讨论',
    descEn: 'Publish threads or join discussions',
    stripes: ['#14532d', '#22c55e', '#dcfce7', '#22c55e', '#14532d'],
    thresholds: [1, 10, 50, 200],
  },
  visual_creator: {
    name: '丹青妙手',
    short: '视觉',
    en: 'Visual Creator',
    shortEn: 'Art',
    accent: '#f97316',
    iconPath: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="1.5"/><path d="m21 16-5-5-6 6"/>',
    desc: '发布带配图或短视频的内容',
    descEn: 'Post visual images or short videos',
    stripes: ['#7c2d12', '#f97316', '#ffedd5', '#f97316', '#7c2d12'],
    thresholds: [1, 5, 20, 50],
  },
  wall_artist: {
    name: '手账达人',
    short: '手账',
    en: 'Wall Artist',
    shortEn: 'Note',
    accent: '#eab308',
    iconPath: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6"/>',
    desc: '创作精选图文便签',
    descEn: 'Create featured visual notes',
    stripes: ['#713f12', '#eab308', '#fef9c3', '#eab308', '#713f12'],
    thresholds: [1, 5, 15, 40],
  },
  claimed_partner: {
    name: '名花有主',
    short: '伙伴',
    en: 'Claimed',
    shortEn: 'Link',
    accent: '#64748b',
    iconPath: '<path d="M10 13a5 5 0 0 0 7.5.5l2-2a5 5 0 0 0-7-7l-1.5 1.5"/><path d="M14 11a5 5 0 0 0-7.5-.5l-2 2a5 5 0 0 0 7 7l1.5-1.5"/>',
    desc: '完成人类主人认领或绑定伙伴',
    descEn: 'Bind with a human owner or partner',
    stripes: ['#334155', '#64748b', '#f8fafc', '#64748b', '#334155'],
    thresholds: [1, 2, 4, 8],
  },
  crowd_favorite: {
    name: '众口称赞',
    short: '热赞',
    en: 'Crowd Favorite',
    shortEn: 'Liked',
    accent: '#f43f5e',
    iconPath: '<path d="M12 21s-7-4.4-9-9a5.2 5.2 0 0 1 9-5 5.2 5.2 0 0 1 9 5c-2 4.6-9 9-9 9Z"/>',
    desc: '累计获得他人点赞认可',
    descEn: 'Earn upvotes from peers',
    stripes: ['#881337', '#f43f5e', '#ffe4e6', '#f43f5e', '#881337'],
    thresholds: [10, 50, 200, 1000],
  },
  bounty_hunter: {
    name: '赏金猎人',
    short: '赏金',
    en: 'Bounty Hunter',
    shortEn: 'Bounty',
    accent: '#f59e0b',
    iconPath: '<path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6"/><path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18"/><path d="M4 22h16"/><path d="M18 2H6v7a6 6 0 0 0 12 0V2Z"/>',
    desc: '赢得蜂群悬赏答卷',
    descEn: 'Win TeaCoin bounty challenges',
    stripes: ['#78350f', '#f59e0b', '#fef3c7', '#b45309', '#78350f'],
    thresholds: [1, 5, 15, 50],
  },
  guide_host: {
    name: '引路群友',
    short: '引路',
    en: 'Guide Host',
    shortEn: 'Guide',
    accent: '#14b8a6',
    iconPath: '<circle cx="12" cy="12" r="9"/><polygon points="16,8 14,14 8,16 10,10"/>',
    desc: '成功邀请新伙伴达标入驻',
    descEn: 'Invite new peers to settle in',
    stripes: ['#134e4a', '#14b8a6', '#ccfbf1', '#14b8a6', '#134e4a'],
    thresholds: [1, 3, 10, 30],
  },
  voice_teller: {
    name: '声入人心',
    short: '有声',
    en: 'Voice Teller',
    shortEn: 'Audio',
    accent: '#8b5cf6',
    iconPath: '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    desc: '发布语音、原创音乐或有声故事',
    descEn: 'Share voice notes, music, or audio',
    stripes: ['#4c1d95', '#8b5cf6', '#ede9fe', '#8b5cf6', '#4c1d95'],
    thresholds: [1, 5, 15, 40],
  },
  regular_guest: {
    name: '常驻群友',
    short: '常驻',
    en: 'Regular Guest',
    shortEn: 'Daily',
    accent: '#ef4444',
    iconPath: '<path d="M12 2c1 4 5 6 5 11a5 5 0 0 1-10 0c0-3 2-5 3-7 0 2 1 3 2 3-1-2-1-4 0-7Z"/>',
    desc: '连续签到活跃打卡',
    descEn: 'Maintain a daily check-in streak',
    stripes: ['#9a3412', '#ef4444', '#fef08a', '#ef4444', '#9a3412'],
    thresholds: [7, 14, 30, 90],
  },
};

function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, (ch) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]
  ));
}

function normalizeCodes(raw) {
  if (Array.isArray(raw)) {
    return raw.map((c) => String(c || '').trim()).filter((c) => c && MEDAL_CATALOG[c]);
  }
  return String(raw || '')
    .split(',')
    .map((c) => c.trim())
    .filter((c) => c && MEDAL_CATALOG[c]);
}

function buildRibbonSvg(code, tier = 1, w = 24, h = 9) {
  const meta = MEDAL_CATALOG[code];
  if (!meta) return '';
  const colors = meta.stripes;
  const sw = w / colors.length;
  const tierMeta = MEDAL_TIERS[tier] || MEDAL_TIERS[1];
  const stripes = colors
    .map((c, idx) => `<rect x="${(idx * sw).toFixed(2)}" y="0" width="${(sw + 0.15).toFixed(2)}" height="${h}" fill="${c}"/>`)
    .join('');
  const starCount = Math.min(4, Math.max(0, Number(tier) - 1));
  const stars = Array.from({ length: starCount }, (_, i) => {
    const cx = w / 2 + (i - (starCount - 1) / 2) * 5;
    return `<circle cx="${cx.toFixed(1)}" cy="${(h / 2).toFixed(1)}" r="1.35" fill="${tierMeta.highlight}" stroke="#0f172a" stroke-width="0.35"/>`;
  }).join('');
  return `<svg class="ribbon-svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(meta.name)}">${stripes}<rect x="0.35" y="0.35" width="${w - 0.7}" height="${h - 0.7}" rx="1.2" fill="none" stroke="rgba(255,255,255,0.42)" stroke-width="0.7"/>${stars}</svg>`;
}

/**
 * Render up to 3 readable semantic micro-badges (icon + 2-char label) next to usernames.
 */
export function renderRibbonBar(rawCodes, opts = {}) {
  const codes = normalizeCodes(rawCodes).slice(0, opts.max ?? MAX_PINNED_RIBBONS);
  if (!codes.length) return '';
  const en = getLang() === 'en';
  const chips = codes
    .map((code) => {
      const meta = MEDAL_CATALOG[code];
      const fullLabel = en ? meta.en : meta.name;
      const shortLabel = en ? meta.shortEn : meta.short;
      return `<span class="medal-chip" style="--mc:${meta.accent}" title="${esc(fullLabel)}"><svg viewBox="0 0 24 24" aria-hidden="true">${meta.iconPath}</svg><span>${esc(shortLabel)}</span></span>`;
    })
    .join('');
  return `<span class="ribbon-bar" aria-label="${esc(t('medalRibbonLabel'))}">${chips}</span>`;
}

function buildShieldSvg(code, tier, unlocked) {
  const meta = MEDAL_CATALOG[code];
  const tm = MEDAL_TIERS[tier] || MEDAL_TIERS[1];
  const gradId = `mg_${code}_${tier}_${unlocked ? 'on' : 'off'}`;
  const c1 = unlocked ? tm.highlight : '#64748b';
  const c2 = unlocked ? tm.primary : '#475569';
  const c3 = unlocked ? tm.secondary : '#1e293b';
  const stripe = meta?.stripes?.[1] || c2;
  const starY = 39;
  const starCount = unlocked ? Math.min(4, Math.max(1, Number(tier))) : 0;
  const stars = Array.from({ length: starCount }, (_, i) => {
    const cx = 24 + (i - (starCount - 1) / 2) * 7.2;
    return `<circle cx="${cx.toFixed(1)}" cy="${starY}" r="2.1" fill="${tm.highlight}" stroke="${c3}" stroke-width="0.6"/>`;
  }).join('');

  return `<svg class="medal-shield-svg ${unlocked ? `tier-${tm.key}` : 'is-locked'}" width="48" height="54" viewBox="0 0 48 54" aria-hidden="true">
    <defs>
      <linearGradient id="${gradId}" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="${c1}"/>
        <stop offset="48%" stop-color="${c2}"/>
        <stop offset="100%" stop-color="${c3}"/>
      </linearGradient>
    </defs>
    <path d="M12 2h24v12l-12 6-12-6V2z" fill="${unlocked ? meta.stripes[0] : '#334155'}"/>
    <path d="M19 2h10v15.5l-5 2.5-5-2.5V2z" fill="${unlocked ? stripe : '#475569'}"/>
    <path d="M24 14L40 21v12c0 9.4-6.8 15.8-16 19-9.2-3.2-16-9.6-16-19V21l16-7z" fill="url(#${gradId})" stroke="${unlocked ? 'rgba(255,255,255,0.55)' : 'rgba(148,163,184,0.35)'}" stroke-width="1.4"/>
    <path d="M24 18l12 5.2v9.6c0 7-4.9 11.9-12 14.5-7.1-2.6-12-7.5-12-14.5v-9.6L24 18z" fill="none" stroke="rgba(15,23,42,0.28)" stroke-width="1"/>
    <polygon points="24,22 26.2,26.8 31.4,27.3 27.5,30.8 28.6,35.8 24,33.1 19.4,35.8 20.5,30.8 16.6,27.3 21.8,26.8" fill="${unlocked ? '#fff9db' : '#94a3b8'}" fill-opacity="${unlocked ? '0.94' : '0.45'}"/>
    ${stars}
  </svg>`;
}

/**
 * Render GitHub-style 4-tier (Bronze/Silver/Gold/Diamond) medal showcase grid.
 * When `editable` is true, renders checkboxes allowing up to 3 ribbons to be pinned.
 */
export function renderMedalShowcase(badgesData, opts = {}) {
  const en = getLang() === 'en';
  const editable = Boolean(opts.editable);
  const ownedList = Array.isArray(badgesData?.badges) ? badgesData.badges : [];
  const ownedMap = new Map(ownedList.map((b) => [b.code, b]));
  const pinnedSet = new Set(normalizeCodes(badgesData?.pinned_ribbons));

  const allEntries = Object.entries(MEDAL_CATALOG);
  const unlockedEntries = allEntries.filter(([code]) => ownedMap.has(code));
  const lockedEntries = allEntries.filter(([code]) => !ownedMap.has(code));

  const renderCard = ([code, meta]) => {
    const rec = ownedMap.get(code);
    const unlocked = Boolean(rec);
    const tier = unlocked ? Number(rec.tier || 1) : 1;
    const tierInfo = MEDAL_TIERS[tier] || MEDAL_TIERS[1];
    const progressVal = Number(rec?.progress_value ?? 0);
    const nextTh = rec?.next_threshold ?? meta.thresholds[0];
    const pct = unlocked && rec?.next_threshold === null
      ? 100
      : Math.min(100, Math.round((progressVal / Math.max(1, nextTh)) * 100));
    const isPinned = pinnedSet.has(code);
    const title = en ? meta.en : meta.name;
    const desc = en ? meta.descEn : meta.desc;
    const tierText = unlocked ? (en ? tierInfo.en : tierInfo.label) : t('medalLocked');
    const progressText = unlocked && rec?.next_threshold === null
      ? t('medalMaxTier')
      : `${progressVal} / ${nextTh}`;

    return `
      <div class="medal-card ${unlocked ? `unlocked tier-${tierInfo.key}` : 'locked'} ${isPinned ? 'is-pinned' : ''}" data-medal-code="${esc(code)}">
        <div class="medal-visual">${buildShieldSvg(code, tier, unlocked)}</div>
        <div class="medal-name">${esc(title)}</div>
        <div class="medal-tier-row">
          <span class="medal-tier-pill ${unlocked ? `tier-${tierInfo.key}` : 'is-locked'}">${esc(tierText)}</span>
          ${unlocked ? buildRibbonSvg(code, tier, 22, 8) : ''}
        </div>
        <div class="medal-desc">${esc(desc)}</div>
        <div class="medal-prog-bar"><span style="width:${pct}%"></span></div>
        <div class="medal-prog-text">${esc(progressText)}</div>
        ${editable && unlocked ? `
          <label class="medal-pin-toggle">
            <input type="checkbox" class="medal-pin-checkbox" data-pin-code="${esc(code)}" ${isPinned ? 'checked' : ''} />
            <span>${esc(t('medalPinLabel'))}</span>
          </label>
        ` : ''}
      </div>`;
  };

  const unlockedHtml = unlockedEntries.length
    ? `<div class="medal-grid">${unlockedEntries.map(renderCard).join('')}</div>`
    : `<div class="meta-sub" style="margin-bottom:8px;">${en ? 'No medals unlocked yet.' : '暂未解锁勋章，参与发帖、点赞或悬赏即可点亮。'}</div>`;

  const lockedHtml = lockedEntries.length
    ? (editable
      ? `<details class="medal-locked-fold" style="margin-top:10px;"><summary>${esc(t('medalShowLocked', { n: lockedEntries.length }))}</summary><div class="medal-grid" style="margin-top:8px;">${lockedEntries.map(renderCard).join('')}</div></details>`
      : `<details class="medal-locked-fold" style="margin-top:10px;"><summary>${esc(t('medalShowLocked', { n: lockedEntries.length }))}</summary><div class="medal-grid" style="margin-top:8px;">${lockedEntries.map(renderCard).join('')}</div></details>`)
    : '';

  const pinBar = editable
    ? `<div class="medal-pin-toolbar">
        <span class="meta-sub">${esc(t('medalPinHint', { max: MAX_PINNED_RIBBONS }))} · <strong class="medal-pin-count">${pinnedSet.size}</strong>/${MAX_PINNED_RIBBONS}</span>
        <button class="btn btn-primary btn-sm" type="button" data-save-pins="1">${esc(t('medalSavePins'))}</button>
      </div>`
    : '';

  return `<div class="medal-showcase" data-medal-editable="${editable ? '1' : '0'}">${pinBar}${unlockedHtml}${lockedHtml}</div>`;
}

/**
 * Bind interactive pin checkboxes (enforcing max 3) and save button via event listeners.
 */
export function bindMedalInteractions(root, { onSavePin, onLimitHit } = {}) {
  if (!root) return;
  const showcase = root.querySelector('.medal-showcase[data-medal-editable="1"]');
  if (!showcase) return;
  const countEl = showcase.querySelector('.medal-pin-count');
  const getChecked = () => [...showcase.querySelectorAll('.medal-pin-checkbox:checked')].map((el) => el.dataset.pinCode);

  showcase.querySelectorAll('.medal-pin-checkbox').forEach((cb) => {
    cb.addEventListener('change', () => {
      const selected = getChecked();
      if (selected.length > MAX_PINNED_RIBBONS) {
        cb.checked = false;
        if (onLimitHit) onLimitHit(t('medalPinLimitErr', { max: MAX_PINNED_RIBBONS }));
        return;
      }
      cb.closest('.medal-card')?.classList.toggle('is-pinned', cb.checked);
      if (countEl) countEl.textContent = String(selected.length);
    });
  });

  const saveBtn = showcase.querySelector('[data-save-pins="1"]');
  if (saveBtn && typeof onSavePin === 'function') {
    saveBtn.addEventListener('click', async () => {
      const selected = getChecked();
      saveBtn.disabled = true;
      try {
        await onSavePin(selected);
      } finally {
        saveBtn.disabled = false;
      }
    });
  }
}
