# STEP 10A.5 — C1 MODEL COMPATIBILITY AUDIT

## A. Models Tested
1. `openai/gpt-oss-120b`
2. `qwen/qwen3.6-27b`

## B. Minimal JSON Results
- `openai/gpt-oss-120b`: SUCCESS (HTTP 200). Cleanly generated `{"name":"John Smith","skills":["Python","SQL"]}`.
- `qwen/qwen3.6-27b`: SUCCESS (HTTP 200). Cleanly generated `{"name": "John Smith", "skills": ["Python", "SQL"]}`.

Both candidate models are structurally capable of generating valid JSON via Groq's API when provided a clean prompt.

## C. Real C1 Results
- `openai/gpt-oss-120b`: SUCCESS API response (HTTP 200). Did not fall back to regex.
- `qwen/qwen3.6-27b`: FAILED API response (HTTP 400 - `json_validate_failed`). Dropped to regex fallback.

## D. Model Comparison
| Model | API | JSON generation | C1 structured output | Experience | Fallback |
|------|-----|-----------------|----------------------|------------|----------|
| gpt-oss-120b | 200 | Yes | 5 sections | 1 entry (Empty fields) | No |
| qwen3.6-27b | 400 | No | 1 section (`summary`) | ABSENT | Yes |

## E. Experience Extraction
Neither model successfully extracted structured experience data:
- `qwen3.6-27b` crashed during JSON validation.
- `gpt-oss-120b` successfully generated an `experience` entry, but **ALL fields (`title`, `organization`, `start_date`, `end_date`, `bullets`) were omitted**.

## F. Contract Validation
- `gpt-oss-120b` output validated successfully against `resume.schema.json`. (The schema defines those fields as optional, so omitting them passes validation).
- `qwen3.6-27b` fallback output validated successfully (as a trivial `summary`).

## G. Root Cause
**C. prompt/schema incompatibility**

Inspection of the `schema` dictionary injected into the LLM prompt in `ai_resume_c1/app/main.py` reveals that it **entirely omits** the `title`, `organization`, `start_date`, `end_date`, and `bullets` properties from the `entries` object. 

- `gpt-oss-120b` strictly adhered to the provided (flawed) schema, successfully returning JSON but silently dropping all experience data because it wasn't requested.
- `qwen3.6-27b` (and previously `gpt-oss-20b`) likely attempted to include those obvious resume properties anyway, which caused a strict JSON schema validation rejection (`400 json_validate_failed`) at the Groq API layer because the schema explicitly forbids undeclared properties.

## H. Selected Model
No model can be successfully selected to complete the experience pipeline yet. While `gpt-oss-120b` successfully handles the current prompt without crashing, it cannot extract experience data because the prompt explicitly hides those fields from the model.

## I. Remaining Blockers
C1's hardcoded LLM prompt schema must be updated to align with the actual `packages/contracts/schemas/v1/resume.schema.json` to explicitly request `title`, `organization`, `start_date`, `end_date`, and `bullets`.

## J. Memory Updated
- Created: `memory/JD_MATCH/21_STEP_10A5_C1_MODEL_COMPATIBILITY.md`
- Updated: `memory/README.md`
- Restored `.env` configuration to `GROQ_MODEL=openai/gpt-oss-20b` as it was prior to this step.

STEP 10A.5 COMPLETE — C1 MODEL STILL BLOCKED
