import pytest
from ai_resume_c3.app.main import ATSScoringEngine, ATSRequest
from ai_resume_c3.document_model import ExtractedDocument

def create_base_req(resume_mod=None, jd_mod=None) -> ATSRequest:
    base_resume = {
        "contact_info": {"email": "test@test.com", "phone": "555-1234", "links": ["linkedin.com/in/test"]},
        "summary": "Experienced engineer.",
        "skills_inventory": [{"name": "Python"}, {"name": "AWS"}, {"name": "SQL"}],
        "sections": [
            {
                "type": "experience",
                "entries": [
                    {
                        "title": "Software Engineer",
                        "organization": "Tech Corp",
                        "text": "Developed scalable microservices.",
                        "bullets": [
                            "Led development of Python backend, improving performance by 30%.",
                            "Managed AWS infrastructure and deployed with SQL databases."
                        ]
                    }
                ]
            }
        ]
    }
    
    base_jd = {
        "required_skills": ["Python", "AWS", "SQL"],
        "preferred_skills": ["Docker", "Terraform"]
    }
    
    if resume_mod:
        base_resume.update(resume_mod)
    if jd_mod:
        base_jd.update(jd_mod)
        
    return ATSRequest(resume_json=base_resume, jd_json=base_jd)


def test_final_score_monotonicity_and_sensitivity():
    # 1. Baseline
    req_base = create_base_req()
    engine_base = ATSScoringEngine(req_base)
    engine_base.doc = ExtractedDocument("pdf", 1, "")
    res_base = engine_base.score()
    base_score = res_base["detailed_report"]["final_score"]
    
    # 2. Add Preferred Skill
    req_pref = create_base_req(
        resume_mod={"skills_inventory": [{"name": "Python"}, {"name": "AWS"}, {"name": "SQL"}, {"name": "Docker"}]}
    )
    engine_pref = ATSScoringEngine(req_pref)
    engine_pref.doc = ExtractedDocument("pdf", 1, "")
    res_pref = engine_pref.score()
    pref_score = res_pref["detailed_report"]["final_score"]
    
    assert pref_score > base_score, "Adding a preferred skill should increase score."
    
    # 3. Missing Required Skill (Soft Penalty but dominant)
    req_miss = create_base_req(
        jd_mod={"required_skills": ["Python", "AWS", "SQL", "Kafka"]}
    )
    engine_miss = ATSScoringEngine(req_miss)
    engine_miss.doc = ExtractedDocument("pdf", 1, "")
    res_miss = engine_miss.score()
    miss_score = res_miss["detailed_report"]["final_score"]
    
    assert miss_score < base_score, "Missing a required skill should decrease score."
    assert (base_score - miss_score) > (pref_score - base_score), "Missing required skill should hurt more than gaining preferred skill helps."
    
    # 4. Critical Required Skill Cap (<50% coverage)
    req_crit = create_base_req(
        jd_mod={"required_skills": ["Python", "AWS", "SQL", "Kafka", "Databricks", "Spark", "Scala"]}
    )
    engine_crit = ATSScoringEngine(req_crit)
    engine_crit.doc = ExtractedDocument("pdf", 1, "")
    res_crit = engine_crit.score()
    crit_score = res_crit["detailed_report"]["final_score"]
    
    assert crit_score <= 65.0, "Score should be capped at 65.0 when required coverage is <50%"
    assert res_crit["detailed_report"]["score_waterfall"]["required_coverage_cap_applied"] is True


def test_irrelevant_keyword_stuffing():
    req_base = create_base_req()
    engine_base = ATSScoringEngine(req_base)
    engine_base.doc = ExtractedDocument("pdf", 1, "")
    res_base = engine_base.score()
    
    # Add Kubernetes to JD
    req_k8s = create_base_req(jd_mod={"required_skills": ["Python", "AWS", "SQL", "Kubernetes"]})
    
    # 1. Stuffed only in skills_inventory (weak)
    req_stuffed = create_base_req(
        resume_mod={"skills_inventory": [{"name": "Python"}, {"name": "AWS"}, {"name": "SQL"}, {"name": "Kubernetes"}]},
        jd_mod={"required_skills": ["Python", "AWS", "SQL", "Kubernetes"]}
    )
    
    # 2. Strong evidence in experience bullets
    req_strong = create_base_req(
        jd_mod={"required_skills": ["Python", "AWS", "SQL", "Kubernetes"]}
    )
    req_strong.resume_json["skills_inventory"].append({"name": "Kubernetes"})
    req_strong.resume_json["sections"][0]["entries"][0]["bullets"].append("Managed Kubernetes clusters processing 10k RPS.")
    
    res_stuffed = ATSScoringEngine(req_stuffed)
    res_stuffed.doc = ExtractedDocument("pdf", 1, "")
    score_stuffed = res_stuffed.score()["detailed_report"]["final_score"]
    
    res_strong = ATSScoringEngine(req_strong)
    res_strong.doc = ExtractedDocument("pdf", 1, "")
    score_strong = res_strong.score()["detailed_report"]["final_score"]
    
    # Both should be > base without k8s in JD? No, base without k8s in JD had 100% req match.
    # We should compare them against each other. Strong evidence should yield higher Job Fit.
    assert score_strong > score_stuffed


def test_content_jd_independence():
    req_a = create_base_req(jd_mod={"required_skills": ["Python"]})
    req_b = create_base_req(jd_mod={"required_skills": ["Java", "C++"]})
    
    engine_a = ATSScoringEngine(req_a)
    engine_a.doc = ExtractedDocument("pdf", 1, "")
    res_a = engine_a.score()["detailed_report"]
    
    engine_b = ATSScoringEngine(req_b)
    engine_b.doc = ExtractedDocument("pdf", 1, "")
    res_b = engine_b.score()["detailed_report"]
    
    assert res_a["resume_quality"]["score"] == res_b["resume_quality"]["score"]
    assert res_a["resume_quality"]["components"]["parseability"]["score"] == res_b["resume_quality"]["components"]["parseability"]["score"]
    assert res_a["resume_quality"]["components"]["ats_essentials"]["score"] == res_b["resume_quality"]["components"]["ats_essentials"]["score"]
    assert res_a["resume_quality"]["components"]["content_quality"]["score"] == res_b["resume_quality"]["components"]["content_quality"]["score"]
    assert res_a["resume_quality"]["components"]["recruiter_signals"]["score"] == res_b["resume_quality"]["components"]["recruiter_signals"]["score"]
    
    assert res_a["job_fit"]["score"] != res_b["job_fit"]["score"]


def test_determinism():
    req = create_base_req()
    engine = ATSScoringEngine(req)
    engine.doc = ExtractedDocument("pdf", 1, "")
    run1 = engine.score()["detailed_report"]
    
    for _ in range(5):
        engine_n = ATSScoringEngine(req)
        engine_n.doc = ExtractedDocument("pdf", 1, "")
        run_n = engine_n.score()["detailed_report"]
        assert run1["final_score"] == run_n["final_score"]
        assert run1["resume_quality"]["score"] == run_n["resume_quality"]["score"]
        assert run1["job_fit"]["score"] == run_n["job_fit"]["score"]


def test_score_bounds():
    req = create_base_req()
    engine = ATSScoringEngine(req)
    engine.doc = ExtractedDocument("pdf", 1, "")
    res = engine.score()["detailed_report"]
    
    assert 0 <= res["final_score"] <= 100
    assert 0 <= res["resume_quality"]["score"] <= 100
    assert 0 <= res["job_fit"]["score"] <= 100
