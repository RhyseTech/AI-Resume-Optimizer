import time
from ai_resume_c2.intelligence.engine import run_jd_intelligence

FIXTURES = {
    "Simple_Data_Engineer": """
Role: Data Engineer
Location: Remote

About the role:
We are looking for a Data Engineer to join our data team.

Requirements:
- 3+ years of experience in data engineering.
- Strong knowledge of Python and SQL.
- Experience with AWS (S3, EC2).
- Must have experience building ETL pipelines.

Preferred Qualifications:
- Experience with Databricks or Snowflake.
- Nice to have: Docker and Kubernetes.
- Bachelor's degree in Computer Science preferred.

Responsibilities:
- Design and develop scalable ETL pipelines.
- Optimize data models for analytics.
    """,
    "Unstructured_Developer": """
Senior Software Developer

We are hiring a senior software developer. You will work on our backend systems.
You need to be very good at Java and Spring Boot.
You'll mentor junior engineers and lead architectural design.
Cloud experience is a plus, preferably Azure.
We don't require C++ or .NET experience.
Minimum 5 years professional experience.
    """,
    "Complex_Cloud_Architect": """
Title: Cloud Architect
Required Skills:
- AWS, Azure, or GCP
- Kubernetes
- Terraform
- 10+ years of industry experience
- 5+ years of AWS experience

Responsibilities:
- Architect multi-region cloud infrastructure.
- Lead a team of 5 DevOps engineers.

Qualifications:
- AWS Certified Solutions Architect is required.
- Master's degree in Computer Science.
- Excellent communication and stakeholder management.
- Python is not required but helpful.
    """
}

def main():
    print("--- JD Requirements Diagnostic ---")
    
    for name, text in FIXTURES.items():
        print(f"\nEvaluating: {name}")
        
        start = time.time()
        model = run_jd_intelligence(text)
        end = time.time()
        
        title = model.job_title.normalized if model.job_title else "N/A"
        sen = model.job_title.seniority if model.job_title and model.job_title.seniority else "None"
        req_skills = ", ".join([s.name for s in model.required_skills])
        pref_skills = ", ".join([s.name for s in model.preferred_skills])
        resps = len(model.responsibilities)
        
        years = "None"
        if model.experience_requirements:
            years = str(model.experience_requirements[0].years)
            
        edu = model.education[0].degree_level if model.education else "None"
        
        print(f"Title: {title} | Seniority: {sen}")
        print(f"Required: {req_skills}")
        print(f"Preferred: {pref_skills}")
        print(f"Responsibilities: {resps}")
        print(f"Years: {years}")
        print(f"Education: {edu}")
        print(f"Quality Score: {model.quality.score}/100")
        print(f"Processing time: {(end - start)*1000:.2f} ms")
        
        if model.conflicts:
            print("Conflicts:", [c.description for c in model.conflicts])
            
        if model.quality.issues:
            print("Issues:", model.quality.issues)

if __name__ == "__main__":
    main()
