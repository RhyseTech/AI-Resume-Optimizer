import pytest
import datetime
from ai_resume_c4.app.main import _extract_resume_experience_years, _experience_score

def test_extract_resume_experience_years():
    today = datetime.date(2025, 1, 1)
    
    # 1. Exact requirement match (handled via _experience_score, here we just check extraction)
    # 6. Sequential employment
    resume_json = {
        "sections": [
            {
                "type": "experience",
                "entries": [
                    {"start_date": "Jan 2020", "end_date": "Dec 2020"},
                    {"start_date": "Jan 2021", "end_date": "Dec 2021"}
                ]
            }
        ]
    }
    # 2020-01-01 to 2020-12-01 = 335 days
    # 2021-01-01 to 2021-12-01 = 334 days
    # Total = 669 days / 365.25 = 1.83 years
    years = _extract_resume_experience_years(resume_json, today)
    assert round(years, 2) == 1.83
    
    # 7. Overlapping employment
    # 8. Duplicate employment
    resume_json = {
        "sections": [
            {
                "type": "experience",
                "entries": [
                    {"start_date": "Jan 2020", "end_date": "Dec 2021"},
                    {"start_date": "Jun 2020", "end_date": "Dec 2022"},
                    {"start_date": "Jan 2020", "end_date": "Dec 2021"} # duplicate
                ]
            }
        ]
    }
    # Merges to Jan 2020 to Dec 2022
    # 2020-01-01 to 2022-12-01 = 1065 days
    years = _extract_resume_experience_years(resume_json, today)
    assert round(years, 2) == round(1065 / 365.25, 2)
    
    # 5. Current employment
    resume_json = {
        "sections": [
            {
                "type": "experience",
                "entries": [
                    {"start_date": "Jan 2024", "end_date": "Present"}
                ]
            }
        ]
    }
    # 2024-01-01 to 2025-01-01 = 366 days
    years = _extract_resume_experience_years(resume_json, today)
    assert round(years, 2) == round(366 / 365.25, 2)
    
    # 9. Missing start date
    # 10. Missing end date
    # 11. Invalid date
    # 12. Future date
    resume_json = {
        "sections": [
            {
                "type": "experience",
                "entries": [
                    {"end_date": "Dec 2021"}, # missing start
                    {"start_date": "Jan 2020"}, # missing end
                    {"start_date": "Invalid", "end_date": "Dec 2021"}, # invalid start
                    {"start_date": "Jan 2026", "end_date": "Dec 2026"}, # future start (rejected)
                    {"start_date": "Jan 2024", "end_date": "Dec 2026"} # future end (clamped to today)
                ]
            }
        ]
    }
    # Only the clamped one produces an interval: 2024-01-01 to 2025-01-01 (clamped) -> 366 days
    years = _extract_resume_experience_years(resume_json, today)
    assert round(years, 2) == round(366 / 365.25, 2)
    
    # 14. Resume with no experience
    resume_json = {"sections": []}
    assert _extract_resume_experience_years(resume_json, today) is None

def test_experience_score_logic():
    # Helper to mock today just for testing logic bounds
    jd_req = {"experience_years": "5 years"}
    
    # 1. Exact match
    res_json = {"experience_years": 5}
    res = _experience_score(res_json, jd_req)
    assert res["score"] == 1.0
    
    # 2. Insufficient experience
    res_json = {"experience_years": 3}
    res = _experience_score(res_json, jd_req)
    assert res["score"] == 0.6
    
    # 3. Excess experience
    res_json = {"experience_years": 10}
    res = _experience_score(res_json, jd_req)
    assert res["score"] == 1.0
    
    # 4. Zero experience
    res_json = {"experience_years": 0}
    res = _experience_score(res_json, jd_req)
    assert res["score"] == 0.0
    
    # 13. No JD requirement
    res = _experience_score({"experience_years": 5}, {})
    assert res["score"] == 1.0
    
    # 15. Range JD requirement
    res = _experience_score({"experience_years": 5}, {"experience_years": "4-6 years"})
    # 4-6 averages to 5
    assert res["score"] == 1.0
