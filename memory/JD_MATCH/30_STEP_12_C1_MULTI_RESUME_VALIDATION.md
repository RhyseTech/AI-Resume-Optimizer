# STEP 12 — C1 MULTI-RESUME VALIDATION

## A. Run Commands

### Backend

```text
python run_services.py
```

### Frontend

```text
# Frontend starts automatically with run_services.py at http://localhost:8010
```

Backend URL: http://127.0.0.1:8001 through 8009  
Frontend URL: http://localhost:8010

## B. Resume Inventory

| Resume | Pages | Text Length | Chunks |
|---|---|---|---|
| Charan_Resume.pdf | 1 | 2602 | 1 |
| Gajendra_DataEngineer_Resume.pdf | 2 | 3974 | 1 |
| Kyvalya_pothula_dotnet_developer.pdf | 1 | 2376 | 1 |
| Praneethkumar_Resume.pdf | 2 | 2433 | 1 |
| Reena ResumeT2.pdf | 2 | 2446 | 1 |
| resume.pdf | 2 | 5845 | 2 |

## C. C1 Extraction Results

| Resume | C1 | Experience | Education | Skills | Projects | Contact | Fallback |
|---|---|---|---|---|---|---|---|
| Charan_Resume.pdf | PASS | 1 | 1 | 1 | 0 | 1 | No |
| Gajendra_DataEngineer_Resume.pdf | PASS | 1 | 1 | 1 | 0 | 1 | No |
| Kyvalya_pothula_dotnet_developer.pdf | PASS | 5 | 4 | 1 | 0 | 1 | No |
| Praneethkumar_Resume.pdf | FAIL | 0 | 0 | 0 | 0 | 0 | Yes |
| Reena ResumeT2.pdf | PASS | 0 | 2 | 1 | 2 | 1 | No |
| resume.pdf | PASS | 3 | 1 | 1 | 1 | 1 | No |

## D. Experience Accuracy

| Resume | Source Jobs | Extracted Jobs | Correct | Missing | Duplicate | Incorrect |
|---|---|---|---|---|---|---|
| Charan_Resume.pdf | 3 | 1 | 1 | 2 | 0 | 0 |
| Gajendra_DataEngineer_Resume.pdf | 1 | 1 | 1 | 0 | 0 | 0 |
| Kyvalya_pothula_dotnet_developer.pdf | 1 | 5 | 1 | 0 | 0 | 4 |
| Praneethkumar_Resume.pdf | 1+ | 0 | 0 | 1+ | 0 | 0 |
| Reena ResumeT2.pdf | 0 | 0 | 0 | 0 | 0 | 0 |
| resume.pdf | 3 | 3 | 0 | 0 | 0 | 3 |

## E. Grounding / Hallucination

| Resume | Grounding | Hallucination | Severity |
|---|---|---|---|
| Charan_Resume.pdf | PASS | NONE | NONE |
| Gajendra_DataEngineer_Resume.pdf | PASS | NONE | NONE |
| Kyvalya_pothula_dotnet_developer.pdf | FAIL | SEVERE | LLM hallucinated "Education", "Bachelor of Technology", and "High School" as Experience entries because PDF extraction interleaved the multi-column text. |
| Praneethkumar_Resume.pdf | FAIL | NONE | LLM failed to return valid JSON (error 400 json_validate_failed) twice in a row, triggering complete document fallback. |
| Reena ResumeT2.pdf | PASS | NONE | Correctly detected 0 experience entries since there were none in the resume. |
| resume.pdf | FAIL | MATERIAL | Hallucinated project names into the organization name (e.g., `Info Services INAAS (Insight-as-a-Service) - AI Analytics Agent`), and completely missed dates for two out of three jobs. |

## F. Chunking Validation

- **Charan_Resume.pdf**: 2602 chars, processed as 1 chunk.
- **Gajendra_DataEngineer_Resume.pdf**: 3974 chars, processed as 1 chunk.
- **Kyvalya_pothula_dotnet_developer.pdf**: 2376 chars, processed as 1 chunk.
- **Praneethkumar_Resume.pdf**: 2433 chars, processed as 1 chunk.
- **Reena ResumeT2.pdf**: 2446 chars, processed as 1 chunk.
- **resume.pdf**: 5845 chars, processed as 2 chunks.
  - Chunk 1: start=0, end=2552, len=2552
  - Chunk 2: start=2052, end=5845, len=3793

## G. Merge Validation

