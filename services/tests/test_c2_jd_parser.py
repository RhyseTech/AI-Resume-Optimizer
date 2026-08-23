import uuid
from ai_resume_c2.app.main import JDParseRequest, _parse, run_parse
from ai_resume_contracts import validate_jd


SAMPLE_JD_TEXT = """
Senior Data Engineer at Acme Cloud Corp
Location: San Francisco, CA (Hybrid)
Employment Type: Full-time

About the Role:
We are looking for a Senior Data Engineer with 5+ years of experience to design and scale high-throughput data pipelines.

Responsibilities:
- Build and maintain scalable ETL data pipelines using PySpark and SQL.
- Deploy containerized applications on AWS using Docker and Kubernetes.
- Collaborate with data science and analytics teams.

Qualifications / Requirements:
- Bachelor's degree in Computer Science, Engineering, or equivalent experience.
- Minimum 5 years of professional software or data engineering experience.
- Strong proficiency in Python, SQL, Spark, and AWS.
- Hands-on experience with Docker and Kubernetes.

Preferred Qualifications:
- Experience with Snowflake, Databricks, and Airflow.
- Master's degree preferred.
"""


def test_c2_parses_sample_jd_text():
    jd_id = uuid.uuid4()
    req = JDParseRequest(jd_id=jd_id, raw_text=SAMPLE_JD_TEXT)
    res = _parse(req)
    
    assert "jd_json" in res
    jd = res["jd_json"]
    
    # Contract validation check
    validate_jd(jd)
    
    assert jd["schema_version"] == "1.0.0"
    assert jd["jd_id"] == str(jd_id)
    assert jd["experience_years"] == 5.0
    assert any("python" in (s["text"].lower() if isinstance(s, dict) else s.lower()) for s in jd["required_skills"])
    assert len(jd["responsibilities"]) > 0


def test_c2_run_parse_dict_payload():
    jd_id = str(uuid.uuid4())
    payload = {"jd_id": jd_id, "raw_text": SAMPLE_JD_TEXT}
    res = run_parse(payload)
    
    assert "jd_json" in res
    validate_jd(res["jd_json"])
    assert res["jd_json"]["jd_id"] == jd_id


def test_c2_extracts_raw_skills_without_whitelist():
    text = "Qualifications:\nPython, SQL, C++, C#, .NET, Node.js, React.js\n"
    req = JDParseRequest(jd_id=uuid.uuid4(), raw_text=text)
    jd = _parse(req)["jd_json"]
    validate_jd(jd)
    
    texts = [s["text"] for s in jd["required_skills"]]
    assert "Python" in texts
    assert "SQL" in texts
    assert "C++" in texts
    assert "C#" in texts
    assert ".NET" in texts
    assert "Node.js" in texts
    assert "React.js" in texts


def test_c2_extracts_preferred_skills():
    text = "Preferred Qualifications:\n- Snowflake\n- Databricks\n- Airflow\nextra characters here."
    req = JDParseRequest(jd_id=uuid.uuid4(), raw_text=text)
    jd = _parse(req)["jd_json"]
    validate_jd(jd)
    
    texts = [s["text"] for s in jd["preferred_skills"]]
    assert "Snowflake" in texts
    assert "Databricks" in texts
    assert "Airflow" in texts


def test_c2_extracts_unknown_skills():
    text = "Requirements:\nExperience with LangChain and Ray\nmore words for length."
    req = JDParseRequest(jd_id=uuid.uuid4(), raw_text=text)
    jd = _parse(req)["jd_json"]
    
    texts = [s["text"] for s in jd["required_skills"]]
    assert "LangChain" in texts
    assert "Ray" in texts


def test_c2_normalization_preservation():
    text = "Skills:\nNode.js, PostgreSQL, C++, C#, .NET\npadding text for length."
    req = JDParseRequest(jd_id=uuid.uuid4(), raw_text=text)
    jd = _parse(req)["jd_json"]
    
    texts = [s["text"] for s in jd["required_skills"]]
    assert "Node.js" in texts
    assert "Node.Js" not in texts
    assert "PostgreSQL" in texts
    assert "Postgresql" not in texts
    assert "C++" in texts
    assert "C#" in texts
    assert ".NET" in texts


def test_c2_duplicate_raw_mentions():
    text = "Skills:\nAWS, AWS, Amazon Web Services\npadding text for length."
    req = JDParseRequest(jd_id=uuid.uuid4(), raw_text=text)
    jd = _parse(req)["jd_json"]
    
    texts = [s["text"] for s in jd["required_skills"]]
    # Should deduplicate exact "AWS"
    assert texts.count("AWS") == 1
    # Should NOT deduplicate "AWS" and "Amazon Web Services" canonically
    assert "Amazon Web Services" in texts


def test_c2_required_preferred_separation():
    text = "Requirements:\nPython\nPreferred Skills:\nAWS\npadding text for length."
    req = JDParseRequest(jd_id=uuid.uuid4(), raw_text=text)
    jd = _parse(req)["jd_json"]
    
    req_texts = [s["text"] for s in jd["required_skills"]]
    pref_texts = [s["text"] for s in jd["preferred_skills"]]
    
    assert "Python" in req_texts
    assert "AWS" not in req_texts
    assert "AWS" in pref_texts
    assert "Python" not in pref_texts


def test_c2_generates_source_span():
    text = "Skills:\nPython is required\npadding text for length."
    req = JDParseRequest(jd_id=uuid.uuid4(), raw_text=text)
    jd = _parse(req)["jd_json"]
    
    skill = [s for s in jd["required_skills"] if s["text"] == "Python"][0]
    assert "source_span" in skill
    assert "span_id" in skill["source_span"]
    assert skill["source_span"]["span_id"].startswith("jd-span-")
    assert "Python" in skill["source_span"]["text"]
