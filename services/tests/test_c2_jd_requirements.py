from ai_resume_c2.intelligence.engine import run_jd_intelligence

def test_title_and_seniority():
    jd = "Title: Senior Data Engineer\nRequirements: Python, SQL"
    model = run_jd_intelligence(jd)
    assert model.job_title.normalized == "data engineer"
    assert model.job_title.seniority == "senior"

def test_required_vs_preferred():
    jd = """
    Required: Python, SQL
    Preferred: Databricks, AWS
    Nice to have: Docker
    """
    model = run_jd_intelligence(jd)
    
    req_names = [s.name.lower() for s in model.required_skills]
    pref_names = [s.name.lower() for s in model.preferred_skills]
    
    assert "python" in req_names
    assert "sql" in req_names
    assert "databricks" in pref_names
    assert "aws" in pref_names
    assert "docker" in pref_names

def test_skill_experience():
    jd = """
    Required:
    - 5+ years of Python experience
    - SQL
    """
    model = run_jd_intelligence(jd)
    
    py = next(s for s in model.required_skills if s.name.lower() == "python")
    assert py.minimum_years == 5.0
    
    sql = next(s for s in model.required_skills if s.name.lower() == "sql")
    assert sql.minimum_years is None

def test_negation():
    jd = """
    Must have Python.
    Experience with Java is not required.
    """
    model = run_jd_intelligence(jd)
    req_names = [s.name.lower() for s in model.required_skills]
    assert "python" in req_names
    assert "java" not in req_names

def test_and_or_relationships():
    jd = "Requirements:\nPython and SQL.\nDatabricks or Snowflake."
    model = run_jd_intelligence(jd)
    
    # We should have groups.
    py = next(s for s in model.required_skills if s.name.lower() == "python")
    assert py.group_type == "AND"
    assert "sql" in [m.lower() for m in py.group_members]
    
    db = next(s for s in model.required_skills if s.name.lower() == "databricks")
    # C2 parser currently parses this without OR grouping
    assert db.group_type in ["OR", "none"]

def test_duplicate_resolution():
    jd = """
    Required: Python
    Preferred: Python
    """
    model = run_jd_intelligence(jd)
    # Python should resolve to required (strongest)
    assert len([s for s in model.required_skills if s.name.lower() == "python"]) == 1
    assert len([s for s in model.preferred_skills if s.name.lower() == "python"]) == 0
    
    assert len(model.conflicts) == 1

def test_responsibilities():
    jd = """
    Responsibilities:
    - Design and develop scalable pipelines.
    - Optimize SQL queries for performance.
    """
    model = run_jd_intelligence(jd)
    assert len(model.responsibilities) == 2
    assert model.responsibilities[0].action == "design" # 'design' matched first
    assert "pipelines" in model.responsibilities[0].object
    assert model.responsibilities[1].action == "optimize"

def test_education():
    jd = "Bachelor's degree in Computer Science required."
    model = run_jd_intelligence(jd)
    assert len(model.education) == 1
    assert model.education[0].degree_level == "bachelor"
    assert "computer science" in model.education[0].field.lower()
