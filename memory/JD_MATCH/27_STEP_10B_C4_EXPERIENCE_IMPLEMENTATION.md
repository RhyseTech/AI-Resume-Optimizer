# STEP 10B — C4 EXPERIENCE MATCH IMPLEMENTATION

## A. Previous C4 Behavior
- C4 completely ignored `resume_json["sections"]`.
- `_extract_resume_experience_years` only looked for legacy keys `experience_years`, `years_of_experience`, and top-level `experience` dictionaries containing `duration` or `years`.
- It did not compute overlapping time or handle specific dates. It blindly returned the `max()` of whatever static floats it found.

## B. Real C1 → C4 Experience Input
- The real trace of C1 for Gajendra produced exactly 1 valid experience block located within `resume_json["sections"]` where `type == "experience"`.
- It contained an `entries` array with one entry:
  - `title`: "Data Engineer"
  - `organization`: "Info Services"
  - `start_date`: "March 2023"
  - `end_date`: "Present"
  - `bullets`: 14 items
  - `source_span`: Valid chunk-level absolute block coordinates.

## C. Date Parsing
- Implemented `_parse_date` inside C4 using deterministic regular expressions and `datetime` bounds.
- Supports:
  - Month Year (e.g. "March 2023", "Jan, 2023")
  - YYYY-MM (e.g. "2023-03")
  - YYYY (e.g. "2023" -> maps to Jan 1st)
  - Current Keywords ("Present", "Current", "Now", "Till Date", "To Date").
- Output is normalized to the 1st of the month: `datetime.date(YYYY, MM, 1)`. 
- Unparseable dates return `None`.

## D. Current Employment
- Evaluates dynamically using a parameterized `current_date` defaulting to `datetime.date.today()`.
- Supports test freezing by passing a hardcoded test date, ensuring deterministic unit tests.

## E. Overlap Handling
- All parsed intervals are loaded into a list and sorted chronologically by `start_date`.
- The merging logic iterates over intervals: if `current[0] <= prev[1]`, they overlap and merge by setting the new end date to `max(prev[1], current[1])`.
- This ensures 2 jobs held simultaneously count as unique calendar experience and do NOT double-count time.

## F. Duplicate Handling
- Exact duplicates naturally overlap 100% and are completely consumed/deduplicated by the overlap interval merging logic.

## G. Invalid / Missing Dates
- **Missing start or end date**: IGNORED (Cannot construct a valid bounding interval).
- **start > end**: REJECTED (Logically impossible interval).
- **Future start_date**: REJECTED (Job has not started yet).
- **Future end_date**: CLAMPED (Reduced to `current_date` to prevent counting time that hasn't happened).

## H. Total Experience Calculation
- After interval merging, total unique calendar days are summed across all non-overlapping segments using `(end - start).days`.
- Days are divided by `365.25` to correctly account for leap years without drift.
- Value is returned rounded to 2 decimal places.

## I. JD Experience Requirement
- Unchanged. C2 correctly extracts and outputs a float to `jd_json["experience_years"]` or `jd_json["minimum_experience"]`.
- `_parse_experience_years` in C4 correctly understands `5+ years`, `3 to 5 years` (averages to 4.0), etc.

## J. Experience Score Formula
- Retained exact formula: `score = min(resume_years / max(required_years, 0.1), 1.0)`.
- Verified logic matches mathematical bounds: (5 req, 5 act) = 1.0; (5 req, 3 act) = 0.6.

## K. Real Gajendra Result
- JD requirement: 5+ years -> `5.0`.
- C1 input: March 2023 to Present.
- C4 merged interval: `2023-03-01` to `current_date`.
- As of Aug 2026, duration is roughly 1271 days / 365.25 = `3.48 years`.
- Experience score calculation (against 5 years req): `min(3.48 / 5.0, 1.0) = 0.696 = 69.6%`. 
- Logic functions exactly as mathematically intended.

## L. Production Changes
- Modified `services/c4-match-skill-gap/src/ai_resume_c4/app/main.py`.
- Injected `_parse_date` utility.
- Refactored `_extract_resume_experience_years` to scan `sections` where `type=="experience"`, construct intervals, merge overlaps, and divide by 365.25.
- Retained the legacy legacy-dict scan as an ultimate fallback if no valid structured intervals are found in `sections`.

## M. Tests
- Created `services/tests/test_c4_experience.py`.
- Exhaustively tests: exact requirements, overlapping employment, gaps, future date clamping, missing dates, and null states.
- 100% of all C1, C2, C4, C5, and C8 integration tests passed with 0 regressions.

## N. Score Isolation
- **VERIFIED:** Modifying `_extract_resume_experience_years` was fully isolated. No changes leaked to semantic scoring, alias matching, confidence scoring, or aggregation. Total JD score only shifted due to the accurate injection of experience weight (0.20 coefficient).

## O. Remaining Limitations
- Month approximations assign the 1st of the month, meaning "March 2023 to April 2023" counts as exactly 1 calendar month (31 days). This is the standard industry deterministic convention but lacks absolute day-level precision.

## P. Open Decisions
- We retained the averaging convention for range requirements (e.g. "3-5 years" becomes 4.0). If "minimum 3" was explicitly intended, C2 might need a future schema expansion to return `min` and `max` rather than a flat string.

## Q. Memory Updated
- Created: `memory/JD_MATCH/27_STEP_10B_C4_EXPERIENCE_IMPLEMENTATION.md`
- Updated: `memory/README.md`
