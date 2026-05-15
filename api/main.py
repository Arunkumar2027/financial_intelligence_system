"""FastAPI application entry point."""
from __future__ import annotations
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from core.config import settings

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        from db.vector_store import get_vector_store
        get_vector_store()
    except Exception:
        pass
    app.state.start_time = time.time()
    yield

def create_app() -> FastAPI:
    app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION,
        description="Multi-Agent Financial Intelligence System",
        docs_url="/api/docs", redoc_url="/api/redoc",
        openapi_url="/api/openapi.json", lifespan=lifespan)

    app.add_middleware(CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    app.add_middleware(GZipMiddleware, minimum_size=500)

    @app.middleware("http")
    async def timing(request: Request, call_next):
        t0 = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Process-Time-Ms"] = f"{(time.perf_counter()-t0)*1000:.2f}"
        return response

    @app.exception_handler(Exception)
    async def generic(request: Request, exc: Exception):
        return JSONResponse(status_code=500, content={"error": str(exc)})

    from api.routers import documents, health, reports, search, analytics, auth
    app.include_router(health.router, prefix="/api/v1", tags=["Health"])
    app.include_router(auth.router, prefix="/api/v1/auth", tags=["Auth"])
    app.include_router(documents.router, prefix="/api/v1/documents", tags=["Documents"])
    app.include_router(search.router, prefix="/api/v1/search", tags=["Search"])
    app.include_router(reports.router, prefix="/api/v1/reports", tags=["Reports"])
    app.include_router(analytics.router, prefix="/api/v1/analytics", tags=["Analytics"])
    return app

app = create_app()
