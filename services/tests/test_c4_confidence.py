import pytest
from ai_resume_c4.app.main import _skill_confidence

def test_confidence_hierarchical():
    # Mock resume_skills and resume_text
    
    # CASE 1: Exact match (Python)
    # Even if semantic is low, exact = 1.0 -> confidence = 1.0 -> present
    res1 = _skill_confidence("Python", ["Python"], "Some random text about Python")
    assert res1["evidence"]["exact"] is True
    assert res1["confidence"] == 1.0
    assert res1["status"] == "present"

    # CASE 2: Alias match (Airflow -> Apache Airflow)
    res2 = _skill_confidence("Airflow", ["Apache Airflow"], "Some random text about Apache Airflow")
    assert res2["evidence"]["exact"] is False
    assert res2["evidence"]["alias"] is True
    assert res2["confidence"] == 1.0
    assert res2["status"] == "present"

    # CASE 3: Only semantic match
    # No exact, no alias, just semantic. Let's force a low semantic match.
    # Since we can't easily mock the sentence transformer inside the function, 
    # we know the semantic score will be computed. If it's low, confidence = semantic.
    res3 = _skill_confidence("Kubernetes", ["Docker"], "I deployed things using Docker containers.")
    assert res3["evidence"]["exact"] is False
    assert res3["evidence"]["alias"] is False
    # Semantic will be computed, it will be the only source of confidence.
    assert res3["confidence"] == res3["evidence"]["semantic"]
