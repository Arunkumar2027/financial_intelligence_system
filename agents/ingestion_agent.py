"""Ingestion Agent: parse, chunk, embed, store."""
from __future__ import annotations
import hashlib, time
from pathlib import Path
from typing import List, Tuple
from core.config import settings
from core.models import AgentState, DocumentChunk, DocumentMetadata, DocumentType, ProcessingStatus
from db.vector_store import get_vector_store

try:
    import pdfplumber; _PDF = True
except ImportError:
    _PDF = False
try:
    from docx import Document as DocxDoc; _DOCX = True
except ImportError:
    _DOCX = False
try:
    import pandas as pd; _PD = True
except ImportError:
    _PD = False

class TextChunker:
    def __init__(self, chunk_size=512, overlap=64):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def split(self, text: str, document_id: str, page: int = 0) -> List[DocumentChunk]:
        words = text.split()
        chunks, start, idx = [], 0, 0
        while start < len(words):
            end = min(start + self.chunk_size, len(words))
            ct = " ".join(words[start:end]).strip()
            if ct:
                chunks.append(DocumentChunk(
                    document_id=document_id, content=ct,
                    chunk_index=idx, page_number=page,
                    metadata={"word_count": end - start}))
                idx += 1
            start = end - self.overlap if end < len(words) else end
        return chunks

class DocumentParser:
    def parse(self, path: Path) -> Tuple[str, int]:
        suffix = path.suffix.lower().lstrip(".")
        return {"pdf": self._pdf, "docx": self._docx, "xlsx": self._excel,
                "xls": self._excel, "csv": self._csv}.get(suffix, self._txt)(path)

    def _pdf(self, p):
        if not _PDF: return self._txt(p)
        pages = []
        with pdfplumber.open(p) as pdf:
            for pg in pdf.pages:
                pages.append(pg.extract_text() or "")
        return "\n\n".join(pages), len(pages)

    def _docx(self, p):
        if not _DOCX: return self._txt(p)
        doc = DocxDoc(p)
        return "\n\n".join(par.text for par in doc.paragraphs if par.text.strip()), 1

    def _excel(self, p):
        if not _PD: return "", 0
        dfs = pd.read_excel(p, sheet_name=None)
        parts = [f"Sheet: {n}\n{df.to_string(index=False)}" for n, df in dfs.items()]
        return "\n\n".join(parts), len(dfs)

    def _csv(self, p):
        if not _PD: return p.read_text(encoding="utf-8", errors="replace"), 1
        return pd.read_csv(p).to_string(index=False), 1

    def _txt(self, p):
        try: return p.read_text(encoding="utf-8", errors="replace"), 1
        except: return "", 0

_TYPE_KW = {
    DocumentType.ANNUAL_REPORT: ["annual report", "form 10-k", "10k"],
    DocumentType.QUARTERLY_REPORT: ["quarterly report", "10-q", "q1", "q2", "q3", "q4"],
    DocumentType.EARNINGS_CALL: ["earnings call", "conference call", "transcript"],
    DocumentType.SEC_FILING: ["sec filing", "form 8-k", "form s-1"],
    DocumentType.BALANCE_SHEET: ["balance sheet", "statement of financial position"],
    DocumentType.INCOME_STATEMENT: ["income statement", "profit and loss"],
    DocumentType.CASH_FLOW: ["cash flow statement"],
    DocumentType.RISK_DISCLOSURE: ["risk factors", "risk disclosure"],
    DocumentType.PROSPECTUS: ["prospectus", "offering memorandum"],
    DocumentType.AUDIT_REPORT: ["audit report", "auditor's report"],
}

def classify_document_type(preview: str) -> DocumentType:
    pl = preview.lower()
    scores = {t: sum(1 for kw in kws if kw in pl) for t, kws in _TYPE_KW.items()}
    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] > 0 else DocumentType.UNKNOWN

def compute_checksum(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for blk in iter(lambda: f.read(65536), b""):
            h.update(blk)
    return h.hexdigest()

class IngestionAgent:
    def __init__(self):
        self.parser = DocumentParser()
        self.chunker = TextChunker(settings.RAG_CHUNK_SIZE, settings.RAG_CHUNK_OVERLAP)
        self.vs = get_vector_store()

    def __call__(self, state: AgentState) -> AgentState:
        doc = state.document
        doc.status = ProcessingStatus.INGESTING
        file_path = Path(settings.UPLOAD_DIR) / doc.metadata.filename
        if not file_path.exists():
            doc.status = ProcessingStatus.FAILED
            doc.error_message = f"File not found: {file_path}"
            state.errors.append(doc.error_message)
            state.document = doc
            return state
        try:
            text, pages = self.parser.parse(file_path)
            doc.metadata.page_count = pages
            doc.metadata.word_count = len(text.split())
            doc.metadata.checksum = compute_checksum(file_path)
            doc.metadata.document_type = classify_document_type(text[:2000])
            chunks = self.chunker.split(text, doc.document_id)
            doc.chunks = chunks
            self.vs.upsert_chunks(chunks)
            state.completed_steps.append("ingestion")
            state.messages.append({"role": "ingestion_agent",
                "content": f"Ingested {doc.metadata.filename}: {pages}p, {len(chunks)} chunks."})
        except Exception as exc:
            doc.status = ProcessingStatus.FAILED
            doc.error_message = str(exc)
            state.errors.append(str(exc))
        state.document = doc
        return state
