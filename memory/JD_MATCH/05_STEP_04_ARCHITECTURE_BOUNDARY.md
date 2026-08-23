# STEP 04 - Architecture Boundary Audit

- **Status**: PASSED
- **Verified**: C2 and C4 responsibilities, shared contracts, downstream pipeline impacts, and evidence architecture capability.
- **Actions**: Static code audit of `c2-jd-parser/src/ai_resume_c2/app/main.py`, `c4-match-skill-gap/src/ai_resume_c4/app/main.py`, and `jd.schema.json`.
- **Confirmed Findings**:
  - C2 improperly assumes responsibility for classification and normalization, destroying raw evidence.
  - The JD contract (`jd.schema.json`) is insufficient for evidence-tracking, as skills are merely an array of strings.
  - Downstream components (C5, C6) need exact span tracking, which is currently non-existent for JDs.
- **Recommended Architecture**: 
  - Option B: C2 preserves JD structure (Raw Extract), C4 normalizes, resolves aliases, matches, and produces evidence.
- **Files Eventually Modifiable**: `jd.schema.json`, C2 `main.py`, C4 `main.py`.
- **Next Step**: Awaiting manual review and user instruction.
