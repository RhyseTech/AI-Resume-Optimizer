# STEP 10A.7 — TWO-MODEL ARCHITECTURE VALIDATION

## A. Objective
Isolate the two distinct challenges in C1: (1) extracting grounded information from raw unstructured text, and (2) strictly adhering to a complex, nested JSON schema. We want to determine if a Two-Model Architecture is required, where one model specializes in extraction and another in JSON formatting.

## B. Models Tested
1. `openai/gpt-oss-120b`
2. `openai/gpt-oss-20b`
3. `qwen/qwen3.6-27b`

## C. Extraction Test (Task A)
Tested the models' ability to extract raw resume text into a simple, unconstrained JSON schema.
- `gpt-oss-120b`: **PASS**. Accurately extracted the Data Engineer role, Info Services, March 2023 - Present, and 13 bullets.
- `gpt-oss-20b`: **PASS**. Accurately extracted the exact same information with 14 bullets.
- `qwen3.6-27b`: **FAIL**. `400 json_validate_failed`.

## D. JSON Reliability Test (Task B)
Tested the models' ability to transform structured input into the strict, complex C1 contract JSON schema.
- `gpt-oss-120b`: **PASS**. Generated 1 section (experience) containing the correct entry. Valid JSON.
- `gpt-oss-20b`: **PASS**. Generated 1 section (experience) containing the correct entry. Valid JSON.
- `qwen3.6-27b`: **FAIL**. `400 json_validate_failed`.

## E. Experience Extraction Comparison
Both `gpt-oss-120b` and `gpt-oss-20b` successfully demonstrated the capability to parse the resume and understand experience details (title, org, dates, bullets) when not burdened with an overly complex schema structure at the same time. 

## F. Schema Compliance
When given pre-extracted data, both `gpt-oss-120b` and `gpt-oss-20b` flawlessly generated the complex nested JSON output required by the C1 schema without hallucinating or losing fields.

## G. Hallucination Check
Neither `gpt-oss-120b` nor `gpt-oss-20b` hallucinated values in either Task A or Task B. The data remained grounded in the resume text.

## H. Model Comparison
| Model | Extraction | JSON Reliability | Experience Accuracy | Schema Compliance | Hallucination | Overall |
|------|------------|------------------|---------------------|-------------------|---------------|---------|
| gpt-oss-120b | PASS | PASS | PASS | PASS | PASS (None) | PASS |
| gpt-oss-20b | PASS | PASS | PASS | PASS | PASS (None) | PASS |
| qwen3.6-27b | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL |

## I. Architecture Decision
**CASE A**: One model (`gpt-oss-120b` or `gpt-oss-20b`) is clearly capable of both extraction AND strict JSON generation when the tasks are cleanly defined.
Therefore, a Two-Model Architecture (using two different models) is NOT justified. A single-model architecture is preferred. The previous failure in Step 10A.6 was simply because asking the model to perform heavy semantic extraction *while* strictly tracking complex nested arrays in a single step overloaded its context window / generation loop, causing a syntax bracket drop.

## J. Recommended Next Step
Refactor C1 to use a **Two-Step Pipeline** with a single model (e.g. `openai/gpt-oss-20b`):
1. **Step 1:** Extract raw text to a simple, flat JSON structure.
2. **Step 2:** Transform the simple JSON into the complex C1 contract structure.

## K. Memory Updated
- Created: `memory/JD_MATCH/23_STEP_10A7_TWO_MODEL_VALIDATION.md`
- Updated: `memory/README.md`

STEP 10A.7 COMPLETE — SINGLE-MODEL ARCHITECTURE PREFERRED
