// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

import { X } from "@phosphor-icons/react/dist/ssr";
import { QueryTrace } from "@/lib/api";

export default function TraceModal({
  trace,
  loading,
  onClose,
}: {
  trace: QueryTrace | null;
  loading: boolean;
  onClose: () => void;
}) {
  return (
    <div className="dialog-backdrop" onClick={onClose}>
      <div
        className="dialog"
        style={{ width: "min(900px, 100%)", maxHeight: "85vh", overflowY: "auto" }}
        onClick={(e) => e.stopPropagation()}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "var(--space-3)" }}>
          <div className="dialog-title" style={{ fontSize: "17px" }}>
            Query: &quot;{trace?.query_text ?? "…"}&quot;
          </div>
          <button className="btn btn-ghost" onClick={onClose} aria-label="Close" style={{ padding: "4px" }}>
            <X size={20} />
          </button>
        </div>

        {loading && (
          <div className="flex flex-col gap-2 mt-2">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="skeleton" style={{ height: 36, width: "100%" }} />
            ))}
          </div>
        )}

        {!loading && (
          <div
            className="grid-cols-1 md:grid-cols-[1.3fr_1fr]"
            style={{ display: "grid", gap: "var(--space-6)", alignItems: "start" }}
          >
            <div>
              <h6 style={{ color: "var(--color-accent-700)" }}>Pipeline trace</h6>
              {trace && trace.node_timings.length === 0 && (
                <p className="text-muted" style={{ fontSize: "13px" }}>
                  No per-node trace was recorded for this query (logged before tracing was added).
                </p>
              )}
              {trace?.node_timings.map((step, i) => (
                <div key={i} style={{ display: "flex", gap: "var(--space-2)", padding: "var(--space-2) 0", alignItems: "flex-start" }}>
                  <span style={{ color: "var(--color-accent)", fontSize: "19px", flex: "none", marginTop: "1px" }}>✓</span>
                  <div style={{ flex: 1 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", gap: "var(--space-2)" }}>
                      <span style={{ fontWeight: 600, fontSize: "14.5px" }}>{step.label}</span>
                      <span className="text-muted" style={{ fontSize: "12px", fontWeight: 600 }}>
                        {step.ms.toFixed(1)}ms
                      </span>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-3)" }}>
              <div>
                <h6 style={{ color: "var(--color-accent-700)" }}>Retrieved chunks</h6>
                {trace && trace.retrieved_evidence.length === 0 && (
                  <p className="text-muted" style={{ fontSize: "12.5px" }}>
                    No retrieval evidence recorded for this query.
                  </p>
                )}
                {trace?.retrieved_evidence.map((chunk, i) => (
                  <div key={i} className="card" style={{ marginBottom: "var(--space-2)", gap: "4px" }}>
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        fontSize: "11.5px",
                        fontWeight: 700,
                        color: "var(--color-accent-700)",
                      }}
                    >
                      <span>
                        {chunk.card_name} · p.{chunk.page_number ?? "?"}
                      </span>
                      <span>{chunk.distance.toFixed(3)}</span>
                    </div>
                    <p style={{ margin: 0, fontSize: "12.5px", lineHeight: 1.5 }}>{chunk.text}</p>
                  </div>
                ))}
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "var(--space-2)" }}>
                <div className="card" style={{ textAlign: "center" }}>
                  <div style={{ fontFamily: "var(--font-heading)", fontWeight: 700, fontSize: "24px", color: "var(--color-accent-700)" }}>
                    {trace?.token_usage ?? "—"}
                  </div>
                  <div className="text-muted" style={{ fontSize: "11px", fontWeight: 600, textTransform: "uppercase" }}>
                    Tokens used
                  </div>
                </div>
                <div className="card" style={{ textAlign: "center" }}>
                  <div style={{ fontFamily: "var(--font-heading)", fontWeight: 700, fontSize: "24px", color: "var(--color-accent-700)" }}>
                    {trace?.latency_ms != null ? `${(trace.latency_ms / 1000).toFixed(2)}s` : "—"}
                  </div>
                  <div className="text-muted" style={{ fontSize: "11px", fontWeight: 600, textTransform: "uppercase" }}>
                    Total latency
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
