# Goal Description

The goal of this phase is to fix the severe extraction, hallucination, and traceability issues found during the baseline C1 multi-resume validation. We will follow strict handling for JSON retries, explicit chunk failure propagation, evidence-based extraction methods, and proven source spans.

## User Review Required

- **Evidence-Based Layout Extraction:** `pdfplumber`'s `layout=True` introduces excessive whitespace, which degrades standard 1-column resumes. We will conditionally use `extract_text(layout=True)` ONLY if `layout["multi_column"]` is detected; otherwise, we will use the clean `extract_text()` default.
- **Strict JSON Retry Architecture:** Attempt 1 will use `response_format={"type": "json_object"}`. If Groq rejects this with a 400 error (or any API failure), Attempt 2 will drop `response_format`, request standard text, safely extract JSON via regex/parsing, validate against the strict schema, and safely reject malformed outputs. No free-form outputs will ever pass downstream.
- **Explicit Chunk Degradation:** If any chunk fails (schema, API, or parsing), `all_failed` will be triggered (or the specific chunk failure will force fallback). We will NOT silently present partial extractions as a success.
- **Proven Source Spans:** We will actively assert `raw_text[start:end] == expected_text` using string searching. If the LLM normalized the text and exact matching fails, we will retain chunk-level bounds but explicitly add a flag `precision: "chunk-level"` or `precision: "exact"` to the schema/data, and never fabricate precision. No hardcoded logic for specific resumes.
- **Generalization:** All logic will remain generic; no resume-specific overrides or expected job counts will be hardcoded.

## Proposed Changes

### ai_resume_c1/app/main.py

#### [MODIFY] main.py (file:///e:/RHYSETECH/product/AI-Resume-Optimizer/AI-Resume-Optimizer/services/c1-resume-parser/src/ai_resume_c1/app/main.py)
- **Fix ID-C1-01 (Multi-column extraction):** In `_extract_pdf`, if `layout["multi_column"]` is True, use `page.extract_text(layout=True)` and strip trailing whitespace. Otherwise, use `page.extract_text()`. Remove the custom interleaving sort.
- **Fix ID-C1-02 (Incomplete extraction):** Update the LLM prompt to explicitly demand: `Extract ALL experience entries. Do not omit any jobs.` No hardcoded counts.
- **Fix ID-C1-03 (JSON Retry Architecture):** Modify the LLM call loop:
  - Attempt 1: `response_format={"type": "json_object"}`.
  - Attempt 2: If attempt 1 fails, drop `response_format` and use safe `json.loads` extraction with strict schema validation.
  - Track failures explicitly: if any chunk fails, trigger total fallback.
- **Fix ID-C1-04 (Source Spans):** Implement dynamic text search in `_map_to_final_schema` to find the exact boundaries of `title` + `organization` + `bullets`. Assert `raw_text[start:end] == extracted` to verify.

## Verification Plan

### Automated Tests
- Run `python services/tests/scratch_c1_validation.py` to compare BEFORE and AFTER extraction quality on all 6 PDFs.
- Run regression tests: `pytest services/tests/ packages/contracts/tests/ -v`.

### Manual Verification
- Output the final results to `memory/JD_MATCH/PHASE_01_C1_MULTI_RESUME_VALIDATION.md`.
- Include a checklist for manual verification as mandated by the instructions.
- Await the user's explicit manual approval.
