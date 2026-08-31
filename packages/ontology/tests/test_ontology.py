from ai_resume_ontology import get_engine

def test_alias_mapping():
    engine = get_engine()
    # AWS -> Amazon Web Services
    res = engine.normalize_term("AWS")
    assert res.skill_id == "aws"
    assert res.relationship == "ACRONYM"
    
    res = engine.normalize_term("Amazon Web Services")
    assert res.skill_id == "aws"
    assert res.relationship == "EXACT"

    # GCP
    res = engine.normalize_term("Google Cloud Platform")
    assert res.skill_id == "gcp"

def test_punctuation():
    engine = get_engine()
    res_c = engine.normalize_term("C")
    res_cpp = engine.normalize_term("C++")
    res_cs = engine.normalize_term("C#")
    
    assert res_c.skill_id == "c"
    assert res_cpp.skill_id == "c_plus_plus"
    assert res_cs.skill_id == "c_sharp"
    
    res_dotnet = engine.normalize_term(".NET")
    assert res_dotnet.skill_id == "dotnet"

def test_version_extraction():
    engine = get_engine()
    res = engine.normalize_term("Python 3.11")
    assert res.skill_id == "python"
    assert res.version == "3.11"
    
    res = engine.normalize_term("Java 17")
    assert res.skill_id == "java"
    assert res.version == "17"

def test_ambiguity_guards():
    engine = get_engine()
    # 'Amazon' alone shouldn't map to AWS
    res = engine.normalize_term("Amazon")
    assert res.skill_id == "unknown"
    
    # 'Go' alone should be ambiguous
    res = engine.normalize_term("Go")
    assert res.skill_id == "ambiguous"
    
    # 'Go' in context of 'programming'
    res = engine.normalize_term("Go", context="programming")
    assert res.skill_id == "go"

def test_relationships():
    engine = get_engine()
    # PostgreSQL vs SQL -> PostgreSQL is child of SQL.
    # Resume has PostgreSQL, JD requires SQL
    res = engine.compare_skills("postgresql", "sql")
    assert res.relationship == "CHILD"
    assert res.confidence == 0.8
    
    # Resume has AWS, JD requires Azure -> Related
    res = engine.compare_skills("aws", "azure")
    assert res.relationship == "RELATED"

def test_negation_preservation():
    engine = get_engine()
    res = engine.normalize_term("AWS", is_negated=True)
    assert res.skill_id == "aws"
    assert res.is_negated is True
