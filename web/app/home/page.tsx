"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import FamilyShell from "@/components/FamilyShell";
import { Banner112, Bi, RiskDial, Notice } from "@/components/ui";
import { api, errorText, uploadGreeting } from "@/lib/api";
import { isFamily } from "@/lib/auth";
import { ago, dateTimeIST, timeIST } from "@/lib/format";
import { usePoll, useUser } from "@/lib/hooks";
import { subscribePush } from "@/lib/push";
import type { ElderStatus } from "@/lib/types";
import { startRecording, type Recording } from "@/lib/wav";
import Icon from "@/components/Icon";
import HomeIllustration from "@/components/HomeIllustration";
import PageIntro from "@/components/PageIntro";

export default function HomePage() {
  return (
    <FamilyShell>
      <HomeContent />
    </FamilyShell>
  );
}

function HomeContent() {
  const user = useUser();
  const status = usePoll(() => api.elderStatus(), 15000);
  const family = isFamily(user ?? null);

  return (
    <>
      <PageIntro
        eyebrow="Your circle of care"
        title="A little peace of mind."
        description="Papa’s everyday moments, and the people who make them feel like home."
        icon="sun"
      />
      {status.data?.state === "ALERT" && <Banner112 />}
      {status.error ? (
        <Notice tone="error">
          Could not load Papa&apos;s status: {errorText(status.error)}
        </Notice>
      ) : null}
      {status.data ? (
        <StatusCard s={status.data} />
      ) : (
        !status.error && (
          <div className="card text-muted">Loading Papa&apos;s status…</div>
        )
      )}
      <nav className="dashboard-actions" aria-label="Quick actions">
        <a href={family ? "#memory-book" : "/rescue/"}>
          <span className="quick-action-icon">
            <Icon name={family ? "book" : "pin"} size={19} />
          </span>
          <span>
            <strong>
              {family ? "Add a familiar detail" : "Open the rescue view"}
            </strong>
            <small>
              {family
                ? "Keep his Memory Book close to home"
                : "See the alert and how you can help"}
            </small>
          </span>
          <Icon name="arrow" size={16} />
        </a>
        <Link href={family ? "/doctor/" : "/rescue/"}>
          <span className="quick-action-icon">
            <Icon name={family ? "chart" : "heart"} size={19} />
          </span>
          <span>
            <strong>
              {family ? "Notice the little patterns" : "Be part of his circle"}
            </strong>
            <small>
              {family
                ? "A view of his week, for the doctor"
                : "Respond when the alert reaches you"}
            </small>
          </span>
          <Icon name="arrow" size={16} />
        </Link>
        <Link href="/saathi/">
          <span className="quick-action-icon">
            <Icon name="mic" size={19} />
          </span>
          <span>
            <strong>Say hello to Saathi</strong>
            <small>A little company for his day</small>
          </span>
          <Icon name="arrow" size={16} />
        </Link>
      </nav>
      {family ? (
        <div className="dashboard-grid">
          <MemoryBook />
          <aside>
            <AlertsCard />
            <GreetingRecorder />
          </aside>
        </div>
      ) : (
        <>
          <AlertsCard />
          <Notice>
            The Memory Book and greeting are for Papa&apos;s family only.
          </Notice>
        </>
      )}
    </>
  );
}

