// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

import { useRef, useState } from "react";
import { X } from "@phosphor-icons/react/dist/ssr";
import { uploadIngestDocument } from "@/lib/api";

export default function UploadCardDialog({
  onClose,
  onUploaded,
}: {
  onClose: () => void;
  onUploaded: (notice: string) => void;
}) {
  const [cardName, setCardName] = useState("");
  const [issuer, setIssuer] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!file || !cardName.trim() || !issuer.trim() || uploading) return;
    setUploading(true);
    setError(null);
    try {
      const result = await uploadIngestDocument({ file, cardName: cardName.trim(), issuer: issuer.trim() });
      onUploaded(
        result.reward_rules_extracted
          ? `Ingested ${result.chunks} chunks and extracted reward rules for "${result.card_name}".`
          : `Ingested ${result.chunks} chunks for "${result.card_name}", but reward-rule extraction failed: ${result.extraction_error}`
      );
      onClose();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="dialog-backdrop" onClick={onClose}>
      <div className="dialog" style={{ width: "min(480px, 100%)" }} onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
          <div className="dialog-title" style={{ fontSize: "18px" }}>
            Add a new card
          </div>
          <button className="btn btn-ghost" onClick={onClose} aria-label="Close" style={{ padding: "4px" }}>
            <X size={20} />
          </button>
        </div>

        <form onSubmit={handleUpload} style={{ display: "flex", flexDirection: "column", gap: "var(--space-2)" }}>
          <div className="field">
            <label>Card name</label>
            <input
              type="text"
              className="input"
              value={cardName}
              onChange={(e) => setCardName(e.target.value)}
              placeholder="e.g. ICICI Amazon Pay"
              autoFocus
              required
            />
          </div>
          <div className="field">
            <label>Issuer</label>
            <input
              type="text"
              className="input"
              value={issuer}
              onChange={(e) => setIssuer(e.target.value)}
              placeholder="e.g. ICICI Bank"
              required
            />
          </div>
          <div className="field">
            <label>Reward terms PDF</label>
            <input
              ref={fileInputRef}
              type="file"
              accept="application/pdf"
              className="input"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              required
            />
          </div>

          {error && (
            <p className="tag tag-accent-2" style={{ display: "block", fontSize: "12px", padding: "var(--space-2)" }}>
              {error}
            </p>
          )}

          <div className="dialog-actions">
            <button type="button" className="btn btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={uploading || !file}>
              {uploading ? "Uploading…" : "Upload & ingest"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
