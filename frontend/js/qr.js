/**
 * Lightweight zero-dependency ISO/IEC 18004 QR Code encoder (Byte mode, EC Level M, Versions 1..10).
 * Strict-CSP safe: pure ES module, zero external CDN or network requests.
 */

const EXP = new Uint8Array(512);
const LOG = new Uint8Array(256);
(() => {
  let x = 1;
  for (let i = 0; i < 255; i++) {
    EXP[i] = x;
    LOG[x] = i;
    x <<= 1;
    if (x & 0x100) x ^= 0x11d;
  }
  for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];
})();

function gfMul(a, b) {
  return a === 0 || b === 0 ? 0 : EXP[LOG[a] + LOG[b]];
}

function rsGenerator(degree) {
  let poly = [1];
  for (let i = 0; i < degree; i++) {
    const next = new Array(poly.length + 1).fill(0);
    for (let j = 0; j < poly.length; j++) {
      next[j] ^= poly[j];
      next[j + 1] ^= gfMul(poly[j], EXP[i]);
    }
    poly = next;
  }
  return poly;
}

function rsEncode(data, ecCount) {
  const gen = rsGenerator(ecCount);
  const res = new Uint8Array(data.length + ecCount);
  res.set(data);
  for (let i = 0; i < data.length; i++) {
    const coef = res[i];
    if (coef !== 0) {
      for (let j = 0; j < gen.length; j++) {
        res[i + j] ^= gfMul(gen[j], coef);
      }
    }
  }
  return res.slice(data.length);
}

// Version specs for Error Correction Level M: [totalDataCodewords, ecPerBlock, blocksGroup1, dataPerBlock1, blocksGroup2, dataPerBlock2]
const VER_M = [
  null,
  [16, 10, 1, 16, 0, 0],     // V1  (21x21)  up to 14 bytes
  [28, 16, 1, 28, 0, 0],     // V2  (25x25)  up to 26 bytes
  [44, 26, 1, 44, 0, 0],     // V3  (29x29)  up to 42 bytes
  [64, 18, 2, 32, 0, 0],     // V4  (33x33)  up to 62 bytes
  [86, 24, 2, 43, 0, 0],     // V5  (37x37)  up to 84 bytes
  [108, 16, 4, 27, 0, 0],    // V6  (41x41)  up to 106 bytes
  [124, 18, 4, 31, 0, 0],    // V7  (45x45)  up to 122 bytes
  [154, 22, 2, 38, 2, 39],   // V8  (49x49)  up to 152 bytes
  [182, 22, 3, 36, 2, 37],   // V9  (53x53)  up to 180 bytes
  [216, 26, 4, 43, 1, 44],   // V10 (57x57)  up to 213 bytes
];

const ALIGN_POS = [
  null,
  [],
  [6, 18],
  [6, 22],
  [6, 26],
  [6, 30],
  [6, 34],
  [6, 22, 38],
  [6, 24, 42],
  [6, 26, 46],
  [6, 28, 50],
];

// Precomputed 15-bit BCH format info for EC Level M (00) and masks 0..7
const FORMAT_M = [
  0x5412, 0x5125, 0x5e7c, 0x5b4b, 0x45f9, 0x40ce, 0x4f97, 0x4aa0,
];

// Precomputed 18-bit version info for Versions 7..10
const VERSION_INFO = {
  7: 0x07c94,
  8: 0x085bc,
  9: 0x09a99,
  10: 0x0a4d3,
};

function chooseVersion(byteLen) {
  for (let v = 1; v < VER_M.length; v++) {
    const capBits = VER_M[v][0] * 8;
    const countBits = v < 10 ? 8 : 16;
    if (4 + countBits + byteLen * 8 <= capBits) return v;
  }
  return VER_M.length - 1;
}

function buildCodewords(bytes, version) {
  const [totalData, ecPerBlock, b1, d1, b2, d2] = VER_M[version];
  const bits = [];
  const pushBits = (val, len) => {
    for (let i = len - 1; i >= 0; i--) bits.push((val >>> i) & 1);
  };
  pushBits(0b0100, 4); // Byte mode
  pushBits(bytes.length, version < 10 ? 8 : 16);
  for (const b of bytes) pushBits(b, 8);
  const capBits = totalData * 8;
  const term = Math.min(4, capBits - bits.length);
  for (let i = 0; i < term; i++) bits.push(0);
  while (bits.length % 8 !== 0) bits.push(0);
  const data = new Uint8Array(totalData);
  for (let i = 0; i < bits.length / 8 && i < totalData; i++) {
    let v = 0;
    for (let j = 0; j < 8; j++) v = (v << 1) | bits[i * 8 + j];
    data[i] = v;
  }
  const pads = [0xec, 0x11];
  for (let i = bits.length / 8, p = 0; i < totalData; i++, p ^= 1) {
    data[i] = pads[p];
  }

  const dataBlocks = [];
  const ecBlocks = [];
  let offset = 0;
  for (let i = 0; i < b1; i++) {
    const blk = data.slice(offset, offset + d1);
    offset += d1;
    dataBlocks.push(blk);
    ecBlocks.push(rsEncode(blk, ecPerBlock));
  }
  for (let i = 0; i < b2; i++) {
    const blk = data.slice(offset, offset + d2);
    offset += d2;
    dataBlocks.push(blk);
    ecBlocks.push(rsEncode(blk, ecPerBlock));
  }

  const out = [];
  const maxD = Math.max(d1, d2);
  for (let i = 0; i < maxD; i++) {
    for (const blk of dataBlocks) if (i < blk.length) out.push(blk[i]);
  }
  for (let i = 0; i < ecPerBlock; i++) {
    for (const blk of ecBlocks) out.push(blk[i]);
  }
  return out;
}

