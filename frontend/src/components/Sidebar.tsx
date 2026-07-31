// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

import { useEffect, useState } from "react";
import { CaretDown, CaretUp, GearSix } from "@phosphor-icons/react/dist/ssr";
import { getCards, getHealth } from "@/lib/api";
import { useRole } from "@/components/RoleContext";

export default function Sidebar({
  pointValue,
  onPointValueChange,
  userId,
  onUserIdChange,
  onNewConversation,
}: {
  pointValue: number;
  onPointValueChange: (value: number) => void;
  userId: string;
  onUserIdChange: (value: string) => void;
  onNewConversation: () => void;
}) {
  const [cards, setCards] = useState<string[]>([]);
  const [apiStatus, setApiStatus] = useState<"checking" | "connected" | "error">("checking");
  const [tracingStatus, setTracingStatus] = useState<string>("");
  const [expanded, setExpanded] = useState(false);
  const { role } = useRole();

  useEffect(() => {
    getCards()
      .then((data) => setCards(data.cards))
      .catch(() => setCards([]));

    getHealth()
      .then((data) => {
        setApiStatus("connected");
        setTracingStatus(data.tracing);
      })
      .catch(() => setApiStatus("error"));
  }, []);

  return (
    <aside
      className="card w-full shrink-0 text-sm md:w-64 md:sticky md:top-4 md:self-start md:max-h-[calc(100vh-2rem)] md:overflow-y-auto"
      style={{ padding: "var(--space-4)" }}
    >
      <button
        onClick={() => setExpanded((v) => !v)}
        className="flex w-full items-center justify-between md:hidden"
        style={{ background: "transparent", border: "none", cursor: "pointer", color: "inherit", padding: 0 }}
      >
        <span className="card-title flex items-center gap-2" style={{ fontSize: "15px" }}>
          <GearSix weight="duotone" size={16} />
          Settings & info
        </span>
        {expanded ? <CaretUp size={16} /> : <CaretDown size={16} />}
      </button>

      <div className={`${expanded ? "flex" : "hidden"} flex-col gap-5 md:flex`} style={{ marginTop: expanded ? "var(--space-3)" : 0 }}>
        <div style={{ visibility: role === "admin" ? "visible" : "hidden" }}>
          <h2 className="card-title mb-2" style={{ fontSize: "15px" }}>
            Settings
          </h2>
          <div className="field">
            <label>Assumed point value (INR per point)</label>
            <input
              type="number"
              min={0.1}
              step={0.1}
              value={pointValue}
              onChange={(e) => onPointValueChange(Number(e.target.value))}
              className="input"
              tabIndex={role === "admin" ? 0 : -1}
            />
          </div>
        </div>

        <div className="field">
          <label>User ID (for memory/preferences)</label>
          <input type="text" value={userId} onChange={(e) => onUserIdChange(e.target.value)} className="input" />
        </div>

        <div>
          <h2 className="card-title mb-2" style={{ fontSize: "15px" }}>
            Cards in this demo
          </h2>
          <ul className="text-muted space-y-1">
            {cards.length === 0 && <li>Loading…</li>}
            {cards.map((card) => (
              <li key={card}>- {card}</li>
            ))}
          </ul>
        </div>

        <div className="text-xs">
          {apiStatus === "connected" && <p style={{ color: "var(--color-accent-700)" }}>🟢 API connected — {tracingStatus}</p>}
          {apiStatus === "error" && (
            <p style={{ color: "var(--color-accent-2-700)" }}>
              🔴 API not reachable. Start it with: <code>uvicorn backend.main:app --port 8000</code>
            </p>
          )}
          {apiStatus === "checking" && <p className="text-muted">Checking API…</p>}
        </div>

        <p className="tag tag-accent-2" style={{ display: "block", fontSize: "11.5px", lineHeight: 1.5 }}>
          ⚠️ Card terms used here are synthetic sample documents for development and testing — not real
          issuer terms. Do not use for real financial decisions.
        </p>

        <button onClick={onNewConversation} className="btn btn-secondary w-full">
          Start new conversation
        </button>
      </div>
    </aside>
  );
}
