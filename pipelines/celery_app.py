"""Celery application for async document processing."""
from celery import Celery
from core.config import settings

celery_app = Celery("financial_pipeline",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["pipelines.tasks"])

celery_app.conf.update(
    task_serializer="json", accept_content=["json"],
    result_serializer="json", timezone="UTC", enable_utc=True,
    task_track_started=True, task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={"pipelines.tasks.process_document":{"queue":"financial_pipeline"}})
