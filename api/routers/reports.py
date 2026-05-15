"""Report download endpoints."""
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from core.config import settings

router = APIRouter()

@router.get("/{document_id}/html")
async def html_report(document_id: str):
    p = Path(settings.REPORTS_DIR)/f"{document_id}_report.html"
    if not p.exists(): raise HTTPException(404,"Report not yet generated")
    return FileResponse(p, media_type="text/html", filename=f"report_{document_id}.html")

@router.get("/{document_id}/json")
async def json_report(document_id: str):
    p = Path(settings.REPORTS_DIR)/f"{document_id}_summary.json"
    if not p.exists(): raise HTTPException(404,"JSON summary not found")
    return FileResponse(p, media_type="application/json", filename=f"summary_{document_id}.json")
