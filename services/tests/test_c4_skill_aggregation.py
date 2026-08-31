import pytest
from ai_resume_c4.app.main import _match, MatchRequest

def test_aggregation_all_required_present():
    jd = {"schema_version": "1.0", "required_skills": ["Python"], "preferred_skills": []}
    # Mock resume skills inside the _match by passing a resume json that will parse Python
    resume_json = {"skills_inventory": [{"name": "Python", "source_span": {}}]}
    res = _match(MatchRequest(resume_json=resume_json, jd_json=jd))
    assert res["jd_match_score"] == 68.0

def test_aggregation_all_required_missing():
    jd = {"schema_version": "1.0", "required_skills": ["Python"], "preferred_skills": []}
    resume_json = {"skills_inventory": []}
    res = _match(MatchRequest(resume_json=resume_json, jd_json=jd))
    assert res["jd_match_score"] <= 55.0  # Just semantic

def test_aggregation_preferred_included():
    jd = {"schema_version": "1.0", "required_skills": ["Python"], "preferred_skills": ["Docker"]}
    # Only Python present
    res1 = _match(MatchRequest(resume_json={"skills_inventory": [{"name": "Python"}]}, jd_json=jd))
    # Both present
    res2 = _match(MatchRequest(resume_json={"skills_inventory": [{"name": "Python"}, {"name": "Docker"}]}, jd_json=jd))
    
    assert res1["jd_match_score"] < res2["jd_match_score"]

def test_empty_lists():
    res = _match(MatchRequest(resume_json={"skills_inventory": []}, jd_json={"required_skills": [], "preferred_skills": []}))
    assert res["jd_match_score"] == 100.0 # If no skills requested, score is baseline + experience max = 100.0
