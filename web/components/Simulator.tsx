"use client";

// "Walk Papa": replays a recorded walk, 1 point per second (30 s of sim time each), to POST /sim/ping.
// On the live API this is the same AWS pipeline as Papa's real phone (Location Service geofences,
// risk engine, Step Functions ladder) for the shared demo elder `papa-demo`. No login.

import { useEffect, useRef, useState } from "react";
import campus from "../../phone/campus_loop.json";
import MapView from "@/components/MapView";
import { BudgetMeter, Ladder, Notice, Timeline } from "@/components/ui";
import { api, ApiError, errorText } from "@/lib/api";
import { config } from "@/lib/config";
import type { LonLat } from "@/lib/geo";
import { resetMockSim } from "@/lib/mockSim";
import type { ElderStatus, SimPingResponse } from "@/lib/types";
import Icon from "./Icon";
import WinterEvening from "./WinterEvening";
import { DEMO_EVENING, type WinterEvening as Evening } from "@/lib/winter";

interface WalkPoint {
  lat: number;
  lon: number;
  acc: number;
  batt: number;
}
interface Walk {
  name: string;
  title: string;
  description: string;
  sim_seconds_per_point: number;
  replay_ms_per_point: number;
  /** The winter evening this walk happens in (lib/demo-evening.json, copied in by make-walks). */
  evening?: Evening;
  points: WalkPoint[];
}

const LOOP = campus.loop as LonLat[];
const WALKS = [
  { file: "normal", label: "Normal evening walk", hi: "Roz ki sair" },
  {
    file: "lost-at-dusk",
    label: "Lost at dusk",
    hi: "Shaam ko raasta bhool gaye",
  },
];

const ACTION_TEXT: Record<string, string> = {
  NONE: "Nothing. Nobody is disturbed and nobody sees where he is.",
  NUDGE: "Wrist nudge: “Papa, andhera ho gaya hai. Ghar chaliye.”",
  ASK_PAPA:
    "His watch rings in Hindi. “Haan theek hoon” is logged, but it is not proof.",
  ESCALATE:
    "Family ladder: Priya → Sharma-ji → guard → everyone. Each sees the map only when reached.",
};

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const nowSec = () => Math.floor(Date.now() / 1000);
const nowMs = () => performance.now();

