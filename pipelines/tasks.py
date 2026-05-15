"""Celery tasks for async pipeline execution."""
from celery import Task
from core.models import FinancialDocument, ProcessingStatus
from pipelines.celery_app import celery_app
from pipelines.orchestrator import get_pipeline

class PipelineTask(Task):
    _pipeline = None
    @property
    def pipeline(self):
        if self._pipeline is None:
            self._pipeline = get_pipeline()
        return self._pipeline

@celery_app.task(bind=True, base=PipelineTask,
    name="pipelines.tasks.process_document",
    max_retries=3, default_retry_delay=30)
def process_document(self, document_data: dict) -> dict:
    doc = FinancialDocument(**document_data)
    try:
        return self.pipeline.run(doc).model_dump()
    except Exception as exc:
        try: raise self.retry(exc=exc)
        except self.MaxRetriesExceededError:
            doc.status = ProcessingStatus.FAILED
            doc.error_message = str(exc)
            return doc.model_dump()
