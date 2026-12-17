const IST = "Asia/Kolkata";

export function timeIST(iso: string | null | undefined) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", hour12: true, timeZone: IST });
}

export function dateTimeIST(iso: string | null | undefined) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit", hour12: true, timeZone: IST });
}

export function ago(iso: string | null | undefined, now = Date.now()) {
  if (!iso) return "never";
  const s = Math.round((now - new Date(iso).getTime()) / 1000);
  if (Number.isNaN(s)) return "—";
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  return `${Math.round(s / 86400)} days ago`;
}

export function metres(m: number | null | undefined) {
  if (m === null || m === undefined) return "—";
  return m >= 1000 ? `${(m / 1000).toFixed(1)} km` : `${Math.round(m)} m`;
}

/** Monday of this week (IST), as YYYY-MM-DD, the default for /reports/sundowning. */
export function thisMonday(now = new Date()) {
  const ist = new Date(now.toLocaleString("en-US", { timeZone: IST }));
  const day = (ist.getDay() + 6) % 7;
  ist.setDate(ist.getDate() - day);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${ist.getFullYear()}-${p(ist.getMonth() + 1)}-${p(ist.getDate())}`;
}

export function shiftWeek(week: string, by: number) {
  const [y, m, d] = week.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + 7 * by));
  return dt.toISOString().slice(0, 10);
}

export const STAGE_LABEL: Record<string, { en: string; hi: string }> = {
  ASK_PAPA: { en: "Calling Papa on his watch", hi: "Papa ko ghadi par call" },
  DAUGHTER: { en: "Priya (daughter)", hi: "Priya ko call" },
  NEIGHBOUR: { en: "Sharma-ji (neighbour)", hi: "Padosi ko call" },
  GUARD: { en: "Colony guard", hi: "Guard ko call" },
  EVERYONE: { en: "Everyone, every 5 min", hi: "Sabko, har 5 minute" },
};
export const STAGES = ["ASK_PAPA", "DAUGHTER", "NEIGHBOUR", "GUARD", "EVERYONE"];
