// Draws the Raasta icon (a road winding home under a setting sun) as PNGs, no dependencies.
// Run: node scripts/make-icons.mjs  -> public/icons/*.png and app/icon.png
import { writeFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { deflateSync } from "node:zlib";

const here = dirname(fileURLToPath(import.meta.url));
const out = join(here, "../public/icons");
mkdirSync(out, { recursive: true });

const SAFFRON = [194, 98, 26];
const SUN = [253, 224, 160];
const ROAD = [255, 255, 255];
const NIGHT = [35, 48, 71];

// Shape in unit square [0,1]^2; returns RGBA for a point. `pad` shrinks art for maskable safe zone.
function shade(x, y, pad, round) {
  // rounded-square background (or full bleed for maskable)
  if (round) {
    const r = 0.22;
    const cx = Math.min(Math.max(x, r), 1 - r);
    const cy = Math.min(Math.max(y, r), 1 - r);
    if (Math.hypot(x - cx, y - cy) > r) return null;
  }
  const u = (x - pad) / (1 - 2 * pad);
  const v = (y - pad) / (1 - 2 * pad);
  let c = SAFFRON;
  // dusk band at the bottom
  if (v > 0.72) c = NIGHT;
  // sun
  if (Math.hypot(u - 0.5, v - 0.38) < 0.2 && v < 0.72) c = SUN;
  // winding road from bottom-left to the sun
  if (v > 0.38 && v < 1.0) {
    const t = (v - 0.38) / 0.62; // 0 at sun, 1 at bottom
    const centre = 0.5 + Math.sin(t * Math.PI * 1.6) * 0.18 * t;
    const half = 0.02 + 0.1 * t;
    if (Math.abs(u - centre) < half) c = ROAD;
  }
  return c;
}

function png(size, { pad = 0, round = true } = {}) {
  const ss = 4;
  const raw = Buffer.alloc((size * 4 + 1) * size);
  for (let y = 0; y < size; y++) {
    raw[y * (size * 4 + 1)] = 0;
    for (let x = 0; x < size; x++) {
      let r = 0, g = 0, b = 0, a = 0;
      for (let sy = 0; sy < ss; sy++)
        for (let sx = 0; sx < ss; sx++) {
          const c = shade((x + (sx + 0.5) / ss) / size, (y + (sy + 0.5) / ss) / size, pad, round);
          if (c) {
            r += c[0];
            g += c[1];
            b += c[2];
            a += 255;
          }
        }
      const n = ss * ss;
      const o = y * (size * 4 + 1) + 1 + x * 4;
      const cov = a / 255;
      raw[o] = cov ? Math.round(r / cov) : 0;
      raw[o + 1] = cov ? Math.round(g / cov) : 0;
      raw[o + 2] = cov ? Math.round(b / cov) : 0;
      raw[o + 3] = Math.round(a / n);
    }
  }
  const crcTable = Array.from({ length: 256 }, (_, n) => {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    return c >>> 0;
  });
  const crc = (buf) => {
    let c = 0xffffffff;
    for (const byte of buf) c = crcTable[(c ^ byte) & 0xff] ^ (c >>> 8);
    return (c ^ 0xffffffff) >>> 0;
  };
  const chunk = (type, data) => {
    const len = Buffer.alloc(4);
    len.writeUInt32BE(data.length);
    const td = Buffer.concat([Buffer.from(type), data]);
    const c = Buffer.alloc(4);
    c.writeUInt32BE(crc(td));
    return Buffer.concat([len, td, c]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0);
  ihdr.writeUInt32BE(size, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // RGBA
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk("IHDR", ihdr),
    chunk("IDAT", deflateSync(raw, { level: 9 })),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

writeFileSync(join(out, "icon-192.png"), png(192));
writeFileSync(join(out, "icon-512.png"), png(512));
writeFileSync(join(out, "maskable-512.png"), png(512, { pad: 0.1, round: false }));
writeFileSync(join(out, "apple-touch-icon.png"), png(180, { round: false }));
writeFileSync(join(out, "badge-96.png"), png(96));
writeFileSync(join(here, "../app/icon.png"), png(64));
// favicon.ico = a 32 px PNG inside an ICO wrapper (browsers ask for /favicon.ico by default).
const fav = png(32);
const ico = Buffer.alloc(22);
ico.writeUInt16LE(0, 0); // reserved
ico.writeUInt16LE(1, 2); // type: icon
ico.writeUInt16LE(1, 4); // one image
ico[6] = 32; // width
ico[7] = 32; // height
ico.writeUInt16LE(1, 10); // colour planes
ico.writeUInt16LE(32, 12); // bits per pixel
ico.writeUInt32LE(fav.length, 14);
ico.writeUInt32LE(22, 18); // offset of the PNG
writeFileSync(join(here, "../public/favicon.ico"), Buffer.concat([ico, fav]));
console.log("icons written");
