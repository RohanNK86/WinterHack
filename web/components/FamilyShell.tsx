"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { isAdmin, isFamily, signOut } from "@/lib/auth";
import { config } from "@/lib/config";
import { useUser } from "@/lib/hooks";
import Icon, { Brand, type IconName } from "./Icon";

const LINKS: {
  href: string;
  en: string;
  hi: string;
  icon: IconName;
  admin?: boolean;
  family?: boolean;
}[] = [
  { href: "/home/", en: "Overview", hi: "Ghar", icon: "home" },
  { href: "/rescue/", en: "Help & rescue", hi: "Madad", icon: "pin" },
  {
    href: "/doctor/",
    en: "Doctor’s notes",
    hi: "Sehat",
    icon: "chart",
    family: true,
  },
  {
    href: "/audit/",
    en: "Privacy record",
    hi: "Record",
    icon: "shield",
    admin: true,
  },
];

export default function FamilyShell({
  children,
}: {
  children: React.ReactNode;
}) {
  const user = useUser();
  const router = useRouter();
  const path = usePathname();
  useEffect(() => {
    if (user === null)
      router.replace(`/login/?next=${encodeURIComponent(path)}`);
  }, [user, router, path]);
  if (!user)
    return (
      <main className="loading-screen">
        <Brand />
        <span>
          {user === undefined
            ? "Getting your space ready…"
            : "Taking you to login…"}
        </span>
      </main>
    );
  const title =
    LINKS.find((l) => path?.startsWith(l.href.replace(/\/$/, "")))?.en ??
    "Family space";
  const role = user.groups.includes("familyadmin")
    ? "Family admin"
    : user.groups.includes("family")
      ? "Family"
      : user.groups.includes("neighbour")
        ? "Neighbour"
        : "Guard";
  return (
    <div className="family-app">
      <a className="portal-skip" href="#main-content">
        Skip to content
      </a>
      <aside className="family-sidebar">
        <Link href="/" aria-label="Raasta home">
          <Brand light />
        </Link>
        <p className="sidebar-label">YOUR CIRCLE OF CARE</p>
        <nav className="family-nav" aria-label="Main">
          {LINKS.filter(
            (l) => (!l.admin || isAdmin(user)) && (!l.family || isFamily(user)),
          ).map((l) => {
            const active = path?.startsWith(l.href.replace(/\/$/, ""));
            return (
              <Link
                key={l.href}
                href={l.href}
                className={active ? "active" : ""}
                aria-current={active ? "page" : undefined}
              >
                <Icon name={l.icon} size={20} />
                <span>
                  {l.en}
                  <small lang="hi">{l.hi}</small>
                </span>
                {active && <span className="nav-active-dot" />}
              </Link>
            );
          })}
        </nav>
        <div className="sidebar-companion">
          <span className="sidebar-companion-icon">
            <Icon name="heart" size={24} />
          </span>
          <h3>
            A little company
            <br />
            goes a long way.
          </h3>
          <p>Papa’s familiar voice companion, just a tap away.</p>
          <Link href="/saathi/">
            Open Saathi <Icon name="arrow" size={16} />
          </Link>
        </div>
        <Link className="sidebar-demo" href="/#walk">
          <Icon name="walk" size={18} /> Take a demo walk{" "}
          <Icon name="arrow" size={15} />
        </Link>
        <div className="sidebar-bottom">
          <span className="avatar">
            {user.username.slice(0, 1).toUpperCase()}
          </span>
          <span className="sidebar-user">
            {user.username}
            <small>{role}</small>
          </span>
          <button
            title="Sign out"
            aria-label="Sign out"
            onClick={async () => {
              await signOut();
              router.replace("/login/");
            }}
          >
            <Icon name="logout" size={18} />
          </button>
        </div>
      </aside>
      <div className="family-workspace">
        <header className="workspace-header">
          <div>
            <span>Family space</span>
            <Icon name="chevron" size={12} />
            <strong>{title}</strong>
          </div>
          <div className="workspace-tools">
            <Link
              href="/saathi/"
              className="workspace-saathi"
              aria-label="Meet Saathi"
            >
              <Icon name="mic" size={15} /> Meet Saathi
            </Link>
            <span className="workspace-role">{role}</span>
            <span
              className={`workspace-mode ${config.useMocks ? "is-demo" : ""}`}
            >
              <span className="status-dot" />
              {config.useMocks ? "Demo data" : "Live data"}
            </span>
          </div>
        </header>
        <main id="main-content" className="workspace-main" tabIndex={-1}>
          {children}
        </main>
        <footer className="workspace-footer">
          <span>
            <Icon name="heart" size={13} /> A little closer to home.
          </span>
          <span>
            In an emergency, <a href="tel:112">call 112</a>.
          </span>
        </footer>
      </div>
    </div>
  );
}
