"use client";

// Papa's Saathi PWA. Two clear primary actions, with optional question shortcuts:
//   "Saathi se poochiye" records his question (16 kHz WAV) -> POST /saathi/ask -> plays the answer.
//   "Mujhe call karo"    -> POST /saathi/callback -> Raasta rings his phone, he answers on the watch.
// First run: a family member records Papa's consent and enters the device key on his phone.

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { api, ApiError, errorText } from "@/lib/api";
import { config } from "@/lib/config";
import {
  clearDeviceSetup,
  deviceSetup,
  saveDeviceSetup,
  type DeviceSetup,
} from "@/lib/device";
import {
  pushSupported,
  registerServiceWorker,
  subscribePush,
} from "@/lib/push";
import type { SaathiAskResponse } from "@/lib/types";
import {
  blobToBase64,
  MAX_SECONDS,
  startRecording,
  type Recording,
} from "@/lib/wav";
import Icon, { Brand } from "@/components/Icon";
import Link from "next/link";

function subscribeSetup(cb: () => void) {
  window.addEventListener("raasta:device", cb);
  return () => window.removeEventListener("raasta:device", cb);
}
let setupRaw: string | null | undefined;
let setupVal: DeviceSetup | null = null;
function setupSnapshot() {
  const raw = window.localStorage.getItem("raasta.device");
  if (raw !== setupRaw) {
    setupRaw = raw;
    setupVal = deviceSetup();
  }
  return setupVal;
}
const changed = () => window.dispatchEvent(new Event("raasta:device"));

export default function SaathiPage() {
  const setup = useSyncExternalStore(
    subscribeSetup,
    setupSnapshot,
    () => undefined,
  );

  useEffect(() => {
    registerServiceWorker()?.catch(() => undefined);
  }, []);

  if (setup === undefined)
    return (
      <main className="grid min-h-screen place-items-center text-2xl">…</main>
    );
  return setup ? <Saathi setup={setup} /> : <Consent />;
}

// ---------------------------------------------------------------- first-run consent (family does this)
function Consent() {
  const [agreed, setAgreed] = useState(false);
  const [by, setBy] = useState("");
  const [key, setKey] = useState("");
  return (
    <main
      className="saathi-setup mx-auto max-w-lg space-y-5 px-4 py-8"
      lang="en"
    >
      <Link href="/" aria-label="Raasta home">
        <Brand />
      </Link>
      <div className="page-intro pt-5">
        <span className="eyebrow">A familiar voice, a tap away</span>
        <h1>Hello, Saathi.</h1>
        <p>Let’s set up Papa’s companion, together.</p>
      </div>
      <div className="setup-reassurance">
        <Icon name="heart" size={22} />
        <span>A familiar voice. Set up with someone he trusts.</span>
      </div>
      <p>
        A family member does this once, with Papa. Read this to him in your own
        words:
      </p>
      <div className="card space-y-3 text-lg" lang="hi">
        <p>
          &quot;Papa, ye Saathi hai. Shaam ki sair par aapka phone aapki jagah
          Raasta ko bhejega, taaki agar aap raasta bhool jaayein to hum aapko
          dhoondh sakein.&quot;
        </p>
        <p>
          &quot;Jab aap ghar par hain, koi aapki jagah nahi dekh sakta. Saat din
          se purani jagah apne aap mit jaati hai.&quot;
        </p>
        <p>
          &quot;Aap kuch bhi poochh sakte hain. Saathi wahi batayega jo humne
          likha hai.&quot;
        </p>
      </div>
      <form
        className="card space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          saveDeviceSetup({
            deviceKey: key.trim(),
            consentBy: by.trim(),
            consentAt: new Date().toISOString(),
          });
          changed();
        }}
      >
        <label className="flex items-start gap-3 text-lg">
          <input
            type="checkbox"
            className="mt-1.5 h-6 w-6"
            checked={agreed}
            onChange={(e) => setAgreed(e.target.checked)}
            required
          />
          <span>
            Papa agreed <span className="hi">Papa ne haan kaha</span>
          </span>
        </label>
        <label className="block">
          Your name (who explained it to him)
          <input
            className="field mt-1"
            value={by}
            onChange={(e) => setBy(e.target.value)}
            required
            placeholder="Priya"
          />
        </label>
        <label className="block">
          Device key{" "}
          {config.useMocks
            ? "(not needed on demo data)"
            : "(from the team chat; stays on this phone only)"}
          <input
            className="field mt-1"
            type="password"
            autoComplete="off"
            value={key}
            onChange={(e) => setKey(e.target.value)}
            required={!config.useMocks}
          />
        </label>
        <p className="text-sm text-muted">
          Agreed on{" "}
          {new Date().toLocaleDateString("en-IN", {
            day: "numeric",
            month: "long",
            year: "numeric",
          })}
          .
        </p>
        <button className="btn btn-primary w-full text-lg" disabled={!agreed}>
          Save and start Saathi
        </button>
      </form>
      <p className="text-sm text-muted">
        Then: Chrome menu → &quot;Add to Home screen&quot;, so Papa opens Saathi
        like any other app. Background GPS comes from OwnTracks (see
        phone/OWNTRACKS.md), not from this page.
      </p>
    </main>
  );
}

