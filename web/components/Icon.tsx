import type { CSSProperties } from "react";

export type IconName =
  | "arrow"
  | "home"
  | "heart"
  | "shield"
  | "walk"
  | "sun"
  | "moon"
  | "bell"
  | "book"
  | "mic"
  | "phone"
  | "watch"
  | "bluetooth"
  | "chart"
  | "clock"
  | "logout"
  | "check"
  | "leaf"
  | "pin"
  | "chevron";
const paths: Record<IconName, React.ReactNode> = {
  arrow: <path d="M4 12h15M13 5l7 7-7 7" />,
  chevron: <path d="m9 5 7 7-7 7" />,
  home: (
    <>
      <path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1Z" />
      <path d="M9 21v-8h6v8" />
    </>
  ),
  heart: (
    <path d="M20.8 4.7a5.5 5.5 0 0 0-7.8 0L12 5.8l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.5a5.5 5.5 0 0 0 0-7.8Z" />
  ),
  shield: (
    <>
      <path d="M12 3 3 7v5c0 5 9 10 9 10s9-5 9-10V7Z" />
      <path d="m8 12 3 3 5-6" />
    </>
  ),
  walk: (
    <>
      <circle cx="14" cy="4" r="2" />
      <path d="m7 21 4-7-2-4 4-3 3 5 4 1M5 12l3-4 5-1M11 14l5 3v5" />
    </>
  ),
  sun: (
    <>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5" />
    </>
  ),
  moon: <path d="M20.5 13A9 9 0 0 1 11 3.5 9 9 0 1 0 20.5 13Z" />,
  bell: <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" />,
  book: (
    <path d="M12 5v16M3 3c4 0 6 0 9 2 3-2 5-2 9-2v16c-4 0-6 0-9 2-3-2-5-2-9-2Z" />
  ),
  mic: (
    <>
      <rect x="9" y="2" width="6" height="13" rx="3" />
      <path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3m-4 0h8" />
    </>
  ),
  phone: (
    <path d="m5 3 4 5-3 3c2 4 3 5 7 7l3-3 5 4c-1 4-4 4-7 3C7 19 3 15 1 8 0 5 1 3 5 3Z" />
  ),
  watch: (
    <>
      <rect x="5" y="6" width="14" height="12" rx="4" />
      <path d="m8 6 1-4h6l1 4M8 18l1 4h6l1-4M12 9v3l2 1" />
    </>
  ),
  bluetooth: <path d="m7 7 10 10-5 5V2l5 5L7 17" />,
  chart: <path d="M3 3v18h19M8 16v-5m5 5V6m5 10v-8" />,
  clock: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 6v6l4 2" />
    </>
  ),
  logout: <path d="M9 4H4v16h5M12 12h9m-4-4 4 4-4 4" />,
  check: <path d="m5 12 4 4L19 6" />,
  leaf: (
    <>
      <path d="M20 3C8 1 2 8 5 15c7 6 16 0 15-12Z" />
      <path d="M3 21 15 9" />
    </>
  ),
  pin: (
    <>
      <path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Z" />
      <circle cx="12" cy="10" r="2.5" />
    </>
  ),
};
export default function Icon({
  name,
  size = 20,
  className,
  style,
}: {
  name: IconName;
  size?: number;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.65"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      style={style}
      aria-hidden="true"
    >
      {paths[name]}
    </svg>
  );
}
export function Brand({
  light = false,
  compact = false,
}: {
  light?: boolean;
  compact?: boolean;
}) {
  return (
    <span className={`brand ${light ? "brand-light" : ""}`}>
      <span className="brand-mark">
        <svg
          width="25"
          height="27"
          viewBox="0 0 28 30"
          fill="none"
          aria-hidden="true"
        >
          <path
            d="M6 26c0-10 16-5 16-15a8 8 0 0 0-16 0"
            stroke="currentColor"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <circle cx="6" cy="11" r="3" fill="currentColor" />
          <path
            d="m18 23 4 3 3-4"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </span>
      <span>
        raasta<span className="brand-dot">.</span>
        {!compact && <small>A little closer to home</small>}
      </span>
    </span>
  );
}
