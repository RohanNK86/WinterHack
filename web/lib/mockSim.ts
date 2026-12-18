// Offline stand-in for POST /sim/ping + GET /sim/status, used only when the web runs on mocks.
// It ports backend/raasta/risk.py (same numbers) so "Walk Papa" behaves believably with no AWS.
// On the live API the real pipeline (Location Service geofences, risk engine, Step Functions) runs.

import campusLoop from "../../phone/campus_loop.json";
import { distanceM, distanceToLineM, closed, type LonLat } from "./geo";
import type { ElderStatus, SimPingRequest, SimPingResponse, RiskAction, TimelineEvent } from "./types";

// ---- risk.py, line for line
const GRACE_MIN = 10;
const DRAIN_OVERDUE = 2;
const DRAIN_OFF_ROUTE = 6;
const WEATHER_CAP = 3;
const SIGNAL_LOST_AFTER_MIN = 5;
const light = (m: number) => (m > 15 ? 1 : m > 0 ? 1.3 : 1.8);
const temp = (t: number) => (t > 15 ? 1 : t >= 10 ? 1.2 : 1.5);
const fog = (v: number) => (v > 1000 ? 1 : v >= 400 ? 1.2 : 1.5);
const weatherMult = (minToSunset: number, t: number, v: number) => Math.min(WEATHER_CAP, light(minToSunset) * temp(t) * fog(v));
function routeDrain(inside: boolean, elapsed: number, usual: number, silentMin: number) {
  if (silentMin >= SIGNAL_LOST_AFTER_MIN || !inside) return DRAIN_OFF_ROUTE;
  return elapsed <= usual + GRACE_MIN ? 0 : DRAIN_OVERDUE;
}
export function actionFor(b: number): RiskAction {
  return b <= 0 ? "ESCALATE" : b <= 20 ? "ASK_PAPA" : b <= 40 ? "NUDGE" : "NONE";
}

// ---- geofences the same way scripts/seed_demo.py builds them: home = 60 m round loop[0], corridor = 40 m round the loop
const LOOP = campusLoop.loop as LonLat[];
const HOME = LOOP[0];
const inHome = (lat: number, lon: number) => distanceM(lat, lon, HOME[1], HOME[0]) <= 60;
const inCorridor = (lat: number, lon: number) => distanceToLineM([lon, lat], closed(LOOP)) <= 40;

const STAGES = ["ASK_PAPA", "DAUGHTER", "NEIGHBOUR", "GUARD", "EVERYONE"] as const;
const NOTIFY: Record<string, string> = { DAUGHTER: "priya", NEIGHBOUR: "sharma-ji", GUARD: "guard-1" };
const STAGE_SIM_SECONDS = 180; // one ladder stage per 3 sim-minutes (6 s of replay at 30x)
const WEATHER = { temp_c: 7, visibility_m: 800 };
const USUAL_MIN = 35;

interface SimState {
  insideHome: boolean;
  insideCorridor: boolean;
  budget: number;
  lastTst: number | null;
  walkStartedAt: number | null;
  returnedAt: number | null;
  homePendingAt: number | null;
  sunset: number | null;
  sent: { nudge: boolean; ask: boolean; escalate: boolean };
  incident: null | { id: string; openedAt: number; stageIdx: number; stageAt: number; notified: string[]; timeline: TimelineEvent[] };
  battery: number;
  pendingNudgeAt: number | null;
}

const fresh = (): SimState => ({
  insideHome: true,
  insideCorridor: true,
  budget: 100,
  lastTst: null,
  walkStartedAt: null,
  returnedAt: null,
  homePendingAt: null,
  sunset: null,
  sent: { nudge: false, ask: false, escalate: false },
  incident: null,
  battery: 64,
  pendingNudgeAt: null,
});

let s: SimState = fresh();
const iso = (t: number) => new Date(t * 1000).toISOString();

export function resetMockSim() {
  s = fresh();
}

function log(event: string, detail: string, at: number) {
  s.incident?.timeline.push({ at: iso(at), event, detail });
}

