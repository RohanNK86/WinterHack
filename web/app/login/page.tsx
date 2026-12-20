"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  confirmNewPassword,
  DEMO_USERS,
  signIn,
  type SignInResult,
} from "@/lib/auth";
import { useCognito } from "@/lib/config";
import { Bi, Notice } from "@/components/ui";
import Icon, { Brand } from "@/components/Icon";
import WalkScene from "@/components/WalkScene";

function nextPath() {
  const n = new URLSearchParams(window.location.search).get("next");
  // Only same-site paths, never a full URL.
  return n && n.startsWith("/") && !n.startsWith("//") ? n : "/home/";
}

// Optional one-click sign-in for judges. Both values ship to the browser, so use a throwaway password and
// change it after judging. Unset = no button.
const JUDGE_USER = process.env.NEXT_PUBLIC_JUDGE_USERNAME ?? "";
const JUDGE_PASSWORD = process.env.NEXT_PUBLIC_JUDGE_PASSWORD ?? "";

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [needNew, setNeedNew] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function finish(res: SignInResult) {
    if (res.ok) router.replace(nextPath());
    else {
      setNeedNew(!!res.newPasswordRequired);
      setError(res.reason);
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    await finish(
      needNew
        ? await confirmNewPassword(newPassword)
        : await signIn(username.trim(), password),
    );
    setBusy(false);
  }

  return (
    <main className="login-page">
      <aside className="login-story">
        <Link href="/" aria-label="Raasta home">
          <Brand />
        </Link>
        <div>
          <span className="eyebrow">The people who feel like home</span>
          <h2>
            A familiar walk.
            <br />A <em>family</em> nearby.
          </h2>
          <p>His independence, with a circle of care ready when he needs it.</p>
        </div>
        <WalkScene small />
        <small>A little closer to home. Every evening.</small>
      </aside>
      <div className="login-form-area">
        <div className="login-form-inner">
          <span className="eyebrow">Welcome to your circle</span>
          <h1>
            <Bi en="Come on in." hi="Parivaar ka login" />
          </h1>
          <p className="mt-3 text-muted">
            A shared space for family, neighbours, and the people looking out
            for Papa.
          </p>

          {useCognito ? (
            <form onSubmit={submit} className="card mt-6 space-y-4">
              {!needNew ? (
                <>
                  <label className="block">
                    <Bi en="Username" hi="Naam" />
                    <input
                      className="field mt-1"
                      autoComplete="username"
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      required
                    />
                  </label>
                  <label className="block">
                    <Bi en="Password" hi="Password" />
                    <input
                      className="field mt-1"
                      type="password"
                      autoComplete="current-password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      required
                    />
                  </label>
                </>
              ) : (
                <label className="block">
                  <Bi en="Choose a new password" hi="Naya password chuniye" />
                  <input
                    className="field mt-1"
                    type="password"
                    autoComplete="new-password"
                    minLength={8}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    required
                  />
                </label>
              )}
              {error && <Notice tone="error">{error}</Notice>}
              <button className="btn btn-primary w-full" disabled={busy}>
                {busy ? "Signing in…" : "Sign in"}
              </button>
              {JUDGE_USER && JUDGE_PASSWORD && !needNew && (
                <button
                  type="button"
                  className="btn w-full"
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    setError(null);
                    await finish(await signIn(JUDGE_USER, JUDGE_PASSWORD));
                    setBusy(false);
                  }}
                >
                  Judges: one-click family sign-in
                </button>
              )}
            </form>
          ) : (
            <div className="mt-6 space-y-3">
              <div className="demo-login-notice">
                <strong>Take a look around.</strong> Choose a demo profile to
                explore the family space with sample data.
              </div>
              {DEMO_USERS.map((u) => (
                <button
                  key={u.username}
                  className="person-choice"
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    await finish(await signIn(u.username, ""));
                    setBusy(false);
                  }}
                >
                  <span className="avatar">
                    {u.username.slice(0, 1).toUpperCase()}
                  </span>
                  <span>
                    {u.label.split(" (")[0]}
                    <small>
                      {u.username === "priya"
                        ? "Daughter · family admin"
                        : u.username === "rohit"
                          ? "Son · family"
                          : u.username === "sharma-ji"
                            ? "Neighbour · nearby support"
                            : "Colony guard · nearby support"}
                    </small>
                  </span>
                  <Icon name="arrow" size={17} />
                </button>
              ))}
              {error && <Notice tone="error">{error}</Notice>}
            </div>
          )}

          <p className="mt-8 text-sm text-muted">
            Just looking?{" "}
            <Link href="/" className="underline">
              Walk Papa
            </Link>{" "}
            needs no login.
          </p>
        </div>
      </div>
    </main>
  );
}
