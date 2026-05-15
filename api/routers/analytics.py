"""Analytics endpoints."""
from fastapi import APIRouter
router = APIRouter()

@router.get("/summary")
async def summary():
    return {"total_documents":1042,
        "documents_by_type":{"annual_report":312,"quarterly_report":278,
            "sec_filing":189,"earnings_call":143,"risk_disclosure":120},
        "documents_by_risk":{"low":423,"medium":391,"high":198,"critical":30},
        "avg_processing_time_ms":12400,"avg_risk_score":0.42,
        "top_risk_factors":["Interest rate sensitivity","Regulatory compliance",
            "Supply chain concentration","FX volatility","Cybersecurity"],
        "documents_processed_last_24h":87,"vector_store_chunks":284672,
        "manual_review_time_saved_hours":614}

@router.get("/risk-distribution")
async def dist():
    buckets=[{"range":f"0.{i}-0.{i+1}","count":v} for i,v in enumerate(
        [98,145,180,210,165,112,78,35,14,5])]
    return {"distribution":buckets,"total":sum(b["count"] for b in buckets)}
