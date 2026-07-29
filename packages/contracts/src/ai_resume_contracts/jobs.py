from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from uuid import UUID, uuid4


@dataclass
class Job:
    id: UUID
    status: str = "queued"
    result: dict | None = None
    error: str | None = None


class JobStore:
    """Process-local development adapter matching the shared polling contract.

    Production deployment can replace this store with the C11 Celery result backend
    without changing component APIs.
    """

    def __init__(self) -> None:
        self._jobs: dict[UUID, Job] = {}
        self._lock = Lock()

    def create(self) -> Job:
        job = Job(uuid4())
        with self._lock:
            self._jobs[job.id] = job
        return job

    def get(self, job_id: UUID) -> Job | None:
        return self._jobs.get(job_id)

    def run(self, job_id: UUID, fn) -> None:
        job = self._jobs[job_id]
        job.status = "processing"
        try:
            job.result = fn()
            job.status = "done"
        except Exception as exc:  # noqa: BLE001 - surfaced through the job contract
            job.error = str(exc)
            job.status = "failed"


def job_response(job: Job) -> dict:
    response = {"job_id": str(job.id), "status": job.status}
    if job.result is not None:
        response["result"] = job.result
    if job.error is not None:
        response["error"] = job.error
    return response
