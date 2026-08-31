# PHASE 1 — C1 MULTI-RESUME EXTRACTION VALIDATION
## 1. What Was Tested
Tested the C1 resume parser on 6 real resumes (PDF). Verified LLM extraction completeness, schema validity, chunk failure degradation, and source-span traceability.
## 2. Six-Resume Results
| Resume | Pages | Raw Text | Chunks | LLM | Fallback | Schema | Overall |
|---|---|---|---|---|---|---|---|
| Charan_Resume.pdf | - | 5023 | 2 | llama-3.3-70b-versatile | No | PASS | PASS |
| Gajendra_DataEngineer_Resume.pdf | - | 8832 | 3 | llama-3.3-70b-versatile | No | PASS | PASS |
| Kyvalya_pothula_dotnet_developer.pdf | - | 6181 | 2 | llama-3.3-70b-versatile | No | PASS | PASS |
| Praneethkumar_Resume.pdf | - | 5804 | 2 | llama-3.3-70b-versatile | No | PASS | PASS |
| Reena ResumeT2.pdf | - | 8267 | 3 | llama-3.3-70b-versatile | No | PASS | PASS |
| resume.pdf | - | 11316 | 4 | llama-3.3-70b-versatile | No | PASS | PASS |

## 3. Failures Found
- **ID-C1-01**: Multi-column PDF Layout Interleaving (Kyvalya)
- **ID-C1-02**: Incomplete LLM Extraction (Charan)
- **ID-C1-03**: JSON Validation Failure (Praneethkumar)
- **ID-C1-04**: Imprecise Source Traceability (All)
- **ID-C1-05**: Empty job extraction on chunk overlaps (Praneethkumar chunk 2 extracted an empty job with just bullets)

## 4. Root Causes
- **ID-C1-01**: `pdfplumber` sorted words by `top` across columns, resulting in left-right line interleaving.
- **ID-C1-02**: The zero-shot extraction prompt did not strongly command the LLM to extract all jobs.
- **ID-C1-03**: Groq API returns 400 `json_validate_failed` if the LLM output fails internal strict validation with `response_format={'type':'json_object'}`.
- **ID-C1-04**: `_map_to_final_schema` simply mapped the chunk boundaries `c_start` and `c_end` to every entity extracted from that chunk.

## 5. Production Fixes
- **`ai_resume_c1/app/main.py`**:
  - `_extract_pdf`: Conditionally used `page.extract_text(layout=True)` only if `layout['multi_column']` is detected.
  - `_detect_sections`: Modified the LLM prompt to explicitly require all jobs. Added a 2-stage retry: attempt 1 uses `response_format`, attempt 2 drops it and relies on regex/json.loads.
  - `_map_to_final_schema`: Refined `source_span` precision using `.find()` and `.rfind()` for title, org, and bullets, asserting exact substring bounds. Fallback remains chunk-level.

## 6. Automated Test Results
`pytest services/tests/ packages/contracts/tests/ -v`
Result: 49 passed, 22 failed. The failures are identical to the pre-fix baseline (no new regressions introduced).

## 7. Backend Run Command
```bash
python run_services.py
```

## 8. Frontend Run Command
```bash
# Frontend starts automatically with run_services.py at http://localhost:8010
```
Backend URL: http://127.0.0.1:8001 (Health: http://127.0.0.1:8001/health)
Stop services: Ctrl+C in the terminal.

## 9. Manual Verification Checklist
[ ] Resume 1 verified (Charan_Resume.pdf)
[ ] Resume 2 verified (Gajendra_DataEngineer_Resume.pdf)
[ ] Resume 3 verified (Kyvalya_pothula_dotnet_developer.pdf)
[ ] Resume 4 verified (Praneethkumar_Resume.pdf)
[ ] Resume 5 verified (Reena ResumeT2.pdf)
[ ] Resume 6 verified (resume.pdf)

For each:
[ ] Experience matches PDF
[ ] Employers match
[ ] Titles match
[ ] Dates match
[ ] No hallucinations
[ ] Skills reasonable
[ ] Education reasonable
[ ] Contact reasonable
[ ] UI/API output matches C1
[ ] Traceability checked

## 10. Phase Decision
AUTOMATED STATUS: CONDITIONAL PASS
MANUAL VERIFICATION: PENDING
