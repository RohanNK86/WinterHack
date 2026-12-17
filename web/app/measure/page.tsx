"use client";

// Walk the loop once with the screen on; keeps a point every ~25 m and gives the [lon, lat] array
// that phone/campus_loop.json and scripts/seed_demo.py expect (first point = home).
// Nothing is sent anywhere: the points stay on this phone until you copy them.

import { useEffect, useRef, useState } from "react";
import MapView from "@/components/MapView";
import { Notice } from "@/components/ui";
import { distanceM, type LonLat } from "@/lib/geo";

const STEP_M = 25;
const MAX_ACCURACY_M = 25;

export default function MeasurePage() {
  const [points, setPoints] = useState<LonLat[]>([]);
  const [watching, setWatching] = useState(false);
  const [accuracy, setAccuracy] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const watchId = useRef<number | null>(null);

  useEffect(
    () => () => {
      if (watchId.current !== null) navigator.geolocation.clearWatch(watchId.current);
    },
    [],
  );

  function start() {
    setError(null);
    setPoints([]);
    setCopied(false);
    if (!navigator.geolocation) {
      setError("This browser has no GPS access.");
      return;
    }
    watchId.current = navigator.geolocation.watchPosition(
      (pos) => {
        setAccuracy(pos.coords.accuracy);
        if (pos.coords.accuracy > MAX_ACCURACY_M) return; // wait for a good fix
        const p: LonLat = [+pos.coords.longitude.toFixed(6), +pos.coords.latitude.toFixed(6)];
        setPoints((prev) => {
          const last = prev[prev.length - 1];
          return !last || distanceM(last[1], last[0], p[1], p[0]) >= STEP_M ? [...prev, p] : prev;
        });
      },
      (e) => setError(e.message || "Location permission was refused."),
      { enableHighAccuracy: true, maximumAge: 0, timeout: 20000 },
    );
    setWatching(true);
  }

  function stop() {
    if (watchId.current !== null) navigator.geolocation.clearWatch(watchId.current);
    watchId.current = null;
    setWatching(false);
  }

  const perimeter = points.reduce((s, p, i) => (i ? s + distanceM(points[i - 1][1], points[i - 1][0], p[1], p[0]) : 0), 0);
  const json = JSON.stringify(points);

  return (
    <main className="mx-auto max-w-2xl space-y-4 px-4 py-6">
      <h1 className="text-3xl font-bold">Measure the walking loop</h1>
      <p className="text-muted">
        Stand at home (the loop&apos;s start), tap Start, walk the usual loop with the screen on, and tap Stop back at home. A point is kept every{" "}
        {STEP_M} m when GPS accuracy is better than {MAX_ACCURACY_M} m. Nothing leaves this phone. See phone/OWNTRACKS.md step 6.
      </p>
      <div className="flex flex-wrap gap-3">
        {!watching ? (
          <button className="btn btn-primary" onClick={start}>
            Start
          </button>
        ) : (
          <button className="btn btn-alert" onClick={stop}>
            Stop
          </button>
        )}
        <button
          className="btn btn-quiet"
          disabled={points.length < 3 || watching}
          onClick={async () => {
            await navigator.clipboard.writeText(json);
            setCopied(true);
          }}
        >
          {copied ? "Copied" : "Copy JSON"}
        </button>
      </div>
      <p>
        {points.length} points · {Math.round(perimeter)} m{accuracy !== null && ` · GPS ±${Math.round(accuracy)} m`}
      </p>
      {error && <Notice tone="error">{error}</Notice>}
      {points.length > 0 && <MapView home={points[0]} path={points} papa={points[points.length - 1]} className="h-80" label="Measured loop" />}
      {points.length >= 3 && !watching && <textarea className="field h-32 font-mono text-xs" readOnly value={json} />}
    </main>
  );
}
