"use client";

// The winter evening the Walk Papa demo happens in: cold, fog, sunset, and the pre-walk nudge his
// watch gets before he leaves. Wording and multipliers come from backend weather.py and risk.py
// (ported in lib/winter.ts), so the page shows what the system really does.

import Icon from "./Icon";
import type { Weather } from "@/lib/types";
import {
  coldLabel,
  conditionsFor,
  fogLabel,
  fogMultiplier,
  lightMultiplier,
  minutesOfDay,
  prewalkNudge,
  storyTime,
  tempMultiplier,
  weatherMultiplier,
  type WinterEvening as Evening,
} from "@/lib/winter";

interface Props {
  evening: Evening;
  /** Weather from /sim/status; used instead of the story evening when the API has it. */
  serverWeather?: Weather | null;
  /** Sim minutes since he left home, or null before a walk starts. */
  simMin: number | null;
  /** Phone battery at the start of the walk (for the "charge your phone" part of the nudge). */
  startBattery: number | null;
}

const fmt = (n: number) => (Number.isInteger(n) ? String(n) : n.toFixed(1));

export default function WinterEvening({ evening, serverWeather, simMin, startBattery }: Props) {
  const c = conditionsFor(serverWeather, evening);
  const story = c.source === "story";
  const sunsetMin = minutesOfDay(c.sunset_local);

  // Minutes to sunset: from the server when it reports them, else on the story clock.
  const storyNow = simMin === null ? minutesOfDay(evening.prewalk_nudge_local) : minutesOfDay(evening.walk_start_local) + simMin;
  const toSunset = !story && serverWeather?.minutes_to_sunset != null ? serverWeather.minutes_to_sunset : sunsetMin - storyNow;

  const light = lightMultiplier(toSunset);
  const cold = tempMultiplier(c.temp_c);
  const fog = fogMultiplier(c.visibility_m);
  const total = weatherMultiplier(toSunset, c.temp_c, c.visibility_m);
  const capped = light * cold * fog > total;
  const nudge = prewalkNudge({ ...evening, temp_c: c.temp_c, sunset_local: c.sunset_local }, startBattery);
  const clock = simMin === null ? storyTime(evening.prewalk_nudge_local, 0) : storyTime(evening.walk_start_local, simMin);

  return (
    <section className="winter-evening" aria-label="Tonight's winter conditions">
      <div className="winter-head">
        <span className="winter-title">
          <Icon name={toSunset > 0 ? "sun" : "moon"} size={18} />
          <span>
            A winter evening
            <small lang="hi">Sardiyon ki shaam</small>
          </span>
        </span>
        <span className="winter-clock" aria-live="polite">
          {story ? (
            <>
              <Icon name="clock" size={14} /> {clock}
            </>
          ) : (
            "Live weather for the demo route"
          )}
        </span>
      </div>

      <dl className="winter-stats">
        <div>
          <dt>Temperature</dt>
          <dd>
            <strong>{Math.round(c.temp_c)}°C</strong>
            <span>{coldLabel(c.temp_c)}</span>
          </dd>
        </div>
        <div>
          <dt>Visibility</dt>
          <dd>
            <strong>{Math.round(c.visibility_m)} m</strong>
            <span>{fogLabel(c.visibility_m)}</span>
          </dd>
        </div>
        <div>
          <dt>Sunset</dt>
          <dd>
            <strong>{storyTime(c.sunset_local, 0)}</strong>
            <span>
              {toSunset > 0 ? `in ${Math.round(toSunset)} min` : toSunset === 0 ? "now" : `dark for ${Math.round(-toSunset)} min`}
            </span>
          </dd>
        </div>
      </dl>

      {nudge && (
        <div className="winter-nudge">
          <span className="winter-nudge-icon" aria-hidden="true">
            <Icon name="watch" size={18} />
          </span>
          <p>
            <span className="winter-nudge-when">
              {storyTime(evening.prewalk_nudge_local, 0)} · on his wrist, before he sets out
            </span>
            <span lang="hi" className="winter-nudge-text">
              “{nudge.hi}”
            </span>
            <span className="winter-nudge-en">{nudge.en}</span>
          </p>
        </div>
      )}

      <p className="winter-rule">
        <Icon name="shield" size={14} />
        <span>
          On his usual route the weather alone never raises an alarm. If he strays, the budget drains{" "}
          <strong>{fmt(total)}× faster</strong> right now (light ×{fmt(light)}, cold ×{fmt(cold)}, fog ×{fmt(fog)}
          {capped ? ", capped at 3×" : ""}).
        </span>
      </p>
    </section>
  );
}
