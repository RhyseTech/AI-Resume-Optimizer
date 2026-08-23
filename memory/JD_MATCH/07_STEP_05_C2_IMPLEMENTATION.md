# STEP 05 - Faithful JD Skill Extraction & Contract Implementation

## Objective
Implement faithful JD skill extraction in C2 and update the contract to pass structured skills to C4, while maintaining backward compatibility.

## Changes Made
1. **Contract (`packages/contracts/schemas/v1/jd.schema.json`)**:
   - Added `$defs/source_span` to match the resume schema.
   - Updated `required_skills` and `preferred_skills` to use `oneOf`, accepting either the legacy string array or the new array of objects with `text`, `required`, and `source_span`.

2. **C2 Parser (`services/c2-jd-parser/src/ai_resume_c2/app/main.py`)**:
   - Removed reliance on the hardcoded 32-element `SKILL_PATTERNS`.
   - Implemented `_extract_raw_skills` utilizing a robust regex pattern (`[a-zA-Z0-9]+\.js\b|C\+\+|C#|\.NET|\b(?:[A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+)*)\b|\b[A-Z]{2,}\b`) to identify tech skills, while filtering out common stop words.
   - Preserves exact skill names (e.g. `Node.js`, `C++`, `AWS`, `React.js`).
   - Dynamically assigns `span_id`s (e.g. `jd-span-1234abcd`) and embeds the original context string via `source_span`.
   - Correctly maps Groq LLM string outputs to the new object format.

3. **C4 Adapter (`services/c4-match-skill-gap/src/ai_resume_c4/app/main.py`)**:
   - Updated `_extract_jd_skills` with a compatibility adapter to seamlessly process both the new structured objects (extracting `"text"`) and legacy strings, allowing existing scoring formulas to run untouched.

4. **Tests (`services/tests/test_c2_jd_parser.py`)**:
   - Added 7 required test cases to verify:
     - Extraction without whitelist.
     - Extraction of preferred skills.
     - Extraction of unknown skills (e.g., `LangChain`, `Ray`).
     - Normalization preservation (e.g., `Node.js` vs `Node.Js`).
     - Duplicate raw mentions.
     - Required vs Preferred separation.
     - Generation of `source_span`.
   - Addressed and fixed issues with test data formatting. All tests passed.

## Verification
- All C2 unit tests passed.
- All regression tests (Wave Services, End-to-End, Schemas) passed.
- Manual test JD script proved successful generation of the structured contract.

## Next Steps
Proceed to STEP 06: Individual skill confidence formula.
