"use client";

import { useState } from "react";
import Link from "next/link";
import Icon from "./Icon";
import styles from "./WatchDemo.module.css";

type CallPhase = "ringing" | "connected" | "replied" | "ended" | "declined";

const CAPTIONS: Record<CallPhase, string> = {
  ringing:
    "Papa’s watch is ringing. Tap the green Answer button on it. This is a silent preview; it does not place a real call.",
  connected:
    "The watch plays the call through its speaker. Papa listens to the guidance, then replies when prompted.",
  replied:
    "He speaks into the watch’s microphone. This example reply is illustrated; no audio is recorded here.",
  ended:
    "The call has ended in this preview. Ending a real call does not close an active alert.",
  declined:
    "A missed or declined call does not confirm safety. During an alert, the escalation workflow can continue to family.",
};

/** Points at the watch button to tap next, so visitors know the picture is interactive. */
const TAP_HINTS: Partial<Record<CallPhase, string>> = {
  ringing: "Tap Answer",
  connected: "Now tap Try reply",
};

export default function WatchDemo() {
  const [phase, setPhase] = useState<CallPhase>("ringing");
  const finished = phase === "ended" || phase === "declined";
  const step =
    phase === "ringing" || phase === "declined"
      ? 0
      : phase === "connected"
        ? 1
        : 2;

  return (
    <section
      id="on-his-wrist"
      className={styles.section}
      aria-labelledby="watch-heading"
    >
      <div className={`page-width ${styles.layout}`}>
        <div className={styles.copy}>
          <span className="eyebrow">
            <Icon name="watch" size={16} /> A little care, on his wrist
          </span>
          <h2 id="watch-heading">
            A familiar voice.
            <br />
            <em>One simple answer.</em>
          </h2>
          <p className={styles.intro}>
            His phone stays in his pocket. A compatible Bluetooth-calling watch
            lets Papa answer a call, hear the guidance, and speak back from his
            wrist.
          </p>
          <ol className={styles.steps}>
            <li>
              <span>01</span>
              <div>
                <h3>Pair the watch with his phone.</h3>
                <p>
                  A family member enables Bluetooth call audio once. The phone
                  stays nearby and handles the call connection, GPS, and
                  internet.
                </p>
              </div>
            </li>
            <li>
              <span>02</span>
              <div>
                <h3>When it rings, tap Answer.</h3>
                <p>
                  Raasta calls Papa’s phone. The paired watch shows its usual
                  incoming-call screen. He taps the green answer control.
                </p>
              </div>
            </li>
            <li>
              <span>03</span>
              <div>
                <h3>Listen, then speak on his wrist.</h3>
                <p>
                  He hears a family greeting when configured, followed by Hindi
                  guidance. When prompted, he replies through the watch’s
                  built-in microphone.
                </p>
              </div>
            </li>
          </ol>
          <div className={styles.saathi}>
            <span>
              <Icon name="mic" size={21} />
            </span>
            <div>
              <strong>He can ask for a call, too.</strong>
              <p>
                Open Saathi on his phone and tap “Mujhe call karo”. Answer on
                the watch, wait for the prompt, and ask a question from the
                family’s Memory Book.
              </p>
              <Link href="/saathi/">
                Meet Saathi <Icon name="arrow" size={15} />
              </Link>
            </div>
          </div>
        </div>
        <div className={styles.preview}>
          <div className={styles.previewLabel}>
            <strong>
              <Icon name="watch" size={19} /> This watch is interactive. Play
              with it!
            </strong>
            <span>Tap the buttons on its screen, just as Papa would.</span>
          </div>
          <div className={styles.deviceStage}>
            <span className={styles.orbit} aria-hidden="true" />
            <span className={styles.orbitOuter} aria-hidden="true" />
            <div className={styles.strap} aria-hidden="true" />
            {phase === "ringing" && (
              <span className={styles.ripples} aria-hidden="true">
                <i />
                <i />
              </span>
            )}
            <div
              className={`${styles.watch} ${phase === "ringing" ? styles.watchRinging : ""}`}
            >
              <div className={styles.screen} data-phase={phase}>
                <div className={styles.screenTop}>
                  <span>Preview</span>
                  <Icon name="bluetooth" size={12} />
                  <span aria-hidden="true" className={styles.battery} />
                </div>
                <span className={styles.callType}>
                  {phase === "ringing"
                    ? "INCOMING CALL"
                    : phase === "declined"
                      ? "CALL DECLINED"
                      : phase === "ended"
                        ? "CALL ENDED"
                        : "CALL CONNECTED"}
                </span>
                <div
                  className={`${styles.callerIcon} ${phase === "ringing" ? styles.ringing : ""}`}
                >
                  <Icon
                    name={
                      finished ? "phone" : phase === "replied" ? "mic" : "heart"
                    }
                    size={27}
                  />
                </div>
                <strong className={styles.caller}>Raasta</strong>
                <span className={styles.callerDetail}>
                  Example saved contact
                </span>
                <div className={styles.screenMessage}>
                  {phase === "ringing" ? (
                    <p>
                      A familiar voice
                      <br />
                      is calling.
                    </p>
                  ) : phase === "connected" ? (
                    <>
                      <small>EXAMPLE GUIDANCE</small>
                      <p lang="hi">
                        “Papa, yahin rukiye.
                        <br />
                        Hum madad kar rahe hain.”
                      </p>
                    </>
                  ) : phase === "replied" ? (
                    <>
                      <small>EXAMPLE REPLY</small>
                      <p lang="hi">
                        “Haan, main
                        <br />
                        yahin hoon.”
                      </p>
                    </>
                  ) : (
                    <p>
                      {phase === "declined" ? "Not answered" : "Call finished"}
                      <small>The alert stays open.</small>
                    </p>
                  )}
                </div>
                <div className={styles.controls}>
                  <button
                    type="button"
                    className={styles.answer}
                    aria-label={
                      phase === "ringing"
                        ? "Answer demo call"
                        : phase === "connected"
                          ? "Show example watch reply"
                          : "Replay watch demo"
                    }
                    onClick={() =>
                      setPhase(
                        phase === "ringing"
                          ? "connected"
                          : phase === "connected"
                            ? "replied"
                            : "ringing",
                      )
                    }
                  >
                    <span className={TAP_HINTS[phase] ? styles.tapMe : ""}>
                      <Icon
                        name={
                          phase === "ringing"
                            ? "phone"
                            : phase === "connected"
                              ? "mic"
                              : "arrow"
                        }
                        size={21}
                      />
                    </span>
                    {phase === "ringing"
                      ? "Answer"
                      : phase === "connected"
                        ? "Try reply"
                        : "Replay"}
                  </button>
                  <button
                    type="button"
                    className={styles.decline}
                    aria-label={
                      phase === "ringing"
                        ? "Decline demo call"
                        : "End demo call"
                    }
                    disabled={finished}
                    onClick={() =>
                      setPhase(phase === "ringing" ? "declined" : "ended")
                    }
                  >
                    <span>
                      <Icon name="phone" size={21} />
                    </span>
                    {phase === "ringing"
                      ? "Decline"
                      : finished
                        ? "Ended"
                        : "End call"}
                  </button>
                </div>
              </div>
            </div>
            {TAP_HINTS[phase] && (
              <span className={styles.tapHint} aria-hidden="true">
                {TAP_HINTS[phase]}
              </span>
            )}
            <span className={styles.watchSideNote}>
              <Icon name="bluetooth" size={15} /> Paired to his phone
            </span>
          </div>
          <div
            className={styles.previewSteps}
            aria-label="Watch call preview progress"
          >
            {["Ring", "Listen", "Reply"].map((label, index) => (
              <span
                key={label}
                className={index === step ? styles.currentStep : ""}
              >
                <i />
                {label}
              </span>
            ))}
          </div>
          <p className={styles.caption} role="status">
            {CAPTIONS[phase]}
          </p>
          <button
            type="button"
            className={styles.restart}
            onClick={() => setPhase("ringing")}
          >
            Restart preview <Icon name="arrow" size={13} />
          </button>
        </div>
        <div
          className={styles.connection}
          aria-label="How the call reaches the watch"
        >
          <span>
            <Icon name="heart" size={17} />
            <strong>Raasta calls</strong>
          </span>
          <Icon name="arrow" size={17} />
          <span>
            <Icon name="phone" size={17} />
            <strong>His phone connects</strong>
          </span>
          <Icon name="bluetooth" size={17} />
          <span>
            <Icon name="watch" size={17} />
            <strong>His watch speaks</strong>
          </span>
        </div>
        <div className={styles.notes}>
          <p>
            <Icon name="shield" size={17} />
            <span>
              <strong>A reply is reassurance, not proof of home.</strong> “I’m
              okay” is logged; it does not close an alert. GPS-confirmed home
              entry or an authorised family-admin closure is still required.
            </span>
          </p>
          <p>
            <Icon name="bluetooth" size={17} />
            <span>
              Use a Bluetooth-calling watch with a speaker and microphone, such
              as compatible Fire-Boltt models. Keep the phone within Bluetooth
              range with call audio enabled. This uses the watch’s normal call
              screen; controls vary by model.{" "}
              <a
                href="https://www.fireboltt.com/blogs/news/smart-watch-with-calling"
                target="_blank"
                rel="noreferrer"
              >
                About Bluetooth calling <Icon name="arrow" size={12} />
              </a>
            </span>
          </p>
        </div>
      </div>
    </section>
  );
}
