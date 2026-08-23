# STEP 08 — INDIVIDUAL SKILL CONFIDENCE

## A. Current Formula Before Changes
Before Step 08, the formula for a single skill's confidence was calculated as:
```python
confidence = 0.45 * exact + 0.30 * alias + 0.25 * semantic
```
This was fundamentally flawed. It double-counted exact matches (since `_alias_match` also matches exacts as a fallback alias array), and hard-capped `alias` matches at `0.55` if `exact` was false. This resulted in synonymous technologies (e.g. `Apache Spark` vs `Spark`) mathematically failing to exceed the `0.65` threshold for `partial` or `0.85` for `present`.

## B. Exact Signal
The `_exact_match` signal correctly returns a `1.0` if the canonical version of the JD skill perfectly matches the canonical version of a resume skill extracted into the C4 inventory. It returns `0.0` otherwise.

## C. Alias Signal
The `_alias_match` signal returns `1.0` if a bidirectional alias is found in `skill_aliases.yaml` (e.g. `Apache Spark` -> `Spark`, or `React` -> `React.js`). It returns `0.0` otherwise.

## D. Semantic Signal
The `_semantic_match` signal uses a loaded SentenceTransformer `all-MiniLM-L6-v2` instance to compare the canonical JD string against moving 800-character windows of the raw resume text. It correctly normalizes the scores and bounds them between `0.0` and `1.0`.

## E. Evidence Signal
[MISSING DEPENDENCY]
The current C4 matching architecture passes only string arrays (via `_extract_resume_skills`) to the `_skill_confidence` calculation. It drops the bounding span/chunk references completely before calculating confidence. There is no reliable evidence score supported by the current architecture. Therefore, we documented Evidence as merely reporting the match conditions (Exact, Alias, Semantic score) rather than fabricating a percentage.

## F. Classification Thresholds
The hardcoded thresholds remain correctly established and were verified as logically sound:
- `>= 0.85` → `present`
- `>= 0.65` → `partial`
- `>= 0.40` → `weak`
- `< 0.40` → `missing`

## G. Formula Decision
[FIXED]
The formula required the smallest defensible correction to stop penalizing true exact and alias matches. 
A hierarchical model was deployed:
1. If `exact > 0.0`, confidence is `1.0`.
2. If `alias > 0.0`, confidence is `1.0`.
3. Otherwise, confidence relies on `semantic` similarity.

## H. Code Changes
Modified `ai_resume_c4/app/main.py::_skill_confidence`:
- Removed the `0.45/0.30/0.25` scalar weights.
- Enforced independent `1.0` confidence propagation for exact and alias hits.
- Falling back cleanly to semantic scores for unstructured similarity.

## I. Unit Tests
- Created `services/tests/test_c4_confidence.py::test_confidence_hierarchical` asserting that `Python` returns `1.0/present`, `Airflow` alias returns `1.0/present`, and isolated Semantic targets rely purely on the semantic score fallback.

## J. Regression Tests
All tests passed successfully:
- `pytest services/tests/test_c4_confidence.py` [PASS]
- `pytest services/tests/test_wave_services.py` [PASS]
- `pytest services/tests/test_end_to_end_flow.py` [PASS]

## K. Real Resume/JD Results
[CONFIRMED] Output on `Gajendra_DataEngineer_Resume.pdf`:
- `Python` → `1.0` (present) - Exact=True
- `Apache Spark` → `1.0` (present) - Exact=False, Alias=True (Matched `Spark` in resume)
- `Databricks` → `1.0` (present) - Exact=True
- `SQL` → `1.0` (present) - Exact=True
- `PySpark` → `1.0` (present) - Exact=True

## L. False Positive Results
[CONFIRMED] Protections working:
- `C++` → `0.1568` (missing) - Not in resume, semantic similarity correctly low.
- `C#` → `0.0679` (missing) - Semantic correctly separated it.
- `React.js` → `0.0487` (missing) - Safely avoided.

## M. Known Limitations
Semantic Matching threshold reliance: Some technologies that the applicant does not have but are semantically broad might trigger a `weak` (0.40+) classification via semantic similarity without any specific context.

## N. Missing Dependencies
- **Evidence Traceability:** The frontend expects an evidence percentage, but the architecture discards token/chunk spans before scoring skills. If evidence score is required in a future step, `_match()` must pass the full inventory objects down to the scoring nodes rather than stripping them.

## O. Next Step
Proceed to STEP 07/09 — (Since Step 08 Individual Confidence is solved, we must now move to the Overall Skill Match Aggregation formula).

## P. Memory Updated
- Created: `memory/JD_MATCH/10_STEP_08_INDIVIDUAL_SKILL_CONFIDENCE.md`
- Updated: `memory/README.md` (Checked off Step 08 and set active step)
