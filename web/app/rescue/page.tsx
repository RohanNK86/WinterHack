"use client";

import { useState } from "react";
import FamilyShell from "@/components/FamilyShell";
import MapView from "@/components/MapView";
import { Banner112, Bi, Ladder, Notice, Timeline } from "@/components/ui";
import { api, ApiError, errorText } from "@/lib/api";
import { isAdmin } from "@/lib/auth";
import { config } from "@/lib/config";
import { metres, timeIST } from "@/lib/format";
import { useMockScenario, usePoll, useUser } from "@/lib/hooks";
import { setMockScenario } from "@/lib/mocks";
import type { ElderLocation, Incident } from "@/lib/types";
import PageIntro from "@/components/PageIntro";
import Icon from "@/components/Icon";

export default function RescuePage() {
  return (
    <FamilyShell>
      <RescueContent />
    </FamilyShell>
  );
}

function RescueContent() {
  const scenario = useMockScenario();
  const status = usePoll(() => api.elderStatus(), 5000, [scenario]);
  const incident = status.data?.incident ?? null;
  // A 403 here is an answer, not a failure (Cedar said no); LocationCard shows it calmly.
  const location = usePoll<ElderLocation>(() => api.elderLocation(), 10000, [
    scenario,
  ]);

  return (
    <>
      <PageIntro
        eyebrow="When a little help matters"
        title="Let’s bring him home."
        description="Your next steps, the people helping, and the route back."
        icon="heart"
      />
      <Banner112 />
      {config.useMocks && <ScenarioToggle />}

      <section
        className={`card rescue-summary space-y-4 ${incident ? "has-incident" : ""}`}
      >
        <span className="rescue-summary-label">
          <Icon name={incident ? "bell" : "shield"} size={18} />
          {status.data
            ? incident
              ? "Your circle is reaching out"
              : "Room for an ordinary evening"
            : "Checking Papa’s status"}
        </span>
        <h2 className="text-3xl font-bold">
          {incident ? (
            <Bi en="Papa is not home yet" hi="Papa abhi ghar nahi pahunche" />
          ) : (
            <Bi
              en={
                status.data
                  ? "No alert right now"
                  : "Getting the latest update…"
              }
              hi={status.data ? "Abhi koi alert nahi" : "Ek pal…"}
            />
          )}
        </h2>
        {status.error ? (
          <Notice tone="error">
            Could not load the alert: {errorText(status.error)}
          </Notice>
        ) : null}
        {incident ? (
          <>
            <p className="text-muted">
              Alert opened {timeIST(incident.opened_at)}. It closes only when
              his phone&apos;s GPS confirms he is home, or an authorised family
              admin records a closure reason.
            </p>
            <Ladder stage={incident.stage} />
            {incident.notified && incident.notified.length > 0 && (
              <p className="text-sm text-muted">
                Reached so far: {incident.notified.join(", ")}
              </p>
            )}
          </>
        ) : (
          status.data && (
            <p className="text-muted">
              Raasta will call you here if Papa needs help on his walk.
            </p>
          )
        )}
      </section>

      <LocationCard loc={location.data} error={location.error} />

      {incident && (
        <Actions incident={incident} onDone={() => status.refresh()} />
      )}

      {incident && (
        <section className="card">
          <h2 className="mb-3 text-xl font-semibold">
            <Bi en="What has happened" hi="Ab tak kya hua" />
          </h2>
          <Timeline items={incident.timeline} />
        </section>
      )}
    </>
  );
}

function ScenarioToggle() {
  const s = useMockScenario();
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <span className="text-muted">Demo data:</span>
      {(["home", "alert"] as const).map((v) => (
        <button
          key={v}
          className={`btn min-h-0 px-3 py-1 ${s === v ? "btn-primary" : "btn-quiet"}`}
          onClick={() => setMockScenario(v)}
        >
          {v === "home" ? "Papa at home" : "Papa lost at dusk"}
        </button>
      ))}
    </div>
  );
}

function LocationCard({
  loc,
  error,
}: {
  loc: ElderLocation | null;
  error: unknown;
}) {
  if (error instanceof ApiError && error.status === 403) {
    return (
      <section className="card privacy-scene">
        <div className="privacy-scene-art" aria-hidden="true">
          <span />
          <span />
          <div>
            <Icon name="shield" size={38} />
          </div>
        </div>
        <div>
          <span className="eyebrow">A little space is a good thing</span>
          <h2 className="mt-3 text-xl font-semibold">
            {error.body.reason ?? "Live location is private."}
          </h2>
          <p className="mt-1 text-muted" lang="hi">
            Papa ki jagah abhi nijee hai.
          </p>
          <p className="mt-2 text-sm text-muted">
            The map opens only during an alert that has reached you. An ordinary
            walk stays his own.
          </p>
          <span className="privacy-scene-label">
            <Icon name="check" size={14} />
            Privacy rule applied
          </span>
        </div>
      </section>
    );
  }
  if (error) {
    return (
      <Notice
        tone={
          error instanceof ApiError && error.status === 409 ? "warn" : "error"
        }
      >
        Live location: {errorText(error)}
      </Notice>
    );
  }
  if (!loc)
    return (
      <div className="card text-muted">
        Checking whether you can see Papa&apos;s location…
      </div>
    );
  const route = loc.route_home?.geometry ?? null;
  const home = route && route.length ? route[route.length - 1] : undefined;
  return (
    <section className="card space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-xl font-semibold">
          <Bi en={`Near ${loc.place}`} hi={`${loc.place} ke paas`} />
        </h2>
        <span className="text-sm text-muted">
          GPS {timeIST(loc.at)} · ±{loc.accuracy_m} m
        </span>
      </div>
      <MapView
        papa={[loc.lon, loc.lat]}
        routeHome={route}
        home={home}
        className="h-96"
        label="Papa's live location and the walking route home"
      />
      <p>
        {metres(loc.heading_from_home_m)} from home.
        {loc.route_home && (
          <>
            {" "}
            Walking route home: {metres(loc.route_home.distance_m)}, about{" "}
            {Math.round(loc.route_home.duration_min)} min.
          </>
        )}
      </p>
      <div className="flex flex-wrap gap-3">
        <a
          className="btn btn-quiet"
          href={`https://www.google.com/maps/dir/?api=1&destination=${loc.lat},${loc.lon}&travelmode=walking`}
          target="_blank"
          rel="noreferrer"
        >
          Directions to Papa
        </a>
      </div>
      <p className="text-xs text-muted">
        Shown because of the rule {loc.policy}. Every view is recorded.
      </p>
    </section>
  );
}

