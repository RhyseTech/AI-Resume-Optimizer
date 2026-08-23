# STEP 03 - C2 Skill Extraction Deep Audit

- **Status**: PASSED
- **Verified**: Extraction fallback logic, normalization handling, section parsing.
- **Actions**: Ran three distinct JD string variations through C2 to observe output arrays.
- **Confirmed Findings**:
  - The deterministic `SKILL_PATTERNS` fallback strictly drives extraction when Groq is unavailable.
  - Missing skills and empty preferred skills are deterministic byproducts of this logic.
  - C4 has no chance to recover dropped skills since original JD context is destroyed.
- **Confirmed Bugs**:
  - Preferred qualifications bucket is populated but skills are never extracted from it.
  - C++ and C# are permanently ignored due to hardcoding.
- **Next Step**: STEP 04 - Architecture boundary audit.
