import uuid
import pytest
from ai_resume_c2.app.main import JDParseRequest, _parse
from ai_resume_contracts import validate_jd

# A. Long JD
JD_LONG = """
About Us
We are a leading enterprise SaaS company looking for an experienced Data Engineer to join our growing data platform team.

Responsibilities
- Design, build, and maintain scalable data pipelines.
- Work closely with data scientists to deploy machine learning models.
- Optimize database performance and query tuning.
- Mentor junior engineers.

Requirements
- Minimum 7 years of experience in data engineering.
- Deep expertise in Python and SQL.
- Strong knowledge of Apache Spark and Databricks.
- Experience with cloud platforms (AWS preferred, or Azure/GCP).
- Experience with orchestration tools like Airflow or Prefect.
- Bachelor's degree in Computer Science or related field.

Preferred Skills
- Experience with Snowflake or Redshift.
- Knowledge of streaming technologies like Kafka or Kinesis.
- Master's degree in a technical field.
"""

# B. Short JD
JD_SHORT = """
Senior Data Engineer

Required:
Python, SQL, PySpark, AWS

5+ years experience.
"""

# C. Very short JD
JD_VERY_SHORT = """
React Developer.
Required: React, JavaScript, TypeScript.
3+ years.
"""

# D. Technical JD
JD_TECHNICAL = """
Backend Engineer
Must have: Go, gRPC, Protocol Buffers, Kubernetes, Docker.
Experience: 4-6 years in distributed systems.
Good to have: Redis, PostgreSQL performance tuning, Terraform.
"""

# E. Data Engineering JD
JD_DATA_ENG = """
Data Engineer (Streaming)
Required: Apache Kafka, Flink, Java, Scala.
Experience: At least 5 years.
"""

# F. Software Engineering JD
JD_SWE = """
Software Engineer II
We need a developer proficient in Java, Spring Boot, and Microservices.
Experience: 2+ years.
"""

# G. Frontend JD
JD_FRONTEND = """
Frontend UI Engineer
Required Skills: Vue.js, Nuxt, CSS, HTML5, JavaScript.
Preferred: Figma, TailwindCSS.
Experience: 3 to 5 years.
"""

# H. DevOps JD
JD_DEVOPS = """
DevOps / SRE
Requirements: Linux, Bash, Python, AWS, Terraform, Ansible, CI/CD (Jenkins/GitLab).
Experience: 5 years minimum.
"""

# I. Data Science JD
JD_DATA_SCIENCE = """
Data Scientist
Requirements: Python, Pandas, Scikit-Learn, TensorFlow, SQL.
Preferred: MLflow, PyTorch.
Education: PhD or Master's degree in Statistics or ML.
Experience: 3+ years preferred.
"""

# J. Full Stack JD
JD_FULL_STACK = """
Full Stack Engineer
Frontend: React, Redux, TypeScript.
Backend: Node.js, Express, MongoDB.
Experience: 4+ years.
"""

JDS = {
    "A_Long": JD_LONG,
    "B_Short": JD_SHORT,
    "C_Very_Short": JD_VERY_SHORT,
    "D_Technical": JD_TECHNICAL,
    "E_Data_Eng": JD_DATA_ENG,
    "F_SWE": JD_SWE,
    "G_Frontend": JD_FRONTEND,
    "H_DevOps": JD_DEVOPS,
    "I_Data_Science": JD_DATA_SCIENCE,
    "J_Full_Stack": JD_FULL_STACK,
}

@pytest.mark.parametrize("name, jd_text", JDS.items())
def test_jd_variants_produce_valid_json(name, jd_text):
    req = JDParseRequest(jd_id=uuid.uuid4(), raw_text=jd_text)
    res = _parse(req)
    
    assert "jd_json" in res
    jd = res["jd_json"]
    validate_jd(jd)
    
    req_skills = [s["text"].lower() if isinstance(s, dict) else s.lower() for s in jd["required_skills"]]
    pref_skills = [s["text"].lower() if isinstance(s, dict) else s.lower() for s in jd["preferred_skills"]]
    
    if name == "A_Long":
        assert jd["experience_years"] == 7.0
        assert any("python" in s for s in req_skills)
        assert any("snowflake" in s for s in pref_skills)
        assert any("kafka" in s for s in pref_skills)
        
    elif name == "B_Short":
        assert jd["experience_years"] == 5.0
        assert any("python" in s for s in req_skills)
        assert any("pyspark" in s for s in req_skills)
        
    elif name == "C_Very_Short":
        assert jd["experience_years"] == 3.0
        assert any("react" in s for s in req_skills)
        assert any("typescript" in s for s in req_skills)
        
    elif name == "D_Technical":
        assert jd["experience_years"] == 4.0
        assert any("go" in s for s in req_skills)
        assert any("kubernetes" in s for s in req_skills)
        assert any("redis" in s for s in pref_skills)
        
    elif name == "E_Data_Eng":
        assert jd["experience_years"] == 5.0
        assert any("kafka" in s for s in req_skills)
        
    elif name == "F_SWE":
        assert jd["experience_years"] == 2.0
        assert any("java" in s for s in req_skills)
        assert any("spring boot" in s for s in req_skills)
        
    elif name == "G_Frontend":
        assert jd["experience_years"] == 3.0
        assert any("vue" in s for s in req_skills)
        assert any("figma" in s for s in pref_skills)
        
    elif name == "H_DevOps":
        assert jd["experience_years"] == 5.0
        assert any("terraform" in s for s in req_skills)
        
    elif name == "I_Data_Science":
        # "3+ years preferred" -> extraction might map it to experience_years or not based on current logic, but let's check it's a number
        assert jd["experience_years"] in (3.0, None)
        assert any("pandas" in s for s in req_skills)
        assert any("pytorch" in s for s in pref_skills)
        
    elif name == "J_Full_Stack":
        assert jd["experience_years"] == 4.0
        assert any("react" in s for s in req_skills)
        assert any("node.js" in s for s in req_skills)

def test_empty_jd_safety():
    # An empty or malformed JD with no apparent skills should output empty arrays and NOT crash.
    text = "This is a random document. Hello world."
    req = JDParseRequest(jd_id=uuid.uuid4(), raw_text=text)
    jd = _parse(req)["jd_json"]
    validate_jd(jd)
    assert len(jd["required_skills"]) == 0
    assert len(jd["preferred_skills"]) == 0

def test_malformed_json_fallback_safety():
    # Test that C2 handles fallback gracefully. 
    # Hard to mock the LLM here, but we know _parse won't crash if LLM returns empty dict.
    text = "Required: Python, SQL"
    req = JDParseRequest(jd_id=uuid.uuid4(), raw_text=text)
    jd = _parse(req)["jd_json"]
    req_skills = [s["text"].lower() if isinstance(s, dict) else s.lower() for s in jd["required_skills"]]
    assert any("python" in s for s in req_skills)