function here(): Promise<GeolocationPosition> {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation)
      reject(new Error("This browser cannot share your location."));
    else
      navigator.geolocation.getCurrentPosition(
        resolve,
        () =>
          reject(
            new Error(
              "Please allow location so Raasta can check you are with Papa.",
            ),
          ),
        {
          enableHighAccuracy: true,
          timeout: 15000,
        },
      );
  });
}

function Actions({
  incident,
  onDone,
}: {
  incident: Incident;
  onDone: () => void;
}) {
  const user = useUser();
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{
    tone: "ok" | "error" | "warn";
    text: string;
  } | null>(null);
  const [reason, setReason] = useState("");
  const [showClose, setShowClose] = useState(false);

  async function run(name: string, fn: () => Promise<unknown>, ok: string) {
    setBusy(name);
    setMsg(null);
    try {
      await fn();
      setMsg({ tone: "ok", text: ok });
      onDone();
    } catch (e) {
      const policy =
        e instanceof ApiError && e.body.policy
          ? ` (rule: ${e.body.policy})`
          : "";
      setMsg({
        tone: e instanceof ApiError && e.status === 403 ? "warn" : "error",
        text: errorText(e) + policy,
      });
    }
    setBusy(null);
  }

  return (
    <section className="card space-y-4">
      <h2 className="text-xl font-semibold">
        <Bi en="Can you help?" hi="Kya aap madad kar sakte hain?" />
      </h2>
      <div className="grid gap-3 sm:grid-cols-3">
        <button
          className="btn btn-primary"
          disabled={!!busy}
          onClick={() =>
            run(
              "accept",
              () => api.respond(incident.incident_id, "ACCEPT"),
              "Thank you. The others are told you are on the way.",
            )
          }
        >
          <Bi en="I'm on my way" hi="Main aa raha/rahi hoon" />
        </button>
        <button
          className="btn btn-quiet"
          disabled={!!busy}
          onClick={() =>
            run(
              "decline",
              () => api.respond(incident.incident_id, "DECLINE"),
              "Okay. Raasta is calling the next person now.",
            )
          }
        >
          <Bi en="I can't go" hi="Main nahi aa sakta/sakti" />
        </button>
        <button
          className="btn btn-leaf"
          disabled={!!busy}
          onClick={() =>
            run(
              "with",
              async () => {
                const p = await here();
                return api.withResponder(
                  incident.incident_id,
                  p.coords.latitude,
                  p.coords.longitude,
                );
              },
              "You are with Papa. The calls stop. The alert closes when his GPS shows he is home.",
            )
          }
        >
          <Bi en="I'm with Papa" hi="Main Papa ke saath hoon" />
        </button>
      </div>
      <p className="text-sm text-muted">
        &quot;I&apos;m with Papa&quot; works only when your phone is within 50 m
        of him. It stops the calls but does not close the alert.
      </p>

      {isAdmin(user ?? null) && (
        <div className="border-t border-line pt-4">
          {!showClose ? (
            <button
              className="text-sm underline"
              onClick={() => setShowClose(true)}
            >
              Close this alert with a reason (family admin)
            </button>
          ) : (
            <form
              className="space-y-2"
              onSubmit={(e) => {
                e.preventDefault();
                run(
                  "close",
                  () => api.adminClose(incident.incident_id, reason.trim()),
                  "Alert closed. Your reason is saved in the record.",
                );
              }}
            >
              <label className="block">
                <Bi
                  en="Why are you closing it?"
                  hi="Band kyon kar rahe hain?"
                />
                <textarea
                  className="field mt-1"
                  rows={2}
                  maxLength={2000}
                  required
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="Rohit took Papa to Civil Hospital for a check-up; he is safe."
                />
              </label>
              <p className="text-sm text-muted">
                Allowed only after someone has marked &quot;I&apos;m with
                Papa&quot;. The reason is kept in the audit record.
              </p>
              <button
                className="btn btn-alert"
                disabled={!!busy || !reason.trim()}
              >
                Close alert
              </button>
            </form>
          )}
        </div>
      )}
      {msg && <Notice tone={msg.tone}>{msg.text}</Notice>}
    </section>
  );
}
