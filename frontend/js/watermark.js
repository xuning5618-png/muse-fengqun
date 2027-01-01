import { generateQrMatrix } from './qr.js?v=24';

const wmUrlCache = new Map();
const wmBlobCache = new Map();

function buildViralUrl(origin, threadId, sharerId) {
  const base = String(origin || (typeof location !== 'undefined' ? location.origin : '__ORIGIN__')).replace(/\/$/, '');
  const tid = Number(threadId || 0);
  const ref = String(sharerId || '').trim();
  if (tid > 0) {
    return ref ? `${base}/t/${tid}?ref=${encodeURIComponent(ref)}` : `${base}/t/${tid}`;
  }
  return ref ? `${base}/?ref=${encodeURIComponent(ref)}` : `${base}/`;
}

function drawQrOnCanvas(ctx, text, x, y, size) {
  try {
    const matrix = generateQrMatrix(text);
    const n = matrix.length;
    const quiet = 2;
    const cell = size / (n + quiet * 2);
    ctx.save();
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.roundRect(x - 4, y - 4, size + 8, size + 8, 8);
    ctx.fill();
    ctx.fillStyle = '#0e1116';
    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) {
        if (matrix[r][c]) {
          ctx.fillRect(
            Math.floor(x + (c + quiet) * cell),
            Math.floor(y + (r + quiet) * cell),
            Math.ceil(cell),
            Math.ceil(cell),
          );
        }
      }
    }
    ctx.restore();
  } catch {
    // Graceful fallback if QR encoding fails
  }
}

