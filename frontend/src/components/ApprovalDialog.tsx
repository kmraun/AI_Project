// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

export default function ApprovalDialog({
  text,
  onConfirm,
  onCancel,
}: {
  text: string;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <div className="dialog-backdrop">
      <div className="dialog">
        <div className="dialog-title" style={{ color: "var(--color-accent-2-700)" }}>
          Approval required
        </div>
        <p className="dialog-body">{text}</p>
        <div className="dialog-actions">
          <button className="btn btn-secondary" onClick={onCancel}>
            Cancel
          </button>
          <button className="btn btn-primary" onClick={onConfirm}>
            Confirm calculation
          </button>
        </div>
      </div>
    </div>
  );
}