// ---------------------------------------------------------------- Papa's screen
type Phase =
  "idle" | "listening" | "thinking" | "answer" | "calling" | "called";

function Saathi({ setup }: { setup: DeviceSetup }) {
  const [phase, setPhase] = useState<Phase>("idle");
  const [answer, setAnswer] = useState<SaathiAskResponse | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [seconds, setSeconds] = useState(0);
  const rec = useRef<Recording | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(
    () => () => {
      rec.current?.cancel();
      if (timer.current) clearInterval(timer.current);
      audio.current?.pause();
    },
    [],
  );

  function stopTimer() {
    if (timer.current) clearInterval(timer.current);
    timer.current = null;
  }

  async function ask(wav: Blob) {
    stopTimer();
    rec.current = null;
    setPhase("thinking");
    try {
      const res = await api.saathiAsk({
        elder_id: "papa",
        audio_wav_base64: await blobToBase64(wav),
      });
      show(res);
    } catch (e) {
      setPhase("idle");
      setMessage(friendly(e));
    }
  }

  function show(res: SaathiAskResponse) {
    setAnswer(res);
    setPhase("answer");
    if (res.audio_url) {
      audio.current?.pause();
      const a = new Audio(res.audio_url);
      audio.current = a;
      // If the voice cannot play, the words are on screen in big type.
      a.play().catch(() => undefined);
    }
  }

  async function toggleAsk() {
    setMessage(null);
    if (phase === "listening" && rec.current) {
      void ask(await rec.current.stop());
      return;
    }
    audio.current?.pause();
    try {
      rec.current = await startRecording((wav) => void ask(wav));
      setPhase("listening");
      setSeconds(0);
      stopTimer();
      timer.current = setInterval(() => setSeconds((s) => s + 1), 1000);
    } catch {
      setMessage(
        "Microphone nahi chala. Settings mein microphone ki ijaazat dijiye.",
      );
    }
  }

  async function callMe() {
    setMessage(null);
    audio.current?.pause();
    setPhase("calling");
    try {
      await api.saathiCallback();
      setPhase("called");
    } catch (e) {
      setPhase("idle");
      setMessage(friendly(e));
    }
  }

  async function askExample(question: string) {
    setMessage(null);
    audio.current?.pause();
    setPhase("thinking");
    try {
      show(await api.saathiAsk({ elder_id: "papa", text: question }));
    } catch (e) {
      setPhase("idle");
      setMessage(friendly(e));
    }
  }

  const listening = phase === "listening";
  return (
    <main className="saathi-main" data-phase={phase}>
      <header className="saathi-header">
        <Link href="/" aria-label="Raasta home">
          <Brand compact />
        </Link>
        <div className="saathi-header-links">
          <Link href="/home/">
            Family space <Icon name="arrow" size={14} />
          </Link>
          <SettingsMenu setup={setup} />
        </div>
      </header>

      <div className="saathi-layout">
        <section className="saathi-story">
          <span className="saathi-wordmark">
            saathi<span>.</span>
          </span>
          <div
            className={`companion-orbit ${listening ? "is-listening" : ""}`}
            aria-hidden="true"
          >
            <span className="companion-ring" />
            <span className="companion-ring" />
            <span className="companion-core">
              <Icon name="heart" size={42} />
              <span>saathi.</span>
            </span>
            <span className="orbit-leaf">
              <Icon name="leaf" size={21} />
            </span>
            <span className="orbit-spark">✦</span>
          </div>
          <h1 className="saathi-welcome">
            Namaste, Papa.
            <small>
              Main yahin hoon.
              <br />
              Aaraam se poochiye.
            </small>
          </h1>
          <p className="saathi-story-note">
            A little company.
            <br />A familiar kind of care.
          </p>
          <div className="saathi-trust-note">
            <Icon name="book" size={20} />
            <p>
              Parivaar ki baatein.
              <br />
              <span>Jawab aapki Memory Book se.</span>
            </p>
          </div>
        </section>

        <div className="saathi-conversation">
          <div className="saathi-section-heading">
            <span className="eyebrow">Aapka saathi</span>
            <span
              className={`companion-status ${listening ? "is-listening" : ""}`}
              role="status"
            >
              <span />
              {listening
                ? "Sun raha hoon"
                : phase === "thinking"
                  ? "Jawab dhoondh raha hoon"
                  : phase === "calling"
                    ? "Call lag raha hai"
                    : "Aaraam se poochiye"}
            </span>
          </div>
          <div className="saathi-actions">
            <button
              onClick={toggleAsk}
              disabled={phase === "thinking" || phase === "calling"}
              className={`saathi-ask ${listening ? "is-listening" : ""}`}
              aria-live="polite"
              aria-busy={phase === "thinking"}
              data-phase={phase}
            >
              <span className="saathi-button-icon" aria-hidden>
                {listening ? (
                  <span className="voice-activity">
                    <i />
                    <i />
                    <i />
                    <i />
                    <i />
                  </span>
                ) : (
                  <Icon name="mic" size={32} />
                )}
              </span>
              <span className="text-3xl font-semibold leading-tight">
                {listening
                  ? "Bol dijiye… phir yahan dabaiye"
                  : phase === "thinking"
                    ? "Soch raha hoon…"
                    : "Saathi se poochiye"}
              </span>
              <span className="mt-2 text-xl opacity-90">
                {listening
                  ? `${seconds} / ${Math.floor(MAX_SECONDS)} sec`
                  : "Ask Saathi"}
              </span>
              {listening && (
                <progress
                  className="recording-progress"
                  aria-label="Recording time"
                  max={MAX_SECONDS}
                  value={Math.min(seconds, MAX_SECONDS)}
                />
              )}
            </button>

            <button
              onClick={callMe}
              disabled={
                listening || phase === "thinking" || phase === "calling"
              }
              className="saathi-call"
            >
              <span className="saathi-button-icon" aria-hidden>
                <Icon name="watch" size={28} />
              </span>
              <span className="text-3xl font-semibold">
                {phase === "calling" ? "Call lag raha hai…" : "Mujhe call karo"}
              </span>
              <span className="mt-1 text-xl opacity-90">Call me</span>
              <span className="saathi-call-note">
                Phone bajega. Ghadi par baat kijiye.
              </span>
            </button>
          </div>

          <div className="saathi-suggestions">
            <p>
              Ya yeh poochiye <span>Tap a question</span>
            </p>
            <div>
              {[
                "Abhi kitne baje hain?",
                "Priya kab aayegi?",
                "Ghar ka raasta?",
              ].map((question) => (
                <button
                  key={question}
                  onClick={() => void askExample(question)}
                  disabled={
                    listening || phase === "thinking" || phase === "calling"
                  }
                >
                  {question}
                  <Icon name="arrow" size={14} />
                </button>
              ))}
            </div>
          </div>

          <section
            className={`saathi-answer ${message ? "has-error" : ""}`}
            aria-live="polite"
            aria-atomic="true"
            aria-busy={phase === "thinking"}
          >
            <div className="saathi-answer-heading">
              <Icon name={phase === "called" ? "phone" : "heart"} size={17} />
              <span>
                {phase === "called"
                  ? "A call for you"
                  : message
                    ? "Phir se koshish kijiye"
                    : "Saathi ki baat"}
              </span>
            </div>
            {message ? (
              <p>{message}</p>
            ) : phase === "called" ? (
              <p>Aapka phone abhi bajega. Ghadi par baat kar lijiye.</p>
            ) : answer && phase === "answer" ? (
              <>
                <p className="font-semibold">{answer.answer_text}</p>
                {answer.audio_url && (
                  <button
                    className="mt-3 text-lg underline"
                    onClick={() => audio.current?.play().catch(() => undefined)}
                  >
                    Phir se suniye
                  </button>
                )}
                {!answer.audio_url && (
                  <p className="mt-2 text-base text-muted">
                    Awaaz abhi nahi chal rahi; jawab upar likha hai.
                  </p>
                )}
              </>
            ) : phase === "thinking" ? (
              <p>Ek pal, Papa. Aapke liye jawab dhoondh raha hoon…</p>
            ) : listening ? (
              <p>Bol dijiye, Papa. Ho jaaye to upar dabaiye.</p>
            ) : (
              <p className="text-muted">
                Baat karni hai? Hara button dabaiye.
                <small className="saathi-answer-hint">
                  Main parivaar ki likhi baaton se jawab doonga.
                </small>
              </p>
            )}
          </section>
          <div className="saathi-watch-guide">
            <span className="icon-tile">
              <Icon name="bluetooth" size={20} />
            </span>
            <div>
              <strong>Phone paas. Saathi kalai par.</strong>
              <p>Paired calling watch par call uthaiye. Beep ke baad boliye.</p>
            </div>
          </div>
        </div>
      </div>

      <footer className="saathi-emergency">
        <a href="tel:112">
          <span>Khatra ho to 112</span>
          <span>112</span>
        </a>
      </footer>
    </main>
  );
}

