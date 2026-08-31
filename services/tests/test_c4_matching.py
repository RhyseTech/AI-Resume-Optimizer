import pytest
from ai_resume_c4.app.main import MatchRequest, _match

def test_keyword_stuffing_sensitivity():
    # Baseline JD
    jd_json = {
        "required_skills": [
            {"name": "Python"},
            {"name": "Kafka"},
            {"name": "AWS"}
        ]
    }
    
    # 1. Resume A: No Kafka
    resume_a = {
        "skills_inventory": [{"name": "Python"}, {"name": "AWS"}],
        "sections": []
    }
    
    # 2. Resume B: Kafka stuffed in skills_inventory (WEAK)
    resume_b = {
        "skills_inventory": [{"name": "Python"}, {"name": "AWS"}, {"name": "Kafka"}],
        "sections": []
    }
    
    # 3. Resume C: Kafka in an experience bullet (STRONG)
    resume_c = {
        "skills_inventory": [{"name": "Python"}, {"name": "AWS"}],
        "sections": [
            {
                "type": "experience",
                "entries": [
                    {
                        "text": "Designed Kafka streaming pipelines processing 5M events/day."
                    }
                ]
            }
        ]
    }
    
    match_a = _match(MatchRequest(resume_json=resume_a, jd_json=jd_json))
    match_b = _match(MatchRequest(resume_json=resume_b, jd_json=jd_json))
    match_c = _match(MatchRequest(resume_json=resume_c, jd_json=jd_json))
    
    score_a = match_a["jd_match_score"]
    score_b = match_b["jd_match_score"]
    score_c = match_c["jd_match_score"]
    
    print(f"Base: {score_a}, Stuffed: {score_b}, Applied: {score_c}")
    
    # Keyword stuffing should yield a very minor bump compared to baseline
    assert score_b > score_a
    assert (score_b - score_a) <= 5 # Configured to only give fractional points
    
    # Applied experience should yield a much larger bump
    assert score_c > score_b
    assert (score_c - score_a) > (score_b - score_a) * 2

def test_output_schema():
    jd_json = {
        "required_skills": [{"name": "Python"}, {"name": "AWS"}, {"name": "SQL"}],
        "responsibilities": ["Pipeline design", "Spark optimization"],
        "experience_years": 5.0
    }
    resume_json = {
        "skills_inventory": [{"name": "Python"}],
        "sections": [
            {
                "type": "experience",
                "entries": [
                    {
                        "start_date": "2018-01",
                        "end_date": "2024-01",
                        "text": "Deployed infrastructure to AWS.",
                        "bullets": ["Wrote Pipeline design docs", "Did Postgres work"]
                    }
                ]
            }
        ]
    }
    
    result = _match(MatchRequest(resume_json=resume_json, jd_json=jd_json))
    
    # Check Required Skills Output
    req_skills = result["required_skills"]
    assert len(req_skills) == 3
    
    python_res = next(r for r in req_skills if r["name"] == "Python")
    assert python_res["relationship"] == "⚠️ Exact"
    assert python_res["evidence"] == "WEAK" # only in skills_inventory
    
    aws_res = next(r for r in req_skills if r["name"] == "AWS")
    assert aws_res["relationship"] == "✅ Acronym" or aws_res["relationship"] == "✅ Exact"
    assert aws_res["evidence"] == "STRONG" # from experience bullet
    
    sql_res = next(r for r in req_skills if r["name"] == "SQL")
    assert sql_res["relationship"] == "✅ Child"
    assert sql_res["evidence"] == "STRONG" # because it found Postgres!
    
    # Check Responsibilities
    resps = result["responsibilities"]
    assert len(resps) == 2
    pipe_resp = next(r for r in resps if "Pipeline design" in r["description"])
    assert "✅" in pipe_resp["match"] or "⚠️" in pipe_resp["match"]
    
    # Check Experience
    exp = result["experience"]
    assert exp["required_years"] == 5.0
    assert exp["actual_years"] >= 5.0
    assert exp["status"] == "✅"

