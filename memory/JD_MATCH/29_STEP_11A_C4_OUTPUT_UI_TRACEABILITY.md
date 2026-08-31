# STEP 11A — C4 OUTPUT → API → FRONTEND TRACEABILITY AUDIT

## A. C4 Actual Output
Using `sample_resume/Gajendra_DataEngineer_Resume.pdf` against the Senior Data Engineer JD, the direct `ai_resume_c4/app/main.py:run_match` function produces:
```json
{
  "jd_match_score": 47.56,
  "component_breakdown": {
    "skill_weight": 0.35,
    "semantic_weight": 0.35,
    "experience_weight": 0.2,
    "education_weight": 0.1,
    "skill_score": 61.3,
    "semantic_score": 34.82,
    "experience_score": 69.6,
    "education_score": 0.0,
    "required_skill_coverage": 0.0,
    "preferred_skill_coverage": 50.0,
    "semantic_similarity": 34.82,
    "missing_required_skills": [],
    "partial_required_skills": [],
    "weak_required_skills": []
  },
  "skill_gap": [
    {
      "skill": "Snowflake",
      "required": false,
      "confidence": 0.1523,
      "status": "missing",
      "classification": "Missing",
      "evidence": {
        "exact": false,
        "alias": false,
        "semantic": 0.1523
      }
    },
    ...
  ],
  ...
}
```

## B. skill_gap Generation
Yes. The actual C4 backend *does* successfully generate `skill_gap`. The list is an array of objects populated with `skill`, `required`, `confidence`, `status`, `classification`, and an `evidence` object.

## C. C4 → API Trace
- **C4 Production:** `run_match()` returns the plain dictionary (no Pydantic validation on the return type).
- **Celery Broker:** `ai_resume_c11/job_backend.py` serializes the dictionary verbatim and stores it in the `AsyncResult`.
- **API Return:** `ai_resume_c4/app/main.py` -> `/api/v1/jobs/{job_id}` returns `{"status": "done", "result": <the unmodified C4 dict>}`.
No fields are dropped here.

## D. API Response
| Field | C4 produces | API receives | API returns |
|---|---|---|---|
| skill_gap | YES | YES | YES |
| skill_score | YES | YES | YES |
| required_coverage | YES | YES | YES |
| preferred_coverage | YES | YES | YES |
| experience_score | YES | YES | YES |
| semantic_score | YES | YES | YES |
| education_score | YES | YES | YES |
| final jd_match_score | YES | YES | YES |

## E. API → Frontend Trace
The frontend `index.html` calls:
```javascript
const matchQ = await apiFetch(`${SERVICES.match}/api/v1/analyses/${STATE.analysisId}/jd-match`, 'POST', ...);
STATE.matchResult = await waitForJob(SERVICES.match, matchQ.job_id);
```
`STATE.matchResult` holds the unmodified `skill_gap` array.

## F. Frontend Rendering
In `renderDashboard()`:
```javascript
const gaps = STATE.matchResult?.skill_gap;
if (gaps && gaps.length) {
  document.getElementById('skillGapSection').hidden = false;
  // ... loop rendering ...
}
```
The Skill Gap rendering is strictly conditional on `gaps.length > 0`.

## G. Field Name / Schema Mismatches
There is a critical schema mismatch.
**Backend Outputs:**
```json
"evidence": { "exact": false, "alias": false, "semantic": 0.1523 }
```
**Frontend Expects:**
```javascript
const matchType = g.exact_match ? 'Exact' : g.alias_match ? 'Alias' : g.semantic_score > 0.6 ? 'Semantic' : '—';
```
Since `g.exact_match` is undefined, this silently evaluates to `"—"`. The table renders, but the evidence logic is broken.

## H. Contract Findings
[MISSING CONTRACT DEFINITION]
There is no `jd_match.schema.json` defined in `packages/contracts/schemas/v1/`. The API contract between C4 and the frontend is unenforced.

## I. Score Consistency
The dashboard reads:
`const jdm = STATE.matchResult?.jd_match_score ?? null;`
This confirms that the `JD MATCH` score displayed in the UI is directly pulled from the final aggregated C4 output. No intermediate logic aggregates the score; C4 is responsible for both individual matching and final score compilation.

## J. Screenshot Explanation
The screenshot shows the top-level scores but no Skill Gap section. Because the frontend explicitly hides the section if `gaps.length == 0`, and because the C2 JD Parser fails to extract any skills from certain short/synthetic JDs (as seen in Step 11), `skill_gap` becomes an empty array `[]`. This suppresses the UI section entirely.

## K. Exact Failure Boundary
The boundary lies between the C4 API response schema and the frontend UI logic, combined with C2 data-bleeding where empty JDs result in an invisible section.

## L. Root Cause Classification
**G. Multiple layers are involved:**
1. **D. Frontend consumes skill_gap but rendering condition hides it:** If C2 extracts 0 skills, C4 returns an empty `skill_gap` array, causing the frontend to silently hide the section.
2. **E. Field-name/schema mismatch:** Even when rendered, the frontend looks for `exact_match` at the root of the gap object, while C4 places it inside an `evidence` object, silently breaking the Match Type column.

## M. Recommended Fix
1. Update `index.html` to consume `g.evidence.exact`, `g.evidence.alias`, and `g.evidence.semantic`.
2. Ensure C2 properly parses short JDs or fallback to showing an "Empty JD/No skills detected" state in the frontend rather than hiding the table.
3. Formalize `jd_match.schema.json` to prevent silent structural divergence.

## N. Files That Would Need Changes
- `services/c10-frontend/index.html`
- `packages/contracts/schemas/v1/jd_match.schema.json` (Needs creation)

## O. Memory Updated
Updated `memory/JD_MATCH/29_STEP_11A_C4_OUTPUT_UI_TRACEABILITY.md` and `memory/README.md`.
