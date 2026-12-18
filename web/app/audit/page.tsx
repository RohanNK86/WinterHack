"use client";

import FamilyShell from "@/components/FamilyShell";
import { Notice } from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { dateTimeIST } from "@/lib/format";
import { usePoll } from "@/lib/hooks";
import PageIntro from "@/components/PageIntro";
import Icon from "@/components/Icon";

export default function AuditPage() {
  return (
    <FamilyShell>
      <AuditContent />
    </FamilyShell>
  );
}

function AuditContent() {
  const audit = usePoll(() => api.audit(50), 15000);
  return (
    <>
      <PageIntro
        eyebrow="Trust, written down"
        title="Care with accountability."
        description="Who saw what, and why. Kisne kya dekha, aur kyon."
        icon="shield"
      />
      <div className="audit-highlights">
        {[
          {
            label: "Recent decisions",
            value: audit.data?.items.length,
            icon: "book" as const,
          },
          {
            label: "Access allowed",
            value: audit.data?.items.filter(
              (a) => a.decision.toUpperCase() === "ALLOW",
            ).length,
            icon: "check" as const,
          },
          {
            label: "Boundaries respected",
            value: audit.data?.items.filter(
              (a) => a.decision.toUpperCase() === "DENY",
            ).length,
            icon: "shield" as const,
          },
        ].map((item) => (
          <div key={item.label}>
            <span className="icon-tile">
              <Icon name={item.icon} size={22} />
            </span>
            <strong>{audit.error ? "—" : (item.value ?? "—")}</strong>
            <span>{item.label}</span>
          </div>
        ))}
      </div>
      <p className="text-muted">
        Every location view, page, close and Saathi tool call is checked by a
        written privacy rule (Cedar) and recorded here. Family admins only.
      </p>
      {audit.error ? (
        <Notice tone="error">{errorText(audit.error)}</Notice>
      ) : null}
      <section className="card audit-records">
        <div className="audit-records-heading">
          <div>
            <span className="eyebrow">The privacy journal</span>
            <h2>Every decision has a reason.</h2>
          </div>
          <span>Latest 50 records</span>
        </div>
        <div
          className="audit-table-scroll"
          tabIndex={0}
          role="region"
          aria-label="Privacy decisions, scroll horizontally on small screens"
        >
          <table className="w-full text-left">
            <caption className="sr-only">
              Recent access decisions for Papa
            </caption>
            <thead className="border-b border-line text-sm text-muted">
              <tr>
                <th className="px-4 py-3 font-medium">When</th>
                <th className="px-4 py-3 font-medium">Who</th>
                <th className="px-4 py-3 font-medium">Asked to</th>
                <th className="px-4 py-3 font-medium">Decision</th>
                <th className="px-4 py-3 font-medium">Rule</th>
                <th className="px-4 py-3 font-medium">Why</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {audit.loading && !audit.data && (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-muted">
                    Opening the privacy journal…
                  </td>
                </tr>
              )}
              {(audit.data?.items ?? []).map((a, i) => (
                <tr key={`${a.at}-${i}`}>
                  <td className="whitespace-nowrap px-4 py-3">
                    {dateTimeIST(a.at)}
                  </td>
                  <td className="px-4 py-3">{a.principal}</td>
                  <td className="px-4 py-3">{a.action}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-sm font-semibold ${
                        a.decision.toUpperCase() === "ALLOW"
                          ? "bg-leaf-soft text-leaf"
                          : "bg-alert-soft text-alert"
                      }`}
                    >
                      {a.decision}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <code className="text-sm">{a.policy || "—"}</code>
                  </td>
                  <td className="px-4 py-3">{a.reason || "—"}</td>
                </tr>
              ))}
              {audit.data && audit.data.items.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-muted">
                    No decisions recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
