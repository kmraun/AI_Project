# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Ingests the card PDFs in data/raw_pdfs/ into the vector store:
PDF -> text extraction -> chunks -> embeddings -> document_chunks (pgvector).

Run: python -m rag.ingest_pdfs
"""

import json
import re
from datetime import date, datetime
from pathlib import Path

import fitz  # PyMuPDF

from database.db import get_session
from database.models import CardDocument, DocumentChunk
from rag.chunk_documents import PageText, chunk_pages
from rag.embed_documents import embed_texts

EFFECTIVE_DATE_RE = re.compile(r"Effective Date:\s*(\d{4}-\d{2}-\d{2})")

RAW_PDF_DIR = Path(__file__).resolve().parent.parent / "data" / "raw_pdfs"
PROCESSED_CHUNKS_DIR = Path(__file__).resolve().parent.parent / "data" / "processed_chunks"

# Maps PDF filename -> (card_name, issuer)
FILENAME_TO_CARD = {
    "axis_atlas.pdf": ("Axis Bank Atlas", "Axis Bank"),
    "hdfc_diners_club_black.pdf": ("HDFC Diners Club Black", "HDFC Bank"),
    "hdfc_infinia.pdf": ("HDFC Infinia", "HDFC Bank"),
    "amex_platinum_travel.pdf": ("Amex Platinum Travel", "American Express"),
    "sbi_cashback.pdf": ("SBI Cashback", "SBI Card"),
}


def extract_pages(pdf_path: Path) -> list[PageText]:
    doc = fitz.open(str(pdf_path))
    pages = [PageText(page_number=i + 1, text=page.get_text()) for i, page in enumerate(doc)]
    doc.close()
    return pages


def extract_effective_date(pages: list[PageText]) -> date | None:
    for page in pages:
        match = EFFECTIVE_DATE_RE.search(page.text)
        if match:
            return datetime.strptime(match.group(1), "%Y-%m-%d").date()
    return None


def get_or_create_card_document(
    session, card_name: str, issuer: str, source_url: str, effective_date: date | None
) -> CardDocument:
    existing = session.query(CardDocument).filter_by(card_name=card_name).first()
    if existing:
        # Backfill metadata that may be missing if this CardDocument row was
        # created by an earlier partial run.
        if not existing.source_url:
            existing.source_url = source_url
        if not existing.effective_date:
            existing.effective_date = effective_date
        return existing
    doc = CardDocument(
        card_name=card_name, issuer=issuer, document_type="reward_terms",
        source_url=source_url, effective_date=effective_date,
    )
    session.add(doc)
    session.flush()
    return doc


def ingest_document(
    session, pdf_path: Path, card_name: str, issuer: str, document_type: str = "reward_terms"
) -> tuple[CardDocument, int]:
    """Card-agnostic ingestion: PDF -> pages -> chunks -> embeddings ->
    DocumentChunk rows, for a card_name/issuer supplied by the caller (used by
    both the batch CLI ingestion and the Ingest view's upload endpoint)."""
    pages = extract_pages(pdf_path)
    effective_date = extract_effective_date(pages)
    card_doc = get_or_create_card_document(session, card_name, issuer, str(pdf_path), effective_date)
    card_doc.document_type = document_type

    # Avoid duplicate ingestion if chunks already exist for this document.
    existing_count = session.query(DocumentChunk).filter_by(document_id=card_doc.document_id).count()
    if existing_count > 0:
        print(f"Skipping {pdf_path.name}: {existing_count} chunks already ingested.")
        return card_doc, 0

    chunks = chunk_pages(pages)
    if not chunks:
        print(f"No text extracted from {pdf_path.name}")
        return card_doc, 0

    embeddings = embed_texts([c.text for c in chunks])

    for chunk, embedding in zip(chunks, embeddings):
        session.add(
            DocumentChunk(
                document_id=card_doc.document_id,
                card_name=card_name,
                chunk_text=chunk.text,
                page_number=chunk.page_number,
                embedding=embedding,
                metadata_json=json.dumps({"issuer": issuer, "source_file": pdf_path.name}),
            )
        )

    _export_processed_chunks(card_name, pdf_path.name, chunks)

    print(f"Ingested {len(chunks)} chunks from {pdf_path.name} ({card_name})")
    return card_doc, len(chunks)


def ingest_file(session, pdf_path: Path) -> int:
    card_name, issuer = FILENAME_TO_CARD.get(pdf_path.name, (pdf_path.stem, "Unknown"))
    _, count = ingest_document(session, pdf_path, card_name, issuer)
    return count


def _export_processed_chunks(card_name: str, source_file: str, chunks) -> None:
    """Writes the chunked (pre-embedding) text to data/processed_chunks/ for
    offline inspection/debugging — the pgvector DB row is the source of truth
    used at query time, this is just a human-readable mirror."""
    PROCESSED_CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = PROCESSED_CHUNKS_DIR / f"{Path(source_file).stem}.json"
    payload = [{"page_number": c.page_number, "text": c.text} for c in chunks]
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def ingest_all() -> None:
    session = get_session()
    try:
        total = 0
        for pdf_path in sorted(RAW_PDF_DIR.glob("*.pdf")):
            total += ingest_file(session, pdf_path)
        session.commit()
        print(f"\nIngestion complete. Total new chunks: {total}")
    finally:
        session.close()


if __name__ == "__main__":
    ingest_all()
