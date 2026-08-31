import os
import json
from ai_resume_c3.app.main import ATSScoringEngine, ATSRequest
from ai_resume_c3.document_model import ExtractedDocument
from ai_resume_c3.ats.scoring.models import FinalATSReport

def run_audit():
    # Base configuration from previous run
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
        "preferred_skills": ["Docker"]
    }

    req = ATSRequest(resume_json=base_resume, jd_json=base_jd)
    eng = ATSScoringEngine(req)
    # Give it an empty doc like before
    eng.doc = ExtractedDocument("pdf", 1, "")
    res = eng.score()
    
    report: dict = res["detailed_report"]
    
    print("=== 2. INVESTIGATE RESUME QUALITY = 24.7 ===")
    rq = report["resume_quality"]
    print(f"Total Resume Quality Score: {rq['score']}")
    
    comps = rq["components"]
    
    print(f"{'Category':<20} | {'Raw Score':<10} | {'Weight':<8} | {'Contribution':<12}")
    print("-" * 60)
    for k, v in comps.items():
        print(f"{k:<20} | {v['score']:<10.2f} | {v['weight']:<8.2f} | {v['contribution']:<12.2f}")
    
    print("\nCalculation Check:")
    sum_contributions = sum(v["contribution"] for v in comps.values())
    print(f"Sum of contributions: {sum_contributions:.2f}")
    print(f"Reported score: {rq['score']:.2f}")

    print("\n=== FINAL SCORE BREAKDOWN ===")
    jf = report["job_fit"]
    print(f"Total Job Fit Score: {jf['score']}")
    jf_comps = jf["components"]
    print(f"{'Category':<25} | {'Raw Score':<10} | {'Weight':<8} | {'Contribution':<12}")
    print("-" * 65)
    for k, v in jf_comps.items():
        print(f"{k:<25} | {v['score']:<10.2f} | {v['weight']:<8.2f} | {v['contribution']:<12.2f}")

    print("\nCalculation Check (Job Fit):")
    sum_jf_contribs = sum(v["contribution"] for v in jf_comps.values())
    print(f"Sum of contributions: {sum_jf_contribs:.2f}")
    print(f"Reported score: {jf['score']:.2f}")

if __name__ == "__main__":
    run_audit()