export default function Simulator() {
  const [walk, setWalk] = useState<Walk | null>(null);
  const [scenario, setScenario] = useState<string | null>(null);
  const [index, setIndex] = useState(-1);
  const [running, setRunning] = useState(false);
  const [last, setLast] = useState<SimPingResponse | null>(null);
  const [status, setStatus] = useState<ElderStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const stopRef = useRef(false);

  // Stop the replay if the visitor leaves the page.
  useEffect(
    () => () => {
      stopRef.current = true;
    },
    [],
  );

  // Status comes from the server (/sim/status), never from what we sent.
  useEffect(() => {
    if (!running) return;
    let stop = false;
    const tick = async () => {
      try {
        const s = await api.simStatus();
        if (!stop) setStatus(s);
      } catch {
        /* the next tick retries; ping errors are shown below */
      }
      if (!stop) setTimeout(tick, 2000);
    };
    tick();
    return () => {
      stop = true;
    };
  }, [running]);

  async function startTst() {
    // The backend ignores samples that are not newer than the last one, and other visitors share
    // papa-demo, so begin after the newest sample the server has seen.
    let base = nowSec();
    try {
      const s = await api.simStatus();
      const lastAt = s.phone.last_ping_at
        ? Math.floor(new Date(s.phone.last_ping_at).getTime() / 1000)
        : 0;
      if (lastAt + 60 > base) base = lastAt + 60;
    } catch {
      /* first run or status unavailable: start now */
    }
    return base;
  }

  async function send(p: WalkPoint, tst: number): Promise<SimPingResponse> {
    for (let attempt = 0; ; attempt++) {
      try {
        return await api.simPing({
          lat: p.lat,
          lon: p.lon,
          tst,
          acc: p.acc,
          batt: p.batt,
        });
      } catch (e) {
        // 409 STATE_BUSY (another sample in flight) and 429 (5 rps throttle) are worth one more try.
        if (
          e instanceof ApiError &&
          (e.status === 409 || e.status === 429) &&
          attempt < 3
        ) {
          await sleep(400 * (attempt + 1));
          continue;
        }
        throw e;
      }
    }
  }

  async function run(file: string) {
    setError(null);
    setLast(null);
    setStatus(null);
    setIndex(-1);
    let w: Walk;
    try {
      const res = await fetch(`/walks/${file}.json`);
      if (!res.ok) throw new Error(`walk file ${file} missing`);
      w = (await res.json()) as Walk;
    } catch (e) {
      setError(errorText(e));
      return;
    }
    setWalk(w);
    setScenario(file);
    if (config.useMocks) resetMockSim();
    stopRef.current = false;
    setRunning(true);
    const base = await startTst();
    for (let i = 0; i < w.points.length && !stopRef.current; i++) {
      const t0 = nowMs();
      try {
        const r = await send(w.points[i], base + i * w.sim_seconds_per_point);
        setLast(r);
        setIndex(i);
        if (config.useMocks) setStatus(await api.simStatus());
      } catch (e) {
        setError(`Stopped: ${errorText(e)}`);
        break;
      }
      const wait = w.replay_ms_per_point - (nowMs() - t0);
      if (wait > 0) await sleep(wait);
    }
    try {
      setStatus(await api.simStatus());
    } catch {
      /* keep the last status */
    }
    setRunning(false);
  }

  const path: LonLat[] =
    walk && index >= 0
      ? walk.points.slice(0, index + 1).map((p) => [p.lon, p.lat])
      : [];
  const papa = path.length ? path[path.length - 1] : null;
  const simMin =
    walk && index >= 0
      ? Math.round(((index + 1) * walk.sim_seconds_per_point) / 60)
      : 0;
  const incident = status?.incident ?? null;
  const evening = walk?.evening ?? DEMO_EVENING;

  return (
    <section id="walk" className="simulator space-y-4">
      <div className="sim-toolbar">
        <div className="sim-choices">
          {WALKS.map((wk) => (
            <button
              key={wk.file}
              className="btn"
              disabled={running}
              aria-pressed={scenario === wk.file}
              onClick={() => run(wk.file)}
            >
              <Icon name={wk.file === "normal" ? "walk" : "moon"} size={18} />
              <span>
                {wk.label}
                <span className="hi" lang="hi">
                  {wk.hi}
                </span>
              </span>
            </button>
          ))}
          {running && (
            <button
              className="btn btn-quiet"
              onClick={() => (stopRef.current = true)}
            >
              Stop
            </button>
          )}
        </div>
        <span className="sim-mode">
          <span className="status-dot" />
          {config.useMocks
            ? "Practice walk · demo data"
            : "Connected to the demo API"}
        </span>
      </div>
      {walk && (
        <div className="sim-walk-description">
          <span
            className={`sim-walk-indicator ${running ? "is-running" : ""}`}
          />
          <p>{walk.description}</p>
        </div>
      )}
      {error && <Notice tone="error">{error}</Notice>}

      <WinterEvening
        evening={evening}
        // Offline the "server" is the story evening itself; only real API weather replaces it.
        serverWeather={config.useMocks ? null : status?.weather}
        simMin={walk && index >= 0 ? simMin : null}
        startBattery={walk?.points[0]?.batt ?? null}
      />

      <div className="sim-map-layout">
        <div className="sim-map-wrap">
          <div className="sim-map-label">
            <Icon name="pin" size={14} />
            <span>
              Campus practice route<small>A separate demo elder</small>
            </span>
          </div>
          <MapView
            home={LOOP[0]}
            corridor={LOOP}
            path={path}
            papa={papa}
            className="sim-map"
            label="Simulated walk on the campus loop"
          />
        </div>
        <div className="sim-readout">
          <div className="sim-readout-header">
            <span>
              <Icon name="clock" size={15} />
              Walk progress
            </span>
            <span className="font-semibold">
              {simMin} min{" "}
              {walk &&
                `· point ${Math.max(0, index + 1)}/${walk.points.length}`}
            </span>
          </div>
          <BudgetMeter
            budget={last?.risk_budget ?? status?.risk_budget ?? 100}
          />
          {walk && (
            <div className="sim-progress">
              <div>
                <span>
                  {running
                    ? "Walking through the story"
                    : index >= walk.points.length - 1
                      ? "Walk complete"
                      : "Walk paused"}
                </span>
                <strong>
                  {Math.round(
                    (Math.max(0, index + 1) / walk.points.length) * 100,
                  )}
                  %
                </strong>
              </div>
              <progress
                aria-label="Simulated walk progress"
                max={walk.points.length}
                value={Math.max(0, index + 1)}
              />
            </div>
          )}
          <dl className="grid grid-cols-2 gap-y-1 text-sm">
            <dt className="text-muted">State</dt>
            <dd className="font-semibold">
              {last?.state ?? status?.state ?? "HOME"}
            </dd>
            <dt className="text-muted">On his usual route</dt>
            <dd>
              {last ? (last.inside_corridor ? "yes" : "no, off route") : "—"}
            </dd>
            <dt className="text-muted">Drain</dt>
            <dd>{last ? `${last.drain_per_min.toFixed(1)} pts/min` : "—"}</dd>
          </dl>
          <div className="sim-action">
            <span>A little care, when it matters</span>
            <p aria-live="polite">{ACTION_TEXT[last?.action ?? "NONE"]}</p>
          </div>
        </div>
      </div>

      <p className="sim-explainer">
        <Icon name="shield" size={15} />
        This is a simulated walk. Papa’s real location stays private during his
        ordinary routine.
      </p>

      {incident && (
        <div className="card space-y-4">
          <h3 className="text-xl font-semibold">His circle of care</h3>
          <Ladder stage={incident.stage} />
          <Timeline items={incident.timeline} />
        </div>
      )}
      {!incident && last?.state === "HOME" && index > 2 && (
        <Notice tone="ok">
          The simulator reports Papa at home. An active alert closes only after
          GPS-confirmed home entry and the 60-second check, or an authorised
          family admin closure.
        </Notice>
      )}
    </section>
  );
}
