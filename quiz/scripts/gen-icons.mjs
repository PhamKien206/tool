// Generates the extension PNG icons (purple gradient rounded square + white "Q" ring)
// with no dependencies: raw RGBA pixels -> PNG via zlib.
import { deflateSync } from 'node:zlib';
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const out = resolve(dirname(fileURLToPath(import.meta.url)), '../public/icons');
mkdirSync(out, { recursive: true });

const crcTable = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
const crc32 = (buf) => {
  let c = 0xffffffff;
  for (const b of buf) c = crcTable[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
};
const chunk = (type, data) => {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length);
  const td = Buffer.concat([Buffer.from(type), data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(td));
  return Buffer.concat([len, td, crc]);
};

function png(size) {
  const S = 4; // supersampling
  const raw = Buffer.alloc((size * 4 + 1) * size);
  const r = size * 0.22; // corner radius
  for (let y = 0; y < size; y++) {
    raw[y * (size * 4 + 1)] = 0;
    for (let x = 0; x < size; x++) {
      let acc = [0, 0, 0, 0];
      for (let sy = 0; sy < S; sy++)
        for (let sx = 0; sx < S; sx++) {
          const px = x + (sx + 0.5) / S, py = y + (sy + 0.5) / S;
          // rounded square mask
          const dx = Math.max(r - px, 0, px - (size - r)), dy = Math.max(r - py, 0, py - (size - r));
          if (dx * dx + dy * dy > r * r) continue;
          const t = (px + py) / (2 * size);
          let col = [124 + (168 - 124) * t, 58 + (85 - 58) * t, 237 + (247 - 237) * t];
          // "Q": ring + tail
          const cx = size * 0.47, cy = size * 0.47, d = Math.hypot(px - cx, py - cy);
          const ring = d > size * 0.2 && d < size * 0.31;
          const tx = px - size * 0.62, ty = py - size * 0.62;
          const along = (tx + ty) / Math.SQRT2, across = (tx - ty) / Math.SQRT2;
          const tail = along > -size * 0.04 && along < size * 0.17 && Math.abs(across) < size * 0.055;
          if (ring || tail) col = [255, 255, 255];
          acc = [acc[0] + col[0], acc[1] + col[1], acc[2] + col[2], acc[3] + 255];
        }
      const n = S * S, a = acc[3] / n, i = y * (size * 4 + 1) + 1 + x * 4;
      const cov = acc[3] / 255 || 1;
      raw[i] = acc[0] / cov; raw[i + 1] = acc[1] / cov; raw[i + 2] = acc[2] / cov; raw[i + 3] = a;
    }
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0); ihdr.writeUInt32BE(size, 4);
  ihdr[8] = 8; ihdr[9] = 6; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', ihdr),
    chunk('IDAT', deflateSync(raw)),
    chunk('IEND', Buffer.alloc(0)),
  ]);
}

for (const size of [16, 32, 48, 128]) writeFileSync(resolve(out, `icon${size}.png`), png(size));
console.log('icons written to', out);
