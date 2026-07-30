// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api";

export interface CardCalcSummary {
  card_name: string;
  excluded: boolean;
  reward_type: string;
  reward_unit: string;
  raw_points_or_percent: number;
  cap_applied: boolean;
  cap_value: number | null;
  reward_value_inr: number;
  effective_return_pct: number;
  milestone_condition: string | null;
  effective_date?: string | null;
  citations: string[];
}

export interface CategoryResult {
  category: string;
  amount: number;
  card_results: CardCalcSummary[];
  recommended_card: string | null;
}

export interface TransferOption {
  partner_name: string;
  partner_type: string;
  transfer_ratio: string;
  estimated_value_inr: number | null;
  notes: string;
}

export interface AgentResponse {
  thread_id: string;
  awaiting_clarification: boolean;
  clarification_question?: string | null;
  clarification_kind?: "missing_info" | "transfer_goal" | "transfer_confirm" | string | null;
  final_answer?: string | null;
  intent?: string | null;
  spend_amount?: number | null;
  spend_category?: string | null;
  point_value_inr?: number | null;
  recommended_card?: string | null;
  card_results?: CardCalcSummary[] | null;
  category_results?: CategoryResult[] | null;
  transfer_options?: TransferOption[] | null;
  guardrail_passed?: boolean | null;
  guardrail_notices?: string[] | null;
  latency_ms?: number | null;
  token_usage?: number | null;
  log_id?: number | null;
}

export interface RecommendationLog {
  query_id: number;
  user_id: string | null;
  query_text: string;
  recommended_card: string | null;
  estimated_value: number | null;
  confidence_score: string | null;
  latency_ms: number | null;
  token_usage: number | null;
  user_feedback: string | null;
  intent?: string | null;
  created_at: string | null;
}

export interface NodeTiming {
  node: string;
  label: string;
  ms: number;
}

export interface RetrievedEvidence {
  card_name: string;
  page_number: number | null;
  distance: number;
  text: string;
}

export interface QueryTrace {
  query_id: number;
  query_text: string;
  intent: string | null;
  recommended_card: string | null;
  confidence_score: string | null;
  latency_ms: number | null;
  token_usage: number | null;
  node_timings: NodeTiming[];
  retrieved_evidence: RetrievedEvidence[];
}

export interface IngestDocument {
  document_id: number;
  card_name: string;
  issuer: string;
  document_type: string;
  effective_date: string | null;
  uploaded_at: string | null;
  pages: number;
  chunks: number;
  status: string;
}

export interface IngestPipeline {
  pdfs: number;
  pages: number;
  chunks: number;
  embedded: number;
}

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? JSON.stringify(body);
    } catch {
      // ignore parse errors, fall back to statusText
    }
    throw new Error(`API error ${res.status}: ${detail}`);
  }
  return res.json() as Promise<T>;
}

export async function getHealth(): Promise<{ status: string; tracing: string }> {
  const res = await fetch(`${API_BASE_URL}/health`, { cache: "no-store" });
  return handle(res);
}

export async function getCards(): Promise<{ cards: string[] }> {
  const res = await fetch(`${API_BASE_URL}/cards`, { cache: "no-store" });
  return handle(res);
}

export async function postQuery(params: {
  query: string;
  point_value_inr: number;
  user_id: string;
  thread_id?: string | null;
}): Promise<AgentResponse> {
  const res = await fetch(`${API_BASE_URL}/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
    cache: "no-store",
  });
  return handle(res);
}

export async function postResume(params: { thread_id: string; answer: string }): Promise<AgentResponse> {
  const res = await fetch(`${API_BASE_URL}/resume`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
    cache: "no-store",
  });
  return handle(res);
}

export async function postFeedback(params: { query_id: number; feedback: "thumbs_up" | "thumbs_down" }): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
    cache: "no-store",
  });
  await handle(res);
}

export async function getMonitoringLogs(limit = 30): Promise<{ logs: RecommendationLog[] }> {
  const res = await fetch(`${API_BASE_URL}/monitoring/logs?limit=${limit}`, { cache: "no-store" });
  return handle(res);
}

export async function getQueryTrace(queryId: number): Promise<QueryTrace> {
  const res = await fetch(`${API_BASE_URL}/monitoring/logs/${queryId}/trace`, { cache: "no-store" });
  return handle(res);
}

export async function getIngestDocuments(): Promise<{ pipeline: IngestPipeline; documents: IngestDocument[] }> {
  const res = await fetch(`${API_BASE_URL}/ingest/documents`, { cache: "no-store" });
  return handle(res);
}

export interface IngestUploadResult {
  document_id: number;
  card_name: string;
  chunks: number;
  reward_rules_extracted: boolean;
  extraction_error: string | null;
}

export async function uploadIngestDocument(params: {
  file: File;
  cardName: string;
  issuer: string;
  documentType?: string;
}): Promise<IngestUploadResult> {
  const body = new FormData();
  body.set("file", params.file);
  body.set("card_name", params.cardName);
  body.set("issuer", params.issuer);
  body.set("document_type", params.documentType ?? "reward_terms");
  const res = await fetch(`${API_BASE_URL}/ingest/upload`, { method: "POST", body, cache: "no-store" });
  return handle(res);
}

export async function deleteIngestDocument(documentId: number): Promise<{ status: string; removed_card: string }> {
  const res = await fetch(`${API_BASE_URL}/ingest/documents/${documentId}`, { method: "DELETE", cache: "no-store" });
  return handle(res);
}