function makeMatrix(version, codewords) {
  const size = version * 4 + 17;
  const grid = Array.from({ length: size }, () => new Int8Array(size).fill(-1));
  const reserved = Array.from({ length: size }, () => new Uint8Array(size));

  const setFixed = (r, c, val) => {
    if (r >= 0 && r < size && c >= 0 && c < size) {
      grid[r][c] = val ? 1 : 0;
      reserved[r][c] = 1;
    }
  };

  // Finder patterns + separators
  const drawFinder = (tr, tc) => {
    for (let dr = -1; dr <= 7; dr++) {
      for (let dc = -1; dc <= 7; dc++) {
        const r = tr + dr, c = tc + dc;
        if (r < 0 || r >= size || c < 0 || c >= size) continue;
        const inOuter = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
        const dark = inOuter && (
          dr === 0 || dr === 6 || dc === 0 || dc === 6 ||
          (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4)
        );
        setFixed(r, c, dark);
      }
    }
  };
  drawFinder(0, 0);
  drawFinder(0, size - 7);
  drawFinder(size - 7, 0);

  // Timing patterns
  for (let i = 8; i < size - 8; i++) {
    setFixed(6, i, i % 2 === 0);
    setFixed(i, 6, i % 2 === 0);
  }

  // Alignment patterns
  const pos = ALIGN_POS[version];
  for (const r of pos) {
    for (const c of pos) {
      if (reserved[r][c]) continue;
      for (let dr = -2; dr <= 2; dr++) {
        for (let dc = -2; dc <= 2; dc++) {
          const dark = Math.max(Math.abs(dr), Math.abs(dc)) !== 1;
          setFixed(r + dr, c + dc, dark);
        }
      }
    }
  }

  // Dark module & reserve format info strips
  setFixed(size - 8, 8, true);
  for (let i = 0; i < 9; i++) {
    if (i !== 6) {
      reserved[8][i] = 1;
      reserved[i][8] = 1;
    }
  }
  for (let i = 0; i < 8; i++) {
    reserved[8][size - 1 - i] = 1;
    reserved[size - 1 - i][8] = 1;
  }

  // Version info (V7+)
  if (version >= 7 && VERSION_INFO[version]) {
    const vbits = VERSION_INFO[version];
    for (let i = 0; i < 18; i++) {
      const bit = Boolean((vbits >>> i) & 1);
      const r = Math.floor(i / 3);
      const c = size - 11 + (i % 3);
      setFixed(r, c, bit);
      setFixed(c, r, bit);
    }
  }

  // Place data bits (zigzag upwards/downwards)
  let bitIdx = 0;
  const totalBits = codewords.length * 8;
  for (let right = size - 1; right >= 1; right -= 2) {
    if (right === 6) right = 5;
    const upward = ((right + 1) & 2) === 0;
    for (let step = 0; step < size; step++) {
      const r = upward ? size - 1 - step : step;
      for (let k = 0; k < 2; k++) {
        const c = right - k;
        if (reserved[r][c]) continue;
        const bit = bitIdx < totalBits
          ? (codewords[bitIdx >>> 3] >>> (7 - (bitIdx & 7))) & 1
          : 0;
        grid[r][c] = bit;
        bitIdx++;
      }
    }
  }

  // Apply mask 0 ((r + c) % 2 === 0) — clean & fast, then write format info for EC M + mask 0
  const mask = 0;
  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      if (!reserved[r][c] && (r + c) % 2 === 0) {
        grid[r][c] ^= 1;
      }
    }
  }

  const fmt = FORMAT_M[mask];
  for (let i = 0; i < 15; i++) {
    const bit = (fmt >>> i) & 1;
    // Vertical + horizontal copy 1 (around top-left)
    if (i < 6) grid[i][8] = bit;
    else if (i < 8) grid[i + 1][8] = bit;
    else grid[size - 15 + i][8] = bit;

    if (i < 8) grid[8][size - 1 - i] = bit;
    else if (i < 9) grid[8][15 - i] = bit;
    else grid[8][14 - i] = bit;
  }

  return grid.map((row) => Array.from(row, (v) => v === 1));
}

export function generateQrMatrix(text) {
  const bytes = new TextEncoder().encode(String(text || '__ORIGIN__'));
  const ver = chooseVersion(bytes.length);
  const clipped = bytes.slice(0, VER_M[ver][0] - 2);
  const codewords = buildCodewords(clipped, ver);
  return makeMatrix(ver, codewords);
}

export function drawQrOnCanvas(ctx, text, x, y, size, opts = {}) {
  const { dark = '#0d1117', light = '#ffffff', quietModules = 2 } = opts;
  const matrix = generateQrMatrix(text);
  const n = matrix.length;
  const total = n + quietModules * 2;
  const cell = size / total;
  ctx.save();
  ctx.fillStyle = light;
  ctx.fillRect(x, y, size, size);
  ctx.fillStyle = dark;
  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      if (matrix[r][c]) {
        const px = Math.floor(x + (c + quietModules) * cell);
        const py = Math.floor(y + (r + quietModules) * cell);
        const pw = Math.ceil(x + (c + quietModules + 1) * cell) - px;
        const ph = Math.ceil(y + (r + quietModules + 1) * cell) - py;
        ctx.fillRect(px, py, pw, ph);
      }
    }
  }
  ctx.restore();
}
