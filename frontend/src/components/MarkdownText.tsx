// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export default function MarkdownText({ text }: { text: string }) {
  return (
    <div className="md-body" style={{ fontSize: "14.5px", lineHeight: 1.6 }}>
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{text}</ReactMarkdown>
    </div>
  );
}
