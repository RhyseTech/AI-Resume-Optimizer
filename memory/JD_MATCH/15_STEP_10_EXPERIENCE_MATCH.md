# STEP 10 — EXPERIENCE MATCH

## A. Current Formula
The current `_experience_score()` formula evaluates candidates purely as a ratio of extracted resume years against extracted JD years, capped at 1.0 (100%):
```python
score = min(resume_years / max(required_years, 0.1), 1.0)
return max(0.0, min(1.0, score)), None
```

## B. JD Experience Extraction
C4 successfully extracts and parses numbers from C2 `jd_json` keys:
- `5` → `5.0`
- `"5 years"` → `5.0`
- `"5+ years"` → `5.0`
- `"Minimum 5 years"` → `5.0`
- `"No experience requirement"` → `None`

## C. Resume Experience Extraction
[CRITICAL MISMATCH] C4 attempts to read `resume_json.get("experience_years")` or `resume_json.get("experience", [])`. However, the official C1 parsing contract (`resume.schema.json`) stores experience inside a nested `sections` array where `type == "experience"`, utilizing `start_date` and `end_date` on `entries`. C4 is completely unaware of the `sections` schema for experience calculation and thus currently returns `None` for perfectly valid resumes.

## D. False Positive Tests
The regex inside `_parse_experience_years` aggressively scrapes the first number it finds, leading to massive false positives if C4 ever did receive unstructured text in the fields it checks:
- `"Managed a team of 10 engineers for 5 years."` → `10.0`
- `"Led a project with 20 developers."` → `20.0`
- `"Supported 15 production applications for 3 years."` → `15.0`
- `"Built 5 pipelines."` → `5.0`

## E. JD Variations
The regex captures simple bounds but ignores textual context:
- `"5-7 years"` → `6.0` (it successfully averages hyphens/to)
- `"3 to 5 years"` → `4.0`
- `"3 years preferred"` → `3.0` (It cannot distinguish between required and preferred textual context if C2 stuffs it into the `experience_years` field).

## F. Resume Variations
If structured data *were* passed via the legacy keys C4 checks:
- 5 years exactly → `5.0`
- 0 years → `0.0`
- Overlapping (e.g. `2019-2021` and `2020-2022`) → It extracts `2021.0` (the highest number found)!
- Multiple entries (`2 years`, `3 years`) → It returns `3.0`.
[CRITICAL] `_extract_resume_experience_years` merely runs `max()` over all numbers found. It does not calculate total elapsed time, does not handle dates, and does not sum durations.

## G. Score Semantics
Because the formula is a linear ratio:
- JD 5, Res 5 → `1.0`
- JD 5, Res 10 → `1.0` (Surplus experience provides no extra credit)
- JD 5, Res 3 → `0.6` (Candidate receives 60% credit for having 3 of the 5 requested years)
- JD 5, Res 0 → `0.0`

## H. Range Behavior
- JD: "5-7 years", Res: 6 → JD averages to `6.0`. Res 6 / 6.0 = `1.0`.
- JD: "5-7 years", Res: 10 → JD averages to `6.0`. Res 10 / 6.0 = `1.0`.
C2 reducing ranges to scalars before C4 constitutes a slight data loss (the maximum bound is discarded), but C4 gracefully handles it via averaging.

## I. Missing Data
- JD `None`, Res 5 → `1.0` (If a JD has no requirement, candidate is perfectly matched).
- JD 5, Res `None` → `0.0` (If JD requires 5 but candidate has None, they get 0%).
- Both `None` → `1.0`.

## J. Real Resume/JD Result
- JD Required Experience: `5+ years`
- C2 extraction: `5.0`
- Resume extraction: `None`
- **Result:** `score = 0.0` with error `"Resume experience not found for required 5 years"`.
The candidate (Gajendra) has ~7 years of experience in the PDF, but because C4 looks in the wrong JSON keys, it extracts nothing.

## K. Score Isolation
This audit confirmed that `_experience_score` operates entirely independently and does not bleed into or modify `skill_score`, `semantic_score`, or `education_score`.

## L. Design Decision
**FAIL**
The current C4 experience module is critically broken on two fronts:
1. **Contract Misalignment:** It ignores the `sections` array and cannot read standard parsed resumes from C1.
2. **Mathematical Defect:** It blindly calculates the `max()` of raw numbers found, treating "Managed 10 engineers" or "2019-2021" as 10 years and 2021 years of experience respectively. It does not perform calendar date arithmetic.

## M. Code Changes
None made during this step (Validation only).

## N. Tests
None required for the audit.

## O. Known Limitations
C4 currently cannot calculate resume experience. The entire experience engine must be rewritten to traverse the `sections` array, parse `start_date` / `end_date`, convert to datetime bounds, merge overlapping calendar segments, and divide by 365.

## P. Memory Updated
- Created: `memory/JD_MATCH/15_STEP_10_EXPERIENCE_MATCH.md`
- Updated: `memory/README.md`

## Q. Next Step
Proceed to implement the Experience Match rewrite (presumably Step 10 Implementation).
