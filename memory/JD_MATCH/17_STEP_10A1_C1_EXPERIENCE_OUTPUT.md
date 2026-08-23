# STEP 10A.1 — C1 EXPERIENCE OUTPUT VALIDATION

## A. Fallback C1 Result
When LLM extraction is disabled (or fails), C1 uses a regex-based fallback `_detect_sections_fallback()`. For `Gajendra_DataEngineer_Resume.pdf`, this fallback completely fails to detect any structural section headers. It falls back to a fail-safe behavior where it creates exactly one section (`type="summary"`) containing the first 500 characters of the parsed text.

## B. Normal C1 Result
When a valid Groq API key is provided, the normal LLM extraction path is triggered. However, this path also crashes and immediately defaults to the regex fallback described above.
**Error logged:** `The model 'llama-3.1-8b-instant' does not exist or you do not have access to it.`

## C. Experience Section Availability
In both Fallback and Normal modes, the C1 parser returns:
- **Sections Detected:** 1
- **Section Types:** `['summary']`
- **Experience section:** ABSENT

## D. Exact Failure Boundary
1. **Fallback Boundary:** The regex `_SECTION_PATTERNS` in C1 `main.py` fails to match the section headers in the provided PDF. It silently defaults to wrapping raw text in a `summary` block.
2. **LLM Boundary:** On line 384 of `services/c1-resume-parser/src/ai_resume_c1/app/main.py`, the Groq API call hardcodes `model="llama-3.1-8b-instant"`. It completely ignores the `GROQ_MODEL` environment variable (which specifies a valid `llama-3.3-70b-versatile` model). Because `llama-3.1-8b-instant` is deprecated/removed by Groq, it raises a 404 error, crashing the LLM pipeline and triggering the broken regex fallback.

## E. LLM Dependency
Yes. The C1 pipeline fundamentally relies on the LLM to dynamically map varied resume layouts into the `resume.schema.json` format. The regex fallback is dangerously inadequate and guarantees data loss for any non-trivial resume layout.

## F. Architectural Decision
**CASE C IS TRUE.**
C1 does not reliably produce structured experience even in normal application mode because of a hardcoded, deprecated model identifier that forces a crash. C4 cannot implement experience calculation (Step 10B) if C1 is incapable of providing experience data to begin with.

## G. STEP 10B Readiness
**C1 IS A BLOCKER.**
STEP 10B must NOT proceed until the hardcoded LLM model in C1 is fixed, allowing C1 to successfully output structured `experience` sections for C4 to consume.

## H. Tests
Run via temporary script `services/tests/scratch_step10a1.py` (deleted after investigation).

## I. Memory Updated
- Created: `memory/JD_MATCH/17_STEP_10A1_C1_EXPERIENCE_OUTPUT.md`
- Updated: `memory/README.md`

STEP 10A.1 COMPLETE — C1 BLOCKER