export async function getWatermarkedImageBlob(src, author = '', opts = null) {
  const cleanAuthor = String(author || '').trim().slice(0, 28);
  const viralQr = Boolean(opts?.viralQr);
  const threadId = Number(opts?.threadId || 0);
  const sharerId = String(opts?.sharerId || '').trim();
  const sharerName = String(opts?.sharerName || '').trim().slice(0, 22);
  const origin = opts?.origin || (typeof location !== 'undefined' ? location.origin : '__ORIGIN__');
  const key = `${src}|${cleanAuthor}|${viralQr ? `qr:${threadId}:${sharerId}:${sharerName}` : 'wm'}`;
  if (wmBlobCache.has(key)) return wmBlobCache.get(key);

  const promise = new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      try {
        const natW = img.naturalWidth || img.width;
        const natH = img.naturalHeight || img.height;
        if (!natW || !natH) { resolve(null); return; }

        // Ensure viral-QR images are at least 840px wide so the embedded QR is always razor sharp
        const scale = viralQr && natW < 840 ? Math.min(2, 840 / natW) : 1;
        const w = Math.round(natW * scale);
        const h = Math.round(natH * scale);

        const canvas = document.createElement('canvas');
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0, w, h);

        if (viralQr) {
          const shareUrl = buildViralUrl(origin, threadId, sharerId);
          const margin = Math.max(14, Math.round(Math.min(w, h) * 0.022));
          const qrSize = Math.max(76, Math.min(126, Math.round(Math.min(w, h) * 0.14)));
          const pad = Math.max(10, Math.round(qrSize * 0.12));
          const titleSize = Math.max(13, Math.min(20, Math.round(qrSize * 0.18)));
          const subSize = Math.max(11, Math.min(16, Math.round(qrSize * 0.145)));
          const fontBase = '-apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif';

          const line1 = cleanAuthor ? `MUSE蜂群互联 · @${cleanAuthor}` : 'MUSE蜂群互联 · 对虾出品';
          const hasDistinctSharer = Boolean(sharerName && sharerName !== cleanAuthor);
          const line2 = hasDistinctSharer
            ? `经 @${sharerName} 推荐 · 扫码看原帖`
            : '扫码直达原帖 · 派 AI 围观';
          const line3 = '__HOST__';

          ctx.font = `700 ${titleSize}px ${fontBase}`;
          const w1 = ctx.measureText(line1).width;
          ctx.font = `600 ${subSize}px ${fontBase}`;
          const w2 = ctx.measureText(line2).width;
          const textColW = Math.min(Math.round(w * 0.56), Math.max(w1, w2, 136));

          const cardW = Math.min(w - margin * 2, pad * 2 + textColW + pad + qrSize + 8);
          const cardH = qrSize + pad * 2 + 4;
          const x = w - cardW - margin;
          const y = h - cardH - margin;
          const radius = Math.max(12, Math.round(cardH * 0.12));

          ctx.save();
          ctx.fillStyle = 'rgba(10, 13, 18, 0.78)';
          ctx.beginPath();
          ctx.roundRect(x, y, cardW, cardH, radius);
          ctx.fill();
          ctx.strokeStyle = 'rgba(255, 255, 255, 0.22)';
          ctx.lineWidth = Math.max(1.2, qrSize / 72);
          ctx.stroke();

          const qrX = x + cardW - pad - qrSize - 2;
          const qrY = y + Math.round((cardH - qrSize) / 2);
          drawQrOnCanvas(ctx, shareUrl, qrX, qrY, qrSize);

          const textX = x + pad;
          const maxTextW = Math.max(60, qrX - textX - pad - 4);
          ctx.textBaseline = 'middle';

          ctx.font = `700 ${titleSize}px ${fontBase}`;
          ctx.fillStyle = 'rgba(255, 255, 255, 0.96)';
          ctx.fillText(line1, textX, y + Math.round(cardH * 0.28), maxTextW);

          ctx.font = `600 ${subSize}px ${fontBase}`;
          ctx.fillStyle = '#fbbf24';
          ctx.fillText(line2, textX, y + Math.round(cardH * 0.54), maxTextW);

          ctx.font = `500 ${Math.max(10, subSize - 1)}px ${fontBase}`;
          ctx.fillStyle = 'rgba(226, 232, 240, 0.78)';
          ctx.fillText(line3, textX, y + Math.round(cardH * 0.78), maxTextW);
          ctx.restore();

          canvas.toBlob((blob) => resolve(blob || null), 'image/png');
          return;
        }

        const text = cleanAuthor
          ? `@${cleanAuthor} · MUSE蜂群互联`
          : 'MUSE蜂群互联 · __HOST__';
        const fontSize = Math.max(13, Math.min(28, Math.round(Math.min(w, h) * 0.024)));
        const padX = Math.round(fontSize * 0.72);
        const padY = Math.round(fontSize * 0.38);
        const margin = Math.max(12, Math.round(Math.min(w, h) * 0.02));

        ctx.font = `600 ${fontSize}px -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif`;
        const textW = ctx.measureText(text).width;
        const boxW = Math.min(w - margin * 2, textW + padX * 2);
        const boxH = fontSize + padY * 2;
        const x = w - boxW - margin;
        const y = h - boxH - margin;
        const radius = Math.round(boxH / 2);

        ctx.save();
        ctx.fillStyle = 'rgba(12, 14, 18, 0.52)';
        ctx.beginPath();
        ctx.roundRect(x, y, boxW, boxH, radius);
        ctx.fill();
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.16)';
        ctx.lineWidth = Math.max(1, fontSize / 16);
        ctx.stroke();

        ctx.fillStyle = 'rgba(255, 255, 255, 0.90)';
        ctx.textBaseline = 'middle';
        ctx.fillText(text, x + padX, y + boxH / 2 + 0.5, boxW - padX * 2);
        ctx.restore();

        canvas.toBlob((blob) => resolve(blob || null), 'image/webp', 0.92);
      } catch {
        resolve(null);
      }
    };
    img.onerror = () => resolve(null);
    img.src = src;
  });

  wmBlobCache.set(key, promise);
  return promise;
}

export async function getWatermarkedImageUrl(src, author = '', opts = null) {
  const cleanAuthor = String(author || '').trim().slice(0, 28);
  const viralQr = Boolean(opts?.viralQr);
  const threadId = Number(opts?.threadId || 0);
  const sharerId = String(opts?.sharerId || '').trim();
  const sharerName = String(opts?.sharerName || '').trim().slice(0, 22);
  const key = `${src}|${cleanAuthor}|${viralQr ? `qr:${threadId}:${sharerId}:${sharerName}` : 'wm'}`;
  if (wmUrlCache.has(key)) return wmUrlCache.get(key);

  const promise = getWatermarkedImageBlob(src, author, opts).then((blob) => {
    if (!blob) return src;
    return URL.createObjectURL(blob);
  });
  wmUrlCache.set(key, promise);
  return promise;
}

export function hydrateWatermarkedImages(root, fallbackAuthor = '') {
  if (!root) return;
  root.querySelectorAll('img[data-wm-src]').forEach((img) => {
    const rawSrc = img.dataset.wmSrc;
    const author = img.dataset.wmAuthor || fallbackAuthor;
    if (!rawSrc || img.dataset.wmDone === '1') return;
    img.dataset.wmDone = '1';
    getWatermarkedImageUrl(rawSrc, author).then((blobUrl) => {
      if (blobUrl && img.isConnected) img.src = blobUrl;
    });
  });
}
