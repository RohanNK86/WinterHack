"use client";

import FamilyShell from "@/components/FamilyShell";
import { Notice } from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { dateTimeIST } from "@/lib/format";
import { usePoll } from "@/lib/hooks";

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
      <div className="page-intro">
        <span className="eyebrow">Trust, written down</span>
        <h1>Care with accountability.</h1>
        <p lang="hi">Kisne kya dekha, aur kyon · Who saw what, and why.</p>
      </div>
      <p className="text-muted">
        Every location view, page, close and Saathi tool call is checked by a
        written privacy rule (Cedar) and recorded here. Family admins only.
      </p>
      {audit.error ? (
        <Notice tone="error">{errorText(audit.error)}</Notice>
      ) : null}
      <div className="card overflow-x-auto p-0">
        <table className="w-full text-left">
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
    </>
  );
}
