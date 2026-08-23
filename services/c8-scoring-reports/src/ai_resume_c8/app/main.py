from uuid import UUID

from fastapi.middleware.cors import CORSMiddleware
from ai_resume_c11.config import settings as c11_settings
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from ai_resume_c11.persistence import (
    load_component_result,
    load_resume_versions,
    get_resume_version,
    persist_component_result,
    persist_resume_version,
    rollback_to_version,
)

# Internal scoring functions (no HTTP hop)
from ai_resume_c3.app.main import ATSRequest, _score as _ats_score
from ai_resume_c4.app.main import MatchRequest, _score as _jd_score

app = FastAPI(title="AI Resume Optimizer C8 Scoring and Reports", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=c11_settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)



class ReportInput(BaseModel):
    resume_id: str = ""
    original_resume_json: dict = Field(default_factory=dict)
    rewritten_resume_json: dict = Field(default_factory=dict)
    jd_json: dict | None = None
    original_ats_score: float = Field(default=0, ge=0, le=100)
    original_jd_match_score: float = Field(default=0, ge=0, le=100)
    rewritten_ats_score: float = Field(default=0, ge=0, le=100)
    rewritten_jd_match_score: float = Field(default=0, ge=0, le=100)
    resume_version_id: UUID | None = None
    rewrite_job_id: str | None = None


class RollbackRequest(BaseModel):
    target_version: int


def _build_report(
    original_ats: float,
    original_jd: float,
    rewritten_ats: float,
    rewritten_jd: float,
) -> dict:
    before = 0.5 * original_ats + 0.5 * original_jd
    after = 0.5 * rewritten_ats + 0.5 * rewritten_jd
    return {
        "before": {
            "ats_score": original_ats,
            "jd_match_score": original_jd,
            "composite": round(before, 2),
        },
        "after": {
            "ats_score": rewritten_ats,
            "jd_match_score": rewritten_jd,
            "composite": round(after, 2),
        },
        "delta": round(after - before, 2),
    }


def _report(payload: ReportInput) -> dict:
    return _build_report(
        original_ats=payload.original_ats_score,
        original_jd=payload.original_jd_match_score,
        rewritten_ats=payload.rewritten_ats_score or payload.original_ats_score,
        rewritten_jd=payload.rewritten_jd_match_score or payload.original_jd_match_score,
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"service": "c8-scoring-reports", "status": "ok"}


@app.post("/api/v1/analyses/{analysis_id}/report", status_code=201)
def create_report(analysis_id: UUID, payload: ReportInput) -> dict:
    """
    Re-score the rewritten resume using C3 + C4 logic directly,
    persist a new ResumeVersion, and store the report in component_results.
    """
    resume_id = UUID(payload.resume_id)

    # Re-run ATS check on rewritten content
    rewritten_ats_result = _ats_score(
        ATSRequest(resume_json=payload.rewritten_resume_json, raw_file_layout={})
    )
    rewritten_ats = rewritten_ats_result["ats_score"]

    # Re-run JD match on rewritten content (if JD provided)
    if payload.jd_json:
        rewritten_jd_result = _jd_score(
            MatchRequest(resume_json=payload.rewritten_resume_json, jd_json=payload.jd_json)
        )
        rewritten_jd = rewritten_jd_result["jd_match_score"]
    else:
        rewritten_jd = payload.original_jd_match_score

    # Persist new resume version
    try:
        version_number = persist_resume_version(
            resume_id=resume_id,
            content=payload.rewritten_resume_json,
            ats_score=rewritten_ats,
            jd_match_score=rewritten_jd,
            rewrite_job_id=payload.rewrite_job_id,
        )
    except Exception:  # noqa: BLE001 - non-fatal for local dev without PostgreSQL
        version_number = None

    report = _build_report(
        payload.original_ats_score,
        payload.original_jd_match_score,
        rewritten_ats,
        rewritten_jd,
    )
    report["resume_id"] = payload.resume_id
    report["resume_version"] = version_number

    # Persist report
    try:
        persist_component_result(analysis_id, "c8-report", report)
    except Exception:  # noqa: BLE001
        pass

    return report


@app.get("/api/v1/analyses/{analysis_id}/report")
def get_report(analysis_id: UUID) -> dict:
    try:
        stored = load_component_result(analysis_id, "c8-report")
    except Exception:  # noqa: BLE001
        stored = None
    if stored is None:
        raise HTTPException(status_code=404, detail="report not found")
    return stored


@app.get("/api/v1/resumes/{resume_id}/versions")
def list_versions(resume_id: UUID) -> list[dict]:
    """Return the full version history for a resume."""
    try:
        return load_resume_versions(resume_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/v1/resumes/{resume_id}/versions/{version_number}")
def get_version(resume_id: UUID, version_number: int) -> dict:
    try:
        version = get_resume_version(resume_id, version_number)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    if version is None:
        raise HTTPException(status_code=404, detail="version not found")
    return version


@app.post("/api/v1/resumes/{resume_id}/rollback", status_code=201)
def rollback(resume_id: UUID, payload: RollbackRequest) -> dict:
    """
    Rollback to a previous version by creating a new version duplicating
    the target version's content.
    """
    try:
        result = rollback_to_version(resume_id, payload.target_version)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"version {payload.target_version} not found for resume {resume_id}",
        )
    return result