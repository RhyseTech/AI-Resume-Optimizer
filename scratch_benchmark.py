import asyncio
import os
import json
import uuid
import sys
from pathlib import Path

base = Path("E:/RHYSETECH/product/AI-Resume-Optimizer/AI-Resume-Optimizer")
sys.path.insert(0, str(base / "services/c1-resume-parser/src"))
sys.path.insert(0, str(base / "services/c2-jd-parser/src"))
sys.path.insert(0, str(base / "services/c3-ats-check/src"))
sys.path.insert(0, str(base / "services/c4-match-skill-gap/src"))
sys.path.insert(0, str(base / "services/c11-platform/src"))
sys.path.insert(0, str(base / "services/c7-resume-rewriter/src"))

os.environ["STORAGE_BACKEND"] = "local"
os.environ["UPLOAD_DIR"] = str(base / "uploads")

from ai_resume_c1.app.main import _parse as parse_resume
from ai_resume_c2.app.main import _parse as parse_jd, JDParseRequest
from ai_resume_c3.app.main import ATSRequest, ATSScoringEngine
from ai_resume_c4.app.main import _match as analyze_skills, MatchRequest
from ai_resume_c7.app.main import RewriteRequest
from ai_resume_c7.rewriter import rewrite

def run_benchmark():
    resume_dir = base / "sample_resume"
    jd_dir = base / "sample_jds"
    
    resumes = list(resume_dir.glob("*.pdf"))
    jds = list(jd_dir.glob("*.txt"))
    
    print(f"Found {len(resumes)} resumes and {len(jds)} JDs.")
    
    # 1. Parse all resumes
    parsed_resumes = {}
    for r in resumes:
        r_id = uuid.uuid4()
        parsed = parse_resume(r_id, r.name, r.read_bytes())
        parsed_resumes[r.name] = parsed
        
    # 2. Parse all JDs
    parsed_jds = {}
    for j in jds:
        j_id = uuid.uuid4()
        req = JDParseRequest(jd_id=j_id, raw_text=j.read_text(encoding="utf-8"))
        parsed = parse_jd(req)
        parsed_jds[j.name] = parsed
        
    results = []
    
    # 3. Matrix
    for r_name, r_data in parsed_resumes.items():
        for j_name, j_data in parsed_jds.items():
            try:
                # Get C4 match
                c4_req = MatchRequest(
                    resume_json=r_data["resume_json"],
                    jd_json=j_data["jd_json"]
                )
                c4_res = analyze_skills(c4_req)
                
                import base64
                b64_str = base64.b64encode((resume_dir / r_name).read_bytes()).decode("utf-8")
                
                # Get C3 scoring
                c3_req = ATSRequest(
                    resume_json=r_data["resume_json"],
                    jd_json=j_data["jd_json"],
                    jd_match_result=c4_res,
                    raw_file_bytes_b64=b64_str,
                    storage_key=None
                )
                engine = ATSScoringEngine(c3_req)
                
                score_report = engine.score()
                rep = score_report["detailed_report"]
                results.append({
                    "Resume": r_name,
                    "JD": j_name,
                    "Parseability": rep["resume_quality"]["components"]["parseability"]["score"],
                    "ATS Essentials": rep["resume_quality"]["components"]["ats_essentials"]["score"],
                    "Content Quality": rep["resume_quality"]["components"]["content_quality"]["score"],
                    "Recruiter Signals": rep["resume_quality"]["components"]["recruiter_signals"]["score"],
                    "Required Match": rep["job_fit"]["components"]["required_skills"]["score"],
                    "Preferred Match": rep["job_fit"]["components"]["preferred_skills"]["score"],
                    "Responsibility Match": rep["job_fit"]["components"]["responsibilities"]["score"],
                    "Experience Match": rep["job_fit"]["components"]["experience"]["score"],
                    "Role Alignment": rep["job_fit"]["components"]["role_alignment"]["score"],
                    "Resume Quality": rep["resume_quality"]["score"],
                    "Job Fit": rep["job_fit"]["score"],
                    "Final ATS Score": rep["final_score"],
                    "Required Coverage": rep["job_fit"]["components"]["required_skills"]["score"],
                    "Critical Penalty": rep["score_waterfall"]["critical_requirement_penalty"],
                })
            except Exception as e:
                print(f"Error on {r_name} x {j_name}: {e}")
                
    # Output
    with open("benchmark_matrix.json", "w") as f:
        json.dump(results, f, indent=2)
        
    print("Matrix created.")

if __name__ == "__main__":
    run_benchmark()
