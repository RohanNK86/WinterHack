// Winter conditions for the Walk Papa demo. The numbers and the nudge wording are ported from the
// backend so the web says exactly what the system does:
//   weather multiplier  <- backend/raasta/risk.py  (light x cold x fog, capped at 3x)
//   pre-walk nudge text <- backend/raasta/weather.py prewalk_text (COLD_C = 15, LOW_BATTERY_PCT = 30)

import demoEvening from "./demo-evening.json";
import type { Weather } from "./types";

export interface WinterEvening {
  temp_c: number;
  visibility_m: number;
  walk_start_local: string; // "17:00"
  sunset_local: string; // "17:20"
  prewalk_nudge_local: string; // "16:45"
  usual_walk_min: number;
}

export const DEMO_EVENING: WinterEvening = {
  temp_c: demoEvening.temp_c,
  visibility_m: demoEvening.visibility_m,
  walk_start_local: demoEvening.walk_start_local,
  sunset_local: demoEvening.sunset_local,
  prewalk_nudge_local: demoEvening.prewalk_nudge_local,
  usual_walk_min: demoEvening.usual_walk_min,
};

// ---- risk.py
const WEATHER_CAP = 3;
export const lightMultiplier = (minToSunset: number) => (minToSunset > 15 ? 1 : minToSunset > 0 ? 1.3 : 1.8);
export const tempMultiplier = (t: number) => (t > 15 ? 1 : t >= 10 ? 1.2 : 1.5);
export const fogMultiplier = (v: number) => (v > 1000 ? 1 : v >= 400 ? 1.2 : 1.5);
export function weatherMultiplier(minToSunset: number, t: number, v: number) {
  return Math.min(WEATHER_CAP, lightMultiplier(minToSunset) * tempMultiplier(t) * fogMultiplier(v));
}

// ---- weather.py
const COLD_C = 15;
const LOW_BATTERY_PCT = 30;

/** Minutes since midnight for "HH:MM". */
export function minutesOfDay(hhmm: string) {
  const [h, m] = hhmm.split(":").map(Number);
  return h * 60 + m;
}

/** "17:20" -> "5:20", the way weather.py's _clock writes it for the watch. */
function watchClock(hhmm: string) {
  const [h, m] = hhmm.split(":").map(Number);
  return `${h % 12 || 12}:${String(m).padStart(2, "0")}`;
}

/** Same line weather.py sends to the watch before the walk (with an English gloss), or null. */
export function prewalkNudge(e: WinterEvening, batteryPct: number | null) {
  const toSunset = minutesOfDay(e.sunset_local) - minutesOfDay(e.walk_start_local);
  const hi: string[] = [];
  const en: string[] = [];
  if (toSunset <= 0) {
    hi.push("bahar andhera ho gaya hai.");
    en.push("it is already dark outside.");
  } else if (toSunset <= e.usual_walk_min) {
    hi.push(`${watchClock(e.sunset_local)} pe andhera ho jayega.`);
    en.push(`it will be dark at ${watchClock(e.sunset_local)}.`);
  }
  if (e.temp_c <= COLD_C) {
    hi.push(`Shawl pehen lijiye, ${Math.round(e.temp_c)}° hai.`);
    en.push(`Wear a shawl, it is ${Math.round(e.temp_c)}°.`);
  }
  if (batteryPct !== null && batteryPct < LOW_BATTERY_PCT) {
    hi.push("Phone charge kar lijiye.");
    en.push("Charge your phone.");
  }
  return hi.length ? { hi: "Papa, " + hi.join(" "), en: "Papa, " + en.join(" ") } : null;
}

/** "17:00" + 14 min -> "5:14 PM". */
export function storyTime(startLocal: string, plusMin: number) {
  const total = (((minutesOfDay(startLocal) + Math.round(plusMin)) % 1440) + 1440) % 1440;
  const h = Math.floor(total / 60);
  const m = total % 60;
  return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}

export function fogLabel(v: number) {
  return v < 400 ? "Dense fog" : v <= 1000 ? "Mist" : "Clear";
}

export function coldLabel(t: number) {
  return t < 10 ? "Very cold" : t <= 15 ? "Cold" : "Mild";
}

/** What the demo shows: the server's weather for papa-demo when it has some, else the story evening. */
export function conditionsFor(server: Weather | null | undefined, evening: WinterEvening) {
  const live = server && server.temp_c !== null && server.visibility_m !== null;
  return {
    source: live ? ("live" as const) : ("story" as const),
    temp_c: live ? server!.temp_c! : evening.temp_c,
    visibility_m: live ? server!.visibility_m! : evening.visibility_m,
    sunset_local: (live && server!.sunset_local) || evening.sunset_local,
  };
}
