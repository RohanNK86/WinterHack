"use client";

import { STAGE_LABEL, STAGES, dateTimeIST, timeIST } from "@/lib/format";
import type { TimelineEvent } from "@/lib/types";

/** English label with a Hindi line under it. */
export function Bi({ en, hi, className }: { en: string; hi: string; className?: string }) {
  return (
    <span className={className}>
      {en}
      <span className="hi" lang="hi">
        {hi}
      </span>
    </span>
  );
}

/** 112 is shown on every rescue state, always. Raasta is not an emergency service. */
export function Banner112({ compact = false }: { compact?: boolean }) {
  return (
    <div
      role="note"
      className={`flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-alert text-white ${compact ? "px-4 py-2" : "px-5 py-4"}`}
    >
      <p className="font-semibold">
        In danger? Call 112 now.
        <span className="block text-sm font-normal opacity-90" lang="hi">
          Khatra ho to abhi 112 par call kijiye. Raasta emergency service nahi hai.
        </span>
      </p>
      <a href="tel:112" className="btn bg-white text-alert">
        Call 112
      </a>
    </div>
  );
}

export function BudgetMeter({ budget, size = "lg" }: { budget: number; size?: "lg" | "sm" }) {
  const b = Math.max(0, Math.min(100, budget));
  const color = b > 40 ? "bg-leaf" : b > 20 ? "bg-amber" : "bg-alert";
  const label = b > 40 ? "All normal" : b > 20 ? "Nudge sent to his wrist" : b > 0 ? "Calling Papa" : "Family ladder running";
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <span className="text-sm text-muted">Winter Risk Budget</span>
        <span className={`font-bold ${size === "lg" ? "text-3xl" : "text-xl"}`}>{Math.round(b)}</span>
      </div>
      <div
        className={`mt-1 w-full overflow-hidden rounded-full bg-line ${size === "lg" ? "h-4" : "h-2.5"}`}
        role="meter"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(b)}
        aria-label="Winter Risk Budget"
      >
        <div className={`h-full ${color} transition-all duration-700`} style={{ width: `${b}%` }} />
      </div>
      <div className="mt-1 flex justify-between text-xs text-muted">
        <span>0 ladder</span>
        <span>20 call</span>
        <span>40 nudge</span>
        <span>100</span>
      </div>
      <p className="mt-1 text-sm">{label}</p>
    </div>
  );
}

export function Ladder({ stage }: { stage: string | null | undefined }) {
  const current = stage ? STAGES.indexOf(stage) : -1;
  return (
    <ol className="grid gap-2 sm:grid-cols-5">
      {STAGES.map((s, i) => {
        const state = i < current ? "done" : i === current ? "now" : "next";
        return (
          <li
            key={s}
            className={`rounded-xl border px-3 py-2 text-sm ${
              state === "now" ? "border-alert bg-alert-soft font-semibold" : state === "done" ? "border-line bg-paper text-muted" : "border-line"
            }`}
          >
            <span className="block text-xs text-muted">{i + 1}</span>
            {STAGE_LABEL[s]?.en ?? s}
            <span className="hi" lang="hi">
              {STAGE_LABEL[s]?.hi}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

const EVENT_LABEL: Record<string, string> = {
  NUDGE_SENT: "Wrist nudge",
  ASK_PAPA_CALL: "Called Papa",
  PAPA_ANSWERED: "Papa answered",
  PAPA_REPLIED: "Papa replied",
  CALL_NOT_ANSWERED: "No answer",
  ESCALATED: "Escalated",
  ACCEPTED: "On the way",
  DECLINED: "Can't go",
  WITH_RESPONDER: "With Papa",
  CLOSED: "Closed: home",
  ADMIN_CLOSED: "Closed by family admin",
  DELIVERY_FAILED: "Delivery failed",
};

export function Timeline({ items }: { items: TimelineEvent[] | null | undefined }) {
  if (!items || items.length === 0) return <p className="text-muted">Nothing yet.</p>;
  return (
    <ol className="space-y-3 border-l-2 border-line pl-4">
      {[...items].reverse().map((t, i) => (
        <li key={`${t.at}-${i}`} className="relative">
          <span className="absolute -left-[1.4rem] top-1.5 h-3 w-3 rounded-full bg-saffron" aria-hidden />
          <p className="text-sm text-muted">
            <time dateTime={t.at} title={dateTimeIST(t.at)}>
              {timeIST(t.at)}
            </time>{" "}
            · {EVENT_LABEL[t.event] ?? t.event}
          </p>
          {t.detail && <p>{t.detail}</p>}
        </li>
      ))}
    </ol>
  );
}

export function Notice({ tone = "info", children }: { tone?: "info" | "ok" | "warn" | "error"; children: React.ReactNode }) {
  const cls = {
    info: "bg-saffron-soft border-saffron/30",
    ok: "bg-leaf-soft border-leaf/30",
    warn: "bg-amber-soft border-amber/30",
    error: "bg-alert-soft border-alert/30",
  }[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`rounded-xl border px-4 py-3 ${cls}`}>
      {children}
    </div>
  );
}
