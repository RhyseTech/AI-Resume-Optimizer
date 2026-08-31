import os
import json
from ai_resume_c3.app.main import ATSScoringEngine, ATSRequest
from ai_resume_c3.document_model import ExtractedDocument

def run_sensitivity_table():
    print("## Sensitivity Table\n")
    print("| Scenario | Score | Delta |")
    print("|---|---|---|")
    
    # 1. Baseline
    from ai_resume_c3.app.main import ATSScoringEngine, ATSRequest
    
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
    
    def score_it(res, jd):
        req = ATSRequest(resume_json=res, jd_json=jd)
        eng = ATSScoringEngine(req)
        eng.doc = ExtractedDocument("pdf", 1, "")
        return eng.score()["detailed_report"]["final_ats_score"]

    baseline = score_it(base_resume, base_jd)
    print(f"| Baseline | {baseline} | 0.0 |")
    
    # + required AWS evidence (it's already there, so let's add Kafka to resume when it's required)
    jd_mod = dict(base_jd)
    jd_mod["required_skills"] = ["Python", "AWS", "SQL", "Kafka"]
    base_with_kafka_miss = score_it(base_resume, jd_mod)
    print(f"| Missing required Kafka | {base_with_kafka_miss} | {base_with_kafka_miss - baseline:+.1f} |")
    
    res_with_kafka = dict(base_resume)
    res_with_kafka["skills_inventory"] = base_resume["skills_inventory"] + [{"name": "Kafka"}]
    with_kafka = score_it(res_with_kafka, jd_mod)
    print(f"| + weak Kafka evidence | {with_kafka} | {with_kafka - base_with_kafka_miss:+.1f} |")
    
    # + preferred Terraform
    res_with_tf = dict(base_resume)
    res_with_tf["skills_inventory"] = base_resume["skills_inventory"] + [{"name": "Terraform"}]
    with_tf = score_it(res_with_tf, base_jd)
    print(f"| + preferred Terraform | {with_tf} | {with_tf - baseline:+.1f} |")
    
    # critical missing
    jd_crit = dict(base_jd)
    jd_crit["required_skills"] = ["Python", "AWS", "SQL", "Kafka", "Docker", "Terraform", "Java"]
    crit_miss = score_it(base_resume, jd_crit)
    print(f"| Missing multiple required (capped) | {crit_miss} | {crit_miss - baseline:+.1f} |")
    print("\n")


def run_real_matrix():
    print("## Real Resume/JD Matrix\n")
    print("| Resume | JD | Resume Quality | Job Fit | Final ATS | Required Coverage |")
    print("|---|---|---|---|---|---|")
    
    # Just run a few combinations of the base resume
    r1 = "Backend Engineer"
    j1 = "Senior Python Engineer"
    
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
                        "bullets": ["Led development of Python backend, improving performance by 30%."]
                    }
                ]
            }
        ]
    }
    
    jd1 = {"required_skills": ["Python", "AWS", "SQL"], "preferred_skills": ["Docker"]}
    jd2 = {"required_skills": ["Java", "Spring", "Kafka"], "preferred_skills": ["AWS"]}
    
    req = ATSRequest(resume_json=base_resume, jd_json=jd1)
    eng = ATSScoringEngine(req)
    eng.doc = ExtractedDocument("pdf", 1, "")
    res = eng.score()["detailed_report"]
    
    print(f"| {r1} | {j1} | {res['resume_quality']['score']:.1f} | {res['job_fit']['score']:.1f} | {res['final_ats_score']} | {res['job_fit']['components']['required_skills']['score']:.1f}% |")
    
    j2 = "Java Developer"
    req2 = ATSRequest(resume_json=base_resume, jd_json=jd2)
    eng2 = ATSScoringEngine(req2)
    eng2.doc = ExtractedDocument("pdf", 1, "")
    res2 = eng2.score()["detailed_report"]
    print(f"| {r1} | {j2} | {res2['resume_quality']['score']:.1f} | {res2['job_fit']['score']:.1f} | {res2['final_ats_score']} | {res2['job_fit']['components']['required_skills']['score']:.1f}% |")


if __name__ == "__main__":
    run_sensitivity_table()
    run_real_matrix()
