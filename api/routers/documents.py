"""Document management endpoints."""
from __future__ import annotations
import asyncio, uuid
from pathlib import Path
from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile, status
from core.config import settings
from core.models import (DocumentMetadata, DocumentStatusResponse, FinancialDocument,
    ProcessingStatus, UploadDocumentResponse)
from db.vector_store import get_vector_store

router = APIRouter()
_docs: dict[str, FinancialDocument] = {}

async def _run(document_id: str):
    doc = _docs.get(document_id)
    if not doc: return
    try:
        from pipelines.orchestrator import get_pipeline
        updated = await asyncio.get_event_loop().run_in_executor(None, get_pipeline().run, doc)
        _docs[document_id] = updated
    except Exception as e:
        doc.status = ProcessingStatus.FAILED
        doc.error_message = str(e)
        _docs[document_id] = doc

@router.post("/upload", response_model=UploadDocumentResponse, status_code=202)
async def upload(background_tasks: BackgroundTasks,
                 file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower().lstrip(".")
    if suffix not in settings.supported_formats_list:
        raise HTTPException(415, f"Unsupported format: .{suffix}")
    content = await file.read()
    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(413, f"File too large (max {settings.MAX_UPLOAD_SIZE_MB}MB)")
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe = f"{uuid.uuid4().hex}_{file.filename}"
    (upload_dir / safe).write_bytes(content)
    doc = FinancialDocument(metadata=DocumentMetadata(
        filename=safe, file_type=suffix, file_size_bytes=len(content)))
    _docs[doc.document_id] = doc
    background_tasks.add_task(_run, doc.document_id)
    return UploadDocumentResponse(document_id=doc.document_id,
        filename=file.filename or safe, status=ProcessingStatus.PENDING,
        message="Document accepted. Processing started.")

@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
async def get_status(document_id: str):
    doc = _docs.get(document_id)
    if not doc: raise HTTPException(404, "Document not found")
    progress = {ProcessingStatus.PENDING:0,ProcessingStatus.INGESTING:20,
        ProcessingStatus.EXTRACTING:45,ProcessingStatus.SCORING:70,
        ProcessingStatus.GENERATING_REPORT:90,ProcessingStatus.COMPLETED:100,
        ProcessingStatus.FAILED:-1}.get(doc.status,0)
    return DocumentStatusResponse(document_id=doc.document_id,status=doc.status,
        progress_percent=float(progress),current_step=doc.status.value.replace("_"," ").title(),
        created_at=doc.created_at,updated_at=doc.updated_at,error_message=doc.error_message)

@router.get("/{document_id}")
async def get_doc(document_id: str):
    doc = _docs.get(document_id)
    if not doc: raise HTTPException(404, "Document not found")
    return doc.model_dump()

@router.get("/")
async def list_docs(skip: int=0, limit: int=20, status_filter: str|None=None):
    docs = list(_docs.values())
    if status_filter: docs = [d for d in docs if d.status.value==status_filter]
    docs.sort(key=lambda d: d.created_at, reverse=True)
    return {"total":len(docs),"skip":skip,"limit":limit,
        "items":[d.model_dump(exclude={"chunks"}) for d in docs[skip:skip+limit]]}

@router.delete("/{document_id}", status_code=204)
async def delete_doc(document_id: str):
    if document_id not in _docs: raise HTTPException(404,"Document not found")
    doc = _docs.pop(document_id)
    try: get_vector_store().delete_document(document_id)
    except Exception: pass
    try:
        p = Path(settings.UPLOAD_DIR)/doc.metadata.filename
        if p.exists(): p.unlink()
    except Exception: pass
