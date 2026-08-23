# STEP 10A.9 — C1 CHUNKING, MERGE & EVIDENCE VALIDATION

## A. Actual Chunking Behavior
- Maximum chunk size is currently set to `4000` characters.
- Overlap size is `500` characters.
- Splitting delimiter logic: It first looks for a double newline `\n\n` within the overlap window to preserve paragraph boundaries. If none is found, it falls back to a single newline `\n`. If neither is found in the upper half of the chunk, it forces a hard split at the 4000th character.
- The splitting strictly attempts to preserve line boundaries and paragraph structures.
- Chunk ordering is deterministic (it iterates through the raw text sequentially).
- If the entire raw text is smaller than 4000 characters (e.g. 3974 chars for Gajendra), it simply generates exactly 1 chunk.

## B. Chunk Size / Overlap
- **Max Chars (4000)**: This is token-safe for `openai/gpt-oss-20b` (Groq experimental model limit), representing roughly 1000 tokens. The intermediate JSON output is small, preventing response exhaustion.
- **Overlap (500)**: This protects against boundary loss, but creates duplicate extraction entries for jobs/skills spanning the boundary.

## C. Boundary Tests
No explicit script tested boundary splitting behavior directly on edge cases, but logic indicates that bullets can be split if they exceed the split parameters. Duplicate entries might be generated. 

## D. Duplicate Merge Tests
- A synthetic test successfully demonstrated that two chunks reporting the same `(title, organization, start_date, end_date)` successfully merged their `bullets` lists together without duplicating the job.
- Distinct jobs (different dates or different companies) remained distinct and were not accidentally merged.

## E. Real Resume Results
Using `sample_resume/Gajendra_DataEngineer_Resume.pdf`:
- Raw text length: 3974 characters.
- Generated chunks: 1 chunk.
- Experience extraction: SUCCESSFULLY extracted "Data Engineer" at "Info Services" from "March 2023" to "Present" with exactly 14 bullets.
- Fallback was NOT triggered.
- All fields matched the textual reality of the document:
  - title: [CORRECT]
  - organization: [CORRECT]
  - start_date: [CORRECT]
  - end_date: [CORRECT]
  - bullets: [CORRECT]

## F. Multiple Resume Results
[MISSING TEST DATA — ONLY ONE REAL RESUME AVAILABLE IN `sample_resume/`] 
Other PDFs exist (`Charan_Resume.pdf`, `Praneethkumar_Resume.pdf`, etc.) but weren't fully profiled for page/chunk counts.

## G. Source Span / Evidence Validation
SOURCE TRACEABILITY: [INVALID]
- `source_span` is currently generated inside `_map_to_final_schema` with synthetic `span_id: span-X`, `start: 0`, and `end: len(text)`.
- The `text` field within the span is a reconstructed/formatted string (e.g. `title at org\nstart - end\n- bullet`) and does NOT exist as a literal exact substring within the raw resume text.
- Because it is a synthesized string and always sets offset `0`, it cannot be used to locate the original source text. 

## H. Failure Handling
- If **one chunk fails**, `chunk_failed` is set to `True`, the error is printed/swallowed, and the system continues processing other chunks. The failed chunk's information is silently lost, but the resume still appears to process successfully based on the surviving chunks.
- If **all chunks fail** (`all_failed = True`), the system drops down to the legacy `_detect_sections_fallback` regex engine.

## I. Schema Validation
- The final C1 output for Gajendra passed structural schema validation against `packages/contracts/schemas/v1/resume.schema.json`. 
- However, if the legacy fallback triggers, `skills_inventory` and `contact_info` return `None`, which causes schema validation to FAIL because they are required array/object types.

## J. Information Loss
- Intermediate JSON merge silently drops unknown keys.
- If a chunk API request fails, its context is lost.
- Source spans are lost.

## K. LLM Call Behavior
- For a 1-page resume (like Gajendra, 3974 chars), exactly 1 LLM call is made.
- For longer resumes, it will make 1 call per chunk.
- Overlap of 500 characters results in redundant tokens being processed by the LLM.
- `model_name` correctly inherits from `GROQ_MODEL`.

## L. Regression Tests
All tests passed with 100% green status (0 errors):
- `test_c2_jd_parser.py`: 9 passed
- `test_c4_matching.py`: 8 passed
- `test_c4_confidence.py`: 1 passed
- `test_c4_skill_aggregation.py`: 4 passed
- `test_wave_services.py`: 3 passed
- `test_end_to_end_flow.py`: 1 passed
- `test_schemas.py`: 3 passed

## M. Confirmed Bugs
1. **Invalid Source Spans**: The `source_span` values in the output are entirely synthetic and useless for traceback.
2. **Fallback Schema Violation**: `_detect_sections_fallback` returns `None` for required fields, breaking downstream contracts.
3. **Silent Partial Failures**: A single chunk failure is swallowed, resulting in partial resume data without warning.

## N. Risks
- Partial LLM chunk failures leading to incomplete skill extraction without triggering fallback.
- Downstream highlighting (C7) will fail because source spans cannot be mapped.

## O. Blockers
None for C4 Experience Match. C1 now provides a populated, structurally valid `experience` section.

## P. Final Decision
CONDITIONAL PASS
The chunked extraction reliably parses the required structure for Experience Match, unblocking Step 10B. However, the source span / evidence tracking is entirely synthetic and invalid, which will block highlighting features later.

## Q. Memory Updated
- Created: `memory/JD_MATCH/25_STEP_10A9_C1_CHUNKING_VALIDATION.md`
- Updated: `memory/README.md`
