# C4 Match & Skill Gap

The **C4 Match & Skill Gap** is a FastAPI microservice responsible for deeply analyzing how well a candidate's parsed resume aligns with the requirements of a parsed Job Description. 

It calculates an overall JD Match Score (0-100) based on four weighted pillars: Required Skills, Semantic Context, Experience Years, and Education Rank. It also produces a detailed skill-by-skill gap analysis that drives the downstream AI Rewrite Engine (C6/C7).

Like all core microservices, it asynchronously processes its payload using Celery.

---

## Complete Architecture Information

### API Endpoints
1. `POST /api/v1/analyses/{analysis_id}/jd-match`
   - **Purpose**: Queues a skill matching job. Expects a `resume_json` (from C1) and a `jd_json` (from C2).
   - **Returns**: A `job_id`, `status="queued"`, and `analysis_id`.

2. `GET /api/v1/jobs/{job_id}`
   - **Purpose**: Polls the Celery queue.
   - **Returns**: The match analysis containing `jd_match_score`, a detailed `component_breakdown`, the `skill_gap` array, and actionable `suggestions`.

3. `GET /health`
   - **Purpose**: Returns the liveness state of the microservice.

### Core Scoring Logic

The final `jd_match_score` is a weighted composite of four factors:
```python
jd_match_score = (
    0.35 * skill_score         # % of Required Skills found on Resume
    + 0.35 * semantic_score    # Cosine Similarity of full Resume vs JD text
    + 0.20 * experience_score  # Math ratio: Resume Years / JD Years
    + 0.10 * education_score   # Math ratio: Resume Degree Rank / JD Degree Rank
)
```

#### 1. Triple-Layer Skill Matching (35% Weight)
For every required and preferred skill found in the JD, C4 attempts to find it in the Resume using three progressively deeper methods:
1. **Exact Match**: Direct Regex boundary matching (`\b[skill]\b`).
2. **Alias Ontology Match**: Resolves the skill against a canonical database (`skill_aliases.yaml` or a built-in default map). If the JD asks for "kubernetes", it will match if the resume says "k8s". 
3. **Semantic Match**: If the exact text isn't found, it falls back to a deep learning model (`sentence-transformers` running `all-MiniLM-L6-v2`) to calculate the cosine similarity between the skill and the resume text. 

The confidence formula per skill is: `0.45 * exact + 0.30 * alias + 0.25 * semantic`. Based on this confidence, skills are rigidly classified as **Present**, **Partial**, **Weak**, or **Missing**.

#### 2. Deep Semantic Context (35% Weight)
Unlike the granular skill semantic match, this step embeds the *entire* parsed text of the Resume and the *entire* parsed text of the Job Description, calculating a massive cosine similarity matrix to see if the candidate's general phrasing matches the employer's domain language.

#### 3. Experience Validation (20% Weight)
Extracts years of experience from both documents (e.g. parsing "5-7 years" or "10+ years"). If the JD requires 5 years, and the resume has 3, the candidate gets `3/5 = 60%` for this pillar.

#### 4. Education Ranking (10% Weight)
Assigns a numeric rank to degrees (High School=0, Associate=1, Bachelor=3, Master=4, PhD=5). If a JD requires a Master's (4) and the candidate has a Bachelor's (3), they score `3/4 = 75%` for this pillar.

---

## Actionable Suggestions
The service dynamically returns a `suggestions` array for the frontend based on the scoring results, such as:
- *"Add truthful evidence for: Docker, Kubernetes."*
- *"Strengthen wording for: Python, React."*
- *"Resume experience not found for required 5 years"*

## Dependency Note
The semantic matching engine requires `sentence-transformers`, `torch`, and `numpy`. If these are not installed or fail to load, the service degrades gracefully and returns a `0.0` for semantic similarity, relying entirely on Exact and Alias matching.
