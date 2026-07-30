// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

import { useEffect, useState } from "react";
import {
  FilePdf,
  TextAlignLeft,
  Scissors,
  VectorTwo,
  Database,
  ArrowRight,
  Plus,
} from "@phosphor-icons/react/dist/ssr";
import { IngestDocument, IngestPipeline, deleteIngestDocument, getIngestDocuments } from "@/lib/api";
import { useToast } from "@/components/ToastContext";
import UploadCardDialog from "@/components/UploadCardDialog";
import ConfirmDialog from "@/components/ConfirmDialog";

export default function IngestPage() {
  const { showToast } = useToast();
  const [pipeline, setPipeline] = useState<IngestPipeline | null>(null);
  const [documents, setDocuments] = useState<IngestDocument[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [removingId, setRemovingId] = useState<number | null>(null);
  const [confirmTarget, setConfirmTarget] = useState<IngestDocument | null>(null);

  async function load() {
    try {
      const data = await getIngestDocuments();
      setPipeline(data.pipeline);
      setDocuments(data.documents);
      setError(null);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  useEffect(() => {
    load();
  }, []);

  const steps = pipeline
    ? [
        { icon: FilePdf, label: "Upload PDF", count: `${pipeline.pdfs} PDFs`, showArrow: true },
        { icon: TextAlignLeft, label: "Extract text", count: `${pipeline.pages} pg`, showArrow: true },
        { icon: Scissors, label: "Chunk", count: `${pipeline.chunks}`, showArrow: true },
        { icon: VectorTwo, label: "Embed", count: `${pipeline.embedded}`, showArrow: true },
        { icon: Database, label: "Store (pgvector)", count: "Indexed", showArrow: false },
      ]
    : [];

  async function handleConfirmRemove() {
    if (!confirmTarget) return;
    const doc = confirmTarget;
    setConfirmTarget(null);
    setRemovingId(doc.document_id);
    try {
      await deleteIngestDocument(doc.document_id);
      await load();
      showToast(`Removed "${doc.card_name}".`);
    } catch (err) {
      showToast(`Remove failed: ${(err as Error).message}`);
    } finally {
      setRemovingId(null);
    }
  }

  return (
    <div>
      <div className="mb-2 flex items-center justify-between">
        <div>
          <h3 style={{ marginBottom: "2px" }}>Document Ingestion</h3>
          <p className="text-muted" style={{ fontSize: "13px" }}>
            Card terms → chunks → embeddings → pgvector index
          </p>
        </div>
        <div style={{ display: "flex", gap: "var(--space-2)" }}>
          <button onClick={load} className="btn btn-secondary">
            Refresh
          </button>
          <button onClick={() => setUploadOpen(true)} className="btn btn-primary">
            <Plus size={16} />
            New document
          </button>
        </div>
      </div>

      {error && (
        <p className="tag tag-accent-2" style={{ display: "block", padding: "var(--space-2)", marginBottom: "var(--space-4)" }}>
          Could not load ingestion data: {error}
        </p>
      )}

      {pipeline === null && !error && (
        <div style={{ display: "flex", gap: "var(--space-4)", marginTop: "var(--space-4)" }}>
          {[0, 1, 2, 3, 4].map((i) => (
            <div key={i} className="skeleton" style={{ height: 60, width: 70, borderRadius: "var(--radius-md)" }} />
          ))}
        </div>
      )}

      {pipeline && (
        <div style={{ display: "flex", gap: "var(--space-2)", alignItems: "center", flexWrap: "wrap", marginTop: "var(--space-4)" }}>
          {steps.map((step, i) => {
            const Icon = step.icon;
            return (
              <div key={i} style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
                <div style={{ textAlign: "center" }}>
                  <Icon weight="duotone" size={26} color="var(--color-accent)" />
                  <div style={{ fontSize: "12.5px", fontWeight: 600, marginTop: "4px" }}>{step.label}</div>
                  <div style={{ fontFamily: "var(--font-heading)", fontWeight: 700, fontSize: "17px", color: "var(--color-accent-700)" }}>
                    {step.count}
                  </div>
                </div>
                {step.showArrow && <ArrowRight size={18} color="var(--color-neutral-400)" style={{ margin: "0 var(--space-1)" }} />}
              </div>
            );
          })}
        </div>
      )}

      {!error && (
        <div style={{ marginTop: "var(--space-6)" }}>
          <h6 style={{ color: "var(--color-accent-700)" }}>Source documents</h6>
          <div style={{ overflowX: "auto" }}>
            <table className="table">
              <thead>
                <tr>
                  <th>Card</th>
                  <th>Issuer</th>
                  <th>Type</th>
                  <th>Effective date</th>
                  <th>Chunks</th>
                  <th>Status</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {documents === null &&
                  [0, 1, 2].map((i) => (
                    <tr key={i}>
                      <td colSpan={7}>
                        <div className="skeleton" style={{ height: 18, width: "100%" }} />
                      </td>
                    </tr>
                  ))}
                {documents?.map((doc) => (
                  <tr key={doc.document_id}>
                    <td style={{ fontWeight: 600 }}>{doc.card_name}</td>
                    <td className="text-muted">{doc.issuer}</td>
                    <td className="text-muted">{doc.document_type}</td>
                    <td className="text-muted">{doc.effective_date ?? "—"}</td>
                    <td className="text-muted">{doc.chunks}</td>
                    <td>
                      <span className={`tag ${doc.status === "Indexed" ? "tag-accent" : "tag-outline"}`}>{doc.status}</span>
                    </td>
                    <td>
                      <button
                        className="btn btn-ghost"
                        style={{ color: "var(--color-accent-2-700)", fontSize: "12.5px" }}
                        onClick={() => setConfirmTarget(doc)}
                        disabled={removingId === doc.document_id}
                      >
                        {removingId === doc.document_id ? "Removing…" : "Remove"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {uploadOpen && (
        <UploadCardDialog
          onClose={() => setUploadOpen(false)}
          onUploaded={(notice) => {
            showToast(notice);
            load();
          }}
        />
      )}

      {confirmTarget && (
        <ConfirmDialog
          title="Remove card"
          message={`Remove "${confirmTarget.card_name}" and all its ingested chunks / reward rules? This cannot be undone.`}
          confirmLabel="Remove"
          danger
          onConfirm={handleConfirmRemove}
          onCancel={() => setConfirmTarget(null)}
        />
      )}
    </div>
  );
}
