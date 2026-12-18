// Shapes from contracts/CONTRACT.md and contracts/mocks/*.json. Keep them identical.

export type ElderState = "HOME" | "WALKING" | "ALERT";
export type Stage = "ASK_PAPA" | "DAUGHTER" | "NEIGHBOUR" | "GUARD" | "EVERYONE" | string;
export type RiskAction = "NONE" | "NUDGE" | "ASK_PAPA" | "ESCALATE";

export interface Weather {
  temp_c: number | null;
  visibility_m: number | null;
  sunset_local: string | null;
  minutes_to_sunset: number | null;
}

export interface TimelineEvent {
  at: string;
  event: string;
  detail?: string;
}

export interface Incident {
  incident_id: string;
  status: string;
  stage: Stage | null;
  opened_at: string | null;
  notified: string[] | null;
  timeline: TimelineEvent[] | null;
}

export interface ElderStatus {
  elder_id: string;
  display_name: string;
  state: ElderState;
  risk_budget: number;
  weather: Weather;
  last_walk: { started_at: string | null; returned_at: string | null; duration_min: number | null };
  phone: { battery_pct: number | null; last_ping_at: string | null };
  incident: Incident | null;
  location: string | null;
}

export interface ElderLocation {
  elder_id: string;
  lat: number;
  lon: number;
  accuracy_m: number;
  at: string;
  place: string;
  heading_from_home_m: number;
  route_home: { distance_m: number; duration_min: number; geometry: [number, number][] } | null;
  policy: string;
}

export interface ApiErrorBody {
  error: string;
  reason?: string;
  policy?: string;
}

export interface SimPingRequest {
  lat: number;
  lon: number;
  tst: number;
  acc?: number;
  batt?: number;
}

export interface SimPingResponse {
  elder_id: string;
  state: ElderState;
  risk_budget: number;
  drain_per_min: number;
  action: RiskAction;
  inside_corridor: boolean;
}

export interface MemoryFact {
  fact_id: string;
  topic: string;
  fact_text: string;
  updated_by: string;
  updated_at: string;
}

export interface SaathiAskRequest {
  elder_id: string;
  text?: string | null;
  audio_wav_base64?: string | null;
  audio_s3_key?: string | null;
  channel: "PWA";
}

export interface SaathiAskResponse {
  answer_text: string;
  audio_url: string | null;
  audio_error?: string;
  grounded_fact_id: string | null;
  repeat_count_today: number;
  grounded: boolean;
}

export interface SundowningReport {
  elder_id: string;
  week_start: string;
  total_questions: number;
  top_questions: { topic: string; example: string; count: number }[];
  by_minutes_from_sunset: { bucket: string; count: number }[];
  peak_window_local: string | null;
  suggestions: string[];
  disclaimer: string;
  summary?: string;
}

export type WalkPattern = "direct" | "pacing" | "lapping" | "random";

export interface WalkWeek {
  week_start: string;
  walks: number;
  usual_loops: number;
  median_loop_min: number | null;
  median_speed_m_per_min: number | null;
  stops_total: number;
  stops_after_sunset: number;
  max_distance_from_home_m: number | null;
  patterns: Record<WalkPattern, number>;
}

export interface WalkReport {
  elder_id: string;
  weeks: WalkWeek[];
  recent_stops: { start_at: string; duration_s: number; minutes_from_sunset: number | null; lat: number; lon: number }[];
  flags: string[];
  has_seeded_data: boolean;
  disclaimer: string;
}

export interface AuditItem {
  at: string;
  principal: string;
  action: string;
  decision: string;
  policy: string;
  reason: string;
}

/** Web Push payload (CONTRACT.md section 1). */
export interface PushPayload {
  kind: "wrist_nudge" | "family_alert";
  title: string;
  body: string;
  url: string;
}
