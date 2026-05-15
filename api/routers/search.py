"""Semantic search endpoints."""
from fastapi import APIRouter, HTTPException
from core.models import SearchQuery, SearchResponse
from db.vector_store import get_vector_store

router = APIRouter()

@router.post("/", response_model=SearchResponse)
async def search(query: SearchQuery):
    if not query.query.strip(): raise HTTPException(400, "Query cannot be empty")
    results, ms = get_vector_store().semantic_search(
        query=query.query, top_k=query.top_k,
        document_ids=query.document_ids,
        similarity_threshold=query.similarity_threshold,
        filters=query.filters)
    return SearchResponse(query=query.query,results=results,
        total_found=len(results),search_time_ms=round(ms,2))

@router.get("/suggest")
async def suggest():
    return {"suggestions": [
        "What are the main revenue drivers?",
        "Identify all liquidity risk factors",
        "Summarise the debt and leverage position",
        "What is the year-over-year revenue growth?",
        "List all regulatory compliance risks",
        "What are the key operational risks mentioned?",
        "Describe the company cash flow situation",
        "What are the management forward guidance statements?",
        "Identify any going concern disclosures",
        "What hedging strategies does the company employ?"]}
