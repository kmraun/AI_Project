// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

import { useState } from "react";
import { CardCalcSummary } from "@/lib/api";

function formatInr(n: number) {
  return `₹${Math.round(n).toLocaleString("en-IN")}`;
}

function confidenceFromReturn(alternatives: CardCalcSummary[], recommended: CardCalcSummary): string {
  if (alternatives.length === 0) return "High";
  const nextBest = alternatives[0];
  const gap = recommended.reward_value_inr - nextBest.reward_value_inr;
  const margin = recommended.reward_value_inr > 0 ? gap / recommended.reward_value_inr : 0;
  if (margin > 0.3) return "High";
  if (margin > 0.1) return "Medium–High";
  return "Medium";
}

type Section = "calc" | "rules" | "caps" | "assumptions" | "alt";

export default function RecommendationCard({
  recommended,
  alternatives,
  spendAmount,
  spendCategory,
  pointValueInr,
}: {
  recommended: CardCalcSummary;
  alternatives: CardCalcSummary[];
  spendAmount?: number | null;
  spendCategory?: string | null;
  pointValueInr?: number | null;
}) {
  const [open, setOpen] = useState<Record<Section, boolean>>({
    calc: false,
    rules: false,
    caps: false,
    assumptions: false,
    alt: false,
  });
  const toggle = (s: Section) => setOpen((prev) => ({ ...prev, [s]: !prev[s] }));
  const arrow = (s: Section) => (open[s] ? "−" : "+");

  const confidence = confidenceFromReturn(alternatives, recommended);

  return (
    <div className="card elev-sm" style={{ maxWidth: "92%", width: "640px", padding: "var(--space-4)" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "var(--space-3)" }}>
        <div>
          <div className="card-kicker">Recommended card</div>
          <div className="card-title" style={{ fontSize: "22px" }}>
            {recommended.card_name}
          </div>
        </div>
        <div style={{ textAlign: "right", flex: "0 0 auto" }}>
          <div
            style={{
              fontFamily: "var(--font-heading)",
              fontWeight: 700,
              fontSize: "24px",
              color: "var(--color-accent-700)",
            }}
          >
            {formatInr(recommended.reward_value_inr)}
          </div>
          <div className="text-muted" style={{ fontSize: "11.5px" }}>
            {recommended.effective_return_pct.toFixed(1)}% effective return
          </div>
        </div>
      </div>

      <div style={{ marginTop: "var(--space-2)" }}>
        <span className="tag tag-accent">Confidence: {confidence}</span>
      </div>

      <div style={{ marginTop: "var(--space-3)" }}>
        <button className="btn btn-ghost" style={{ paddingInline: 0 }} onClick={() => toggle("calc")}>
          {arrow("calc")} Calculation
        </button>
        {open.calc && (
          <div style={{ padding: "var(--space-2) 0 var(--space-1) var(--space-2)", display: "flex", flexDirection: "column", gap: "6px" }}>
            {spendAmount != null && (
              <Row label="Spend amount" value={formatInr(spendAmount)} />
            )}
            {spendCategory && <Row label="Spend category" value={spendCategory} />}
            <Row label="Reward rate" value={`${recommended.raw_points_or_percent} ${recommended.reward_unit}`} />
            {pointValueInr != null && <Row label="Assumed point value" value={`₹${pointValueInr.toFixed(2)}`} />}
            <Row label="Estimated reward value" value={formatInr(recommended.reward_value_inr)} />
          </div>
        )}

        <button className="btn btn-ghost" style={{ paddingInline: 0, marginTop: "var(--space-1)" }} onClick={() => toggle("rules")}>
          {arrow("rules")} Rule cited
        </button>
        {open.rules && (
          <div style={{ padding: "var(--space-2) 0 var(--space-1) var(--space-2)" }}>
            {recommended.citations.length === 0 && (
              <p className="text-muted" style={{ margin: 0, fontSize: "13px" }}>
                No citation was retrieved for this rule.
              </p>
            )}
            {recommended.citations.map((c, i) => {
              const match = c.match(/^(.*?) p\.(\d+): (.*)$/);
              return (
                <p key={i} style={{ margin: "0 0 6px", fontSize: "13.5px", fontStyle: "italic", lineHeight: 1.6 }}>
                  {match ? (
                    <>
                      &quot;{match[3]}&quot;
                      <span className="text-muted" style={{ display: "block", fontSize: "11.5px", marginTop: "4px", fontStyle: "normal" }}>
                        Source: {match[1]}, p.{match[2]}
                      </span>
                    </>
                  ) : (
                    c
                  )}
                </p>
              );
            })}
          </div>
        )}

        <button className="btn btn-ghost" style={{ paddingInline: 0, marginTop: "var(--space-1)" }} onClick={() => toggle("caps")}>
          {arrow("caps")} Caps &amp; exclusions
        </button>
        {open.caps && (
          <div style={{ padding: "var(--space-2) 0 var(--space-1) var(--space-2)", display: "flex", flexDirection: "column", gap: "5px" }}>
            <p style={{ margin: 0, fontSize: "13px", lineHeight: 1.5 }}>
              — {recommended.cap_applied
                ? `Monthly/annual cap of ${recommended.cap_value} applied to this reward.`
                : "No cap was triggered by this transaction based on retrieved terms."}
            </p>
            {recommended.milestone_condition && (
              <p style={{ margin: 0, fontSize: "13px", lineHeight: 1.5 }}>— Milestone condition: {recommended.milestone_condition}</p>
            )}
          </div>
        )}

        <button className="btn btn-ghost" style={{ paddingInline: 0, marginTop: "var(--space-1)" }} onClick={() => toggle("assumptions")}>
          {arrow("assumptions")} Assumptions
        </button>
        {open.assumptions && (
          <div style={{ padding: "var(--space-2) 0 var(--space-1) var(--space-2)", display: "flex", flexDirection: "column", gap: "5px" }}>
            <p style={{ margin: 0, fontSize: "13px", lineHeight: 1.5 }}>
              — Each reward point/mile is valued at ₹{(pointValueInr ?? 1).toFixed(2)} for this comparison.
            </p>
            {recommended.effective_date && (
              <p style={{ margin: 0, fontSize: "13px", lineHeight: 1.5 }}>
                — Reward terms effective as of {recommended.effective_date}.
              </p>
            )}
          </div>
        )}

        <button className="btn btn-ghost" style={{ paddingInline: 0, marginTop: "var(--space-1)" }} onClick={() => toggle("alt")}>
          {arrow("alt")} Alternatives
        </button>
        {open.alt && (
          <table className="table" style={{ marginTop: "var(--space-1)" }}>
            <tbody>
              {alternatives.length === 0 && (
                <tr>
                  <td className="text-muted">No other eligible cards were retrieved.</td>
                </tr>
              )}
              {alternatives.map((alt) => (
                <tr key={alt.card_name}>
                  <td style={{ fontWeight: 600 }}>{alt.card_name}</td>
                  <td className="text-muted">
                    {alt.excluded ? alt.reward_unit : `${alt.raw_points_or_percent} ${alt.reward_unit}`}
                  </td>
                  <td style={{ textAlign: "right", color: "var(--color-accent-700)", fontWeight: 600 }}>
                    {formatInr(alt.reward_value_inr)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      <p className="text-muted" style={{ fontSize: "11.5px", margin: "var(--space-3) 0 0" }}>
        Verify current terms with the issuer before acting — reward rules change frequently.
      </p>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ fontSize: "13px", display: "flex", justifyContent: "space-between", maxWidth: "420px" }}>
      <span className="text-muted">{label}</span>
      <span style={{ fontWeight: 600 }}>{value}</span>
    </div>
  );
}
