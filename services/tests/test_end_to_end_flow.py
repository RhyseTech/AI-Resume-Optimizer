from uuid import uuid4

from ai_resume_c1.app.main import _parse
from ai_resume_c3.app.main import ATSRequest, _score as ats_score
from ai_resume_c4.app.main import MatchRequest, _score as match_score
from ai_resume_c5.app.main import ValidationRequest, _validate
from ai_resume_c7 import rewriter
from ai_resume_c8.app.main import ReportInput, _report


def test_upload_parse_score_gate_rewrite_report(monkeypatch):
    resume_id = uuid4()
    parsed = _parse(resume_id, "resume.pdf", b"not-a-real-pdf")
    resume_json = parsed["resume_json"]
    jd_json = {"schema_version": "1.0.0", "jd_id": str(uuid4()), "title": "Data Engineer", "required_skills": ["Python"], "preferred_skills": [], "experience_years": None, "education": None, "responsibilities": []}

    ats = ats_score(ATSRequest(resume_json=resume_json, raw_file_layout={"tables": False}))
    match = match_score(MatchRequest(resume_json=resume_json, jd_json=jd_json))
    plan = {"schema_version": "1.0.0", "plan_id": str(uuid4()), "analysis_id": str(uuid4()), "changes": [{"target_field": "summary.0", "proposed_change": "Clarify source text", "justification": "Existing parsed span", "source_evidence_ref": "span-0", "constraint_flags": ["require_evidence", "no_metric_invention"]}]}
    gate = _validate(ValidationRequest(resume_json=resume_json, rewrite_plan_json=plan))
    assert gate["gate_passed"] is True

    monkeypatch.setattr(rewriter, "_call_groq", lambda source, change: (source + " (clarified)", {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}))
    rewritten = rewriter.rewrite(resume_json, gate["gate_passed"], gate["approved_changes"])
    assert rewritten["gate_passed"] is True
    report = _report(ReportInput(original_ats_score=ats["ats_score"], original_jd_match_score=match["jd_match_score"], rewritten_ats_score=ats["ats_score"], rewritten_jd_match_score=match["jd_match_score"], resume_version_id=uuid4()))
    assert "before" in report and "after" in report and "delta" in report
