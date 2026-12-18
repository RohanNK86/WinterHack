import type { Metadata, Viewport } from "next";
import "./globals.css";
import "./refinements.css";
import "./portals.css";

export const metadata: Metadata = {
  title: "Raasta · a winter walk-home companion",
  description:
    "Raasta helps a parent with early dementia get home from his winter evening walk. Family alerts only when something is unusual; 112 is always shown.",
};

export const viewport: Viewport = {
  themeColor: "#183e33",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
