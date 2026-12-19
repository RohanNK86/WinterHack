// Generates the two "Walk Papa" scenarios from phone/campus_loop.json (the same loop Rohan seeds as
// papa-demo's geofences). Re-run after the loop is measured:  npm run walks
//
// Each point is 30 s of sim time; the simulator replays 1 point per second (30x).
//   normal.json        stays inside the corridor, home in ~35 min, never alerts
//   lost-at-dusk.json  leaves the corridor after 8 min and keeps walking away

import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const { loop, measured } = JSON.parse(readFileSync(join(here, "../../phone/campus_loop.json"), "utf8"));
const outDir = join(here, "../public/walks");
// The winter evening both walks happen in (7 °C, dense fog, sunset 20 min in): lib/demo-evening.json.
const evening = JSON.parse(readFileSync(join(here, "../lib/demo-evening.json"), "utf8"));
delete evening._note;
mkdirSync(outDir, { recursive: true });

const [lon0, lat0] = loop[0];
const sx = 111320 * Math.cos((lat0 * Math.PI) / 180);
const sy = 111320;
const toXY = ([lon, lat]) => [(lon - lon0) * sx, (lat - lat0) * sy];
const toLonLat = ([x, y]) => [+(lon0 + x / sx).toFixed(6), +(lat0 + y / sy).toFixed(6)];

const ring = [...loop.map(toXY), toXY(loop[0])];
const segs = ring.slice(1).map((b, i) => ({ a: ring[i], b, len: Math.hypot(b[0] - ring[i][0], b[1] - ring[i][1]) }));
const perimeter = segs.reduce((s, g) => s + g.len, 0);

function along(d) {
  let rest = ((d % perimeter) + perimeter) % perimeter;
  for (const g of segs) {
    if (rest <= g.len) {
      const t = g.len ? rest / g.len : 0;
      return [g.a[0] + t * (g.b[0] - g.a[0]), g.a[1] + t * (g.b[1] - g.a[1])];
    }
    rest -= g.len;
  }
  return ring[0];
}

// Deterministic GPS wobble (+-3 m) so the trace looks like a phone, not a ruler.
let seed = 7;
const wobble = () => ((seed = (seed * 16807) % 2147483647) / 2147483647 - 0.5) * 6;
const point = (xy, i, batt) => {
  const [lon, lat] = toLonLat([xy[0] + wobble(), xy[1] + wobble()]);
  return { lat, lon, acc: 8 + (i % 5), batt };
};

const SIM_SECONDS_PER_POINT = 30;
const USUAL_MIN = 35;

// ---- normal: 2 points at home, the loop in 35 min, then 4 points at home (debounce needs >= 60 s)
const normal = [];
const loopPoints = (USUAL_MIN * 60) / SIM_SECONDS_PER_POINT; // 70
normal.push(point([0, 0], 0, 64), point([0, 0], 1, 64));
for (let i = 1; i < loopPoints; i++) normal.push(point(along((i / loopPoints) * perimeter), i, 64 - Math.floor(i / 12)));
for (let i = 0; i < 4; i++) normal.push(point([0, 0], i, 58));

// ---- lost at dusk: same start, follows the loop for 8 min, then walks straight away from it
const lost = [];
lost.push(point([0, 0], 0, 41), point([0, 0], 1, 41));
const step = perimeter / loopPoints;
const followPoints = (8 * 60) / SIM_SECONDS_PER_POINT; // 16
for (let i = 1; i <= followPoints; i++) lost.push(point(along(i * step), i, 41));
const turn = along(followPoints * step);
const centroid = ring.slice(0, -1).reduce((c, p) => [c[0] + p[0] / loop.length, c[1] + p[1] / loop.length], [0, 0]);
let dir = [turn[0] - centroid[0], turn[1] - centroid[1]];
const n = Math.hypot(dir[0], dir[1]) || 1;
dir = [dir[0] / n, dir[1] / n];
for (let i = 1; i <= 64; i++) {
  // Wanders a little (gentle curve) while drifting away: fog, unfamiliar lane.
  const bend = Math.sin(i / 9) * 0.35;
  const d = [dir[0] - bend * dir[1], dir[1] + bend * dir[0]];
  const xy = [turn[0] + d[0] * step * i * 0.95, turn[1] + d[1] * step * i * 0.95];
  lost.push(point(xy, i, Math.max(12, 41 - Math.floor(i / 6))));
}

const meta = (name, title, description, points) => ({
  name,
  title,
  description,
  elder_id: "papa-demo",
  sim_seconds_per_point: SIM_SECONDS_PER_POINT,
  replay_ms_per_point: 1000,
  loop_measured: Boolean(measured),
  evening,
  points,
});

writeFileSync(
  join(outDir, "normal.json"),
  JSON.stringify(
    meta("normal", "Normal evening walk", "His usual loop, on time. Nothing happens and nobody sees where he is.", normal),
  ) + "\n",
);
writeFileSync(
  join(outDir, "lost-at-dusk.json"),
  JSON.stringify(
    meta(
      "lost-at-dusk",
      "Lost at dusk",
      "Leaves his route after 8 minutes as the light goes, and keeps walking away.",
      lost,
    ),
  ) + "\n",
);
console.log(`perimeter ${Math.round(perimeter)} m; normal ${normal.length} points, lost-at-dusk ${lost.length} points`);
