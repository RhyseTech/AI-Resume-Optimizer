from uuid import UUID

from fastapi.middleware.cors import CORSMiddleware
from ai_resume_c11.config import settings as c11_settings
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job
from ai_resume_c11.persistence import persist_component_result, persist_resume_version
from ai_resume_c7.rate_limit_redis import redis_rate_limiter
from ai_resume_c7.rewriter import rewrite, RewriteRejected

app = FastAPI(title="AI Resume Optimizer C7 Resume Rewriter", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=c11_settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)



class RewriteRequest(BaseModel):
    user_id: str
    resume_json: dict
    gate_passed: bool
    approved_changes: list[dict]


def run_rewrite(payload: dict) -> dict:
    result = rewrite(
        payload["resume_json"],
        payload["gate_passed"],
        payload["approved_changes"],
        analysis_id=payload.get("analysis_id"),
    )
    return result


@app.get("/health")
def health() -> dict[str, str]:
    return {"service": "c7-resume-rewriter", "status": "ok"}


@app.post("/api/v1/analyses/{analysis_id}/rewrite", status_code=202)
def start_rewrite(analysis_id: UUID, payload: RewriteRequest) -> dict:
    if not redis_rate_limiter.allow(payload.user_id):
        raise HTTPException(status_code=429, detail="rewrite rate limit exceeded")

    job_payload = payload.model_dump(mode="json")
    job_payload["analysis_id"] = str(analysis_id)

    job_id = enqueue("ai_resume_c7.app.main:run_rewrite", job_payload)
    return {"job_id": job_id, "status": "queued", "analysis_id": str(analysis_id)}


@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: UUID) -> dict:
    return get_celery_job(str(job_id))