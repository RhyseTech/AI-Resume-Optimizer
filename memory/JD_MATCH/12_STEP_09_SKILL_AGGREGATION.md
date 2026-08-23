# STEP 09 — SKILL COMPONENT AGGREGATION

## A. Current Formula Before Changes
Before Step 09, `skill_score` was explicitly tied to binary tracking of "Present" required skills:
`required_coverage = present_required_count / total_required_count`
`skill_score = required_coverage`

## B. Confirmed Required Skill Behavior
[CONFIRMED] Partial and Weak matches for required skills previously contributed exactly 0.0 to the `skill_score`. If a skill was not strictly `>= 0.85` (Present), it was mathematically treated identically to a Missing skill in the aggregated score.

## C. Confirmed Preferred Skill Behavior
[CONFIRMED] Preferred skills had exactly 0 impact on the `skill_score`. They were aggregated into `preferred_coverage` merely for frontend metadata/UI rendering, but the overall JD Match ignored them.

## D. Current Mathematical Result
On Gajendra's resume with the initial formula:
- Matched Required: 4 / 12
- Matched Preferred: 1 / 4
- `skill_score` = 33.33% (4/12). 
All partial/weak fallback confidences were discarded. Databricks (Preferred, 1.0 confidence) was completely ignored.

## E. Design Decision
[DESIGN DECISION] A defensible aggregation model must naturally scale partial matches and appropriately weigh preferred skills without arbitrarily punishing the score if preferred skills are overwhelmingly missing while required are present. 
We selected **Model C (Required + Preferred item-weighted confidence sum)**:
- Required skills carry a weight of `1.0` per item.
- Preferred skills carry a weight of `0.5` per item.
The formula aggregates the raw `confidence` values (which are 1.0 for exact/alias and seamlessly scale down for semantic similarity bounds). 
`skill_score = (sum(confidence * 1.0 for req) + sum(confidence * 0.5 for pref)) / total_weight`

This ensures:
1. Partial/weak matches organically contribute fractional credit.
2. Missing skills pull the average down heavily by injecting a near 0.0.
3. Preferred skills contribute to distinguishing strong candidates but lack the weight to overpower core required deficits.

## F. Implementation
Modified `ai_resume_c4/app/main.py::_match`:
- Computed `req_weighted_sum` and `pref_weighted_sum` mapping `confidence` scores.
- Dynamically calculated `total_weight = len(jd_required) * 1.0 + len(jd_preferred) * 0.5`.
- Replaced `skill_score = required_coverage` with the weighted sum.
- Left `required_coverage` and `preferred_coverage` intact as binary ratios so the frontend metadata ring charts remain accurate to strict "present" definitions.

## G. Tests
Created `services/tests/test_c4_skill_aggregation.py` validating:
- All required present = 100%
- All required missing = Fallback to semantic average only (sub 40%)
- Mixed lists correctly balancing the 1.0 / 0.5 weights.
- Empty lists correctly safely defaulting `skill_score` to 1.0 without dividing by zero.

## H. Real Resume/JD Result
[CONFIRMED] Running Gajendra's resume through the new formula:
- Python (1.0), SQL (1.0), PySpark (1.0), Spark (1.0) drove strong required weight.
- Node (0.31), Postgres (0.23), C++ (0.15) supplied organic fractional credit.
- Databricks (1.0) provided strong 0.5 preferred weight.
- Total **Skill Score: 42.57%** (up from 33.33% by accounting for partial matches and preferred Databricks).

## I. Score Isolation
[CORRECT] `semantic_score`, `experience_score`, and `education_score` were completely untouched. The final 35/35/20/10 `jd_match_score` aggregation remains unchanged and inherited the new `skill_score` dynamically.

## J. Known Limitations
If a JD has 0 required skills and 20 preferred skills, the score is strictly based on preferred skills. This is semantically correct but unusual for JD structures. 

## K. Next Step
Proceed to **STEP 08 (Experience Match)** as numbered in the project rules (Wait, the user prompted "Overall Skill Match / Experience" as Step 07/09. Moving strictly to Experience Score evaluation next).

STEP 09 COMPLETE — SKILL COMPONENT ONLY