function StatusCard({ s }: { s: ElderStatus }) {
  const headline =
    s.state === "HOME"
      ? {
          en: `${s.display_name} is home.`,
          hi: `${s.display_name} ghar par hain.`,
        }
      : s.state === "WALKING"
        ? {
            en: `${s.display_name} is on his walk.`,
            hi: `${s.display_name} sair par hain.`,
          }
        : {
            en: `${s.display_name} needs a hand.`,
            hi: `${s.display_name} ko ghar pahunchne mein madad chahiye.`,
          };
  const w = s.weather;
  return (
    <>
      <section
        className={`status-card ${s.state === "ALERT" ? "is-alert" : s.state === "WALKING" ? "is-walking" : ""}`}
        aria-live="polite"
      >
        <div className="status-hero">
          <div>
            <div className="status-card-heading">
              <span className="status-illustration">
                <Icon
                  name={
                    s.state === "HOME"
                      ? "home"
                      : s.state === "WALKING"
                        ? "walk"
                        : "heart"
                  }
                  size={32}
                />
              </span>
              <h2>
                <Bi en={headline.en} hi={headline.hi} />
              </h2>
              <span className="status-pill">
                <span className="status-dot" />
                {s.state === "HOME"
                  ? "At home"
                  : s.state === "WALKING"
                    ? "Out for a walk"
                    : "Help needed"}
              </span>
            </div>
            {s.state === "ALERT" && (
              <Link href="/rescue/" className="btn btn-alert mt-4">
                Open the rescue view <Icon name="arrow" size={16} />
              </Link>
            )}
          </div>
          <HomeIllustration state={s.state} />
        </div>
        <div className="status-bottom">
          <div className="status-budget">
            <RiskDial budget={s.risk_budget} />
            <div>
              <span className="eyebrow">Winter Risk Budget</span>
              <strong>
                {s.risk_budget <= 20
                  ? "Time to reach out"
                  : s.risk_budget <= 40
                    ? "A little attention"
                    : "Room for his routine"}
              </strong>
              <p>Only an unusual walk uses the budget.</p>
            </div>
          </div>
          <p className="status-privacy">
            <Icon name="shield" size={17} />
            His location stays private at home and on a normal walk. The map
            opens only during an alert, for the people it has reached.
          </p>
        </div>
      </section>
      <div className="status-metrics">
        <div className="metric-card">
          <span>
            Outside today <Icon name="sun" size={19} />
          </span>
          <strong>
            {w.temp_c ?? "—"}°<span className="text-sm"> C</span>
          </strong>
          <small>
            Visibility{" "}
            {w.visibility_m !== null ? `${w.visibility_m} m` : "unavailable"}
          </small>
        </div>
        <div className="metric-card">
          <span>
            Sunset <Icon name="moon" size={18} />
          </span>
          <strong>{w.sunset_local ?? "—"}</strong>
          <small>
            {w.minutes_to_sunset === null
              ? "Sunset time unavailable"
              : w.minutes_to_sunset >= 0
                ? `In ${Math.round(w.minutes_to_sunset)} minutes`
                : `${Math.round(-w.minutes_to_sunset)} minutes ago`}
          </small>
        </div>
        <div className="metric-card">
          <span>
            His phone <Icon name="phone" size={17} />
          </span>
          <strong
            className={
              s.phone.battery_pct !== null && s.phone.battery_pct < 30
                ? "text-alert"
                : ""
            }
          >
            {s.phone.battery_pct ?? "—"}
            <span className="text-sm"> %</span>
          </strong>
          <small>Last seen {ago(s.phone.last_ping_at)}</small>
        </div>
      </div>
      {s.last_walk.started_at && (
        <p className="flex flex-wrap items-center gap-2 text-xs text-muted">
          <Icon name="walk" size={15} />
          Last walk · {timeIST(s.last_walk.started_at)}
          {s.last_walk.returned_at
            ? ` – ${timeIST(s.last_walk.returned_at)}`
            : " · not back yet"}
          {s.last_walk.duration_min !== null &&
            ` · ${Math.round(s.last_walk.duration_min)} min`}
        </p>
      )}
    </>
  );
}
function AlertsCard() {
  const [state, setState] = useState<{
    tone: "ok" | "error";
    text: string;
  } | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <section className="card flex flex-wrap items-center justify-between gap-4">
      <div>
        <div className="card-title">
          <span className="icon-tile">
            <Icon name="bell" size={19} />
          </span>
          <h2 className="font-semibold">
            <Bi en="Stay in the loop" hi="Is phone par alert" />
          </h2>
        </div>
        <p className="text-muted">
          Get a notification when the ladder reaches you, and when Papa is home
          again.
        </p>
        {state && (
          <div className="mt-2">
            <Notice tone={state.tone}>{state.text}</Notice>
          </div>
        )}
      </div>
      <button
        className="btn btn-primary"
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          try {
            await api.pushSubscribeFamily(await subscribePush());
            setState({ tone: "ok", text: "Alerts are on for this phone." });
          } catch (e) {
            setState({ tone: "error", text: errorText(e) });
          }
          setBusy(false);
        }}
      >
        Turn on alerts
      </button>
    </section>
  );
}

