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
    original_detailed_report: dict | None = None
    rewritten_ats_score: float = Field(default=0, ge=0, le=100)
    rewritten_jd_match_score: float = Field(default=0, ge=0, le=100)
    resume_version_id: UUID | None = None
    rewrite_job_id: str | None = None
    optimization_objective: str = Field(default="global", description="jd_match, content_quality, formatting, or global")


class RollbackRequest(BaseModel):
    target_version: int


def _build_report(
    original_ats: float,
    original_jd: float,
    rewritten_ats: float,
    rewritten_jd: float,
    original_detailed: dict | None = None,
    rewritten_detailed: dict | None = None,
) -> dict:
    before = 0.5 * original_ats + 0.5 * original_jd
    after = 0.5 * rewritten_ats + 0.5 * rewritten_jd
    return {
        "before": {
            "ats_score": original_ats,
            "jd_match_score": original_jd,
            "composite": round(before, 2),
            "detailed_report": original_detailed,
        },
        "after": {
            "ats_score": rewritten_ats,
            "jd_match_score": rewritten_jd,
            "composite": round(after, 2),
            "detailed_report": rewritten_detailed,
        },
        "delta": round(after - before, 2),
    }


def _report(payload: ReportInput) -> dict:
    return _build_report(
        original_ats=payload.original_ats_score,
        original_jd=payload.original_jd_match_score,
        rewritten_ats=payload.rewritten_ats_score or payload.original_ats_score,
        rewritten_jd=payload.rewritten_jd_match_score or payload.original_jd_match_score,
        original_detailed=payload.original_detailed_report,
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
    rewritten_detailed = rewritten_ats_result.get("detailed_report")

    # Re-run JD match on rewritten content (if JD provided)
    if payload.jd_json:
        rewritten_jd_result = _jd_score(
            MatchRequest(resume_json=payload.rewritten_resume_json, jd_json=payload.jd_json)
        )
        rewritten_jd = rewritten_jd_result["jd_match_score"]
    else:
        rewritten_jd = payload.original_jd_match_score

    # Validation Gates (Step 12: Do No Harm Policy)
    validation_passed = True
    failure_reasons = []
    
    if payload.original_detailed_report and rewritten_detailed:
        orig = payload.original_detailed_report
        new = rewritten_detailed
        
        orig_final = orig.get("final_score", 0)
        new_final = new.get("final_score", 0)
        
        orig_jf = orig.get("job_fit", {}).get("score", 0)
        new_jf = new.get("job_fit", {}).get("score", 0)
        
        orig_ess = orig.get("resume_quality", {}).get("components", {}).get("ats_essentials", {}).get("score", 0)
        new_ess = new.get("resume_quality", {}).get("components", {}).get("ats_essentials", {}).get("score", 0)
        
        orig_cq = orig.get("resume_quality", {}).get("components", {}).get("content_quality", {}).get("score", 0)
        new_cq = new.get("resume_quality", {}).get("components", {}).get("content_quality", {}).get("score", 0)
        
        orig_parse = orig.get("resume_quality", {}).get("components", {}).get("parseability", {}).get("score", 0)
        new_parse = new.get("resume_quality", {}).get("components", {}).get("parseability", {}).get("score", 0)
        
        obj = payload.optimization_objective
        
        target_met = False
        if obj == "jd_match":
            if new_jf > orig_jf: target_met = True
            else: failure_reasons.append(f"JD Match Target failed ({orig_jf} -> {new_jf})")
        elif obj == "content_quality":
            if new_cq > orig_cq: target_met = True
            else: failure_reasons.append(f"Content Quality Target failed ({orig_cq} -> {new_cq})")
        elif obj == "formatting":
            if new_ess > orig_ess or new_parse > orig_parse: target_met = True
            else: failure_reasons.append("Formatting Target failed (Essentials/Parseability did not improve)")
        else: # global
            if new_final > orig_final: target_met = True
            else: failure_reasons.append(f"Global Target failed (Final Score {orig_final} -> {new_final})")

        no_harm_met = True
        
        # Hard safety bounds (must NEVER degrade)
        if new_ess < orig_ess:
            no_harm_met = False
            failure_reasons.append(f"ATS Essentials degraded ({orig_ess} -> {new_ess})")
        if new_parse < orig_parse:
            no_harm_met = False
            failure_reasons.append(f"Parseability degraded ({orig_parse} -> {new_parse})")
            
        # Target-specific bounds
        if obj == "jd_match":
            if new_final < orig_final: no_harm_met = False; failure_reasons.append("Final Score degraded")
        elif obj == "content_quality":
            if new_final < orig_final: no_harm_met = False; failure_reasons.append("Final Score degraded")
            if new_jf < orig_jf: no_harm_met = False; failure_reasons.append("JD Match degraded")
        elif obj == "formatting":
            if new_final < orig_final: no_harm_met = False; failure_reasons.append("Final Score degraded")
            if new_jf < orig_jf: no_harm_met = False; failure_reasons.append("JD Match degraded")
        else: # global
            if new_jf < orig_jf: no_harm_met = False; failure_reasons.append("JD Match degraded")
            
        validation_passed = target_met and no_harm_met
            
    # Persist new resume version ONLY if it passes validation, otherwise rollback
    version_number = None
    if validation_passed:
        try:
            version_number = persist_resume_version(
                resume_id=resume_id,
                content=payload.rewritten_resume_json,
                ats_score=rewritten_ats,
                jd_match_score=rewritten_jd,
                rewrite_job_id=payload.rewrite_job_id,
            )
        except Exception:  # noqa: BLE001 - non-fatal for local dev without PostgreSQL
            pass
    else:
        # Automatic rollback
        try:
            if payload.resume_version_id:
                # We need the integer version number of the original
                # Since payload.resume_version_id is the UUID of the BEFORE version,
                # we don't even need to write the new one. The frontend will just see it failed.
                pass
        except Exception:
            pass

    report = _build_report(
        payload.original_ats_score,
        payload.original_jd_match_score,
        rewritten_ats,
        rewritten_jd,
        original_detailed=payload.original_detailed_report,
        rewritten_detailed=rewritten_detailed,
    )
    report["resume_id"] = payload.resume_id
    report["resume_version"] = version_number
    report["validation"] = {
        "passed": validation_passed,
        "failure_reasons": failure_reasons
    }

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