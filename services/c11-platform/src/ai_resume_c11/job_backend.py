from __future__ import annotations

import importlib
from typing import Any

from celery.result import AsyncResult

from .queue import celery_app
from .config import settings
from .persistence import persist_artifact, persist_job


@celery_app.task(name="ai_resume_optimizer.execute_named")
def execute_named(function_path: str, payload: dict[str, Any]) -> dict[str, Any]:
    job_id = execute_named.request.id
    if not settings.celery_task_always_eager:
        persist_job(job_id, function_path, "processing")
    module_name, function_name = function_path.split(":", 1)
    function = getattr(importlib.import_module(module_name), function_name)
    result = function(payload)
    if not settings.celery_task_always_eager:
        persist_job(job_id, function_path, "done", result=result)
        persist_artifact(result)
    return result


def enqueue(function_path: str, payload: dict[str, Any]) -> str:
    return execute_named.delay(function_path, payload).id


def get_job(job_id: str) -> dict[str, Any]:
    result = AsyncResult(job_id, app=celery_app)
    status = result.status.lower()
    normalized_status = {"pending": "queued", "started": "processing", "retry": "processing"}.get(status, status)
    response: dict[str, Any] = {"job_id": job_id, "status": normalized_status}
    if result.successful():
        response["status"] = "done"
        response["result"] = result.result
    elif result.failed():
        response["status"] = "failed"
        response["error"] = str(result.result)
    return response
