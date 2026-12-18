"use client";

import { useRef, useState } from "react";
import Icon, { type IconName } from "./Icon";
import WalkScene from "./WalkScene";

const MOMENTS: {
  title: string;
  icon: IconName;
  label: string;
  message: string;
  detail: string;
}[] = [
  {
    title: "His everyday walk",
    icon: "walk",
    label: "A little independence",
    message: "The evening is his to enjoy.",
    detail:
      "On his familiar route and on time, Raasta stays quiet. His location stays private.",
  },
  {
    title: "A wrong turn",
    icon: "moon",
    label: "A gentle check-in",
    message: "A familiar voice on his wrist.",
    detail:
      "If something is unusual, Raasta can nudge him and call with guidance home. Saying he is okay does not close an alert.",
  },
  {
    title: "A helping hand",
    icon: "heart",
    label: "His circle steps in",
    message: "The people he trusts, one by one.",
    detail:
      "Family, a neighbour, then a guard. The map opens for a responder only after the alert reaches them.",
  },
  {
    title: "Home again",
    icon: "home",
    label: "A familiar ending",
    message: "Back where the kettle is on.",
    detail:
      "GPS confirms he is home, then checks again after 60 seconds before closing the alert.",
  },
];

export default function WalkStory() {
  const [moment, setMoment] = useState(0);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const current = MOMENTS[moment];
  return (
    <div className="walk-story">
      <div className="story-scene-wrap">
        <WalkScene phase={moment} />
        <span className="story-number" aria-hidden="true">
          0{moment + 1}
          <span> / 04</span>
        </span>
      </div>
      <div
        className="story-tabs"
        role="tablist"
        aria-label="Explore a Raasta evening"
      >
        {MOMENTS.map((item, i) => (
          <button
            key={item.title}
            ref={(el) => {
              tabs.current[i] = el;
            }}
            type="button"
            role="tab"
            id={`moment-tab-${i}`}
            aria-controls="moment-panel"
            aria-selected={moment === i}
            tabIndex={moment === i ? 0 : -1}
            onClick={() => setMoment(i)}
            onKeyDown={(event) => {
              const keys = ["ArrowRight", "ArrowLeft", "Home", "End"];
              if (!keys.includes(event.key)) return;
              event.preventDefault();
              const next =
                event.key === "Home"
                  ? 0
                  : event.key === "End"
                    ? MOMENTS.length - 1
                    : (i +
                        (event.key === "ArrowRight" ? 1 : -1) +
                        MOMENTS.length) %
                      MOMENTS.length;
              setMoment(next);
              tabs.current[next]?.focus();
            }}
          >
            <Icon name={item.icon} size={18} />
            <span>{item.title}</span>
          </button>
        ))}
      </div>
      <div
        id="moment-panel"
        role="tabpanel"
        aria-labelledby={`moment-tab-${moment}`}
        className="story-panel"
        tabIndex={0}
      >
        <span className="eyebrow">{current.label}</span>
        <h3>{current.message}</h3>
        <p>{current.detail}</p>
        <span className="story-disclaimer">
          An illustrated example · explore each moment above
        </span>
      </div>
    </div>
  );
}
