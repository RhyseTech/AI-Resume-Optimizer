import os
import json
from ai_resume_c3.app.main import ATSScoringEngine, ATSRequest
from ai_resume_c3.document_model import ExtractedDocument
from ai_resume_c3.ats.scoring.models import FinalATSReport
from ai_resume_c3.ats.scoring.aggregator import aggregate_scores

# We will manipulate `aggregate_scores` directly for the alternative models
def run_all_audits():
    # 3. AUDIT 35% / 65%
    print("=== 3. AUDIT 35% / 65% ===")
    
    # We will simulate the component scores
    def calc_model(rq_score, jf_score, w_rq, w_jf):
        return (rq_score * w_rq) + (jf_score * w_jf)
    
    resumes = [
        {"name": "Excellent Resume, Perfect JD Match", "rq": 95, "jf": 95},
        {"name": "Terrible Resume, Perfect JD Match", "rq": 40, "jf": 95},
        {"name": "Excellent Resume, Poor JD Match", "rq": 95, "jf": 40},
        {"name": "Average Resume, Average JD Match", "rq": 70, "jf": 70},
    ]
    
    print(f"| Resume | Model A (35/65) | Model B (40/60) | Model C (30/70) | Model D (50/50) |")
    print("|---|---:|---:|---:|---:|")
    for r in resumes:
        ma = calc_model(r['rq'], r['jf'], 0.35, 0.65)
        mb = calc_model(r['rq'], r['jf'], 0.40, 0.60)
        mc = calc_model(r['rq'], r['jf'], 0.30, 0.70)
        md = calc_model(r['rq'], r['jf'], 0.50, 0.50)
        print(f"| {r['name']} | {ma:.1f} | {mb:.1f} | {mc:.1f} | {md:.1f} |")

    # 5. AUDIT REQUIRED-SKILL 50% CAP
    print("\n=== 5. AUDIT REQUIRED-SKILL CAP ===")
    
    def calc_cap(rq, jf, req_cov, threshold):
        score = calc_model(rq, jf, 0.35, 0.65)
        if req_cov < threshold:
            score = min(score, 65.0)
        return score

    test_cases = [
        {"name": "Average RQ (70), Good JF (80), Req 45%", "rq": 70, "jf": 80, "req": 45},
        {"name": "High RQ (90), High JF (90), Req 20%", "rq": 90, "jf": 90, "req": 20},
        {"name": "Low RQ (50), Avg JF (70), Req 60%", "rq": 50, "jf": 70, "req": 60},
    ]
    
    print(f"| Case | Score without cap | 30% cap | 40% cap | 50% cap | 60% cap | 70% cap |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for t in test_cases:
        base = calc_model(t['rq'], t['jf'], 0.35, 0.65)
        c30 = calc_cap(t['rq'], t['jf'], t['req'], 30)
        c40 = calc_cap(t['rq'], t['jf'], t['req'], 40)
        c50 = calc_cap(t['rq'], t['jf'], t['req'], 50)
        c60 = calc_cap(t['rq'], t['jf'], t['req'], 60)
        c70 = calc_cap(t['rq'], t['jf'], t['req'], 70)
        print(f"| {t['name']} | {base:.1f} | {c30:.1f} | {c40:.1f} | {c50:.1f} | {c60:.1f} | {c70:.1f} |")
        
    # 6. HARD CAP BEHAVIOR (Discontinuity Test)
    print("\n=== 6. HARD CAP DISCONTINUITY TEST ===")
    # Fix RQ = 80, Other JF components = 100, Required Coverage drops from 100 to 0
    print("| Required Coverage | Job Fit (Pre-cap) | Final Score |")
    print("|---|---:|---:|")
    for cov in range(100, -10, -10):
        # req weight = 45. Other weights sum to 55. Total JF = cov * 0.45 + 55
        jf = (cov * 0.45) + 55
        score = calc_model(80, jf, 0.35, 0.65)
        # current cap logic: if req < 50%, final = min(final, 65)
        final = score
        if cov < 50:
            final = min(final, 65.0)
        print(f"| {cov}% | {jf:.1f} | {final:.1f} |")


if __name__ == "__main__":
    run_all_audits()
