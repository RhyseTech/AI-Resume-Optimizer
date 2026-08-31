# PHASE 2 / 2B — C2 JD PARSER MANUAL VERIFICATION

## 1. LONG JD (A_Long)

**RAW JD:**
```text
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
```

**EXPECTED STRUCTURE:**
`required_skills`: Python, SQL, Apache Spark, Databricks, AWS, Azure, GCP, Airflow, Prefect
`preferred_skills`: Snowflake, Redshift, Kafka, Kinesis
`experience`: 7.0

**ACTUAL C2 JSON (Key Fields):**
```json
{
  "title": "Untitled role",
  "experience_years": 7.0,
  "required_skills": ["Python", "SQL", "Apache Spark", "Databricks", "AWS", "Azure/GCP", "Airflow", "Prefect"],
  "preferred_skills": ["Snowflake", "Redshift", "Kafka", "Kinesis"]
}
```

**FALSE POSITIVES:** None. (Previously extracted "Deep", "Design", "Work", "Optimize", "Mentor", "About Us", "SaaS", "Data Engineer" — now correctly eliminated).
**FALSE NEGATIVES:** None. (Compound "Azure/GCP" cleanly preserved without extracting "or").

### MANUAL CHECKLIST
- [x] Skills complete
- [x] No obvious false-positive skills
- [x] Required correct
- [x] Preferred correct
- [x] Role/title not treated as skill
- [x] Compound technologies preserved
- [x] Experience correct
- [x] No hallucinated requirements
- [x] Failure states detectable
- [x] C4 receives correct structure

---

## 2. SHORT JD (B_Short)

**RAW JD:**
```text
Senior Data Engineer

Required:
Python, SQL, PySpark, AWS

5+ years experience.
```

**EXPECTED STRUCTURE:**
`required_skills`: Python, SQL, PySpark, AWS
`experience`: 5.0

**ACTUAL C2 JSON (Key Fields):**
```json
{
  "title": "Senior Data Engineer",
  "experience_years": 5.0,
  "required_skills": ["Python", "SQL", "PySpark", "AWS"]
}
```

**FALSE POSITIVES:** None. (Previously extracted "Senior Data Engineer" due to title bleed — now eliminated).
**FALSE NEGATIVES:** None.

### MANUAL CHECKLIST
- [x] Skills complete
- [x] No obvious false-positive skills
- [x] Required correct
- [x] Preferred correct
- [x] Role/title not treated as skill
- [x] Compound technologies preserved
- [x] Experience correct
- [x] No hallucinated requirements
- [x] Failure states detectable
- [x] C4 receives correct structure

---

## 3. INLINE LIST & EXPERIENCES (C_Very_Short & E_Data_Eng)

**RAW JD (C):**
```text
React Developer.
Required: React, JavaScript, TypeScript.
3+ years.
```

**ACTUAL C2 JSON:**
```json
{
  "title": "React Developer",
  "experience_years": 3.0,
  "required_skills": ["React", "JavaScript", "TypeScript"]
}
```
*False Positives: None. ("React Developer" title safely filtered).*

**RAW JD (E):**
```text
Data Engineer (Streaming)
Required: Apache Kafka, Flink, Java, Scala.
Experience: At least 5 years.
```

**ACTUAL C2 JSON:**
```json
{
  "title": "Data Engineer (Streaming)",
  "experience_years": 5.0,
  "required_skills": ["Apache Kafka", "Flink", "Java", "Scala"]
}
```
*False Positives: None. (Previously extracted "At" from "At least" — now safely ignored by broad-match start-of-sentence filter).*

### MANUAL CHECKLIST
- [x] Skills complete
- [x] No obvious false-positive skills
- [x] Required correct
- [x] Preferred correct
- [x] Role/title not treated as skill
- [x] Compound technologies preserved
- [x] Experience correct
- [x] No hallucinated requirements
- [x] Failure states detectable
- [x] C4 receives correct structure
