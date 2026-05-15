"""Health check endpoints."""
import time
from fastapi import APIRouter, Request
from core.config import settings
from core.models import HealthResponse

router = APIRouter()

@router.get("/health", response_model=HealthResponse)
async def health(request: Request):
    start = getattr(request.app.state, "start_time", time.time())
    services = {"api": "ok"}
    try:
        from db.vector_store import get_vector_store
        get_vector_store().collection_stats()
        services["vector_store"] = "ok"
    except Exception as e:
        services["vector_store"] = f"degraded: {e}"
    overall = "healthy" if all(v=="ok" for v in services.values()) else "degraded"
    return HealthResponse(status=overall, version=settings.APP_VERSION,
        uptime_seconds=round(time.time()-start,1), services=services)

@router.get("/ready")
async def ready(): return {"status": "ready"}

@router.get("/live")
async def live(): return {"status": "alive"}