const TOPICS = [
  { id: "family_visit", label: "Family visits" },
  { id: "medicine", label: "Medicine" },
  { id: "home", label: "Home & address" },
  { id: "time", label: "Time & routine" },
  { id: "people", label: "People" },
  { id: "other", label: "Other" },
];

function MemoryBook() {
  const facts = usePoll(() => api.memoryList(), null);
  const [topic, setTopic] = useState("family_visit");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState("all");
  const items = facts.data?.items ?? [];
  const visible = items.filter(
    (fact) => filter === "all" || fact.topic === filter,
  );

  async function add(e: React.FormEvent) {
    e.preventDefault();
    if (!text.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await api.memoryAdd(topic, text.trim());
      setText("");
      await facts.refresh();
    } catch (err) {
      setError(errorText(err));
    }
    setBusy(false);
  }

  async function remove(id: string) {
    setError(null);
    try {
      await api.memoryDelete(id);
      await facts.refresh();
    } catch (err) {
      setError(errorText(err));
    }
  }

  return (
    <section id="memory-book" className="card memory-card space-y-4">
      <div>
        <div className="card-title">
          <span className="icon-tile">
            <Icon name="book" size={19} />
          </span>
          <h2 className="font-semibold">
            <Bi en="The Memory Book" hi="Yaadon ki kitaab" />
          </h2>
          {facts.data && (
            <span className="memory-count">
              {items.length} {items.length === 1 ? "memory" : "memories"}
            </span>
          )}
        </div>
        <p className="text-muted">
          Saathi answers Papa only from these facts. Write them the way you
          would say them to him. If nothing here fits, Saathi says &quot;Pakka
          nahi pata, Priya se poochte hain.&quot;
        </p>
      </div>
      <div className="memory-composer-label">
        <Icon name="leaf" size={15} />
        <span>A small detail can make his day feel familiar.</span>
      </div>
      <form onSubmit={add} className="grid gap-3 sm:grid-cols-[12rem_1fr_auto]">
        <label className="sr-only" htmlFor="topic">
          Topic
        </label>
        <select
          id="topic"
          className="field"
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
        >
          {TOPICS.map((t) => (
            <option key={t.id} value={t.id}>
              {t.label}
            </option>
          ))}
        </select>
        <label className="sr-only" htmlFor="fact">
          Fact
        </label>
        <input
          id="fact"
          className="field"
          maxLength={500}
          placeholder="Priya Shanivaar subah 10 baje aayegi."
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <button className="btn btn-primary" disabled={busy || !text.trim()}>
          {busy ? "Saving…" : "Add memory"}
        </button>
      </form>
      {error && <Notice tone="error">{error}</Notice>}
      {facts.error ? (
        <Notice tone="error">{errorText(facts.error)}</Notice>
      ) : null}
      <div className="memory-filters" aria-label="Filter memories by topic">
        <button
          type="button"
          aria-pressed={filter === "all"}
          onClick={() => setFilter("all")}
        >
          All memories
        </button>
        {TOPICS.filter((t) => items.some((f) => f.topic === t.id)).map((t) => (
          <button
            type="button"
            key={t.id}
            aria-pressed={filter === t.id}
            onClick={() => setFilter(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>
      <ul className="memory-list">
        {visible.map((f) => (
          <li
            key={f.fact_id}
            className="flex items-start justify-between gap-4 py-3"
          >
            <div>
              <span className="memory-topic">
                {TOPICS.find((t) => t.id === f.topic)?.label ?? f.topic}
              </span>
              <p className="text-lg">{f.fact_text}</p>
              <p className="text-sm text-muted">
                {TOPICS.find((t) => t.id === f.topic)?.label ?? f.topic} ·{" "}
                {f.updated_by} · {dateTimeIST(f.updated_at)}
              </p>
            </div>
            <button
              className="btn btn-quiet text-sm"
              onClick={() => remove(f.fact_id)}
              aria-label={`Delete: ${f.fact_text}`}
            >
              Delete
            </button>
          </li>
        ))}
        {facts.data && visible.length === 0 && (
          <li className="memory-empty">
            <Icon name="book" size={28} />
            <strong>
              {items.length
                ? "No memories in this topic yet."
                : "Every familiar detail starts with you."}
            </strong>
            <p>Add a visit, a routine, or a comforting detail above.</p>
          </li>
        )}
      </ul>
    </section>
  );
}

function GreetingRecorder() {
  const rec = useRef<Recording | null>(null);
  const [phase, setPhase] = useState<
    "idle" | "recording" | "recorded" | "saving"
  >("idle");
  const [wav, setWav] = useState<Blob | null>(null);
  const [url, setUrl] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ tone: "ok" | "error"; text: string } | null>(
    null,
  );

  const done = (b: Blob) => {
    setWav(b);
    setUrl((old) => {
      if (old) URL.revokeObjectURL(old);
      return URL.createObjectURL(b);
    });
    setPhase("recorded");
  };

  async function start() {
    setMsg(null);
    try {
      rec.current = await startRecording(done);
      setPhase("recording");
    } catch (e) {
      setMsg({
        tone: "error",
        text: `Could not use the microphone: ${errorText(e)}`,
      });
    }
  }

  async function stop() {
    if (!rec.current) return;
    done(await rec.current.stop());
    rec.current = null;
  }

  async function save() {
    if (!wav) return;
    setPhase("saving");
    try {
      const { upload_url } = await api.greetingUploadUrl();
      await uploadGreeting(upload_url, wav);
      setMsg({
        tone: "ok",
        text: "Saved. Papa hears this first when Raasta calls him on his watch.",
      });
      setPhase("recorded");
    } catch (e) {
      setMsg({ tone: "error", text: errorText(e) });
      setPhase("recorded");
    }
  }

  return (
    <section className="card greeting-card space-y-3">
      <div className="card-title">
        <span className="icon-tile">
          <Icon name="mic" size={19} />
        </span>
        <h2 className="font-semibold">
          <Bi en="A voice he knows" hi="Papa ke liye aapki awaaz" />
        </h2>
      </div>
      <p className="text-muted">
        Record a short greeting (up to 15 seconds). When he is late, his watch
        rings and he hears you first, for example: &quot;Papa, main Priya.
        Andhera ho raha hai, ghar chaliye.&quot;
      </p>
      <div className="flex flex-wrap items-center gap-3">
        {phase !== "recording" ? (
          <button
            className="btn btn-primary"
            onClick={start}
            disabled={phase === "saving"}
          >
            {wav ? "Record again" : "Record greeting"}
          </button>
        ) : (
          <button className="btn btn-alert" onClick={stop}>
            ● Stop recording
          </button>
        )}
        {url && phase !== "recording" && (
          <audio controls src={url} className="max-w-full" />
        )}
        {wav && phase !== "recording" && (
          <button
            className="btn btn-leaf"
            onClick={save}
            disabled={phase === "saving"}
          >
            {phase === "saving" ? "Saving…" : "Save greeting"}
          </button>
        )}
      </div>
      {msg && <Notice tone={msg.tone}>{msg.text}</Notice>}
    </section>
  );
}
