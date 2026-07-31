// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

import { useRef, useState, useEffect } from "react";
import { ArrowDown } from "@phosphor-icons/react/dist/ssr";
import Sidebar from "@/components/Sidebar";
import ChatMessage, { ChatMessageData } from "@/components/ChatMessage";
import ApprovalDialog from "@/components/ApprovalDialog";
import { useToast } from "@/components/ToastContext";
import { AgentResponse, CardCalcSummary, postFeedback, postQuery, postResume } from "@/lib/api";

let idCounter = 0;
function nextId() {
  idCounter += 1;
  return idCounter;
}

const GOAL_CHIPS = [
  { label: "Hotel stays", value: "hotel" },
  { label: "Flights", value: "flights" },
  { label: "Cashback", value: "cashback" },
  { label: "Luxury travel", value: "luxury_travel" },
];

const PROMPT_CHIPS = [
  "₹50,000 domestic flight — which card?",
  "Optimize my monthly category spend",
  "Transfer 40,000 points — hotel or airline?",
];

export default function ChatPage() {
  const [pointValue, setPointValue] = useState(1.0);
  const [userId, setUserId] = useState("demo_user");
  const [messages, setMessages] = useState<ChatMessageData[]>([]);
  const [threadId, setThreadId] = useState<string | null>(null);
  const [pendingKind, setPendingKind] = useState<string | null>(null);
  const [pendingApprovalId, setPendingApprovalId] = useState<number | null>(null);
  const [pendingApprovalText, setPendingApprovalText] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [isNearBottom, setIsNearBottom] = useState(true);
  const bottomRef = useRef<HTMLDivElement>(null);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const { showToast } = useToast();

  useEffect(() => {
    if (isNearBottom) {
      bottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, loading, isNearBottom]);

  function handleScroll() {
    const el = scrollContainerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    setIsNearBottom(distanceFromBottom < 120);
  }

  function scrollToBottom() {
    setIsNearBottom(true);
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }

  function handleNewConversation() {
    setMessages([]);
    setThreadId(null);
    setPendingKind(null);
    setPendingApprovalId(null);
    setPendingApprovalText(null);
    setInput("");
  }

  function applyResult(result: AgentResponse) {
    setThreadId(result.thread_id);

    if (result.awaiting_clarification) {
      const question = result.clarification_question ?? "Could you clarify?";
      const kind = result.clarification_kind ?? "missing_info";
      setPendingKind(kind);

      if (kind === "transfer_confirm") {
        const id = nextId();
        setPendingApprovalId(id);
        setPendingApprovalText(question);
        setMessages((prev) => [...prev, { id, kind: "approval", text: question, status: "requested" }]);
      } else if (kind === "transfer_goal") {
        setMessages((prev) => [
          ...prev,
          { id: nextId(), kind: "clarify", text: question, chipOptions: GOAL_CHIPS },
        ]);
      } else {
        setMessages((prev) => [...prev, { id: nextId(), kind: "clarify", text: question }]);
      }
      return;
    }

    setPendingKind(null);
    const logId = result.log_id ?? null;
    const answerId = nextId();
    setMessages((prev) => [
      ...prev,
      { id: answerId, kind: "text", text: result.final_answer ?? "(no answer generated)" },
    ]);

    if (result.intent === "single_transaction" || result.intent === "card_comparison") {
      const results = result.card_results ?? [];
      const recommended = results.find((c) => c.card_name === result.recommended_card) ?? results[0];
      if (recommended) {
        const alternatives: CardCalcSummary[] = results
          .filter((c) => c.card_name !== recommended.card_name)
          .sort((a, b) => b.reward_value_inr - a.reward_value_inr);
        setMessages((prev) => [
          ...prev,
          {
            id: nextId(),
            kind: "rec",
            recommended,
            alternatives,
            spendAmount: result.spend_amount,
            spendCategory: result.spend_category,
            pointValueInr: result.point_value_inr,
            logId,
          },
        ]);
      }
    } else if (result.intent === "monthly_optimization" && result.category_results) {
      setMessages((prev) => [
        ...prev,
        {
          id: nextId(),
          kind: "alloc",
          text: "Here's the retrieved rule-based allocation across your categories.",
          results: result.category_results!,
          logId,
        },
      ]);
    } else if (result.intent === "transfer_strategy" && result.transfer_options && result.transfer_options.length > 0) {
      setMessages((prev) => [...prev, { id: nextId(), kind: "transfer", options: result.transfer_options!, logId }]);
    }
  }

  async function runQuery(text: string) {
    setLoading(true);
    try {
      let result: AgentResponse;
      if (pendingKind && threadId) {
        result = await postResume({ thread_id: threadId, answer: text });
      } else {
        result = await postQuery({ query: text, point_value_inr: pointValue, user_id: userId });
      }
      applyResult(result);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { id: nextId(), kind: "text", text: `Something went wrong: ${(err as Error).message}` },
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text || loading || pendingKind === "transfer_confirm") return;
    setMessages((prev) => [...prev, { id: nextId(), kind: "user", text }]);
    setInput("");
    await runQuery(text);
  }

  async function handleChipPick(value: string, label: string) {
    if (loading) return;
    setMessages((prev) => [...prev, { id: nextId(), kind: "user", text: label }]);
    await runQuery(value);
  }

  async function handleConfirmTransfer() {
    if (!threadId || pendingApprovalId == null) return;
    const id = pendingApprovalId;
    setPendingApprovalId(null);
    setPendingApprovalText(null);
    setMessages((prev) =>
      prev.map((m) => (m.id === id && m.kind === "approval" ? { ...m, status: "confirmed", resolvedText: "Confirmed — calculating transfer routing." } : m))
    );
    await runQuery("yes");
  }

  function handleCancelTransfer() {
    if (pendingApprovalId == null) return;
    const id = pendingApprovalId;
    setPendingApprovalId(null);
    setPendingApprovalText(null);
    setMessages((prev) =>
      prev.map((m) => (m.id === id && m.kind === "approval" ? { ...m, status: "cancelled", resolvedText: "Cancelled — no transfer calculated." } : m))
    );
    // The thread is left paused at the approval interrupt; start a fresh
    // conversation rather than resuming, since resuming would compute the
    // transfer anyway (there is no "abandon this thread" endpoint).
    setThreadId(null);
    setPendingKind(null);
  }

  async function handleFeedback(index: number, feedback: "thumbs_up" | "thumbs_down") {
    const message = messages[index];
    if (!("logId" in message) || message.logId == null) return;
    try {
      await postFeedback({ query_id: message.logId, feedback });
      setMessages((prev) => prev.map((m, i) => (i === index ? { ...m, feedback } : m)));
      showToast(feedback === "thumbs_up" ? "Thanks for the feedback!" : "Thanks — we'll use this to improve.");
    } catch (err) {
      console.error("Feedback failed", err);
      showToast("Could not save feedback — please try again.");
    }
  }

  return (
    <div className="flex flex-col gap-6 md:flex-row md:flex-1 md:min-h-0">
      <Sidebar
        pointValue={pointValue}
        onPointValueChange={setPointValue}
        userId={userId}
        onUserIdChange={setUserId}
        onNewConversation={handleNewConversation}
      />

      <div className="relative flex flex-1 flex-col min-h-[70vh] md:min-h-0">
        <p className="text-muted mb-4" style={{ fontSize: "13px" }}>
          Grounded card recommendations — retrieved, calculated, explained.
        </p>

        <div
          ref={scrollContainerRef}
          onScroll={handleScroll}
          className="flex flex-1 min-h-0 flex-col gap-4 overflow-y-auto"
          style={{ paddingBottom: "var(--space-4)" }}
        >
          {messages.length === 0 && (
            <div style={{ alignSelf: "flex-start", maxWidth: "80%" }}>
              <div className="card-kicker" style={{ marginBottom: "4px" }}>
                Assistant
              </div>
              <p style={{ margin: 0, fontSize: "14.5px", lineHeight: 1.6 }}>
                Hi — I&apos;m your credit card rewards assistant. Tell me about a transaction, your monthly spend
                pattern, or a points transfer decision, and I&apos;ll ground the recommendation in the retrieved
                card terms.
              </p>
            </div>
          )}
          {messages.map((m, i) => (
            <ChatMessage
              key={m.id}
              message={m}
              onFeedback={(fb) => handleFeedback(i, fb)}
              onPickChip={(value) => {
                const label = m.kind === "clarify" ? m.chipOptions?.find((o) => o.value === value)?.label ?? value : value;
                handleChipPick(value, label);
              }}
            />
          ))}
          {loading && (
            <div style={{ alignSelf: "flex-start", display: "flex", gap: "5px", padding: "var(--space-2) 0" }}>
              {[0, 0.15, 0.3].map((delay) => (
                <div
                  key={delay}
                  style={{
                    width: 6,
                    height: 6,
                    borderRadius: "50%",
                    background: "var(--color-accent)",
                    animation: `dcBounce 1.2s infinite ease-in-out`,
                    animationDelay: `${delay}s`,
                  }}
                />
              ))}
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {!isNearBottom && messages.length > 0 && (
          <button
            onClick={scrollToBottom}
            aria-label="Scroll to latest message"
            className="btn btn-secondary elev-sm"
            style={{
              position: "absolute",
              bottom: "80px",
              right: "0",
              borderRadius: "50%",
              width: "36px",
              height: "36px",
              padding: 0,
            }}
          >
            <ArrowDown size={16} />
          </button>
        )}

        {messages.length === 0 && (
          <div style={{ padding: "0 0 var(--space-2)", display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
            {PROMPT_CHIPS.map((label) => (
              <button key={label} className="btn btn-secondary" onClick={() => handleChipPick(label, label)}>
                {label}
              </button>
            ))}
          </div>
        )}

        <form onSubmit={handleSubmit} className="flex gap-2" style={{ paddingTop: "var(--space-3)" }}>
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={pendingKind === "transfer_confirm"}
            placeholder="Ask about a transaction, spend pattern, or point transfer…"
            className="input"
            style={{ flex: 1 }}
          />
          <button type="submit" disabled={loading || !input.trim() || pendingKind === "transfer_confirm"} className="btn btn-primary">
            Send
          </button>
        </form>
      </div>

      {pendingApprovalId != null && pendingApprovalText && (
        <ApprovalDialog text={pendingApprovalText} onConfirm={handleConfirmTransfer} onCancel={handleCancelTransfer} />
      )}
    </div>
  );
}
