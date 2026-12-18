import Icon from "./Icon";
import { useId } from "react";

/** An illustrative route, never a representation of a person's live location. */
export default function WalkScene({
  small = false,
  phase = 0,
}: {
  small?: boolean;
  phase?: number;
}) {
  const id = useId().replace(/:/g, "");
  const dusk = phase === 1 || phase === 2;
  const position =
    phase === 3
      ? "translate(151 252)"
      : phase === 2
        ? "translate(255 143)"
        : phase === 1
          ? "translate(315 128)"
          : "translate(383 80)";
  return (
    <div
      className={`walk-scene scene-phase-${phase} ${small ? "walk-scene-small" : ""}`}
    >
      <div className="scene-heading">
        <span className="scene-weather">
          <Icon name={dusk ? "moon" : "sun"} size={17} />{" "}
          {dusk
            ? "As the light fades"
            : phase === 3
              ? "Home, before too long"
              : "A winter evening"}
        </span>
        <span className="scene-caption">A little company, all the way.</span>
      </div>
      <svg
        className="scene-art"
        viewBox="0 0 600 470"
        fill="none"
        role="img"
        aria-label="Illustration of an evening walking route returning to a warm home"
      >
        <defs>
          <pattern
            id={`${id}-grid`}
            width="28"
            height="28"
            patternUnits="userSpaceOnUse"
          >
            <circle cx="1" cy="1" r="1" fill="#b7c8ae" opacity=".4" />
          </pattern>
          <linearGradient
            id={`${id}-sky`}
            x1="300"
            y1="0"
            x2="300"
            y2="470"
            gradientUnits="userSpaceOnUse"
          >
            <stop stopColor={dusk ? "#cad5ca" : "#edf0e3"} />
            <stop offset="1" stopColor={dusk ? "#b6c9b8" : "#dae5d2"} />
          </linearGradient>
          <filter
            id={`${id}-shadow`}
            x="-50%"
            y="-50%"
            width="200%"
            height="200%"
          >
            <feDropShadow
              dx="0"
              dy="9"
              stdDeviation="9"
              floodColor="#233f32"
              floodOpacity=".13"
            />
          </filter>
        </defs>
        <rect width="600" height="470" fill={`url(#${id}-sky)`} />
        <rect width="600" height="470" fill={`url(#${id}-grid)`} />
        <path
          d="M-30 350C70 290 75 160 185 140S390 180 440 75 600 0 650 10"
          stroke="#fbfaf2"
          strokeWidth="46"
        />
        <path
          d="M50-30c60 110 145 220 270 240s180 130 220 290"
          stroke="#fbfaf2"
          strokeWidth="35"
        />
        <path
          d="M-30 350C70 290 75 160 185 140S390 180 440 75 600 0 650 10"
          stroke="#d9d7c6"
          strokeWidth="1.5"
          strokeDasharray="6 9"
        />
        <rect
          x="120"
          y="22"
          width="92"
          height="63"
          rx="15"
          fill="#c4d6b9"
          transform="rotate(-12 120 22)"
        />
        <rect
          x="356"
          y="248"
          width="100"
          height="83"
          rx="16"
          fill="#c4d6b9"
          transform="rotate(12 356 248)"
        />
        <rect
          x="51"
          y="188"
          width="60"
          height="63"
          rx="13"
          fill="#d5dcc5"
          transform="rotate(20 51 188)"
        />
        <rect
          x="459"
          y="145"
          width="100"
          height="57"
          rx="14"
          fill="#d3d9c3"
          transform="rotate(-16 459 145)"
        />
        <path
          d="M165 330c-17-45-54-61-34-112s82-61 139-50 103-6 128-46"
          stroke={phase === 3 ? "#598064" : "#d5794b"}
          strokeWidth="5"
          strokeDasharray="2 12"
          strokeLinecap="round"
        />
        <circle cx="165" cy="330" r="48" fill="#ecb08a" opacity=".15" />
        <circle
          cx="165"
          cy="330"
          r="33"
          stroke="#e8a778"
          strokeDasharray="4 5"
        />
        <g filter={`url(#${id}-shadow)`}>
          <rect x="123" y="294" width="84" height="67" rx="12" fill="#fffcf4" />
          <path d="m112 301 53-45 53 45" fill="#c76d48" />
          <path d="M151 361v-32a14 14 0 0 1 28 0v32" fill="#24483a" />
          <rect x="133" y="312" width="12" height="15" rx="3" fill="#f6cd77" />
          <rect x="185" y="312" width="12" height="15" rx="3" fill="#f6cd77" />
        </g>
        <g fill="#628061">
          <circle cx="81" cy="358" r="17" />
          <circle cx="69" cy="348" r="13" />
          <circle cx="250" cy="340" r="20" />
          <circle cx="237" cy="327" r="14" />
          <circle cx="469" cy="240" r="20" />
          <circle cx="455" cy="228" r="14" />
          <circle cx="303" cy="74" r="20" />
          <circle cx="290" cy="61" r="14" />
        </g>
        <g stroke="#466047" strokeWidth="3" strokeLinecap="round">
          <path d="M78 360v25m171-43v26m219-126v22M302 76v21" />
        </g>
        <g
          className="scene-walker"
          transform={position}
          filter={`url(#${id}-shadow)`}
        >
          <circle cx="15" cy="38" r="36" fill="#fbfaf3" />
          <circle cx="15" cy="12" r="11" fill="#c89170" />
          <path d="M3 8c1-14 23-15 25 0" fill="#eef0e5" />
          <path d="M3 32c0-12 23-12 24 0l7 28H-4Z" fill="#e5844f" />
          <path
            d="m3 59-6 28m27-28 9 28"
            stroke="#254638"
            strokeWidth="8"
            strokeLinecap="round"
          />
          <path
            d="m-1 35-10 21m39-21 9 18"
            stroke="#c89170"
            strokeWidth="6"
            strokeLinecap="round"
          />
          <path
            d="m40 51 6 37"
            stroke="#795c44"
            strokeWidth="3"
            strokeLinecap="round"
          />
        </g>
        <g transform="translate(306 358) rotate(-7)">
          <rect width="180" height="47" rx="13" fill="#fcfaf2" />
          <circle cx="25" cy="24" r="11" fill="#e2ebdb" />
          <path
            d="m20 24 3 3 6-7"
            stroke="#43674e"
            strokeWidth="2"
            strokeLinecap="round"
          />
          <text
            x="46"
            y="29"
            fill="#274737"
            fontSize="13"
            fontFamily="system-ui,sans-serif"
            fontWeight="600"
          >
            {phase === 3
              ? "Home, sweet home"
              : phase === 2
                ? "A little help nearby"
                : phase === 1
                  ? "A familiar voice"
                  : "The familiar way home"}
          </text>
        </g>
        <circle cx="525" cy="62" r="25" fill="#efcf8a" opacity=".75" />
        <path d="M480 416h55m-27-27v55" stroke="#b2c0a5" strokeWidth="1.5" />
        <text
          x="504"
          y="380"
          fill="#809478"
          fontSize="10"
          fontFamily="system-ui,sans-serif"
        >
          N
        </text>
        <text
          x="115"
          y="398"
          fill="#667e5e"
          fontSize="12"
          fontFamily="system-ui,sans-serif"
          letterSpacing="2"
        >
          HOME, SWEET HOME
        </text>
      </svg>
      <div className="scene-bottom">
        <span>
          <Icon name="shield" size={16} /> Space to wander. Care when it
          matters.
        </span>
        <span>Illustrated route</span>
      </div>
    </div>
  );
}
