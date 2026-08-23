import pytest
from ai_resume_c4.app.main import _exact_match, _alias_match, _norm_skill, _extract_resume_skills

def test_norm_skill_preserves_punctuation():
    assert _norm_skill("C++") == "c++"
    assert _norm_skill("C#") == "c#"
    assert _norm_skill(".NET") == ".net"
    assert _norm_skill("Node.js") == "node.js"


def test_exact_match():
    skills = ["python", "c++", "c#", ".net", "java", "sql", "apache spark"]
    
    assert _exact_match("Python", skills) == 1.0
    assert _exact_match("C++", skills) == 1.0
    assert _exact_match("C#", skills) == 1.0
    assert _exact_match(".NET", skills) == 1.0
    assert _exact_match("SQL", skills) == 1.0
    assert _exact_match("Apache Spark", skills) == 1.0
    
    # Missing exactly
    assert _exact_match("Ruby", skills) == 0.0


def test_alias_match():
    # If JD is Airflow, and resume has Apache Airflow
    skills = ["apache airflow", "amazon web services", "google cloud platform", "node js", "postgres"]
    
    assert _alias_match("Airflow", skills) == 1.0
    assert _alias_match("AWS", skills) == 1.0
    assert _alias_match("GCP", skills) == 1.0
    assert _alias_match("Node.js", skills) == 1.0
    assert _alias_match("PostgreSQL", skills) == 1.0
    
    # Missing alias
    assert _alias_match("Azure", skills) == 0.0


def test_false_positive_protections():
    # Spark vs PySpark
    assert _exact_match("Spark", ["PySpark"]) == 0.0
    assert _alias_match("Spark", ["PySpark"]) == 0.0
    
    # SQL vs PostgreSQL
    assert _exact_match("SQL", ["PostgreSQL", "Postgres"]) == 0.0
    assert _alias_match("SQL", ["PostgreSQL", "Postgres"]) == 0.0
    
    # AWS vs Azure
    assert _alias_match("AWS", ["Azure"]) == 0.0
    
    # Kubernetes vs Docker
    assert _alias_match("Kubernetes", ["Docker"]) == 0.0
    assert _alias_match("Docker", ["Kubernetes"]) == 0.0
    
    # Java vs JavaScript
    assert _exact_match("Java", ["JavaScript"]) == 0.0
    assert _alias_match("Java", ["JavaScript"]) == 0.0
    
    # React vs React Native
    assert _exact_match("React", ["React Native"]) == 0.0
    assert _alias_match("React", ["React Native"]) == 0.0


def test_extract_resume_skills_prefers_inventory():
    # If skills_inventory is present, it uses it.
    resume = {
        "skills_inventory": [
            {"name": "React Native"},
            {"name": "Node.js"}
        ],
        "summary": "I am a React Native developer",
        "skills": ["Legacy Skill"]
    }
    extracted = _extract_resume_skills(resume)
    assert "React Native" in extracted
    assert "Node.js" in extracted
    assert "Legacy Skill" in extracted
    
    # It shouldn't arbitrarily split the summary and get "React"
    assert "React" not in extracted


def test_unknown_technologies():
    # LangChain, Ray, Snowflake
    assert _exact_match("LangChain", ["LangChain"]) == 1.0
    assert _exact_match("Ray", ["Ray"]) == 1.0
    assert _exact_match("Snowflake", ["Snowflake"]) == 1.0


def test_cpp_vs_csharp_false_positive():
    assert _exact_match("C++", ["C#"]) == 0.0
    assert _exact_match("C#", ["C++"]) == 0.0


def test_jd_structured_skills_handling():
    from ai_resume_c4.app.main import _extract_jd_skills
    
    jd_json = {
        "required_skills": [
            {"name": "Python", "source_span": {"span_id": "span-1", "start": 0, "end": 6, "text": "Python"}},
            "LegacyString"
        ],
        "preferred_skills": [
            {"name": "Docker", "source_span": {"span_id": "span-2", "start": 0, "end": 6, "text": "Docker"}}
        ]
    }
    
    req, pref = _extract_jd_skills(jd_json)
    
    assert "Python" in req
    assert "LegacyString" in req
    assert "Docker" in pref

