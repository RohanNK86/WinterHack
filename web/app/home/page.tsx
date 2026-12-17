"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import FamilyShell from "@/components/FamilyShell";
import { Banner112, Bi, BudgetMeter, Notice } from "@/components/ui";
import { api, errorText, uploadGreeting } from "@/lib/api";
import { isFamily } from "@/lib/auth";
import { ago, dateTimeIST, timeIST } from "@/lib/format";
import { usePoll, useUser } from "@/lib/hooks";
import { subscribePush } from "@/lib/push";
import type { ElderStatus } from "@/lib/types";
import { startRecording, type Recording } from "@/lib/wav";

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
      {status.data?.state === "ALERT" && <Banner112 />}
      {status.error ? <Notice tone="error">Could not load Papa&apos;s status: {errorText(status.error)}</Notice> : null}
      {status.data ? <StatusCard s={status.data} /> : !status.error && <div className="card text-muted">Loading Papa&apos;s status…</div>}
      <AlertsCard />
      {family ? (
        <>
          <MemoryBook />
          <GreetingRecorder />
        </>
      ) : (
        <Notice>The Memory Book and greeting are for Papa&apos;s family only.</Notice>
      )}
    </>
  );
}

function StatusCard({ s }: { s: ElderStatus }) {
  const tone = s.state === "HOME" ? "bg-leaf-soft" : s.state === "WALKING" ? "bg-saffron-soft" : "bg-alert-soft";
  const headline =
    s.state === "HOME"
      ? { en: `${s.display_name} is home.`, hi: `${s.display_name} ghar par hain.` }
      : s.state === "WALKING"
        ? { en: `${s.display_name} is on his walk.`, hi: `${s.display_name} sair par hain.` }
        : { en: `${s.display_name} needs help getting home.`, hi: `${s.display_name} ko ghar pahunchne mein madad chahiye.` };
  const w = s.weather;
  return (
    <section className={`card ${tone}`} aria-live="polite">
      <h1 className="text-3xl font-bold">
        <Bi en={headline.en} hi={headline.hi} />
      </h1>
      {s.state === "ALERT" && (
        <Link href="/rescue/" className="btn btn-alert mt-4">
          Open the rescue view
        </Link>
      )}
      <div className="mt-5 grid gap-4 sm:grid-cols-3">
        <div className="sm:col-span-1">
          <BudgetMeter budget={s.risk_budget} size="sm" />
        </div>
        <dl className="grid grid-cols-2 gap-x-4 gap-y-2 sm:col-span-2">
          <dt className="text-muted">Weather</dt>
          <dd>
            {w.temp_c ?? "—"}°C · visibility {w.visibility_m ?? "—"} m
          </dd>
          <dt className="text-muted">Sunset</dt>
          <dd>
            {w.sunset_local ?? "—"}
            {w.minutes_to_sunset !== null && (
              <span className="text-muted">
                {" "}
                ({w.minutes_to_sunset >= 0 ? `in ${Math.round(w.minutes_to_sunset)} min` : `${Math.round(-w.minutes_to_sunset)} min ago`})
              </span>
            )}
          </dd>
          <dt className="text-muted">Last walk</dt>
          <dd>
            {s.last_walk.started_at ? (
              <>
                {timeIST(s.last_walk.started_at)}
                {s.last_walk.returned_at ? ` → ${timeIST(s.last_walk.returned_at)}` : " → not back yet"}
                {s.last_walk.duration_min !== null && <span className="text-muted"> ({Math.round(s.last_walk.duration_min)} min)</span>}
              </>
            ) : (
              "—"
            )}
          </dd>
          <dt className="text-muted">His phone</dt>
          <dd>
            {s.phone.battery_pct ?? "—"}% · seen {ago(s.phone.last_ping_at)}
            {s.phone.battery_pct !== null && s.phone.battery_pct < 30 && <span className="text-alert"> · low battery</span>}
          </dd>
        </dl>
      </div>
      <p className="mt-4 text-sm text-muted">
        Where he is stays private while he is home or walking normally. It is shown only during an alert, and only to people the alert has reached.
      </p>
    </section>
  );
}

