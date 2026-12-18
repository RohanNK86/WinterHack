"use client";

import { useState } from "react";
import FamilyShell from "@/components/FamilyShell";
import { Bi, Notice } from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { isFamily } from "@/lib/auth";
import { shiftWeek, thisMonday } from "@/lib/format";
import { usePoll, useUser } from "@/lib/hooks";
import type { SundowningReport, WalkPattern } from "@/lib/types";
import Icon from "@/components/Icon";
import PageIntro from "@/components/PageIntro";

export default function DoctorPage() {
  const user = useUser();
  return (
    <FamilyShell>
      {isFamily(user ?? null) ? <DoctorContent /> : <Notice tone="warn">These reports are available to Papa’s family.</Notice>}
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
      <EveningWalks />
      <button
        className="btn btn-quiet print:hidden"
        onClick={() => window.print()}
      >
        Print for the doctor
      </button>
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
    </>
  );
}

const WEEK_LABEL = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", timeZone: "Asia/Kolkata" });
const PATTERNS: WalkPattern[] = ["direct", "pacing", "lapping", "random"];

function EveningWalks() {
  const { data, error, loading, refresh } = usePoll(api.walks, null);
  const weeks = data?.weeks ?? [];

  return (
    <section className="card space-y-4" aria-labelledby="walk-report-heading">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="walk-report-heading" className="flex items-center gap-2 text-xl font-semibold">
          <Icon name="walk" size={21} /> Evening walks
        </h2>
        {data?.has_seeded_data && <span className="workspace-mode">Includes demo data</span>}
      </header>
      {loading && <p role="status" className="text-muted">Loading evening walks…</p>}
      {Boolean(error) && (
        <>
          <Notice tone="error">Could not load evening walks. {errorText(error)}</Notice>
          <button type="button" className="btn btn-quiet print:hidden" onClick={refresh}>Retry</button>
        </>
      )}
      {!error && data && (
        <>
          {weeks.some((week) => week.walks > 0) ? (
            <>
              <div className="grid gap-6 md:grid-cols-2">
                <WalkBars title="Median usual loop time" unit="min" bars={weeks.map((week) => ({
                  date: week.week_start, value: week.median_loop_min,
                }))} />
                <WalkBars title="Stops per week" bars={weeks.map((week) => ({
                  date: week.week_start, value: week.walks > 0 ? week.stops_total : null,
                  detail: week.walks > 0 ? `${week.stops_after_sunset} after sunset` : undefined,
                }))} />
              </div>
              <div className="border-t border-line pt-3">
                <h3 className="font-semibold">GPS path patterns across these weeks</h3>
                <dl className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {PATTERNS.map((pattern) => (
                    <div className="rounded-md bg-paper px-3 py-2" key={pattern}>
                      <dt className="capitalize text-muted">{pattern}</dt>
                      <dd className="font-semibold">{weeks.reduce((sum, week) => sum + week.patterns[pattern], 0)}</dd>
                    </div>
                  ))}
                </dl>
              </div>
              {data.flags.length > 0 && (
                <ul className="list-disc space-y-1 pl-5">
                  {data.flags.map((flag) => <li key={flag}>{flag}</li>)}
                </ul>
              )}
            </>
          ) : (
            <p className="text-muted">No recorded walks in this period.</p>
          )}
          <Notice tone="warn">{data.disclaimer}</Notice>
        </>
      )}
    </section>
  );
}

function WalkBars({ title, unit, bars }: {
  title: string;
  unit?: string;
  bars: { date: string; value: number | null; detail?: string }[];
}) {
  const max = Math.max(1, ...bars.map(({ value }) => value ?? 0));
  return (
    <figure className="min-w-0">
      <figcaption className="font-semibold">{title}</figcaption>
      <ol className="mt-2 grid grid-cols-4 gap-1 text-center text-xs sm:gap-3">
        {bars.map(({ date, value, detail }) => (
          <li key={date} className="min-w-0">
            <div className="flex h-28 flex-col items-center justify-end gap-1 border-b border-line bg-paper px-1">
              <strong>{value === null ? "—" : `${value}${unit ? ` ${unit}` : ""}`}</strong>
              <div aria-hidden="true" className="w-full max-w-12 rounded-t bg-night/70" style={{ height: `${((value ?? 0) / max) * 72}%` }} />
            </div>
            <time dateTime={date} className="mt-1 block font-medium">{WEEK_LABEL.format(new Date(`${date}T00:00:00+05:30`))}</time>
            {detail && <span className="block text-muted">{detail}</span>}
          </li>
        ))}
      </ol>
    </figure>
  );
}
