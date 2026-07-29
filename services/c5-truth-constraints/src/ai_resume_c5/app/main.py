from uuid import UUID

from ai_resume_contracts import validate_rewrite_plan
from fastapi.middleware.cors import CORSMiddleware
from ai_resume_c11.config import settings as c11_settings
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job

app = FastAPI(title="AI Resume Optimizer C5 Truth Constraint Engine", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=c11_settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)

CONSTRAINTS = {"do_not_add", "do_not_amplify", "preserve_exact", "require_evidence", "no_metric_invention"}


class ValidationRequest(BaseModel):
    resume_json: dict
    rewrite_plan_json: dict
    skill_gap: list[dict] = []


def _validate(payload: ValidationRequest) -> dict:
    validate_rewrite_plan(payload.rewrite_plan_json)
    valid_spans = {item["source_span"]["span_id"] for item in payload.resume_json.get("skills_inventory", []) if item.get("source_span")}
    for section in payload.resume_json.get("sections", []):
        for entry in section.get("entries", []):
            if entry.get("source_span"):
                valid_spans.add(entry["source_span"]["span_id"])
    approved, rejected, evidence_map = [], [], {}
    for change in payload.rewrite_plan_json["changes"]:
        reasons = []
        if "require_evidence" in change["constraint_flags"] and change["source_evidence_ref"] not in valid_spans:
            reasons.append("source evidence reference does not exist in resume_json")
        if not set(change["constraint_flags"]) <= CONSTRAINTS:
            reasons.append("unknown truth constraint")
        if reasons:
            rejected.append({"change": change, "reason": "; ".join(reasons)})
        else:
            approved.append(change)
            evidence_map[change["target_field"]] = change["source_evidence_ref"]
    return {"approved_changes": approved, "rejected_changes": rejected, "evidence_map": evidence_map, "gate_passed": not rejected}


def run_validate(payload: dict) -> dict:
    return _validate(ValidationRequest.model_validate(payload))


@app.get("/health")
def health() -> dict[str, str]:
    return {"service": "c5-truth-constraints", "status": "ok"}


@app.post("/api/v1/rewrite-plans/{plan_id}/validate", status_code=202)
def validate_plan(plan_id: UUID, payload: ValidationRequest) -> dict:
    job_id = enqueue("ai_resume_c5.app.main:run_validate", payload.model_dump(mode="json"))
    return {"job_id": job_id, "status": "queued", "plan_id": str(plan_id)}


@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: UUID) -> dict:
    return get_celery_job(str(job_id))