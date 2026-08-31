import uuid
import json
from ai_resume_c2.app.main import _parse, JDParseRequest

def parse_jd_test(text, override_llm=None):
    # Mocking LLM failure is tricky, we can simulate by replacing groq parsing locally or passing raw_text.
    req = JDParseRequest(jd_id=uuid.uuid4(), raw_text=text)
    res = _parse(req)
    return res["jd_json"]

print("==================================================")
print("10-JD TEST MATRIX")
print("==================================================")
JDS = {
    "A_Long": """About Us\nWe are a leading enterprise SaaS company looking for an experienced Data Engineer to join our growing data platform team.\n\nResponsibilities\n- Design, build, and maintain scalable data pipelines.\n- Work closely with data scientists to deploy machine learning models.\n- Optimize database performance and query tuning.\n- Mentor junior engineers.\n\nRequirements\n- Minimum 7 years of experience in data engineering.\n- Deep expertise in Python and SQL.\n- Strong knowledge of Apache Spark and Databricks.\n- Experience with cloud platforms (AWS preferred, or Azure/GCP).\n- Experience with orchestration tools like Airflow or Prefect.\n- Bachelor's degree in Computer Science or related field.\n\nPreferred Skills\n- Experience with Snowflake or Redshift.\n- Knowledge of streaming technologies like Kafka or Kinesis.\n- Master's degree in a technical field.""",
    "B_Short": """Senior Data Engineer\n\nRequired:\nPython, SQL, PySpark, AWS\n\n5+ years experience.""",
    "C_Very_Short": """React Developer.\nRequired: React, JavaScript, TypeScript.\n3+ years.""",
    "D_Technical": """Backend Engineer\nMust have: Go, gRPC, Protocol Buffers, Kubernetes, Docker.\nExperience: 4-6 years in distributed systems.\nGood to have: Redis, PostgreSQL performance tuning, Terraform.""",
    "E_Data_Eng": """Data Engineer (Streaming)\nRequired: Apache Kafka, Flink, Java, Scala.\nExperience: At least 5 years.""",
    "F_SWE": """Software Engineer II\nWe need a developer proficient in Java, Spring Boot, and Microservices.\nExperience: 2+ years.""",
    "G_Frontend": """Frontend UI Engineer\nRequired Skills: Vue.js, Nuxt, CSS, HTML5, JavaScript.\nPreferred: Figma, TailwindCSS.\nExperience: 3 to 5 years.""",
    "H_DevOps": """DevOps / SRE\nRequirements: Linux, Bash, Python, AWS, Terraform, Ansible, CI/CD (Jenkins/GitLab).\nExperience: 5 years minimum.""",
    "I_Data_Science": """Data Scientist\nRequirements: Python, Pandas, Scikit-Learn, TensorFlow, SQL.\nPreferred: MLflow, PyTorch.\nEducation: PhD or Master's degree in Statistics or ML.\nExperience: 3+ years preferred.""",
    "J_Full_Stack": """Full Stack Engineer\nFrontend: React, Redux, TypeScript.\nBackend: Node.js, Express, MongoDB.\nExperience: 4+ years."""
}

for name, text in JDS.items():
    jd = parse_jd_test(text)
    req = [s["text"] if isinstance(s, dict) else s for s in jd["required_skills"]]
    pref = [s["text"] if isinstance(s, dict) else s for s in jd["preferred_skills"]]
    print(f"| {name} | ... | {req} | ... | {pref} | {jd.get('experience_years')} | ? |")

print("==================================================")
print("CRITICAL SHORT-JD TEST")
print("==================================================")
short_jds = [
    "Senior Data Engineer\n\nRequired:\nPython, SQL, PySpark, AWS\n\n5+ years experience.",
    "React Developer.\nRequired: React, JavaScript, TypeScript.\n3+ years.",
    "Backend Engineer - Python, FastAPI, PostgreSQL.\n4+ years."
]
for i, text in enumerate(short_jds):
    jd = parse_jd_test(text)
    req = [s["text"] if isinstance(s, dict) else s for s in jd["required_skills"]]
    print(f"JD {i+1} Required: {req}")

print("==================================================")
print("REQUIRED VS PREFERRED")
print("==================================================")
rp_text = "Required:\nPython, SQL\n\nPreferred:\nDatabricks, Snowflake"
jd_rp = parse_jd_test(rp_text)
print("Required:", [s["text"] if isinstance(s, dict) else s for s in jd_rp["required_skills"]])
print("Preferred:", [s["text"] if isinstance(s, dict) else s for s in jd_rp["preferred_skills"]])

print("==================================================")
print("EXPERIENCE STRINGS")
print("==================================================")
exp_strings = [
    "5+ years", "5 years", "5-7 years", "3 to 5 years", 
    "minimum 5 years", "at least 5 years", "3 years preferred"
]
for es in exp_strings:
    jd = parse_jd_test(f"Data Engineer\nExperience: {es}.")
    print(f"[{es}] -> {jd.get('experience_years')}")

print("==================================================")
print("FAILURE TESTS & EMPTY JD")
print("==================================================")
import unittest.mock
from ai_resume_c2.app import main

def test_failure(mode, text):
    with unittest.mock.patch('ai_resume_c2.app.main._extract_from_groq') as mock_llm:
        if mode == "LLM API failure":
            mock_llm.return_value = {"title": None, "required_skills": [], "preferred_skills": [], "responsibilities": [], "qualifications": [], "preferred_qualifications": [], "company": None, "location": None, "experience_years": None, "education": None, "employment_type": None, "industry": None, "keywords": []}
        elif mode == "invalid JSON":
            mock_llm.return_value = {"title": None, "required_skills": [], "preferred_skills": [], "responsibilities": [], "qualifications": [], "preferred_qualifications": [], "company": None, "location": None, "experience_years": None, "education": None, "employment_type": None, "industry": None, "keywords": []}
        elif mode == "empty LLM response":
            mock_llm.return_value = {"title": None, "required_skills": [], "preferred_skills": [], "responsibilities": [], "qualifications": [], "preferred_qualifications": [], "company": None, "location": None, "experience_years": None, "education": None, "employment_type": None, "industry": None, "keywords": []}
        elif mode == "valid JSON with missing fields":
            mock_llm.return_value = {"title": "Test"}
        elif mode == "valid JSON with empty skill arrays":
            mock_llm.return_value = {"required_skills": [], "preferred_skills": []}
            
        try:
            jd = main._parse(JDParseRequest(jd_id=uuid.uuid4(), raw_text=text))["jd_json"]
            req = [s["text"] if isinstance(s, dict) else s for s in jd["required_skills"]]
            print(f"[{mode}] Required Skills: {req}")
        except Exception as e:
            print(f"[{mode}] Error: {e}")

test_failure("LLM API failure", "Required: Python, SQL")
test_failure("invalid JSON", "Required: Python, SQL")
test_failure("empty LLM response", "Required: Python, SQL")
test_failure("valid JSON with missing fields", "Required: Python, SQL")
test_failure("valid JSON with empty skill arrays", "Required: Python, SQL")

jd_empty = parse_jd_test("This is a random document about buying groceries. We like apples.")
print(f"[EMPTY JD] Required Skills: {jd_empty['required_skills']}")

print("==================================================")
print("SCORE INFLATION CHECK")
print("==================================================")
jd_score = parse_jd_test("Required: Rust, Elixir, Erlang, Haskell, Clojure")
print(f"Required Skills for Score Check: {[s['text'] if isinstance(s, dict) else s for s in jd_score['required_skills']]}")
