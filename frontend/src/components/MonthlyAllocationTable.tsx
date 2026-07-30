// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

import { CategoryResult } from "@/lib/api";

function formatInr(n: number) {
  return `₹${Math.round(n).toLocaleString("en-IN")}`;
}

function bestCard(result: CategoryResult) {
  const eligible = result.card_results.filter((c) => !c.excluded);
  if (eligible.length === 0) return null;
  return eligible.reduce((best, c) => (c.reward_value_inr > best.reward_value_inr ? c : best));
}

export default function MonthlyAllocationTable({ text, results }: { text: string; results: CategoryResult[] }) {
  const excludedNotes = results
    .map((r) => ({ r, best: bestCard(r) }))
    .filter(({ r, best }) => !best || r.card_results.every((c) => c.excluded));

  return (
    <div className="card elev-sm" style={{ maxWidth: "94%", width: "660px", padding: "var(--space-4)" }}>
      <div className="card-kicker">Monthly allocation</div>
      <p style={{ margin: "var(--space-1) 0 var(--space-2)", fontSize: "14px" }}>{text}</p>
      <table className="table">
        <thead>
          <tr>
            <th>Category</th>
            <th>Spend</th>
            <th>Use card</th>
            <th style={{ textAlign: "right" }}>Est. value</th>
          </tr>
        </thead>
        <tbody>
          {results.map((r) => {
            const best = bestCard(r);
            return (
              <tr key={r.category}>
                <td style={{ fontWeight: 600 }}>{r.category}</td>
                <td className="text-muted">{formatInr(r.amount)}</td>
                <td style={{ color: "var(--color-accent-700)", fontWeight: 600 }}>
                  {best ? best.card_name : "None eligible"}
                </td>
                <td style={{ textAlign: "right", fontWeight: 600 }}>{best ? formatInr(best.reward_value_inr) : "₹0"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {excludedNotes.length > 0 && (
        <p className="text-muted" style={{ fontSize: "11.5px", margin: "var(--space-2) 0 0" }}>
          Some categories had no eligible accelerated card in the retrieved terms — base/no-reward card assumed
          instead.
        </p>
      )}
    </div>
  );
}