The deterministic merge strategy (`_merge_intermediate_results`) merges jobs across overlapping chunks based on `title`, `organization`, `start_date`, and `end_date`. While this works theoretically, minor hallucinations by the LLM in the chunk overlaps result in failure to merge properly. Additionally, bullets are globally appended to the list, losing logical order.

## H. Source Traceability

Source spans are **APPROXIMATE / BLOCK LEVEL**. The implementation assigns `raw_text[c_start:c_end]` representing the ENTIRE chunk text to every entity extracted from that chunk. This invalidates the C5 "Truth Gate" which requires exact word-level tracking. If a chunk is 3,000 characters, the `source_span` for a single 15-character skill will be the entire 3,000-character chunk.

## I. Failure Safety

Based on code inspection and observed test logs:
- **chunk failure**: If any single chunk fails to parse correctly, `all_failed = True` is triggered, falling back the entire document to the legacy regex parser. (Observed in `Praneethkumar_Resume.pdf`)
- **API failure**: Retries up to 2 times, then fails the chunk, triggering document fallback.
- **malformed JSON**: Caught as exception, chunk is skipped/failed, triggering fallback.

## J. Schema Validation

| Resume | Schema | Details |
|---|---|---|
| Charan_Resume.pdf | PASS | - |
| Gajendra_DataEngineer_Resume.pdf | PASS | - |
| Kyvalya_pothula_dotnet_developer.pdf | PASS | - |
| Praneethkumar_Resume.pdf | FAIL | Parse failed |
| Reena ResumeT2.pdf | PASS | - |
| resume.pdf | PASS | - |

## K. Regression Tests

Regression tests result: 49 passed, 22 failed.
Major failures occurred across:
- `test_c1_chunking.py` (chunk generation / merging)
- `test_c7_adversarial.py` (rewriter constraint engines)
- `test_c7_rewriter.py`
- `test_parser_accuracy.py`

## L. Bugs Found

1. **ID-C1-01 (Severity: SEVERE): Multi-column PDF Layout Interleaving**  
   Affects: `Kyvalya_pothula_dotnet_developer.pdf`  
   Root cause: `pdfplumber` flattening logic merges multi-column sections horizontally. The LLM reads "Education" interleaved inside "Experience", leading it to extract Education details as Experience jobs.
2. **ID-C1-02 (Severity: SEVERE): Incomplete LLM Extraction**  
   Affects: `Charan_Resume.pdf`  
   Root cause: LLM stopped extraction after 1 job despite the chunk containing 3 jobs.
3. **ID-C1-03 (Severity: SEVERE): Inadequate JSON Mode Reliability**  
   Affects: `Praneethkumar_Resume.pdf`  
   Root cause: Groq API returns 400 `json_validate_failed` error. The zero-shot extraction prompt triggers internal validation failure at the Groq provider API level. Document entirely fails C1 pipeline.
4. **ID-C1-04 (Severity: SEVERE): Broken Source Traceability**  
   Affects: All resumes  
   Root cause: Source spans return the boundary of the extraction chunk rather than the precise span of the text entity. This guarantees downstream failure in the C5 constraint gate which demands precise evidence validation.

## M. C1 Overall Decision

**FAIL**

The C1 chunking parser is fundamentally unsafe for production ingestion. It suffers from severe reliability issues (failing completely on standard PDFs), layout-induced hallucinations (extracting education as experience), incomplete extraction, and fundamentally breaks the project's core feature (evidence traceability). 

## N. C4 Readiness

"Can C4 safely consume C1 output from these 6 real resumes?"

**NO**

C4 expects clean, accurate experience jobs with correct titles, employers, and dates. Feeding hallucinated jobs (e.g., "Bachelor Of Technology" as an employer) or losing 60%+ of a candidate's actual jobs (Charan) will irrecoverably pollute the C4 skill and match calculations.

## O. What Must Be Fixed Before C4/C5

1. Fix chunk-level `source_span` precision (it must be word-level, not block-level).
2. Fix multi-column PDF text extraction (perhaps by relying on PDF structural parsing or pre-processing columns).
3. Fix the JSON failure mode on Groq to ensure standard resumes don't crash the pipeline.
4. Provide few-shot examples or structure hints to guarantee LLM extracts all jobs in a chunk.

## P. Memory Updated

Created memory/JD_MATCH/30_STEP_12_C1_MULTI_RESUME_VALIDATION.md

STEP 12 COMPLETE — C1 MULTI-RESUME VALIDATION ONLY
