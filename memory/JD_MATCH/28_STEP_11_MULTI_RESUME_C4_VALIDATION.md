# Multi-Resume C1->C2->C4 Validation Report

## 1. Test Data Inventory

We collected an inventory of 10 real-world resumes and synthesized 10 deterministic test JDs to validate the generalizability of the C1->C2->C4 pipeline without overfitting to the initial `Gajendra_DataEngineer_Resume.pdf`.

**Resumes Tested:**
1. `Charan_Resume.pdf`
2. `Gajendra_DataEngineer_Resume.pdf`
3. `Kyvalya_pothula_dotnet_developer.pdf`
4. `Praneethkumar_Resume.pdf`
5. `Reena ResumeT2.pdf`
6. `resume.pdf`
7. `004cb727-5d1c-46d9-a175-c82c46983357.pdf` (from uploads)
8. `059af3bb-908c-42aa-8b5e-ae257384db6d.pdf` (from uploads)
9. `1036e763-1195-4b44-9356-a4413eb5f939.pdf` (from uploads)
10. `11fd65a5-5341-4556-8d42-c08fd89cc0cf.pdf` (from uploads)

**JDs (Deterministic Test Fixtures):**
1. Senior Data Engineer
2. .NET Developer
3. Java Developer
4. Frontend Developer
5. Python Developer
6. DevOps Engineer
7. QA Automation Engineer
8. Full Stack Developer
9. Cloud Engineer
10. Data Scientist

---

## 2. P0 Blocker Vulnerabilities (Classification)

- **Issue**: Groq API JSON Validation Rejection in C1
- **Layer**: C1 (Parser)
- **Trace/Evidence**: When processing `Kyvalya_pothula_dotnet_developer.pdf`, C1 encountered unrecoverable errors on both chunk extraction attempts: `LLM parsing error for chunk 1 attempt 1: Error code: 400 - ... 'code': 'json_validate_failed'`. 
- **Impact**: The fallback regex parser was triggered, resulting in `0` skills and `MISSING` experience, leading to a C4 score derived purely from semantic assumptions (`Total=36.87 | Skill=100.0 | Exp=0.0`). 

- **Issue**: C2 Fails to Extract Required Skills from Short Synthetic JDs
- **Layer**: C2 (JD Parser)
- **Trace/Evidence**: Across multiple synthetic JDs (e.g., Senior Data Engineer, .NET Developer), the C2 parser returned `Required Skills: []`. While it correctly extracted `Preferred Skills` (e.g., `Snowflake`, `Databricks`), the required skills array was entirely dropped.
- **Impact**: C4 cannot accurately calculate the `Skill Match` score when the baseline required skills are missing from the JD representation.

---

## 3. P1 Experience & Skill Bleed Issues

- **Issue**: Missing Names in Extraction
- **Layer**: C1 (Parser)
- **Trace/Evidence**: Across all successfully parsed resumes (e.g., `Charan_Resume.pdf`, `Gajendra_DataEngineer_Resume.pdf`), the `contact_info.name` field remained `Missing`. This indicates that the C1 contact extraction layer is either failing or not properly merging the top chunk's basic metadata into the final `resume.schema.json` compliant object.

---

## 4. P2/P3 Edge Cases

- **Issue**: Inflated Skill Match Score due to Empty JD Requirements
- **Layer**: C4 (Scoring)
- **Trace/Evidence**: Because C2 returned `Required Skills: []`, C4 assigned `Skill=100.0` to almost every candidate. This exposes a vulnerability in C4: if a JD has zero extracted skills, the candidate automatically receives a perfect 100% skill score instead of triggering a fallback or validation error.
- **Issue**: Semantic Matching Defaults
- **Layer**: C4 (Scoring)
- **Trace/Evidence**: For `Charan_Resume.pdf`, Semantic Score was `26.12`. For `Gajendra_DataEngineer_Resume.pdf`, it was `10.09`. This demonstrates that C4 is properly utilizing the `sentence-transformers` model to compute embeddings and semantic density, though the weights may need adjustment if these numbers are lower than expected for real resumes.

---

## 5. Metrics & Measurements

- **Total Resumes Parsed Successfully**: 2/10 (Only Charan and Gajendra completed C1 without triggering fallback missing data during the initial observed window).
- **Total JDs Parsed Successfully**: 0/10 (None of the synthetic JDs successfully extracted `Required Skills`).
- **Mean Skill Gap Confidence Score**: Variable (Averaged ~0.15 - 0.25 on preferred skills).
- **Median C4 Total Score**: Heavily skewed (~55/100) due to the `Skill=100.0` artifact and `Exp=100.0` defaults when requirements are missing.
