// Typed client for contracts/CONTRACT.md. One function per route.
// Mocks mode serves contracts/mocks in the browser; live mode calls NEXT_PUBLIC_API_URL.

import { config, DEMO_ELDER_ID, ELDER_ID } from "./config";
import { idToken, currentUser } from "./auth";
import { mockApi, MockHttpError, mockScenario } from "./mocks";
import { mockSimPing, mockSimStatus } from "./mockSim";
import { deviceAuthHeader } from "./device";
import type {
  ApiErrorBody,
  AuditItem,
  ElderLocation,
  ElderStatus,
  MemoryFact,
  SaathiAskRequest,
  SaathiAskResponse,
  SimPingRequest,
  SimPingResponse,
  SundowningReport,
  WalkReport,
} from "./types";

/** Every non-2xx answer. `body` is the contract error `{error, reason, policy?}`. */
export class ApiError extends Error {
  constructor(
    public status: number,
    public body: ApiErrorBody,
  ) {
    super(body.reason || body.error || `HTTP ${status}`);
  }
}

type AuthKind = "cognito" | "device" | "none";

async function call<T>(
  method: string,
  path: string,
  opts: { body?: unknown; auth?: AuthKind; query?: Record<string, string | number | undefined> } = {},
): Promise<T> {
  const url = new URL(config.apiUrl + path);
  for (const [k, v] of Object.entries(opts.query ?? {})) if (v !== undefined) url.searchParams.set(k, String(v));
  const headers: Record<string, string> = {};
  if (opts.body !== undefined) headers["content-type"] = "application/json";
  const auth = opts.auth ?? "cognito";
  if (auth === "cognito") {
    const token = await idToken();
    if (token) headers.authorization = `Bearer ${token}`;
  } else if (auth === "device") {
    const h = deviceAuthHeader();
    if (h) headers.authorization = h;
  }
  let res: Response;
  try {
    res = await fetch(url, {
      method,
      headers,
      body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
    });
  } catch {
    throw new ApiError(0, { error: "NETWORK", reason: "Could not reach Raasta. Check the internet connection." });
  }
  const text = await res.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }
  if (!res.ok) {
    const body =
      data && typeof data === "object" && "error" in data
        ? (data as ApiErrorBody)
        : { error: `HTTP_${res.status}`, reason: res.status === 401 ? "Please log in again." : `Request failed (${res.status})` };
    throw new ApiError(res.status, body);
  }
  return data as T;
}

/** Run a mock, turning mock errors into the same ApiError the live API gives. Small delay feels real. */
async function mock<T>(fn: () => T): Promise<T> {
  await new Promise((r) => setTimeout(r, 150));
  try {
    return fn();
  } catch (e) {
    if (e instanceof MockHttpError) throw new ApiError(e.status, e.body);
    throw e;
  }
}

// The backend's own mock mode picks fixtures by ?state=; it is ignored once the API is real.
const fixtureState = () => (mockScenario() === "alert" ? "alert" : undefined);

