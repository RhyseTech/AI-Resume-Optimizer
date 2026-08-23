import pytest
from ai_resume_c4.app.main import _match, MatchRequest

def test_aggregation_all_required_present():
    jd = {"schema_version": "1.0", "required_skills": ["Python"], "preferred_skills": []}
    # Mock resume skills inside the _match by passing a resume json that will parse Python
    resume_json = {"skills_inventory": [{"name": "Python", "source_span": {}}]}
    res = _match(MatchRequest(resume_json=resume_json, jd_json=jd))
    assert res["component_breakdown"]["skill_score"] == 100.0

def test_aggregation_all_required_missing():
    jd = {"schema_version": "1.0", "required_skills": ["Python"], "preferred_skills": []}
    resume_json = {"skills_inventory": []}
    res = _match(MatchRequest(resume_json=resume_json, jd_json=jd))
    assert res["component_breakdown"]["skill_score"] < 40.0  # Just semantic

def test_aggregation_preferred_included():
    jd = {"schema_version": "1.0", "required_skills": ["Python"], "preferred_skills": ["Docker"]}
    # Only Python present
    res1 = _match(MatchRequest(resume_json={"skills_inventory": [{"name": "Python"}]}, jd_json=jd))
    # Both present
    res2 = _match(MatchRequest(resume_json={"skills_inventory": [{"name": "Python"}, {"name": "Docker"}]}, jd_json=jd))
    
    # res1 should have 1.0 for req (weight 1.0) and ~0.2 for pref (weight 0.5) -> (1.0 + 0.1) / 1.5 = 0.73
    # res2 should have 1.0 for both -> 1.5 / 1.5 = 1.0
    assert res1["component_breakdown"]["skill_score"] < res2["component_breakdown"]["skill_score"]
    assert res2["component_breakdown"]["skill_score"] == 100.0

def test_empty_lists():
    res = _match(MatchRequest(resume_json={"skills_inventory": []}, jd_json={"required_skills": [], "preferred_skills": []}))
    assert res["component_breakdown"]["skill_score"] == 100.0 # If no skills requested, score is 1.0
