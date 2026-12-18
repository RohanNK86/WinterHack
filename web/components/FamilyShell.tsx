"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { isAdmin, signOut } from "@/lib/auth";
import { config } from "@/lib/config";
import { useUser } from "@/lib/hooks";

const LINKS = [
  { href: "/home/", en: "Home", hi: "Ghar" },
  { href: "/rescue/", en: "Rescue", hi: "Madad" },
  { href: "/doctor/", en: "Doctor", hi: "Doctor" },
  { href: "/audit/", en: "Audit", hi: "Record", admin: true },
];

/** Logged-in frame for family, neighbour and guard pages. Redirects to /login when signed out. */
export default function FamilyShell({ children }: { children: React.ReactNode }) {
  const user = useUser();
  const router = useRouter();
  const path = usePathname();

  useEffect(() => {
    if (user === null) router.replace(`/login/?next=${encodeURIComponent(path)}`);
  }, [user, router, path]);

  if (!user) {
    return <main className="grid min-h-screen place-items-center text-muted">{user === undefined ? "Loading…" : "Taking you to login…"}</main>;
  }

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-line bg-paper/95 backdrop-blur">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
          <Link href="/" className="text-xl font-bold text-saffron">
            Raasta
          </Link>
          <nav className="flex flex-wrap gap-1" aria-label="Main">
            {LINKS.filter((l) => !l.admin || isAdmin(user)).map((l) => {
              const active = path?.startsWith(l.href.replace(/\/$/, ""));
              return (
                <Link
                  key={l.href}
                  href={l.href}
                  className={`rounded-lg px-3 py-1.5 ${active ? "bg-saffron-soft font-semibold" : "hover:bg-card"}`}
                  aria-current={active ? "page" : undefined}
                >
                  {l.en} <span className="text-sm text-muted" lang="hi">· {l.hi}</span>
                </Link>
              );
            })}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-sm">
            {config.useMocks && <span className="rounded-full bg-amber-soft px-2 py-0.5 text-amber">Demo data</span>}
            <span className="text-muted">{user.username}</span>
            <button
              className="underline"
              onClick={async () => {
                await signOut();
                router.replace("/login/");
              }}
            >
              Sign out
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-5xl space-y-6 px-4 py-6">{children}</main>
    </div>
  );
}