function AlertsCard() {
  const [state, setState] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <section className="card flex flex-wrap items-center justify-between gap-4">
      <div>
        <h2 className="text-xl font-semibold">
          <Bi en="Alerts on this phone" hi="Is phone par alert" />
        </h2>
        <p className="text-muted">Get a notification when the ladder reaches you, and when Papa is home again.</p>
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
    <section className="card space-y-4">
      <div>
        <h2 className="text-xl font-semibold">
          <Bi en="Memory Book" hi="Yaadon ki kitaab" />
        </h2>
        <p className="text-muted">
          Saathi answers Papa only from these facts. Write them the way you would say them to him. If nothing here fits, Saathi says
          &quot;Pakka nahi pata, Priya se poochte hain.&quot;
        </p>
      </div>
      <form onSubmit={add} className="grid gap-3 sm:grid-cols-[12rem_1fr_auto]">
        <label className="sr-only" htmlFor="topic">
          Topic
        </label>
        <select id="topic" className="field" value={topic} onChange={(e) => setTopic(e.target.value)}>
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
          Add
        </button>
      </form>
      {error && <Notice tone="error">{error}</Notice>}
      {facts.error ? <Notice tone="error">{errorText(facts.error)}</Notice> : null}
      <ul className="divide-y divide-line">
        {(facts.data?.items ?? []).map((f) => (
          <li key={f.fact_id} className="flex items-start justify-between gap-4 py-3">
            <div>
              <p className="text-lg">{f.fact_text}</p>
              <p className="text-sm text-muted">
                {TOPICS.find((t) => t.id === f.topic)?.label ?? f.topic} · {f.updated_by} · {dateTimeIST(f.updated_at)}
              </p>
            </div>
            <button className="btn btn-quiet text-sm" onClick={() => remove(f.fact_id)} aria-label={`Delete: ${f.fact_text}`}>
              Delete
            </button>
          </li>
        ))}
        {facts.data && facts.data.items.length === 0 && <li className="py-3 text-muted">No facts yet.</li>}
      </ul>
    </section>
  );
}

function GreetingRecorder() {
  const rec = useRef<Recording | null>(null);
  const [phase, setPhase] = useState<"idle" | "recording" | "recorded" | "saving">("idle");
  const [wav, setWav] = useState<Blob | null>(null);
  const [url, setUrl] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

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
      setMsg({ tone: "error", text: `Could not use the microphone: ${errorText(e)}` });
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
      setMsg({ tone: "ok", text: "Saved. Papa hears this first when Raasta calls him on his watch." });
      setPhase("recorded");
    } catch (e) {
      setMsg({ tone: "error", text: errorText(e) });
      setPhase("recorded");
    }
  }

  return (
    <section className="card space-y-3">
      <h2 className="text-xl font-semibold">
        <Bi en="Your voice for Papa" hi="Papa ke liye aapki awaaz" />
      </h2>
      <p className="text-muted">
        Record a short greeting (up to 15 seconds). When he is late, his watch rings and he hears you first, for example: &quot;Papa, main Priya.
        Andhera ho raha hai, ghar chaliye.&quot;
      </p>
      <div className="flex flex-wrap items-center gap-3">
        {phase !== "recording" ? (
          <button className="btn btn-primary" onClick={start} disabled={phase === "saving"}>
            {wav ? "Record again" : "Record greeting"}
          </button>
        ) : (
          <button className="btn btn-alert" onClick={stop}>
            ● Stop recording
          </button>
        )}
        {url && phase !== "recording" && <audio controls src={url} className="max-w-full" />}
        {wav && phase !== "recording" && (
          <button className="btn btn-leaf" onClick={save} disabled={phase === "saving"}>
            {phase === "saving" ? "Saving…" : "Save greeting"}
          </button>
        )}
      </div>
      {msg && <Notice tone={msg.tone}>{msg.text}</Notice>}
    </section>
  );
}
