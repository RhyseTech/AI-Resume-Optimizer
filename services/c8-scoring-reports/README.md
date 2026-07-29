# C8 Scoring and Reports

The report service keeps ATS and JD-match values separate and calculates the display-only composite exactly as `0.5 * ATS + 0.5 * JD Match`. Production wiring persists the report alongside the C11 `resume_versions` row.
