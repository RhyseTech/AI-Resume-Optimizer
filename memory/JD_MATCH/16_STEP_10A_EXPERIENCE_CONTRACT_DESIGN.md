# STEP 10A — EXPERIENCE CONTRACT & CALCULATION DESIGN

## A. Official C1 Experience Contract
The official C1 parser schema (`packages/contracts/schemas/v1/resume.schema.json`) stores experience in a generalized `sections` array:
```json
"sections": [
  {
    "type": "experience",
    "entries": [
      {
        "entry_id": "...",
        "text": "...",
        "title": "...",
        "organization": "...",
        "start_date": "...",
        "end_date": "..."
      }
    ]
  }
]
```
The contract relies on explicit `start_date` and `end_date` strings rather than pre-calculated numerical durations.

## B. Real Resume Experience Output
Running the C1 fallback parser locally on `Gajendra_DataEngineer_Resume.pdf` returned only a `summary` section wrapping the first 500 characters of text. Without the LLM enabled, the regex fallback failed to detect the `experience` section headers in the PDF. However, even if the LLM parser correctly instantiated the `experience` section per the schema, C4 would still lose it due to the failure boundary below.

## C. C1 → C4 Failure Boundary
**[CRITICAL MISMATCH]**
C4 currently attempts to extract resume experience by reading top-level legacy keys:
```python
resume_json.get("experience_years")
resume_json.get("experience")
```
Because C1 outputs experience heavily nested inside `sections[]` where `type == "experience"`, C4 receives `None` and fundamentally drops all resume experience data.

## D. Experience Ownership
**Decision: Option B (C1 preserves periods, C4 calculates total experience).**
C1 serves strictly as a "faithful structural parser". Calculating calendar overlap arithmetic is business logic that belongs in the C4 matching engine. C1 should solely populate the `start_date` and `end_date` strings.

## E. Date Calculation Requirements
To successfully calculate experience from strings, C4 must handle:
- **One completed job:** Diff `start_date` and `end_date`.
- **Current job:** If `end_date` is missing, `null`, "Present", or "Current", substitute `datetime.date.today()`.
- **Missing start date:** Ignore entry (cannot compute duration) or gracefully fallback to 0.
- **Invalid date:** Ignore or attempt fuzzy parsing (e.g., "Jan 2020" → `2020-01-01`).
- **Future dates:** Cap calculations at `today` to prevent hallucinated centuries of experience.

## F. Overlap Handling
**Decision: Interval Union**
If Job A (2019–2022) and Job B (2020–2023) overlap, blindly summing their durations yields 6 years. However, the candidate only possesses 4 years of calendar professional experience. To avoid exponentially rewarding overlapping freelance/contract roles, C4 must collapse all date bounds into merged calendar intervals before calculating total elapsed days.

## G. Current Employment
Current employment is typically indicated by an empty or "Present" `end_date`. C4 will substitute the system's current date at runtime.

## H. Internship / Employment Types
**[MISSING CONTRACT DEFINITION]**
`resume.schema.json` contains no fields for `employment_type` (e.g., Internship, Full-Time, Part-Time). Therefore, C4 cannot discount or exclude internships. All entries must be weighted equally as valid calendar experience.

## I. JD Experience Contract
`jd.schema.json` enforces that experience is passed to C4 as a single scalar:
```json
"experience_years": {"type": ["number", "null"], "minimum": 0}
```
If a JD requires "5-7 years", C2 evaluates and reduces this to `6.0`. 
**[DATA LOSS]** C2 loses the upper bound, range context, and whether the requirement is strictly "Required" vs "Preferred". 

## J. Experience Score Assessment
The current formula:
`score = min(resume_years / max(required_years, 0.1), 1.0)`
- JD 5 / Res 5 = `1.0`
- JD 5 / Res 3 = `0.6`
- JD 5 / Res 10 = `1.0`
- JD 5 / Res 0 = `0.0`
This linear cap safely and effectively awards proportional credit and perfectly penalizes deficits. The formula should remain untouched.

## K. Missing Data States
**[MISSING CONTRACT DEFINITION]**
- If `jd_json.experience_years` is `null`, C4 cannot distinguish if the JD genuinely required zero experience, or if C2 failed to extract it.
- If `resume_json.sections` lacks an `experience` block, C4 cannot definitively distinguish a fresh graduate from a C1 parsing failure.

## L. Recommended Implementation
In Step 10B, modify `_extract_resume_experience_years` in `ai_resume_c4/app/main.py` to:
1. Locate the `experience` section inside `resume_json["sections"]`.
2. Extract all `start_date` and `end_date` pairs.
3. Parse strings into `datetime` objects (defaulting to the 1st of the month, using `today` for Present).
4. Perform an interval merge/union on all date ranges.
5. Sum the total days of all merged intervals and divide by 365.25.

## M. Open Decisions
- Should C1 fallback parsing be improved? (Out of scope for C4 verification, but noted).

## N. Memory Updated
- Created: `memory/JD_MATCH/16_STEP_10A_EXPERIENCE_CONTRACT_DESIGN.md`
- Updated: `memory/README.md`
