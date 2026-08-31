from uuid import uuid4

from ai_resume_contracts import validate_rewrite_plan
from ai_resume_c4.app.main import MatchRequest, _score
from ai_resume_c5.app.main import ValidationRequest, _validate
from ai_resume_c8.app.main import ReportInput, _report


def test_c4_uses_resolved_skill_formula_and_thresholds():
    result = _score(MatchRequest(resume_json={"skills_inventory": [{"name": "Python"}]}, jd_json={"required_skills": ["Python"], "preferred_skills": [], "experience_years": None, "education": None}))
    assert any(x in result["required_skills"][0]["relationship"] for x in ["Exact", "Alias", "Related", "Child"])
    assert result["required_skills"][0]["score_contribution"] > 0
    assert result["jd_match_score"] > 0


def test_c5_rejects_missing_evidence_as_hard_gate():
    plan = {"schema_version": "1.0.0", "plan_id": str(uuid4()), "analysis_id": str(uuid4()), "changes": [{"target_field": "experience.0", "proposed_change": "Add claim", "justification": "gap", "source_evidence_ref": "missing", "constraint_flags": ["require_evidence"]}]}
    validate_rewrite_plan(plan)
    result = _validate(ValidationRequest(resume_json={"sections": [], "skills_inventory": []}, rewrite_plan_json=plan))
    assert result["gate_passed"] is False
    assert result["approved_changes"] == []


def test_c8_composite_is_display_only_average():
    result = _report(ReportInput(original_ats_score=60, original_jd_match_score=80, rewritten_ats_score=70, rewritten_jd_match_score=90, resume_version_id=uuid4()))
    assert result["before"]["composite"] == 70
    assert result["after"]["composite"] == 80
    assert result["delta"] == 10
