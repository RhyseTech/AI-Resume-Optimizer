import pytest
from unittest.mock import patch
from uuid import uuid4
from ai_resume_c8.app.main import create_report, ReportInput

@patch("ai_resume_c8.app.main._ats_score")
@patch("ai_resume_c8.app.main._jd_score")
@patch("ai_resume_c8.app.main.persist_resume_version")
@patch("ai_resume_c8.app.main.persist_component_result")
def test_c8_validation_gates_pass(mock_persist_comp, mock_persist_res, mock_jd, mock_ats):
    mock_ats.return_value = {
        "ats_score": 60,
        "detailed_report": {
            "final_score": 60,
            "job_fit": {"score": 60},
            "resume_quality": {
                "components": {
                    "ats_essentials": {"score": 100},
                    "parseability": {"score": 100}
                }
            }
        }
    }
    mock_jd.return_value = {"jd_match_score": 60}
    mock_persist_res.return_value = 2

    # Simulate a successful rewrite that increases scores globally
    payload = ReportInput(
        resume_id=str(uuid4()),
        original_ats_score=50,
        original_jd_match_score=50,
        rewritten_resume_json={"content": "mock"},
        jd_json={"content": "mock"},
        optimization_objective="global",
        original_detailed_report={
            "final_score": 50,
            "job_fit": {"score": 50},
            "resume_quality": {
                "components": {
                    "ats_essentials": {"score": 100},
                    "parseability": {"score": 100},
                    "content_quality": {"score": 50}
                }
            }
        }
    )
    
    report = create_report(uuid4(), payload)
    
    assert report["validation"]["passed"] is True
    assert len(report["validation"]["failure_reasons"]) == 0
    mock_persist_res.assert_called_once()

@patch("ai_resume_c8.app.main._ats_score")
@patch("ai_resume_c8.app.main._jd_score")
@patch("ai_resume_c8.app.main.persist_resume_version")
@patch("ai_resume_c8.app.main.persist_component_result")
def test_c8_validation_gates_fail_regression(mock_persist_comp, mock_persist_res, mock_jd, mock_ats):
    # Simulate a rewrite that lowers the ATS essentials score (layout broken)
    mock_ats.return_value = {
        "ats_score": 60,
        "detailed_report": {
            "final_score": 60,
            "job_fit": {"score": 60},
            "resume_quality": {
                "components": {
                    "ats_essentials": {"score": 50}, # Dropped from 100
                    "parseability": {"score": 100}
                }
            }
        }
    }
    mock_jd.return_value = {"jd_match_score": 60}

    payload = ReportInput(
        resume_id=str(uuid4()),
        original_ats_score=50,
        original_jd_match_score=50,
        rewritten_resume_json={"content": "mock"},
        jd_json={"content": "mock"},
        optimization_objective="global",
        original_detailed_report={
            "final_score": 50,
            "job_fit": {"score": 50},
            "resume_quality": {
                "components": {
                    "ats_essentials": {"score": 100},
                    "parseability": {"score": 100},
                    "content_quality": {"score": 50}
                }
            }
        }
    )
    
    report = create_report(uuid4(), payload)
    
    assert report["validation"]["passed"] is False
    assert "ATS Essentials degraded" in report["validation"]["failure_reasons"][0]
    
    # Assert it DID NOT persist the new version because it failed validation
    mock_persist_res.assert_not_called()

@patch("ai_resume_c8.app.main._ats_score")
@patch("ai_resume_c8.app.main._jd_score")
@patch("ai_resume_c8.app.main.persist_resume_version")
@patch("ai_resume_c8.app.main.persist_component_result")
def test_c8_validation_gates_objective_formatting(mock_persist_comp, mock_persist_res, mock_jd, mock_ats):
    # Simulate a rewrite that targets formatting. ATS Essentials goes up. JD Match stays the same.
    mock_ats.return_value = {
        "ats_score": 60,
        "detailed_report": {
            "final_score": 60,
            "job_fit": {"score": 50},
            "resume_quality": {
                "components": {
                    "ats_essentials": {"score": 100}, # Improved from 50
                    "parseability": {"score": 100},
                    "content_quality": {"score": 50}
                }
            }
        }
    }
    mock_jd.return_value = {"jd_match_score": 50}
    mock_persist_res.return_value = 2

    payload = ReportInput(
        resume_id=str(uuid4()),
        original_ats_score=50,
        original_jd_match_score=50,
        rewritten_resume_json={"content": "mock"},
        jd_json={"content": "mock"},
        optimization_objective="formatting",
        original_detailed_report={
            "final_score": 50,
            "job_fit": {"score": 50},
            "resume_quality": {
                "components": {
                    "ats_essentials": {"score": 50},
                    "parseability": {"score": 100},
                    "content_quality": {"score": 50}
                }
            }
        }
    )
    
    report = create_report(uuid4(), payload)
    
    # Must pass because it achieved formatting target and harmed nothing, even though JD Match didn't increase
    assert report["validation"]["passed"] is True
    mock_persist_res.assert_called_once()
