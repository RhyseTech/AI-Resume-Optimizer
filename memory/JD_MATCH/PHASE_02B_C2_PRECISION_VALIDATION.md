# PHASE 2B — C2 PRECISION VALIDATION

## 1. Original Problem
Following the original Phase 2 fixes, the C2 parser successfully mitigated the issue of returning empty `required_skills` arrays for short JDs by implementing a fallback regex that matched any capitalized word sequence. However, this exposed a severe precision problem: when processing prose paragraphs (like `about` and `responsibilities`), ordinary capitalized verbs and nouns (e.g., "Design", "Work", "Optimize", "About Us", "Senior Data Engineer") were incorrectly extracted as technical skills.

## 2. Root Cause Analysis
- **Greedy Regex:** The regex `\b(?:[A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+)*)\b` grabbed every capitalized sentence starter.
- **Title Leakage:** The job title itself ("Data Engineer") appeared in the text and was parsed as a skill.
- **Compound Fragmentation:** Words like `Scikit-Learn` and `CI/CD` were fragmented into `Scikit` and `Learn` because `\b` did not permit internal punctuation.
- **Experience Bound Loss:** Range strings (`3 to 5 years`) lost their upper bound because the regex blindly caught the first digit to map to the single `experience_years` contract.

## 3. Implementation / Fixes
Instead of a giant blocklist, structural context was added:
1. **Delimiter Context:** If a line contains commas or colons, it is treated as a list. Small segments (≤ 3 words) are split and extracted as skills without arbitrary matching. If a segment is longer, the regex is run against it to extract embedded capitalized skills (e.g., finding `Java` in `We need a developer proficient in Java`).
2. **Sentence Starter Filtering:** The fallback regex now uses `match.start() == 0 and len(clean_line.split()) > 3` to completely ignore capitalized words appearing at the very beginning of prose sentences (e.g. "Design, build and maintain").
3. **Compound Matching:** The regex was updated to `\b[a-zA-Z0-9]+(?:[\.\-\/][a-zA-Z0-9]+)+\b` to properly parse `CI/CD` and `Node.js`.
4. **Role Filtering:** `_merge_results` now executes a sweep over the extracted skills to remove exact matches against the parsed `job_title` (e.g. "Senior Data Engineer") and drops strings ending with common role suffixes (e.g. "developer", "engineer").

## 4. Before/After Results
**Before (Phase 2):**
- A_Long: `['Deep', 'Python', 'SQL', 'Apache Spark', 'Databricks', 'AWS', 'Azure/GCP', 'Airflow', 'Prefect', 'Design']`
- F_SWE: `['II', 'Spring Boot', 'Microservices']`

**After (Phase 2B):**
- A_Long: `['Python', 'SQL', 'Apache Spark', 'Databricks', 'AWS', 'Azure/GCP', 'Airflow', 'Prefect']` ("Deep" and "Design" correctly rejected).
- F_SWE: `['Java', 'Spring Boot', 'Microservices']` ("Java" correctly recovered, "II" rejected).

## 5. Contract Limitations
**[MISSING CONTRACT DEFINITION]**: Experience range extraction currently captures only the minimum lower-bound (e.g. `3` from `3 to 5 years`). The upper bound is dropped. This is due to the `jd.schema.json` relying strictly on a single `experience_years` float property.

## 6. Regression Results
- `pytest services/tests/test_c2_jd_parser.py -v`: 9 Passed
- `pytest services/tests/ -v`: 58 Passed, 11 Failed (3x C1 unrelated chunking, 6x C7 unrelated LLM ValueError, 2x C1 unrelated parser accuracy assertions). Zero C2 regressions.
- `pytest packages/contracts/tests/ -v`: 3 Passed

C2→C4 validation remains perfectly safe, as false-positive prose tokens no longer falsely inflate skill gap matrices.
