# STEP 09B — SKILL AGGREGATION SAFETY

## A. Current Model
[CONFIRMED] The current production model leverages proportional item weights:
- Required skill weight = `1.0`
- Preferred skill weight = `0.5`
```python
skill_score = (sum(req_conf * 1.0) + sum(pref_conf * 0.5)) / (req_count * 1.0 + pref_count * 0.5)
```

## B. Empty JD Behavior
- **0 Required, 0 Preferred:** Safely defaults to `skill_score = 1.0` (100%), preventing divide-by-zero crashes.
- **0 Required, X Preferred:** Score calculates purely on preferred skills, correctly recognizing them as the only provided criteria.
- **X Required, 0 Preferred:** Evaluates strictly on required items.
- **Extraction Failure (Raw text has skills, but C2 array is empty):** C4 is unaware of the extraction failure and evaluates it as `0 req, 0 pref` yielding `100%`. (See section F).

## C. Preferred Influence & Required Dominance
Mathematical boundary testing reveals the maximum theoretical percentage of the `skill_score` that Preferred skills can control:
- **10 Req, 5 Pref:** Preferred controls `20.00%` of score.
- **10 Req, 10 Pref:** Preferred controls `33.33%` of score.
- **10 Req, 20 Pref:** Preferred controls `50.00%` of score.
- **5 Req, 20 Pref:** Preferred controls `66.67%` of score.
*Finding:* Required skills cleanly dominate the score unless the JD is heavily malformed with 2x-4x more preferred skills than required skills. Even in highly saturated preferred lists, missing required skills still severely punishes the score.

## D. Required vs Preferred Sensitivity
Controlled scenario testing on a 10 Required / 10 Preferred baseline:
- **Scenario 1 (10 Req / 0 Pref present):** `100%` (if JD had no pref).
- **Scenario 2 (5 Req / 10 Pref present):** `66.6%`. 
- **Scenario 3 (8 Req / 10 Pref present):** `86.6%`.
- **Scenario 5 (0 Req / 10 Pref present):** `33.3%`.
*Finding:* Preferred skills **cannot** compensate too strongly for missing required skills. A candidate with literally every preferred skill but zero required skills receives a `33.3%` skill score, safely flagging them as a poor fit.

## E. Partial Match Behavior
Because the weight scalars (`1.0` and `0.5`) apply to both the fractional numerator and the denominator pool, a partial match of `0.40` yields exactly `0.40` contribution to its respective category without arbitrary magnification. The formula behaves completely linearly across confidence thresholds.

## F. Extraction Failure State
[MISSING CONTRACT STATE]
C4 currently receives `required_skills: []` and `preferred_skills: []`. It has no telemetry to distinguish:
1. A JD that legitimately lists zero skills.
2. A catastrophic C2 parsing failure that extracted zero skills despite them existing in raw text.
3. A malformed upstream payload.
Because C4 defaults empty lists to `1.0` (100%), an extraction failure fails open, falsely awarding the candidate a perfect skill score.

## G. JD Variations
The formula behaves highly consistently across synthetic structures:
- **Required only:** Pure average.
- **Small preferred (normal JD):** Preferred acts as a gentle tiebreaker/bonus (max ~20% sway).
- **Large preferred:** Preferred provides higher sway but still mathematically blocks unqualified candidates.

## H. Decision: CONDITIONAL PASS
The mathematical formula itself is robust, safe, and heavily defensible as a product feature. It behaves predictably across all JD architectures.

**Condition:** The [MISSING CONTRACT STATE] creates a critical fail-open vulnerability. If C2 fails to extract skills, C4 awards 100%. A future step must introduce metadata (e.g., `extraction_status` or fallback unstructured evaluations) to prevent falsely passing candidates on broken JDs.

## I. Next Step
Proceed to **STEP 10 (Experience Match)**. No score changes or formula changes are required for the skill component.

## J. Memory Updated
- Created: `memory/JD_MATCH/14_STEP_09B_SKILL_AGGREGATION_SAFETY.md`
- Updated: `memory/README.md`
