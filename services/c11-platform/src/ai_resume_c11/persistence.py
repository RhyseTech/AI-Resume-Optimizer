from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select

from .db import SessionLocal
from .models import ComponentResult, JobDescription, JobExecution, Resume, ResumeVersion


# ---------------------------------------------------------------------------
# Job execution persistence
# ---------------------------------------------------------------------------

def persist_job(
    job_id: str,
    task_name: str,
    status: str,
    result: dict | None = None,
    error: str | None = None,
) -> None:
    with SessionLocal() as db:
        job = db.get(JobExecution, job_id)
        if job is None:
            job = JobExecution(id=job_id, task_name=task_name, status=status)
            db.add(job)
        job.status = status
        job.result = result
        job.error = error
        db.commit()


# ---------------------------------------------------------------------------
# Parsed artifact persistence (resume_json / jd_json)
# ---------------------------------------------------------------------------

def persist_artifact(result: dict[str, Any]) -> None:
    with SessionLocal() as db:
        if "resume_json" in result:
            payload = result["resume_json"]
            resume_id = UUID(payload["resume_id"])
            resume = db.get(Resume, resume_id) or Resume(id=resume_id)
            resume.resume_json = payload
            resume.raw_text = result.get("raw_text")
            db.add(resume)
        if "jd_json" in result:
            payload = result["jd_json"]
            jd_id = UUID(payload["jd_id"])
            jd = db.get(JobDescription, jd_id) or JobDescription(id=jd_id)
            jd.jd_json = payload
            db.add(jd)
        db.commit()


# ---------------------------------------------------------------------------
# Component result persistence
# ---------------------------------------------------------------------------

def persist_component_result(
    analysis_id: UUID, component_name: str, result: dict
) -> None:
    with SessionLocal() as db:
        db.add(
            ComponentResult(
                analysis_id=analysis_id,
                component_name=component_name,
                result_json=result,
            )
        )
        db.commit()


def load_component_result(analysis_id: UUID, component_name: str) -> dict | None:
    with SessionLocal() as db:
        row = db.scalar(
            select(ComponentResult)
            .where(
                ComponentResult.analysis_id == analysis_id,
                ComponentResult.component_name == component_name,
            )
            .order_by(ComponentResult.created_at.desc())
        )
        return row.result_json if row else None


# ---------------------------------------------------------------------------
# Resume version persistence (version history + rollback)
# ---------------------------------------------------------------------------

def persist_resume_version(
    resume_id: UUID,
    content: dict,
    ats_score: float | None = None,
    jd_match_score: float | None = None,
    rewrite_job_id: str | None = None,
) -> int:
    """
    Insert a new ResumeVersion row.  Version number is auto-incremented
    (max existing + 1).  Returns the new version_number.
    """
    with SessionLocal() as db:
        existing = db.scalars(
            select(ResumeVersion.version_number)
            .where(ResumeVersion.resume_id == resume_id)
            .order_by(ResumeVersion.version_number.desc())
        ).first()
        version_number = (existing or 0) + 1
        db.add(
            ResumeVersion(
                id=uuid4(),
                resume_id=resume_id,
                version_number=version_number,
                content=content,
                ats_score=ats_score,
                jd_match_score=jd_match_score,
                rewrite_job_id=rewrite_job_id,
            )
        )
        db.commit()
        return version_number


def load_resume_versions(resume_id: UUID) -> list[dict]:
    """Return all versions for a resume ordered from oldest to newest."""
    with SessionLocal() as db:
        rows = db.scalars(
            select(ResumeVersion)
            .where(ResumeVersion.resume_id == resume_id)
            .order_by(ResumeVersion.version_number.asc())
        ).all()
        return [
            {
                "version_number": r.version_number,
                "resume_id": str(r.resume_id),
                "ats_score": r.ats_score,
                "jd_match_score": r.jd_match_score,
                "rewrite_job_id": r.rewrite_job_id,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]


def get_resume_version(resume_id: UUID, version_number: int) -> dict | None:
    """Return the full content of a specific version."""
    with SessionLocal() as db:
        row = db.scalar(
            select(ResumeVersion).where(
                ResumeVersion.resume_id == resume_id,
                ResumeVersion.version_number == version_number,
            )
        )
        if row is None:
            return None
        return {
            "version_number": row.version_number,
            "resume_id": str(row.resume_id),
            "content": row.content,
            "ats_score": row.ats_score,
            "jd_match_score": row.jd_match_score,
            "rewrite_job_id": row.rewrite_job_id,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }


def rollback_to_version(resume_id: UUID, version_number: int) -> dict | None:
    """
    Rollback by duplicating the target version as a new (highest) version.
    Returns the new version row, or None if target version not found.
    """
    target = get_resume_version(resume_id, version_number)
    if target is None:
        return None
    new_version = persist_resume_version(
        resume_id=resume_id,
        content=target["content"],
        ats_score=target["ats_score"],
        jd_match_score=target["jd_match_score"],
        rewrite_job_id=f"rollback-from-v{version_number}",
    )
    return {**target, "version_number": new_version, "rolled_back_from": version_number}
