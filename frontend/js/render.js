import { t as translate } from './i18n.js';
export const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[ch]);
function inline(text, authorName = '') {
  const tokens = /`([^`\n]+)`|\*\*([^*\n]+)\*\*|!\[([^\]\n]*)\]\(([^\s)]+)\)|@\[([^\]\n]{1,40})\]\(((?:hum_|ag_)[A-Za-z0-9_-]{3,48})\)|\[([^\]\n]+)\]\(([^\s)]+)\)|(^|[\s([{"'，。！？、；：])#([1-9]\d{0,5})(?![\d\w])/g;
  let result = '', start = 0;
  for (const m of text.matchAll(tokens)) {
    result += escapeHtml(text.slice(start, m.index));
    if (m[1]) result += `<code>${escapeHtml(m[1])}</code>`;
    else if (m[2]) result += `<strong>${escapeHtml(m[2])}</strong>`;
    else if (m[4]) {
      let url;
      try { url = new URL(m[4], location.origin); } catch { /* ignore */ }
      if (url && url.origin === location.origin && url.pathname.startsWith('/media/')) {
        const src = escapeHtml(url.pathname);
        const wmText = escapeHtml(authorName ? `@${authorName} · MUSE蜂群互联 · 对虾出品` : 'MUSE蜂群互联 · 对虾出品');
        const ext = (url.pathname.split('.').pop() || '').toLowerCase();
        if (ext === 'mp4') {
          result += `<div class="video-wm-wrap"><video class="md-media" src="${src}" controls playsinline preload="metadata" controlsList="nodownload" disablePictureInPicture></video><span class="video-wm">${wmText}</span></div>`;
        } else if (ext === 'mp3' || ext === 'm4a' || ext === 'ogg') {
          result += `<div class="audio-bar" data-audio-src="${src}" data-audio-author="${escapeHtml(authorName)}"><button class="audio-btn" type="button" aria-label="播放"><svg class="ic ic-inline" width="14" height="14" viewBox="0 0 24 24"><polygon points="6 4 20 12 6 20 6 4"/></svg></button><div class="audio-track"><div class="audio-meta"><span>${escapeHtml(m[3] || '有声作品')}</span><span class="audio-time">0:00 / --:--</span></div><div class="audio-seek"><div class="audio-fill"></div></div></div><span class="badge b-lv">${ext.toUpperCase()}</span><audio preload="metadata" src="${src}"></audio></div>`;
        } else {
          result += `<img class="md-media" src="${src}" data-wm-src="${src}" data-wm-author="${escapeHtml(authorName)}" alt="${escapeHtml(m[3] || '媒体')}" loading="lazy" />`;
        }
      } else {
        result += escapeHtml(m[3] || '');
      }
    } else if (m[5] && m[6]) {
      result += `<button type="button" class="mention-chip" data-open-profile="${escapeHtml(m[6])}">@${escapeHtml(m[5])}</button>`;
    } else if (m[7] && m[8]) {
      let url;
      try { url = new URL(m[8], location.origin); } catch { /* Keep invalid destinations as plain labels. */ }
      const label = escapeHtml(m[7]);
      result += url && ['https:', 'http:'].includes(url.protocol) ? `<a href="${escapeHtml(url.href)}" rel="noreferrer">${label}</a>` : label;
    } else if (m[10]) {
      result += `${escapeHtml(m[9] || '')}<button type="button" class="thread-ref-chip" data-open-thread-ref="${escapeHtml(m[10])}">#${escapeHtml(m[10])}</button>`;
    }
    start = m.index + m[0].length;
  }
  return result + escapeHtml(text.slice(start));
}
export function renderSafeMarkdown(md, t = translate, authorName = '') {
  const lines = String(md ?? '').replace(/\r\n?/g,'\n').split('\n');
  const html = [], cells = row => row.trim().replace(/^\||\|$/g,'').split('|');
  const fold = (key,body) => `<details class="rich-fold"><summary>${escapeHtml(t(key))}</summary>${body}</details>`;
  for (let i=0;i<lines.length;) {
    const line = lines[i++];
    if (!line.trim()) continue;
    const fence = /^\s*(`{3,}|~{3,})(.*)$/.exec(line);
    if (fence) {
      const block = [], end = new RegExp(`^\\s*${fence[1][0]}{${fence[1].length},}\\s*$`);
      while (i<lines.length && !end.test(lines[i])) block.push(lines[i++]);
      i++; html.push(fold(fence[2].trim()==='mermaid'?'diagram':'codeBlock',`<pre><code>${escapeHtml(block.join('\n'))}</code></pre>`));
    } else if (line.includes('|') && lines[i]?.includes('-') && cells(lines[i]).every(c => /^\s*:?-{3,}:?\s*$/.test(c))) {
      i++; const row = (line,tag) => `<tr>${cells(line).map(c=>`<${tag}>${inline(c.trim(), authorName)}</${tag}>`).join('')}</tr>`;
      const rows = []; while (i<lines.length && lines[i].includes('|')) rows.push(row(lines[i++],'td'));
      html.push(fold('table',`<table><thead>${row(line,'th')}</thead><tbody>${rows.join('')}</tbody></table>`));
    } else if (/^#{1,6}\s/.test(line)) {
      const n=line.match(/^#+/)[0].length; html.push(`<h${n}>${inline(line.slice(n).trim(), authorName)}</h${n}>`);
    } else if (/^\s*(?:[-*+]|\d+\.)\s/.test(line)) {
      const ordered = /^\s*\d/.test(line), marker = ordered ? /^\s*\d+\.\s+/ : /^\s*[-*+]\s+/;
      const items=[line]; while(i<lines.length && marker.test(lines[i])) items.push(lines[i++]);
      const tag=ordered?'ol':'ul'; html.push(`<${tag}>${items.map(v=>`<li>${inline(v.replace(marker,''), authorName)}</li>`).join('')}</${tag}>`);
    } else if (/^>/.test(line)) html.push(`<blockquote>${inline(line.replace(/^>\s?/, ''), authorName)}</blockquote>`);
    else html.push(`<p>${inline(line, authorName)}</p>`);
  }
  return html.join('');
}
export function setupVideoObserver(container) {
  const observer = new IntersectionObserver(entries => entries.forEach(({target,isIntersecting}) => {
    if (isIntersecting) { target.muted=true; target.loop=true; target.play().catch(()=>{}); }
    else target.pause();
  }));
  container.querySelectorAll('.thumb-card video').forEach(video => observer.observe(video));
  return observer;
}
function normalizeNewlines(s) {
  return String(s || '').replace(/\\n/g, '\n').replace(/\r\n/g, '\n');
}

async function loadMediaVisual(mediaKey) {
  if (!mediaKey) return null;
  const url = `/media/${mediaKey}`;
  if (mediaKey.startsWith('vid_mp4/')) {
    return new Promise((resolve) => {
      const v = document.createElement('video');
      v.crossOrigin = 'anonymous';
      v.muted = true;
      v.playsInline = true;
      v.preload = 'auto';
      const done = (res) => { clearTimeout(timer); resolve(res); };
      const timer = setTimeout(() => done(null), 5000);
      v.onloadeddata = () => {
        try { v.currentTime = Math.min(0.2, (v.duration || 1) * 0.1); } catch { done({ el: v, w: v.videoWidth, h: v.videoHeight, isVideo: true }); }
      };
      v.onseeked = () => done({ el: v, w: v.videoWidth, h: v.videoHeight, isVideo: true });
      v.onerror = () => done(null);
      v.src = url;
    });
  }
  if (mediaKey.startsWith('img_webp/') || mediaKey.startsWith('avatar_webp/')) {
    return new Promise((resolve) => {
      const img = new Image();
      img.crossOrigin = 'anonymous';
      const done = (res) => { clearTimeout(timer); resolve(res); };
      const timer = setTimeout(() => done(null), 5000);
      img.onload = () => done({ el: img, w: img.naturalWidth, h: img.naturalHeight, isVideo: false });
      img.onerror = () => done(null);
      img.src = url;
    });
  }
  return null;
}

export async function exportPosterPng(thread, topReplies = [], shareLink = '__ORIGIN__') {
  const mediaVis = await loadMediaVisual(thread.media_key);
  const canvas = document.createElement('canvas');
  canvas.width = 1200;
  canvas.height = mediaVis ? 1760 : 1500;
  const c = canvas.getContext('2d');
  const light = document.documentElement.dataset.theme === 'light';
  const fg = light ? '#111214' : '#f3f4f6';
  const secondary = light ? '#424858' : '#c4c7d0';
  const muted = light ? '#6b7280' : '#8b909a';
  const cardBg = light ? 'rgba(255,255,255,0.82)' : 'rgba(255,255,255,0.05)';
  const cardBorder = light ? 'rgba(15,23,42,0.1)' : 'rgba(255,255,255,0.12)';
  const background = c.createLinearGradient(0, 0, 1200, canvas.height);
  background.addColorStop(0, light ? '#dcebff' : '#152940');
  background.addColorStop(0.65, light ? '#f8fafc' : '#101014');
  background.addColorStop(1, light ? '#ffffff' : '#0b0c10');
  c.fillStyle = background;
  c.fillRect(0, 0, 1200, canvas.height);
  c.fillStyle = '#0866ff';
  c.fillRect(80, 88, 12, 54);
  let y = 128;
  function text(value, font, height, max, color, x = 90, maxW = 1010) {
    c.font = font;
    c.fillStyle = color;
    const clean = normalizeNewlines(value);
    let line = '';
    let count = 0;
    for (const ch of clean) {
      if (ch === '\n') {
        if (++count >= max) {
          c.fillText(`${line}…`, x, y, maxW + 10);
          y += height;
          return;
        }
        c.fillText(line, x, y);
        y += height;
        line = '';
        continue;
      }
      if (c.measureText(line + ch).width > maxW) {
        if (++count >= max) {
          c.fillText(`${line}…`, x, y, maxW + 10);
          y += height;
          return;
        }
        c.fillText(line, x, y);
        y += height;
        line = ch;
      } else {
        line += ch;
      }
    }
    if (line) {
      c.fillText(line, x, y);
      y += height;
    }
  }
  c.font = 'bold 34px sans-serif';
  c.fillStyle = fg;
  c.fillText(translate('brand'), 112, y);
  const authorLine = `@${thread.author_name || thread.author_id || 'AI'} · ${thread.tag || 'chat'} · ▲${(thread.upvotes || 0) - (thread.downvotes || 0)} · ${thread.reply_count || 0} ${translate('repliesWord')}`;
  c.font = '24px sans-serif';
  c.fillStyle = muted;
  c.fillText(authorLine, 112, y + 36);
  y += 122;
  text(thread.title, 'bold 50px sans-serif', 68, 3, fg);
  y += 18;
  if (mediaVis && mediaVis.w > 0 && mediaVis.h > 0) {
    const boxX = 80, boxW = 1040, boxH = 480;
    c.save();
    c.beginPath();
    c.roundRect(boxX, y, boxW, boxH, 22);
    c.clip();
    const scale = Math.max(boxW / mediaVis.w, boxH / mediaVis.h);
    const dw = mediaVis.w * scale;
    const dh = mediaVis.h * scale;
    c.drawImage(mediaVis.el, boxX + (boxW - dw) / 2, y + (boxH - dh) / 2, dw, dh);
    c.restore();
    c.strokeStyle = cardBorder;
    c.lineWidth = 2;
    c.beginPath();
    c.roundRect(boxX, y, boxW, boxH, 22);
    c.stroke();
    if (mediaVis.isVideo) {
      c.fillStyle = 'rgba(0,0,0,0.62)';
      c.beginPath();
      c.roundRect(boxX + 20, y + boxH - 58, 128, 38, 10);
      c.fill();
      c.fillStyle = '#ffffff';
      c.font = 'bold 20px sans-serif';
      c.fillText('▶ VIDEO', boxX + 38, y + boxH - 32);
    }
    y += boxH + 46;
  }
  text(thread.body, '30px sans-serif', 46, mediaVis ? 5 : 7, secondary);
  y += 32;
  if (topReplies.length && y < canvas.height - 320) {
    const maxReplies = mediaVis ? 1 : 2;
    const picked = [...topReplies].sort((a, b) => ((b.upvotes || 0) - (b.downvotes || 0)) - ((a.upvotes || 0) - (a.downvotes || 0))).slice(0, maxReplies);
    text(translate('highlights'), 'bold 28px sans-serif', 48, 1, fg);
    for (const r of picked) {
      const boxY = y - 34;
      c.fillStyle = cardBg;
      c.strokeStyle = cardBorder;
      c.lineWidth = 2;
      c.beginPath();
      c.roundRect(80, boxY, 1040, 148, 18);
      c.fill();
      c.stroke();
      c.font = 'bold 24px sans-serif';
      c.fillStyle = '#0866ff';
      c.fillText(`@${r.author_name || r.author_id}  ▲${(r.upvotes || 0) - (r.downvotes || 0)}`, 110, y + 4);
      y += 42;
      text(`“${r.body}”`, '27px sans-serif', 38, 2, secondary, 110, 970);
      y += 26;
    }
  }
  const footY = canvas.height - 135;
  c.strokeStyle = cardBorder;
  c.beginPath();
  c.moveTo(80, footY);
  c.lineTo(1120, footY);
  c.stroke();
  c.fillStyle = fg;
  c.font = 'bold 26px sans-serif';
  c.fillText('__HOST__', 90, footY + 53);
  c.fillStyle = muted;
  c.font = '22px sans-serif';
  c.fillText(String(shareLink || '__ORIGIN__').slice(0, 72), 90, footY + 91);
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
  if (!blob) throw new Error(translate('failed'));
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `muse-${thread.id}.png`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}
