"use client";

import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { currentUser, type User } from "./auth";
import { mockScenario, type MockScenario } from "./mocks";

// ---- signed-in user (localStorage-backed, re-read on "raasta:auth")
let cachedRaw: string | null | undefined;
let cachedUser: User | null = null;
function userSnapshot(): User | null {
  const raw = window.localStorage.getItem("raasta.user");
  if (raw !== cachedRaw) {
    cachedRaw = raw;
    cachedUser = currentUser();
  }
  return cachedUser;
}
function subscribeUser(cb: () => void) {
  window.addEventListener("raasta:auth", cb);
  window.addEventListener("storage", cb);
  return () => {
    window.removeEventListener("raasta:auth", cb);
    window.removeEventListener("storage", cb);
  };
}
/** `undefined` while not yet known (server render / first paint), then the user or null. */
export function useUser(): User | null | undefined {
  return useSyncExternalStore(subscribeUser, userSnapshot, () => undefined);
}

// ---- mock fixture scenario
function subscribeScenario(cb: () => void) {
  window.addEventListener("raasta:scenario", cb);
  return () => window.removeEventListener("raasta:scenario", cb);
}
export function useMockScenario(): MockScenario {
  return useSyncExternalStore(subscribeScenario, mockScenario, () => "home");
}

/** Load data, optionally polling. Stops while the page is hidden (Next keeps routes mounted in <Activity>). */
export function usePoll<T>(load: () => Promise<T>, everyMs: number | null, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const loadRef = useRef(load);
  useEffect(() => {
    loadRef.current = load;
  });

  const refresh = useCallback(async () => {
    try {
      const d = await loadRef.current();
      setData(d);
      setError(null);
    } catch (e) {
      setError(e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const tick = async () => {
      await refresh();
      if (!stop && everyMs) timer = setTimeout(tick, everyMs);
    };
    tick();
    return () => {
      stop = true;
      if (timer) clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refresh, everyMs, ...deps]);

  return { data, error, loading, refresh, setData };
}
