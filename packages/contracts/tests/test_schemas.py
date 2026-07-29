from uuid import uuid4

from ai_resume_contracts import validate_jd, validate_resume, validate_rewrite_plan


def test_resume_contract_accepts_minimal_payload():
    validate_resume({
        "schema_version": "1.0.0", "resume_id": str(uuid4()), "sections": [],
        "skills_inventory": [], "contact_info": {}, "parse_confidence": 0.9,
    })


def test_jd_contract_accepts_minimal_payload():
    validate_jd({
        "schema_version": "1.0.0", "jd_id": str(uuid4()), "title": "Data Engineer",
        "required_skills": [], "preferred_skills": [], "experience_years": None,
        "education": None, "responsibilities": [],
    })


def test_rewrite_plan_contract_requires_evidence_reference():
    validate_rewrite_plan({
        "schema_version": "1.0.0", "plan_id": str(uuid4()), "analysis_id": str(uuid4()),
        "changes": [{"target_field": "experience.0.bullets.0", "proposed_change": "Clarify work",
                      "justification": "Existing source bullet", "source_evidence_ref": "span-1",
                      "constraint_flags": ["require_evidence"]}],
    })
