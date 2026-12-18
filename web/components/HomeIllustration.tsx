/** Decorative illustration; it does not represent a real home or location. */
export default function HomeIllustration({
  state = "HOME",
}: {
  state?: "HOME" | "WALKING" | "ALERT";
}) {
  return (
    <svg
      className={`home-illustration home-illustration-${state.toLowerCase()}`}
      viewBox="0 0 260 200"
      fill="none"
      aria-hidden="true"
    >
      <circle cx="151" cy="90" r="77" fill="currentColor" opacity=".045" />
      <circle cx="200" cy="42" r="21" fill="#d4ae61" opacity=".65" />
      <path
        d="M5 170c44-24 73-11 114-17s86-16 136 15"
        stroke="currentColor"
        strokeWidth="1.5"
        opacity=".18"
      />
      <path d="M49 190c45-11 66-11 99-2" stroke="currentColor" opacity=".1" />
      <path
        d="M114 192c7-25 39-21 37-52"
        stroke="#c9aa7a"
        strokeWidth="13"
        opacity=".25"
      />
      <rect x="90" y="93" width="95" height="68" rx="5" fill="#fff9eb" />
      <path d="m77 96 61-52 61 52" fill="#c2805a" />
      <path d="m88 92 50-43 51 43" stroke="#ad6d47" strokeWidth="2" />
      <rect x="153" y="48" width="10" height="25" rx="2" fill="#aa7657" />
      <path d="M127 161v-30a12 12 0 0 1 24 0v30" fill="#365a43" />
      <circle cx="145" cy="141" r="1.5" fill="#e5cc8e" />
      <rect x="100" y="110" width="17" height="20" rx="2" fill="#e4b96a" />
      <path d="M108.5 110v20m-8.5-10h17" stroke="#fff9eb" strokeWidth="2" />
      <rect x="161" y="110" width="14" height="20" rx="2" fill="#e4b96a" />
      <path d="M168 110v20" stroke="#fff9eb" strokeWidth="2" />
      <g fill="#698563">
        <ellipse cx="61" cy="125" rx="21" ry="31" />
        <ellipse cx="42" cy="132" rx="13" ry="20" />
        <ellipse cx="213" cy="131" rx="19" ry="27" />
      </g>
      <path
        d="M59 135v31m154-23v21"
        stroke="#476345"
        strokeWidth="3"
        strokeLinecap="round"
      />
      <path
        d="M23 174v-13m-5 7h10m192 8v-11m-5 5h10"
        stroke="#829371"
        strokeLinecap="round"
      />
      <path
        d="M103 160h60"
        stroke="#c7cbb2"
        strokeWidth="3"
        strokeLinecap="round"
      />
      {state !== "HOME" && (
        <g transform="translate(165 139)">
          <circle cx="0" cy="-12" r="5" fill="#b68361" />
          <path
            d="M-5-4h10l3 18H-8Z"
            fill={state === "ALERT" ? "#b75c42" : "#b58b54"}
          />
          <path
            d="m-4 14-2 12m10-12 3 12"
            stroke="#365143"
            strokeWidth="3"
            strokeLinecap="round"
          />
        </g>
      )}
    </svg>
  );
}
