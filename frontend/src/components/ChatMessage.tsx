// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

import { CardCalcSummary, CategoryResult, TransferOption } from "@/lib/api";
import RecommendationCard from "@/components/RecommendationCard";
import MonthlyAllocationTable from "@/components/MonthlyAllocationTable";
import MarkdownText from "@/components/MarkdownText";

export type Feedback = "thumbs_up" | "thumbs_down" | null;

export type ChatMessageData =
  | { id: number; kind: "user"; text: string }
  | { id: number; kind: "text"; text: string; logId?: number | null; feedback?: Feedback }
  | { id: number; kind: "clarify"; text: string; chipOptions?: { label: string; value: string }[] }
  | { id: number; kind: "approval"; text: string; status: "requested" | "confirmed" | "cancelled"; resolvedText?: string }
  | {
      id: number;
      kind: "rec";
      recommended: CardCalcSummary;
      alternatives: CardCalcSummary[];
      spendAmount?: number | null;
      spendCategory?: string | null;
      pointValueInr?: number | null;
      logId?: number | null;
      feedback?: Feedback;
    }
  | { id: number; kind: "alloc"; text: string; results: CategoryResult[]; logId?: number | null; feedback?: Feedback }
  | { id: number; kind: "transfer"; options: TransferOption[]; logId?: number | null; feedback?: Feedback };

function formatInr(n: number | null) {
  if (n == null) return "—";
  return `₹${Math.round(n).toLocaleString("en-IN")}`;
}

function FeedbackBar({
  logId,
  feedback,
  onFeedback,
}: {
  logId?: number | null;
  feedback?: Feedback;
  onFeedback?: (feedback: "thumbs_up" | "thumbs_down") => void;
}) {
  if (logId == null) return null;
  return (
    <div className="mt-2 flex gap-2" style={{ borderTop: "1px solid var(--color-divider)", paddingTop: "6px" }}>
      <button
        onClick={() => onFeedback?.("thumbs_up")}
        className="btn btn-ghost"
        style={{ padding: "2px 6px", fontSize: "12px", background: feedback === "thumbs_up" ? "var(--color-accent-100)" : "transparent" }}
        aria-label="Thumbs up"
      >
        👍
      </button>
      <button
        onClick={() => onFeedback?.("thumbs_down")}
        className="btn btn-ghost"
        style={{ padding: "2px 6px", fontSize: "12px", background: feedback === "thumbs_down" ? "var(--color-accent-2-100)" : "transparent" }}
        aria-label="Thumbs down"
      >
        👎
      </button>
    </div>
  );
}

export default function ChatMessage({
  message,
  onFeedback,
  onPickChip,
}: {
  message: ChatMessageData;
  onFeedback?: (feedback: "thumbs_up" | "thumbs_down") => void;
  onPickChip?: (value: string) => void;
}) {
  if (message.kind === "user") {
    return (
      <div style={{ alignSelf: "flex-end", maxWidth: "70%" }}>
        <div className="card" style={{ background: "var(--color-accent-100)", padding: "var(--space-2) var(--space-3)" }}>
          <p style={{ margin: 0, fontSize: "14.5px", fontWeight: 600 }}>{message.text}</p>
        </div>
      </div>
    );
  }

  if (message.kind === "text") {
    return (
      <div style={{ alignSelf: "flex-start", maxWidth: "80%" }}>
        <div className="card-kicker" style={{ marginBottom: "4px" }}>
          Assistant
        </div>
        <MarkdownText text={message.text} />
        <FeedbackBar logId={message.logId} feedback={message.feedback} onFeedback={onFeedback} />
      </div>
    );
  }

  if (message.kind === "clarify") {
    return (
      <div style={{ alignSelf: "flex-start", maxWidth: "82%", display: "flex", flexDirection: "column", gap: "var(--space-2)" }}>
        <div className="card-kicker" style={{ marginBottom: "2px" }}>
          Assistant
        </div>
        <p style={{ margin: 0, fontSize: "14.5px", lineHeight: 1.6 }}>{message.text}</p>
        {message.chipOptions && message.chipOptions.length > 0 && (
          <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap", marginTop: "2px" }}>
            {message.chipOptions.map((opt) => (
              <button key={opt.value} className="btn btn-secondary" onClick={() => onPickChip?.(opt.value)}>
                {opt.label}
              </button>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (message.kind === "approval") {
    return (
      <div style={{ alignSelf: "flex-start", maxWidth: "82%" }}>
        <span className="tag tag-accent-2">Approval {message.status}</span>
        <p style={{ margin: "6px 0 0", fontSize: "14px", lineHeight: 1.6 }}>{message.text}</p>
        {message.resolvedText && (
          <p className="text-muted" style={{ fontSize: "12.5px", marginTop: "4px", fontWeight: 600 }}>
            {message.resolvedText}
          </p>
        )}
      </div>
    );
  }

  if (message.kind === "rec") {
    return (
      <div style={{ alignSelf: "flex-start" }}>
        <RecommendationCard
          recommended={message.recommended}
          alternatives={message.alternatives}
          spendAmount={message.spendAmount}
          spendCategory={message.spendCategory}
          pointValueInr={message.pointValueInr}
        />
        <FeedbackBar logId={message.logId} feedback={message.feedback} onFeedback={onFeedback} />
      </div>
    );
  }

  if (message.kind === "alloc") {
    return (
      <div style={{ alignSelf: "flex-start" }}>
        <MonthlyAllocationTable text={message.text} results={message.results} />
        <FeedbackBar logId={message.logId} feedback={message.feedback} onFeedback={onFeedback} />
      </div>
    );
  }

  // transfer
  return (
    <div style={{ alignSelf: "flex-start" }}>
      <div className="card elev-sm" style={{ maxWidth: "94%", width: "660px", padding: "var(--space-4)" }}>
        <div className="card-kicker">Transfer options</div>
        <table className="table" style={{ marginTop: "var(--space-1)" }}>
          <thead>
            <tr>
              <th>Route</th>
              <th>Ratio</th>
              <th style={{ textAlign: "right" }}>Est. value</th>
              <th>Notes</th>
            </tr>
          </thead>
          <tbody>
            {message.options.map((opt) => (
              <tr key={opt.partner_name}>
                <td style={{ fontWeight: 600 }}>{opt.partner_name}</td>
                <td className="text-muted">{opt.transfer_ratio}</td>
                <td style={{ textAlign: "right", color: "var(--color-accent-700)", fontWeight: 600 }}>
                  {formatInr(opt.estimated_value_inr)}
                </td>
                <td className="text-muted">{opt.notes}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <FeedbackBar logId={message.logId} feedback={message.feedback} onFeedback={onFeedback} />
    </div>
  );
}
