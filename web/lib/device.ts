// Papa's phone setup for the Saathi PWA. The device key is a secret (Secrets Manager `device_key`),
// so it is never built into the site: a family member types it once on Papa's phone, and it stays
// in that phone's local storage only. The API checks it as HTTP Basic `papa:<device_key>`.

const KEY = "raasta.device";

export interface DeviceSetup {
  deviceKey: string;
  consentBy: string; // who recorded Papa's agreement
  consentAt: string; // ISO date-time
}

export function deviceSetup(): DeviceSetup | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as DeviceSetup) : null;
  } catch {
    return null;
  }
}

export function saveDeviceSetup(s: DeviceSetup) {
  window.localStorage.setItem(KEY, JSON.stringify(s));
}

export function clearDeviceSetup() {
  window.localStorage.removeItem(KEY);
}

export function deviceAuthHeader(): string | null {
  const s = deviceSetup();
  if (!s?.deviceKey) return null;
  return "Basic " + btoa(`papa:${s.deviceKey}`);
}
