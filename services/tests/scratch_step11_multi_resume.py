import os
from dotenv import load_dotenv
load_dotenv()
import glob
import json
import uuid
from ai_resume_c1.app.main import _extract_text, _detect_sections
from ai_resume_c2.app.main import _parse as parse_jd_structured
from ai_resume_c4.app.main import run_match

# 1. Gather Resumes
resumes = glob.glob("sample_resume/*.pdf")
uploads = glob.glob("uploads/resumes/*.pdf")
resumes.extend(uploads[:4]) # take 4 to make it 10

# 2. Test Fixtures for JDs
JDS = [
    {
        "id": "jd_data_eng",
        "title": "Senior Data Engineer",
        "text": """
        Required Qualifications:
        - 5+ years of professional experience.
        - Strong proficiency in Python, SQL.
        - Experience with PySpark, Apache Spark, and PostgreSQL.
        - Experience with AWS or Azure.
        Preferred Qualifications:
        - Snowflake, Databricks, Airflow.
        """
    },
    {
        "id": "jd_dotnet",
        "title": ".NET Developer",
        "text": """
        Required:
        - 3+ years experience.
        - Expert in C#, .NET Core, ASP.NET.
        - Experience with SQL Server, Entity Framework.
        - Microservices architecture.
        Preferred:
        - Azure DevOps, Docker.
        """
    },
    {
        "id": "jd_java",
        "title": "Java Developer",
        "text": """
        Required:
        - 4 years of experience.
        - Java, Spring Boot, Hibernate.
        - REST APIs, Microservices.
        - PostgreSQL or MySQL.
        Preferred:
        - AWS, Kubernetes.
        """
    },
    {
        "id": "jd_frontend",
        "title": "Frontend Developer",
        "text": """
        Required:
        - 2+ years experience.
        - JavaScript, TypeScript, React.js.
        - HTML5, CSS3, Tailwind.
        Preferred:
        - Next.js, Redux.
        """
    },
    {
        "id": "jd_python",
        "title": "Python Developer",
        "text": """
        Required:
        - 3+ years experience.
        - Python, Django or FastAPI.
        - REST APIs.
        - PostgreSQL.
        Preferred:
        - Docker, AWS.
        """
    },
    {
        "id": "jd_devops",
        "title": "DevOps Engineer",
        "text": """
        Required:
        - 4+ years experience.
        - Kubernetes, Docker.
        - CI/CD (Jenkins, GitLab CI).
        - AWS or GCP.
        - Terraform.
        Preferred:
        - Python scripting.
        """
    },
    {
        "id": "jd_qa",
        "title": "QA Automation Engineer",
        "text": """
        Required:
        - 3 years experience.
        - Selenium, Cypress.
        - Java or Python.
        - API Testing.
        Preferred:
        - CI/CD integration.
        """
    },
    {
        "id": "jd_fullstack",
        "title": "Full Stack Developer",
        "text": """
        Required:
        - 5 years experience.
        - Node.js, React.js.
        - TypeScript.
        - MongoDB or PostgreSQL.
        Preferred:
        - AWS, Docker.
        """
    },
    {
        "id": "jd_cloud",
        "title": "Cloud Engineer",
        "text": """
        Required:
        - 4 years experience.
        - Deep AWS knowledge (EC2, S3, IAM, Lambda).
        - Infrastructure as Code (Terraform, CloudFormation).
        - Linux administration.
        Preferred:
        - Kubernetes.
        """
    },
    {
        "id": "jd_data_sci",
        "title": "Data Scientist",
        "text": """
        Required:
        - 3+ years experience.
        - Python, Pandas, Scikit-learn.
        - Machine Learning, NLP.
        - SQL.
        Preferred:
        - TensorFlow, PyTorch.
        """
    }
]

print("--- MULTI-RESUME / MULTI-JD TEST HARNESS ---")
print(f"Gathered {len(resumes)} resumes.")

for i, r_path in enumerate(resumes):
    jd = JDS[i % len(JDS)]
    
    print(f"\n=============================================")
    print(f"TEST {i+1}: {os.path.basename(r_path)} <---> {jd['title']}")
    print(f"=============================================")
    
    # Run C1
    print(">> Running C1...")
    try:
        with open(r_path, "rb") as f:
            content = f.read()
        raw_text, _ = _extract_text(os.path.basename(r_path), content)
        sections, conf, contact, skills = _detect_sections(raw_text)
        
        resume_json = {
            "sections": sections,
            "skills_inventory": skills,
            "contact_info": contact
        }
        
        print("  C1 PASS")
        
        # Determine basic extraction quality
        name = contact.get('name', 'Missing')
        print(f"  Name: {name}")
        print(f"  Skills Extracted: {len(skills)}")
        
        exp_sec = next((s for s in sections if s["type"] == "experience"), None)
        if exp_sec:
            print(f"  Experience Entries: {len(exp_sec.get('entries', []))}")
        else:
            print("  Experience: MISSING")
            
    except Exception as e:
        print(f"  C1 FAIL: {e}")
        continue
        
    # Run C2
    print(">> Running C2...")
    try:
        from ai_resume_c2.app.main import JDParseRequest
        jd_res = parse_jd_structured(JDParseRequest(jd_id=uuid.uuid4(), raw_text=jd["text"]))
        jd_json = jd_res.get("jd_json", jd_res)
        print("  C2 PASS")
        print(f"  Required Skills: {jd_json.get('required_skills', [])}")
        print(f"  Preferred Skills: {jd_json.get('preferred_skills', [])}")
        print(f"  Experience Req: {jd_json.get('experience')}")
    except Exception as e:
        print(f"  C2 FAIL: {e}")
        continue
        
    # Run C4
    print(">> Running C4...")
    try:
        match_res = run_match({"resume_json": resume_json, "jd_json": jd_json})
        print("  C4 PASS")
        
        b = match_res.get("component_breakdown", {})
        print(f"  Scores: Total={match_res.get('jd_match_score')} | Skill={b.get('skill_score')} | Exp={b.get('experience_score')} | Sem={b.get('semantic_score')} | Edu={b.get('education_score')}")
        
        print("  Skill Gap:")
        for sg in match_res.get("skill_gap", []):
            req_pref = "REQ" if sg["required"] else "PREF"
            print(f"    - [{req_pref}] {sg['skill']}: {sg['classification']} (Conf: {sg['confidence']})")
            
    except Exception as e:
        print(f"  C4 FAIL: {e}")
        import traceback
        traceback.print_exc()

