import type { Metadata, Viewport } from "next";

export const metadata: Metadata = {
  title: "Saathi",
  description: "Papa ka saathi: poochiye, ya call mangaiye.",
  manifest: "/saathi.webmanifest",
  appleWebApp: { capable: true, title: "Saathi", statusBarStyle: "default" },
  icons: { apple: "/icons/apple-touch-icon.png" },
};

export const viewport: Viewport = {
  themeColor: "#c2621a",
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
};

export default function SaathiLayout({ children }: { children: React.ReactNode }) {
  return <div lang="hi">{children}</div>;
}
