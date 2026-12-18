// Small geometry helpers (same maths as backend/raasta/sim.py and scripts/seed_demo.py).

export type LonLat = [number, number];

export function distanceM(lat1: number, lon1: number, lat2: number, lon2: number) {
  const r = Math.PI / 180;
  const a = lat1 * r;
  const b = lat2 * r;
  const dlat = b - a;
  const dlon = (lon2 - lon1) * r;
  const h = Math.sin(dlat / 2) ** 2 + Math.cos(a) * Math.cos(b) * Math.sin(dlon / 2) ** 2;
  return 6371000 * 2 * Math.asin(Math.min(1, Math.sqrt(h)));
}

/** Distance in metres from a point to a polyline, on a local flat projection (fine at walk scale). */
export function distanceToLineM(p: LonLat, line: LonLat[]) {
  const [lon0, lat0] = line[0];
  const sx = 111320 * Math.cos((lat0 * Math.PI) / 180);
  const sy = 111320;
  const xy = (q: LonLat) => [(q[0] - lon0) * sx, (q[1] - lat0) * sy];
  const [px, py] = xy(p);
  let best = Infinity;
  for (let i = 0; i < line.length - 1; i++) {
    const [ax, ay] = xy(line[i]);
    const [bx, by] = xy(line[i + 1]);
    const dx = bx - ax;
    const dy = by - ay;
    const len2 = dx * dx + dy * dy;
    const t = len2 === 0 ? 0 : Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / len2));
    best = Math.min(best, Math.hypot(px - (ax + t * dx), py - (ay + t * dy)));
  }
  return best;
}

/** A closed copy of the loop (first point repeated at the end). */
export function closed(loop: LonLat[]): LonLat[] {
  const last = loop[loop.length - 1];
  return last[0] === loop[0][0] && last[1] === loop[0][1] ? loop : [...loop, loop[0]];
}

/** A circle polygon (for drawing the 60 m home geofence). */
export function circle(center: LonLat, radiusM: number, steps = 32): LonLat[] {
  const [lon0, lat0] = center;
  const sx = 111320 * Math.cos((lat0 * Math.PI) / 180);
  const pts: LonLat[] = [];
  for (let i = 0; i <= steps; i++) {
    const a = (i / steps) * 2 * Math.PI;
    pts.push([lon0 + (radiusM * Math.cos(a)) / sx, lat0 + (radiusM * Math.sin(a)) / 111320]);
  }
  return pts;
}
