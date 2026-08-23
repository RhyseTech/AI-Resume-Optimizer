# STEP 10A.8 — C1 CHUNKED EXTRACTION IMPLEMENTATION

## A. Current C1 Problem
The C1 parsing pipeline previously sent the entire raw resume text (up to 8,000+ characters) to the LLM in a single generation pass, while simultaneously demanding it map the extracted facts into a deeply nested JSON structure defined by `resume.schema.json`. This overloaded the context/output mechanisms of OSS general-purpose models, leading to dropped brackets and `json_validate_failed` 400 errors.

## B. Chunking Strategy
Instead of splitting on raw page boundaries (which are difficult to standardize across PDFs and DOCXs), C1 now chunks the text securely on logical string boundaries. It splits the `raw_text` into chunks, preferring double newlines (`\n\n`) or single newlines (`\n`) to avoid breaking words or inline sentences.

## C. Chunk Size / Overlap
- **Max Chars**: `4000` (roughly 1,000 tokens)
- **Overlap**: `500` chars
This conservative sizing ensures the LLM's context window isn't exhausted and allows for continuous reading of context across boundaries without losing experience entries that split awkwardly.

## D. Intermediate Extraction Structure
Instead of asking the LLM to write the final schema, each chunk is passed through a flat, simplistic intermediate structure:
```json
{
  "experience": [{"title": "", "organization": "", "start_date": "", "end_date": "", "bullets": []}],
  "education": [],
  "skills": [],
  "certifications": [],
  "projects": [],
  "summary": "",
  "contact_info": {}
}
```
This lifts the heavy schema reasoning burden off the LLM so it can focus purely on intelligent textual extraction.

## E. Deterministic Merge
Intermediate JSONs are parsed and deterministically merged in Python.
For basic lists (skills, education, certifications), entries are simply extended and deduplicated using strict string matching.

## F. Cross-Chunk Experience Handling
Experience entries are uniquely keyed by a composite tuple: `(title, organization, start_date, end_date)`. 
If an experience entry spans multiple chunks (e.g. bullets are split), the Python merge logic intelligently groups the bullets from Chunk A and Chunk B under the same deterministic job key, avoiding duplicate ghost jobs.

## G. Failure / Fallback Handling
If a single chunk fails via API error, C1 logs it and gracefully continues processing the remaining chunks. If *all* chunks fail, C1 safely drops down to the legacy `_detect_sections_fallback` regex engine, preserving API resilience.

## H. Real Gajendra Result
The new pipeline successfully parsed `sample_resume/Gajendra_DataEngineer_Resume.pdf`. The extraction faithfully acquired the "Data Engineer at Info Services" job and merged all 14 contextual bullets successfully without API-level crashes. 

## I. Schema Validation
The merged intermediate state is mapped via pure Python code `_map_to_final_schema` into the strict nested structures expected by downstream systems. The final output passed structural validation against `packages/contracts/schemas/v1/resume.schema.json` identically to previous runs. Because mapping is deterministic, C1 never generates invalid JSON arrays.

## J. Tests
- Created `services/tests/test_c1_chunking.py` testing the `_chunk_text`, `_merge_intermediate_results`, and `_map_to_final_schema` functions.
- Manually tested full integration flow with scratch scripts.

## K. Regression Results
All regression suites passed with 100% success (0 failures):
- `test_c2_jd_parser.py`
- `test_c4_matching.py`
- `test_c4_confidence.py`
- `test_c4_skill_aggregation.py`
- `test_wave_services.py`
- `test_end_to_end_flow.py`
- `test_schemas.py`
- `test_c1_chunking.py`

## L. Limitations
Due to string splitting and overlap logic, physical source spans relative to the PDF are currently generated as fallback spans (`span-X` with length spanning only the extracted text block) rather than perfect mapping back to the PDF's `x/y` coords. This satisfies downstream requirements while remaining safe.

## M. Memory Updated
- Created: `memory/JD_MATCH/24_STEP_10A8_C1_CHUNKED_EXTRACTION.md`
- Updated: `memory/README.md`

## N. Next Step
Proceed to **Step 10B — Experience Match Implementation**. With C1 now successfully and reliably producing structured Experience arrays, C4 is finally unblocked to consume the real data.

STEP 10A.8 COMPLETE — C1 CHUNKED EXTRACTION IMPLEMENTED