function friendly(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 0)
      return "Internet nahi mil raha. Thodi der baad phir dabaiye.";
    if (e.status === 401)
      return "Phone ka setup poora nahi hai. Priya ko bataiye.";
    // The server already writes these in simple Hindi (no_speech, stt_unavailable, llm_unavailable, call_failed).
    if (e.body.reason) return e.body.reason;
    if (e.body.error === "call_failed")
      return "Call nahi lag paya. Thodi der baad phir dabaiye.";
    if (e.body.error === "llm_unavailable")
      return "Saathi abhi jawab nahi de pa raha. Priya ko call kijiye.";
  }
  return `Kuch gadbad hui: ${errorText(e)}`;
}

function SettingsMenu({ setup }: { setup: DeviceSetup }) {
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  return (
    <div className="relative" lang="en">
      <button
        className="saathi-settings-trigger"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
      >
        <Icon name="shield" size={16} /> Family settings
      </button>
      {open && (
        <div className="card absolute right-0 z-10 mt-2 w-72 space-y-3 text-base shadow-lg">
          <p className="text-sm text-muted">
            Consent recorded by {setup.consentBy} on{" "}
            {new Date(setup.consentAt).toLocaleDateString("en-IN")}.
          </p>
          {pushSupported() && (
            <button
              className="btn btn-primary w-full"
              onClick={async () => {
                try {
                  await api.pushSubscribePapa(await subscribePush());
                  setNote("Wrist nudges are on.");
                } catch (e) {
                  setNote(errorText(e));
                }
              }}
            >
              Turn on wrist nudges
            </button>
          )}
          <button
            className="btn btn-quiet w-full"
            onClick={() => {
              if (
                window.confirm(
                  "Remove the device key and consent from this phone?",
                )
              ) {
                clearDeviceSetup();
                changed();
              }
            }}
          >
            Reset this phone
          </button>
          {note && <p className="text-sm">{note}</p>}
        </div>
      )}
    </div>
  );
}