export function mockSimPing(p: SimPingRequest): SimPingResponse {
  const previous = s.lastTst ?? p.tst;
  if (s.lastTst !== null && p.tst <= s.lastTst) return result(0);
  const home = inHome(p.lat, p.lon);
  const corridor = inCorridor(p.lat, p.lon);

  if (s.insideHome && !home) {
    // EXIT home: a new walk, budget 100. Dusk falls 20 sim-minutes in, so a late walk drains faster.
    s.walkStartedAt = p.tst;
    s.returnedAt = null;
    s.budget = 100;
    s.sunset = p.tst + 20 * 60;
    s.sent = { nudge: false, ask: false, escalate: false };
    s.pendingNudgeAt = null;
    s.insideHome = false;
  }
  if (!s.insideHome && home) {
    // ENTER home: never close at once. Debounce: a ping >= 60 s later still inside closes it.
    if (s.homePendingAt === null) s.homePendingAt = p.tst;
    else if (p.tst - s.homePendingAt >= 60) {
      s.insideHome = true;
      s.returnedAt = p.tst;
      s.homePendingAt = null;
      if (s.incident) {
        log("CLOSED", "GPS confirmed home (60 s debounce). Only GPS closes an incident.", p.tst);
        s.incident = null;
      }
    }
  } else if (!home) s.homePendingAt = null;
  s.insideCorridor = corridor;

  let drain = 0;
  if (!s.insideHome && s.walkStartedAt !== null) {
    const minToSunset = s.sunset !== null ? (s.sunset - p.tst) / 60 : 60;
    drain =
      routeDrain(corridor, (p.tst - s.walkStartedAt) / 60, USUAL_MIN, (p.tst - previous) / 60) *
      weatherMult(minToSunset, WEATHER.temp_c, WEATHER.visibility_m);
    s.budget = Math.max(0, Math.min(100, s.budget - drain * ((p.tst - previous) / 60)));
  } else {
    s.budget = 100;
  }
  if (p.batt !== undefined) s.battery = p.batt;
  s.lastTst = p.tst;
  fireActions(p.tst);
  advanceLadder(p.tst);
  return result(drain);
}

function fireActions(at: number) {
  if (s.budget <= 40 && !s.sent.nudge) {
    s.sent.nudge = true;
    s.pendingNudgeAt = at;
  }
  if (s.budget <= 20 && !s.sent.ask) {
    s.sent.ask = true;
    s.incident = {
      id: `inc-demo-${Math.floor(at)}`,
      openedAt: at,
      stageIdx: 0,
      stageAt: at,
      notified: [],
      timeline: [],
    };
    if (s.pendingNudgeAt) log("NUDGE_SENT", 'Wrist: "Papa, andhera ho gaya hai. Ghar chaliye."', s.pendingNudgeAt);
    log("ASK_PAPA_CALL", 'Watch rings. Papa: "haan theek hoon". Not proof; still outside.', at);
  }
  if (s.budget <= 0 && !s.sent.escalate) s.sent.escalate = true;
}

function advanceLadder(at: number) {
  const inc = s.incident;
  if (!inc) return;
  while (inc.stageIdx < STAGES.length - 1 && at - inc.stageAt >= STAGE_SIM_SECONDS) {
    inc.stageIdx += 1;
    inc.stageAt += STAGE_SIM_SECONDS;
    const stage = STAGES[inc.stageIdx];
    const who = NOTIFY[stage];
    if (who && !inc.notified.includes(who)) inc.notified.push(who);
    if (stage === "EVERYONE") for (const w of Object.values(NOTIFY)) if (!inc.notified.includes(w)) inc.notified.push(w);
    log("ESCALATED", who ? `${who} called + web push. Live map unlocked for ${who}.` : "Everyone paged again (every 5 min).", inc.stageAt);
  }
}

function state(): ElderStatus["state"] {
  return s.insideHome ? "HOME" : s.incident ? "ALERT" : "WALKING";
}

function result(drain: number): SimPingResponse {
  return {
    elder_id: "papa-demo",
    state: state(),
    risk_budget: Math.round(s.budget * 10) / 10,
    drain_per_min: Math.round(drain * 10) / 10,
    action: actionFor(s.budget),
    inside_corridor: s.insideCorridor,
  };
}

export function mockSimStatus(): ElderStatus {
  const inc = s.incident;
  const at = s.lastTst;
  return {
    elder_id: "papa-demo",
    display_name: "Papa",
    state: state(),
    risk_budget: Math.round(s.budget * 10) / 10,
    weather: {
      temp_c: WEATHER.temp_c,
      visibility_m: WEATHER.visibility_m,
      sunset_local: s.sunset ? new Date(s.sunset * 1000).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" }) : null,
      minutes_to_sunset: s.sunset && at ? Math.round((s.sunset - at) / 60) : null,
    },
    last_walk: {
      started_at: s.walkStartedAt ? iso(s.walkStartedAt) : null,
      returned_at: s.returnedAt ? iso(s.returnedAt) : null,
      duration_min: s.walkStartedAt && s.returnedAt ? Math.round((s.returnedAt - s.walkStartedAt) / 60) : null,
    },
    phone: { battery_pct: s.battery, last_ping_at: at ? iso(at) : null },
    incident: inc
      ? {
          incident_id: inc.id,
          status: "ACTIVE_OUTSIDE_HOME",
          stage: STAGES[inc.stageIdx],
          opened_at: iso(inc.openedAt),
          notified: [...inc.notified],
          timeline: [...inc.timeline],
        }
      : null,
    location: inc ? "Use GET /elder/location (Cedar-gated)" : null,
  };
}
