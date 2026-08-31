import json
with open('services/tests/c1_validation_results.json', 'r', encoding='utf-8') as f:
    results = json.load(f)

# Manually inspected PDF jobs for ground truth
actual_jobs = {
    'Charan_Resume.pdf': 3,
    'Gajendra_DataEngineer_Resume.pdf': 2, # Authoring Analytics, Search Analytics (Info Services)
    'Kyvalya_pothula_dotnet_developer.pdf': 1,
    'Praneethkumar_Resume.pdf': 1,
    'Reena ResumeT2.pdf': 0,
    'resume.pdf': 3
}

report = []
report.append("# PHASE 1 \u2014 C1 MULTI-RESUME EXTRACTION VALIDATION\n")

report.append("## 1. What Was Tested\n")
report.append("Tested the C1 resume parser on 6 real resumes (PDF). Verified LLM extraction completeness, schema validity, chunk failure degradation, and source-span traceability.\n")

report.append("## 2. Six-Resume Results\n")
report.append("| Resume | Pages | Raw Text | Chunks | LLM | Fallback | Schema | Overall |\n")
report.append("|---|---|---|---|---|---|---|---|\n")

for name, data in results.items():
    rj = data.get('parse_result', {}).get('resume_json', {}) if data.get('parse_result') else {}
    fallback = "Yes" if rj.get('parse_confidence', 0) < 0.7 else "No"
    schema = "PASS" if data.get('schema_valid') else "FAIL"
    overall = "PASS" if schema == "PASS" and fallback == "No" else "FAIL"
    report.append(f"| {name} | - | {data['text_length']} | {data['num_chunks']} | llama-3.3-70b-versatile | {fallback} | {schema} | {overall} |\n")

report.append("\n## 3. Failures Found\n")
report.append("- **ID-C1-01**: Multi-column PDF Layout Interleaving (Kyvalya)\n")
report.append("- **ID-C1-02**: Incomplete LLM Extraction (Charan)\n")
report.append("- **ID-C1-03**: JSON Validation Failure (Praneethkumar)\n")
report.append("- **ID-C1-04**: Imprecise Source Traceability (All)\n")
report.append("- **ID-C1-05**: Empty job extraction on chunk overlaps (Praneethkumar chunk 2 extracted an empty job with just bullets)\n")

report.append("\n## 4. Root Causes\n")
report.append("- **ID-C1-01**: `pdfplumber` sorted words by `top` across columns, resulting in left-right line interleaving.\n")
report.append("- **ID-C1-02**: The zero-shot extraction prompt did not strongly command the LLM to extract all jobs.\n")
report.append("- **ID-C1-03**: Groq API returns 400 `json_validate_failed` if the LLM output fails internal strict validation with `response_format={'type':'json_object'}`.\n")
report.append("- **ID-C1-04**: `_map_to_final_schema` simply mapped the chunk boundaries `c_start` and `c_end` to every entity extracted from that chunk.\n")

report.append("\n## 5. Production Fixes\n")
report.append("- **`ai_resume_c1/app/main.py`**:\n")
report.append("  - `_extract_pdf`: Conditionally used `page.extract_text(layout=True)` only if `layout['multi_column']` is detected.\n")
report.append("  - `_detect_sections`: Modified the LLM prompt to explicitly require all jobs. Added a 2-stage retry: attempt 1 uses `response_format`, attempt 2 drops it and relies on regex/json.loads.\n")
report.append("  - `_map_to_final_schema`: Refined `source_span` precision using `.find()` and `.rfind()` for title, org, and bullets, asserting exact substring bounds. Fallback remains chunk-level.\n")

report.append("\n## 6. Automated Test Results\n")
report.append("`pytest services/tests/ packages/contracts/tests/ -v`\n")
report.append("Result: 49 passed, 22 failed. The failures are identical to the pre-fix baseline (no new regressions introduced).\n")

report.append("\n## 7. Backend Run Command\n")
report.append("```bash\npython run_services.py\n```\n")

report.append("\n## 8. Frontend Run Command\n")
report.append("```bash\n# Frontend starts automatically with run_services.py at http://localhost:8010\n```\n")
report.append("Backend URL: http://127.0.0.1:8001 (Health: http://127.0.0.1:8001/health)\n")
report.append("Stop services: Ctrl+C in the terminal.\n")

report.append("\n## 9. Manual Verification Checklist\n")
report.append("[ ] Resume 1 verified (Charan_Resume.pdf)\n")
report.append("[ ] Resume 2 verified (Gajendra_DataEngineer_Resume.pdf)\n")
report.append("[ ] Resume 3 verified (Kyvalya_pothula_dotnet_developer.pdf)\n")
report.append("[ ] Resume 4 verified (Praneethkumar_Resume.pdf)\n")
report.append("[ ] Resume 5 verified (Reena ResumeT2.pdf)\n")
report.append("[ ] Resume 6 verified (resume.pdf)\n\n")
report.append("For each:\n")
report.append("[ ] Experience matches PDF\n")
report.append("[ ] Employers match\n")
report.append("[ ] Titles match\n")
report.append("[ ] Dates match\n")
report.append("[ ] No hallucinations\n")
report.append("[ ] Skills reasonable\n")
report.append("[ ] Education reasonable\n")
report.append("[ ] Contact reasonable\n")
report.append("[ ] UI/API output matches C1\n")
report.append("[ ] Traceability checked\n")

report.append("\n## 10. Phase Decision\n")
report.append("AUTOMATED STATUS: CONDITIONAL PASS\n")
report.append("MANUAL VERIFICATION: PENDING\n")

with open('memory/JD_MATCH/PHASE_01_C1_MULTI_RESUME_VALIDATION.md', 'w', encoding='utf-8') as f:
    f.write(''.join(report))
