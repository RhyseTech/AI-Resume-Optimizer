"""
Database integration tests — require a running PostgreSQL instance.
Set DATABASE_URL env variable pointing at a test database.

Run with:
    pytest services/tests/test_db_integration.py -v
"""
from __future__ import annotations

import os
import uuid

import pytest

# Skip entire module if PostgreSQL is not configured
pytestmark = pytest.mark.skipif(
    "postgresql" not in os.getenv("DATABASE_URL", ""),
    reason="DATABASE_URL not pointing at PostgreSQL — skipping DB integration tests",
)


@pytest.fixture(scope="module")
def db_session():
    from ai_resume_c11.db import SessionLocal, engine, Base
    from ai_resume_c11 import models  # noqa: F401 — ensure models are registered

    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    yield session
    session.close()


# ─── JobExecution ─────────────────────────────────────────────────────────────

def test_persist_and_load_job(db_session):
    from ai_resume_c11.persistence import persist_job
    job_id = f"test-job-{uuid.uuid4()}"
    persist_job(job_id, "test.task", "done", result={"ok": True})

    from ai_resume_c11.models import JobExecution
    row = db_session.get(JobExecution, job_id)
    assert row is not None
    assert row.status == "done"
    assert row.result == {"ok": True}


# ─── Resume artifact ─────────────────────────────────────────────────────────

def test_persist_resume_artifact(db_session):
    from ai_resume_c11.persistence import persist_artifact
    resume_id = uuid.uuid4()
    payload = {
        "resume_json": {
            "schema_version": "1.0.0",
            "resume_id": str(resume_id),
            "sections": [],
            "skills_inventory": [],
            "contact_info": {},
            "parse_confidence": 0.9,
        },
        "raw_text": "Sample resume text",
    }
    persist_artifact(payload)

    from ai_resume_c11.models import Resume
    row = db_session.get(Resume, resume_id)
    assert row is not None
    assert row.raw_text == "Sample resume text"


# ─── ResumeVersion: persist + load + rollback ────────────────────────────────

def test_resume_version_lifecycle(db_session):
    from ai_resume_c11.persistence import (
        persist_resume_version,
        load_resume_versions,
        get_resume_version,
        rollback_to_version,
    )

    resume_id = uuid.uuid4()
    content_v1 = {"resume_id": str(resume_id), "version": 1, "text": "v1 content"}
    content_v2 = {"resume_id": str(resume_id), "version": 2, "text": "v2 content"}

    # Create v1
    v1 = persist_resume_version(resume_id, content_v1, ats_score=70.0, jd_match_score=60.0)
    assert v1 == 1

    # Create v2
    v2 = persist_resume_version(resume_id, content_v2, ats_score=80.0, jd_match_score=75.0)
    assert v2 == 2

    # Load history
    versions = load_resume_versions(resume_id)
    assert len(versions) == 2
    assert versions[0]["version_number"] == 1
    assert versions[1]["ats_score"] == 80.0

    # Get specific version
    v1_row = get_resume_version(resume_id, 1)
    assert v1_row is not None
    assert v1_row["content"]["text"] == "v1 content"

    # Rollback to v1 — creates v3 with v1 content
    rolled = rollback_to_version(resume_id, 1)
    assert rolled is not None
    assert rolled["version_number"] == 3
    assert rolled["rolled_back_from"] == 1

    versions_after = load_resume_versions(resume_id)
    assert len(versions_after) == 3


# ─── ComponentResult ─────────────────────────────────────────────────────────

def test_persist_and_load_component_result(db_session):
    from ai_resume_c11.persistence import persist_component_result, load_component_result

    analysis_id = uuid.uuid4()
    result = {"ats_score": 82.5, "issues": ["multi-column layout"]}
    persist_component_result(analysis_id, "c3-ats-check", result)

    loaded = load_component_result(analysis_id, "c3-ats-check")
    assert loaded is not None
    assert loaded["ats_score"] == 82.5


# ─── Unique constraint on (resume_id, version_number) ───────────────────────

def test_duplicate_version_number_raises(db_session):
    from ai_resume_c11.models import ResumeVersion
    from sqlalchemy.exc import IntegrityError

    resume_id = uuid.uuid4()
    v = ResumeVersion(
        id=uuid.uuid4(),
        resume_id=resume_id,
        version_number=1,
        content={"x": 1},
    )
    db_session.add(v)
    db_session.commit()

    v_dup = ResumeVersion(
        id=uuid.uuid4(),
        resume_id=resume_id,
        version_number=1,  # duplicate!
        content={"x": 2},
    )
    db_session.add(v_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
