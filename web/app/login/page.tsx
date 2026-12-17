"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { confirmNewPassword, DEMO_USERS, signIn, type SignInResult } from "@/lib/auth";
import { useCognito } from "@/lib/config";
import { Bi, Notice } from "@/components/ui";

function nextPath() {
  const n = new URLSearchParams(window.location.search).get("next");
  // Only same-site paths, never a full URL.
  return n && n.startsWith("/") && !n.startsWith("//") ? n : "/home/";
}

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
    await finish(needNew ? await confirmNewPassword(newPassword) : await signIn(username.trim(), password));
    setBusy(false);
  }

  return (
    <main className="mx-auto max-w-md px-4 py-10">
      <Link href="/" className="text-xl font-bold text-saffron">
        Raasta
      </Link>
      <h1 className="mt-6 text-3xl font-bold">
        <Bi en="Family login" hi="Parivaar ka login" />
      </h1>
      <p className="mt-2 text-muted">For Papa&apos;s family, neighbour and colony guard.</p>

      {useCognito ? (
        <form onSubmit={submit} className="card mt-6 space-y-4">
          {!needNew ? (
            <>
              <label className="block">
                <Bi en="Username" hi="Naam" />
                <input className="field mt-1" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required />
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
        </form>
      ) : (
        <div className="mt-6 space-y-3">
          <Notice tone="warn">
            Demo login: the app is on demo data until the AWS user pool is live. Pick a person to see the app as them.
          </Notice>
          {DEMO_USERS.map((u) => (
            <button
              key={u.username}
              className="btn btn-quiet w-full justify-between"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                await finish(await signIn(u.username, ""));
                setBusy(false);
              }}
            >
              <span>{u.label}</span>
              <span className="text-sm text-muted">{u.groups.join(", ")}</span>
            </button>
          ))}
          {error && <Notice tone="error">{error}</Notice>}
        </div>
      )}

      <p className="mt-8 text-sm text-muted">
        Just looking? <Link href="/" className="underline">Walk Papa</Link> needs no login.
      </p>
    </main>
  );
}
