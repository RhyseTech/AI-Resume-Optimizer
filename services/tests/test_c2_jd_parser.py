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
    assert any("python" in s.lower() for s in jd["required_skills"])
    assert len(jd["responsibilities"]) > 0


def test_c2_run_parse_dict_payload():
    jd_id = str(uuid.uuid4())
    payload = {"jd_id": jd_id, "raw_text": SAMPLE_JD_TEXT}
    res = run_parse(payload)
    
    assert "jd_json" in res
    validate_jd(res["jd_json"])
    assert res["jd_json"]["jd_id"] == jd_id
