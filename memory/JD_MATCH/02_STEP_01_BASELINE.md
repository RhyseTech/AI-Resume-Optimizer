# STEP 01 - Baseline + C4 Execution Verification

- **Status**: PASSED
- **Verified**: C4 API entry point, rule paths, 4-pillar calculation formula, output schema.
- **Actions**: Executed scratch script testing `_score()` using raw `MatchRequest` inputs.
- **Confirmed Findings**: 
  - C4 successfully aggregates the 35/35/20/10 pillar weights.
  - ATS Score and JD Match are strictly separated.
  - Skill coverage score calculation relies solely on boolean 'present' threshold mapping.
- **Confirmed Bugs**:
  - The 15% Evidence weighting in skill confidence is missing (uses 45/30/25).
  - Semantic matching silently degrades to 0.0 when sentence-transformers fails.
  - Evidence output contains no real source spans.
- **Next Step**: STEP 02 - C2 to C4 input verification.
