# C7 Resume Rewriter — Specification Review Draft

**Status:** Implemented with the approved defaults documented below.

## Purpose

C7 applies only the `approved_changes` returned by C5 to the original `resume_json`. It must never generate, modify, or submit an unvalidated change.

## Proposed API

- `POST /api/v1/analyses/{analysis_id}/rewrite` → `202 Accepted` with `{ job_id, status: "queued" }`.
- `GET /api/v1/jobs/{job_id}` → the shared queued/processing/done/failed job response.

Request input:

- Original versioned `resume_json`.
- C5 validation result containing `gate_passed: true` and `approved_changes[]`.
- No raw draft plan is accepted by C7.

Result output:

- Rewritten `resume_json`.
- Per-change `before_text`, `after_text`, `source_evidence_ref`, and `related_check_code`.
- Token usage/cost and model metadata.

## Hard security invariants

1. Reject the request unless C5 returns `gate_passed: true`.
2. Reject any change not present in `approved_changes[]`.
3. Send only the targeted source span and approved change to the LLM.
4. Post-validate the generated diff against every applicable constraint:
   `do_not_add`, `do_not_amplify`, `preserve_exact`, `require_evidence`, and `no_metric_invention`.
5. Persist no rewritten version unless post-generation validation passes.
6. On any violation, return a failed job with no rewritten content.

## Operational controls requiring approval

- **Provider/model:** Groq via `GROQ_API_KEY`, using `llama-3.3-70b-versatile` through `GROQ_MODEL`.
- **Timeout:** 30 seconds per provider call.
- **Retries:** two retries with exponential backoff starting at one second.
- **Rate limit:** three rewrite requests per user per hour.
- **Cost tracking:** token counts and provider cost must be recorded per job.

## Required adversarial tests

- Add unsupported employer, title, technology, certification, or responsibility.
- Amplify a skill level beyond the evidence.
- Alter an exact date, title, company, or credential.
- Invent or alter a metric.
- Use a missing, forged, or mismatched evidence reference.
- Attempt an LLM call with `gate_passed: false`.
- Return malformed or extra output fields.
- Exceed timeout, retry budget, or user rate limit.

## Approval checklist

- [x] Provider approved: Groq via `GROQ_API_KEY`.
- [x] Groq model selected: `llama-3.3-70b-versatile`.
- [x] Timeout set to 30 seconds.
- [x] Retry/backoff set to two retries with one-second exponential backoff.
- [x] Per-user rate limit set to three requests/hour.
- [ ] Output and persistence behavior approved.
- [ ] Adversarial test cases approved.
