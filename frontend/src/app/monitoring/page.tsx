// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

import { useEffect, useState } from "react";
import { RecommendationLog, QueryTrace, getMonitoringLogs, getQueryTrace } from "@/lib/api";
import TraceModal from "@/components/TraceModal";

function confTag(confidence: string | null) {
  if (!confidence) return "tag-outline";
  const c = confidence.toLowerCase();
  if (c.includes("high")) return "tag-accent";
  if (c.includes("low")) return "tag-accent-2";
  return "tag-outline";
}

export default function MonitoringPage() {
  const [logs, setLogs] = useState<RecommendationLog[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [trace, setTrace] = useState<QueryTrace | null>(null);
  const [traceLoading, setTraceLoading] = useState(false);

  async function loadLogs() {
    try {
      const data = await getMonitoringLogs(30);
      setLogs(data.logs);
      setError(null);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  useEffect(() => {
    loadLogs();
  }, []);

  useEffect(() => {
    if (selectedId == null) return;
    setTraceLoading(true);
    setTrace(null);
    getQueryTrace(selectedId)
      .then(setTrace)
      .catch(() => setTrace(null))
      .finally(() => setTraceLoading(false));
  }, [selectedId]);

  return (
    <div>
      <div className="mb-2 flex items-center justify-between">
        <div>
          <h3 style={{ marginBottom: "2px" }}>Trace &amp; Monitoring</h3>
          <p className="text-muted" style={{ fontSize: "13px" }}>
            Recent activity log — click a row to view its full pipeline trace and retrieved evidence.
          </p>
        </div>
        <button onClick={loadLogs} className="btn btn-secondary">
          Refresh
        </button>
      </div>

      {error && (
        <p className="tag tag-accent-2" style={{ display: "block", padding: "var(--space-2)", marginBottom: "var(--space-4)" }}>
          Could not load monitoring data: {error}
        </p>
      )}

      {logs === null && !error && (
        <div className="mt-4 flex flex-col gap-2">
          <div className="skeleton" style={{ height: 18, width: "60%" }} />
          <div className="skeleton" style={{ height: 60, width: "100%" }} />
          <div className="skeleton" style={{ height: 60, width: "100%" }} />
        </div>
      )}

      {logs && logs.length === 0 && (
        <p className="tag tag-outline" style={{ display: "block", padding: "var(--space-2)" }}>
          No recommendations logged yet — ask a question in the Chat tab first.
        </p>
      )}

      {logs && logs.length > 0 && (
        <div style={{ marginTop: "var(--space-4)" }}>
          <h6 style={{ color: "var(--color-accent-700)" }}>Recent queries</h6>
          <div style={{ overflowX: "auto" }}>
            <table className="table">
              <thead>
                <tr>
                  <th>User</th>
                  <th>Query</th>
                  <th>Card</th>
                  <th>Confidence</th>
                  <th>Latency</th>
                  <th>Tokens</th>
                  <th>Feedback</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((l) => (
                  <tr key={l.query_id} onClick={() => setSelectedId(l.query_id)} style={{ cursor: "pointer" }}>
                    <td className="text-muted">{l.user_id ?? "—"}</td>
                    <td style={{ maxWidth: "320px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }} title={l.query_text}>
                      {l.query_text}
                    </td>
                    <td style={{ color: "var(--color-accent-700)", fontWeight: 600 }}>{l.recommended_card ?? "—"}</td>
                    <td>
                      {l.confidence_score ? <span className={`tag ${confTag(l.confidence_score)}`}>{l.confidence_score}</span> : "—"}
                    </td>
                    <td className="text-muted">{l.latency_ms != null ? `${(l.latency_ms / 1000).toFixed(2)}s` : "—"}</td>
                    <td className="text-muted">{l.token_usage ?? "—"}</td>
                    <td>
                      {l.user_feedback === "thumbs_up" && "👍"}
                      {l.user_feedback === "thumbs_down" && "👎"}
                      {!l.user_feedback && "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {selectedId != null && <TraceModal trace={trace} loading={traceLoading} onClose={() => setSelectedId(null)} />}
    </div>
  );
}
