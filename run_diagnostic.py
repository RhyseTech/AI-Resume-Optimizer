import os
import json
import uuid
import sys
from pathlib import Path

# Add src to path
base = Path("E:/RHYSETECH/product/AI-Resume-Optimizer/AI-Resume-Optimizer")
sys.path.insert(0, str(base / "services/c1-resume-parser/src"))
sys.path.insert(0, str(base / "services/c3-ats-check/src"))
sys.path.insert(0, str(base / "services/c11-platform/src"))

os.environ["STORAGE_BACKEND"] = "local"
os.environ["UPLOAD_DIR"] = str(base / "uploads")

from ai_resume_c1.app.main import _parse
from ai_resume_c3.app.main import ATSRequest, ATSScoringEngine

def run_diagnostics():
    sample_dir = base / "sample_resume"
    results = []
    
    # Also add edge cases
    empty_pdf = b"%PDF-1.4 %%EOF"
    
    files = list(sample_dir.glob("*.pdf")) + [("empty.pdf", empty_pdf)]
    
    for item in files:
        if isinstance(item, tuple):
            name, content = item
        else:
            name = item.name
            content = item.read_bytes()
            
        print(f"--- Processing {name} ---")
        resume_id = uuid.uuid4()
        
        try:
            # Run C1
            parsed = _parse(resume_id, name, content)
            
            # Run C3
            req = ATSRequest(
                resume_json=parsed["resume_json"],
                raw_file_bytes_b64="",
                storage_key=parsed.get("storage_key")
            )
            
            # Clear storage_key so it forces using base64 bytes for test
            req.storage_key = None
            import base64
            req.raw_file_bytes_b64 = base64.b64encode(content).decode("utf-8")
                
            engine = ATSScoringEngine(req)
            score_data = engine.score()
            
            # Content Quality
            content_score = score_data["categories"]["content_quality"]
            
            # Find the check results related to content quality (they are in issues)
            # Actually, `engine.content_report` has all the stats since we attached it in _compute_content_quality
            if hasattr(engine, 'content_report') and engine.content_report:
                report = engine.content_report
                res = {
                    "filename": name,
                    "bullets": report.total_bullets,
                    "quantified": report.quantified_bullets,
                    "outcome": report.outcome_bullets,
                    "responsibility_only": report.responsibility_bullets,
                    "weak_bullets": report.weak_bullets,
                    "content_score": report.score,
                    "top_issues": [iss["evidence"] for iss in score_data["issues"] if iss["category"] == "content_quality" and iss["status"] in ["warning", "fail"]][:5]
                }
            else:
                res = {
                    "filename": name,
                    "bullets": 0,
                    "content_score": content_score,
                    "top_issues": []
                }
            results.append(res)
            print(f"Content Score: {res.get('content_score', 0)}/25, Bullets: {res.get('bullets', 0)}, Top Issues: {len(res.get('top_issues', []))}")
        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"Error on {name}: {e}")
            
    with open("diagnostic_results.json", "w") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    run_diagnostics()
