"use client";

import { useState } from "react";
import FamilyShell from "@/components/FamilyShell";
import { Bi, Notice } from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { shiftWeek, thisMonday } from "@/lib/format";
import { usePoll } from "@/lib/hooks";
import type { SundowningReport } from "@/lib/types";
import Icon from "@/components/Icon";
import PageIntro from "@/components/PageIntro";

export default function DoctorPage() {
  return (
    <FamilyShell>
      <DoctorContent />
    </FamilyShell>
  );
}

const BUCKET_LABEL: Record<string, string> = {
  "-120..-60": "2–1 h before sunset",
  "-60..0": "Last hour before sunset",
  "0..40": "0–40 min after sunset",
  "40..120": "40 min–2 h after",
};

function DoctorContent() {
  const [week, setWeek] = useState(thisMonday());
  const report = usePoll(() => api.sundowning(week), null, [week]);

  return (
    <>
      <PageIntro
        eyebrow="The little things, over time"
        title="For Papa’s doctor."
        description="A pattern to share. A conversation to start. Doctor ke liye."
        icon="chart"
      />
      <div className="report-toolbar">
        <div>
          <Icon name="clock" size={20} />
          <span>
            <strong>One week at a time</strong>
            <small>Choose a week to explore his conversations.</small>
          </span>
        </div>
        <div className="report-week-picker">
          <button
            className="btn btn-quiet"
            onClick={() => setWeek(shiftWeek(week, -1))}
            aria-label="Previous week"
          >
            ←
          </button>
          <label className="text-sm">
            <span className="sr-only">Week starting</span>
            <input
              type="date"
              className="field"
              value={week}
              onChange={(e) => e.target.value && setWeek(e.target.value)}
            />
          </label>
          <button
            className="btn btn-quiet"
            onClick={() => setWeek(shiftWeek(week, 1))}
            aria-label="Next week"
            disabled={week >= thisMonday()}
          >
            →
          </button>
        </div>
      </div>
      {report.error ? (
        <Notice tone="error">
          Could not load the report: {errorText(report.error)}
        </Notice>
      ) : null}
      {report.loading && !report.data && (
        <div className="card text-muted">Loading…</div>
      )}
      {report.data && <Report r={report.data} />}
    </>
  );
}

function Report({ r }: { r: SundowningReport }) {
  const max = Math.max(1, ...r.by_minutes_from_sunset.map((b) => b.count));
  return (
    <>
      <section className="report-overview">
        <div className="report-overview-copy">
          <span className="eyebrow">
            <Icon name="book" size={14} />
            His week, in little moments
          </span>
          <p className="text-muted">Week of {r.week_start}</p>
          <p className="mt-1 text-2xl">
            Papa asked Saathi <strong>{r.total_questions}</strong> questions
            this week
            {r.peak_window_local ? (
              <>
                , most between <strong>{r.peak_window_local}</strong>
              </>
            ) : null}
            .
          </p>
          {r.summary && <p className="mt-3 whitespace-pre-line">{r.summary}</p>}
        </div>
        <div className="report-count">
          <Icon name="mic" size={22} />
          <strong>{r.total_questions}</strong>
          <span>
            questions shared
            <br />
            with Saathi
          </span>
        </div>
      </section>

      <section className="card report-chart">
        <h2 className="text-xl font-semibold">
          <Bi
            en="Questions around sunset"
            hi="Suraj dhalne ke aas-paas sawaal"
          />
        </h2>
        {r.total_questions === 0 ? (
          <p className="mt-3 text-muted">No questions this week.</p>
        ) : (
          <figure className="mt-4">
            <div
              className="flex h-56 items-end gap-4"
              role="img"
              aria-label="Questions by time from sunset"
            >
              {r.by_minutes_from_sunset.map((b) => (
                <div
                  key={b.bucket}
                  className="report-bar-group flex h-full flex-1 flex-col items-center justify-end gap-1"
                >
                  <span className="report-bar-value font-semibold">
                    {b.count}
                  </span>
                  <div
                    className={`w-full rounded-t-lg ${b.bucket.startsWith("0..") ? "bg-saffron" : "bg-night/70"}`}
                    style={{
                      height: `${(b.count / max) * 100}%`,
                      minHeight: b.count ? 4 : 0,
                    }}
                  />
                </div>
              ))}
            </div>
            <div className="mt-2 flex gap-4 border-t border-line pt-2 text-center text-xs text-muted">
              {r.by_minutes_from_sunset.map((b) => (
                <span key={b.bucket} className="flex-1">
                  {BUCKET_LABEL[b.bucket] ?? `${b.bucket} min`}
                </span>
              ))}
            </div>
            <figcaption className="sr-only">
              {r.by_minutes_from_sunset
                .map((b) => `${BUCKET_LABEL[b.bucket] ?? b.bucket}: ${b.count}`)
                .join("; ")}
            </figcaption>
          </figure>
        )}
      </section>

      <div className="grid gap-6 md:grid-cols-2">
        <section className="card">
          <h2 className="text-xl font-semibold">
            <Bi en="Asked most" hi="Sabse zyada poocha" />
          </h2>
          <ul className="mt-3 space-y-2">
            {r.top_questions.map((q) => (
              <li
                key={q.topic}
                className="flex items-baseline justify-between gap-3"
              >
                <span>&quot;{q.example}&quot;</span>
                <span className="whitespace-nowrap font-semibold">
                  {q.count}×
                </span>
              </li>
            ))}
            {r.top_questions.length === 0 && <li className="text-muted">—</li>}
          </ul>
        </section>
        <section className="card">
          <h2 className="text-xl font-semibold">
            <Bi en="Ideas to try" hi="Ye try kar sakte hain" />
          </h2>
          <ul className="mt-3 list-disc space-y-2 pl-5">
            {r.suggestions.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ul>
        </section>
      </div>

      <Notice tone="warn">{r.disclaimer}</Notice>
      <button
        className="btn btn-quiet print:hidden"
        onClick={() => window.print()}
      >
        Print for the doctor
      </button>
    </>
  );
}
