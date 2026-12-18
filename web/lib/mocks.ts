// In-browser mock API. Serves contracts/mocks/*.json (the single source of truth) so the web runs
// with no backend. The memory book is kept in memory so add/delete work during a demo session.

import elderLocationForbidden from "../../contracts/mocks/elder_location.forbidden.json";
import elderLocationLive from "../../contracts/mocks/elder_location.live.json";
import elderStatusAlert from "../../contracts/mocks/elder_status.alert.json";
import elderStatusHome from "../../contracts/mocks/elder_status.home.json";
import memoryList from "../../contracts/mocks/memory_list.json";
import saathiAskResponse from "../../contracts/mocks/saathi_ask.response.json";
import sundowningReport from "../../contracts/mocks/sundowning_report.json";
import walkReport from "../../contracts/mocks/walk_report.json";

import type {
  AuditItem,
  ElderLocation,
  ElderStatus,
  MemoryFact,
  SaathiAskResponse,
  SundowningReport,
  WalkReport,
} from "./types";

export type MockScenario = "home" | "alert";
const SCENARIO_KEY = "raasta.mockScenario";

/** Which fixture set the mock family pages show. The rescue page has a toggle for demos. */
export function mockScenario(): MockScenario {
  if (typeof window === "undefined") return "home";
  return window.localStorage.getItem(SCENARIO_KEY) === "alert" ? "alert" : "home";
}

export function setMockScenario(s: MockScenario) {
  window.localStorage.setItem(SCENARIO_KEY, s);
  window.dispatchEvent(new Event("raasta:scenario"));
}

const clone = <T,>(v: T): T => JSON.parse(JSON.stringify(v)) as T;

let facts: MemoryFact[] = clone(memoryList.items);

export class MockHttpError extends Error {
  constructor(
    public status: number,
    public body: { error: string; reason?: string; policy?: string },
  ) {
    super(body.reason ?? body.error);
  }
}

export const mockApi = {
  status(): ElderStatus {
    return clone((mockScenario() === "alert" ? elderStatusAlert : elderStatusHome) as ElderStatus);
  },
  location(): ElderLocation {
    if (mockScenario() !== "alert") throw new MockHttpError(403, clone(elderLocationForbidden));
    return clone(elderLocationLive as ElderLocation);
  },
  memoryList(): { items: MemoryFact[] } {
    return { items: clone(facts) };
  },
  memoryAdd(topic: string, fact_text: string, by: string) {
    const fact_id = `mem-${Date.now().toString(36)}`;
    facts = [{ fact_id, topic, fact_text, updated_by: by, updated_at: new Date().toISOString() }, ...facts];
    return { ok: true as const, fact_id };
  },
  memoryDelete(factId: string) {
    const before = facts.length;
    facts = facts.filter((f) => f.fact_id !== factId);
    if (facts.length === before)
      throw new MockHttpError(404, { error: "NOT_FOUND", reason: "That fact is not in the Memory Book" });
    return { ok: true as const };
  },
  saathiAsk(): SaathiAskResponse {
    // The fixture's audio URL is not a real file; the PWA shows the text when audio cannot play.
    return clone(saathiAskResponse as SaathiAskResponse);
  },
  sundowning(week?: string): SundowningReport {
    const r = clone(sundowningReport as SundowningReport);
    return week ? { ...r, week_start: week } : r;
  },
  walks(): WalkReport {
    return clone(walkReport);
  },
  audit(): { items: AuditItem[] } {
    // Same item the backend's mock /audit returns, plus the ALLOW rows a real escalation writes.
    return {
      items: [
        {
          at: "2026-12-17T17:41:10+05:30",
          principal: "Responder::priya",
          action: "ReadLiveLocation",
          decision: "DENY",
          policy: "no-location-at-home",
          reason: "Papa is home",
        },
        {
          at: "2026-12-17T17:40:35+05:30",
          principal: "Responder::sharma-ji",
          action: "ReadLiveLocation",
          decision: "ALLOW",
          policy: "responder-live-location",
          reason: "Escalation reached NEIGHBOUR",
        },
        {
          at: "2026-12-17T17:36:40+05:30",
          principal: "Agent::saathi",
          action: "CloseIncident",
          decision: "DENY",
          policy: "agent-never-shares-or-closes",
          reason: "Only a confirmed GPS home ENTER closes an incident",
        },
      ],
    };
  },
};