export const api = {
  health: () => call<{ ok: boolean; version: string; authz_engine: string; region: string; mocks?: boolean }>("GET", "/health", { auth: "none" }),

  // ---- family (Cognito)
  elderStatus: (elder = ELDER_ID) =>
    config.useMocks ? mock(mockApi.status) : call<ElderStatus>("GET", "/elder/status", { query: { elder, state: fixtureState() } }),

  elderLocation: (elder = ELDER_ID) =>
    config.useMocks ? mock(mockApi.location) : call<ElderLocation>("GET", "/elder/location", { query: { elder, state: fixtureState() } }),

  respond: (incident_id: string, action: "ACCEPT" | "DECLINE") =>
    config.useMocks
      ? mock(() => ({ ok: true as const }))
      : call<{ ok: boolean }>("POST", "/incident/respond", { body: { incident_id, action } }),

  withResponder: (incident_id: string, lat: number, lon: number) =>
    config.useMocks
      ? mock(() => ({ ok: true as const, status: "WITH_RESPONDER" }))
      : call<{ ok: boolean; status: string }>("POST", "/incident/with-responder", { body: { incident_id, lat, lon } }),

  adminClose: (incident_id: string, reason: string) =>
    config.useMocks
      ? mock(() => ({ ok: true as const }))
      : call<{ ok: boolean }>("POST", "/incident/admin-close", { body: { incident_id, reason } }),

  audit: (limit = 50) => (config.useMocks ? mock(mockApi.audit) : call<{ items: AuditItem[] }>("GET", "/audit", { query: { limit } })),

  memoryList: () => (config.useMocks ? mock(mockApi.memoryList) : call<{ items: MemoryFact[] }>("GET", "/memory")),

  memoryAdd: (topic: string, fact_text: string) =>
    config.useMocks
      ? mock(() => mockApi.memoryAdd(topic, fact_text, currentUser()?.username ?? "family"))
      : call<{ ok: boolean; fact_id: string }>("POST", "/memory", { body: { topic, fact_text } }),

  memoryDelete: (factId: string) =>
    config.useMocks
      ? mock(() => mockApi.memoryDelete(factId))
      : call<{ ok: boolean }>("DELETE", `/memory/${encodeURIComponent(factId)}`),

  greetingUploadUrl: () =>
    config.useMocks
      ? mock(() => ({ upload_url: "https://example.invalid/mock-upload" }))
      : call<{ upload_url: string }>("POST", "/voice/greeting"),

  sundowning: (week?: string) =>
    config.useMocks ? mock(() => mockApi.sundowning(week)) : call<SundowningReport>("GET", "/reports/sundowning", { query: { week } }),

  walks: () =>
    config.useMocks ? mock(mockApi.walks) : call<WalkReport>("GET", "/reports/walks", { query: { weeks: 4 } }),

  pushSubscribeFamily: (subscription: PushSubscriptionJSON) =>
    config.useMocks
      ? mock(() => ({ ok: true as const }))
      : call<{ ok: boolean }>("POST", "/push/subscribe/family", { body: { subscription } }),

  // ---- simulator (no login, elder fixed to papa-demo by the server)
  simPing: (p: SimPingRequest) =>
    config.useMocks ? mock(() => mockSimPing(p)) : call<SimPingResponse>("POST", "/sim/ping", { body: p, auth: "none" }),

  simStatus: () =>
    config.useMocks
      ? mock(mockSimStatus)
      : call<ElderStatus>("GET", "/sim/status", { auth: "none" }).then((s) => ({ ...s, elder_id: s.elder_id || DEMO_ELDER_ID })),

  // ---- Papa's phone (device key, Basic auth)
  saathiAsk: (req: Omit<SaathiAskRequest, "channel">) =>
    config.useMocks
      ? mock(mockApi.saathiAsk)
      : call<SaathiAskResponse>("POST", "/saathi/ask", { body: { ...req, channel: "PWA" }, auth: "device" }),

  saathiCallback: () =>
    config.useMocks
      ? mock(() => ({ ok: true as const, call_sid: "CA-mock" }))
      : call<{ ok: boolean; call_sid: string }>("POST", "/saathi/callback", { body: { elder_id: ELDER_ID }, auth: "device" }),

  pushSubscribePapa: (subscription: PushSubscriptionJSON) =>
    config.useMocks
      ? mock(() => ({ ok: true as const }))
      : call<{ ok: boolean }>("POST", "/push/subscribe", { body: { subscription, who: "papa" }, auth: "device" }),
};

/** PUT the recorded WAV to the presigned S3 URL from /voice/greeting. */
export async function uploadGreeting(uploadUrl: string, wav: Blob) {
  if (config.useMocks) return mock(() => ({ ok: true as const }));
  const res = await fetch(uploadUrl, { method: "PUT", headers: { "Content-Type": "audio/wav" }, body: wav });
  if (!res.ok) throw new ApiError(res.status, { error: "UPLOAD_FAILED", reason: "The greeting could not be saved." });
  return { ok: true as const };
}

/** A short human sentence for any error, for calm UI messages. */
export function errorText(e: unknown): string {
  if (e instanceof ApiError) return e.body.reason || e.body.error;
  if (e instanceof Error) return e.message;
  return "Something went wrong.";
}
