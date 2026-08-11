# C5 Truth Constraint Engine

The **C5 Truth Constraint Engine** is a hard-gate FastAPI microservice responsible for ensuring that any AI-generated rewrite plan is firmly grounded in the reality of the candidate's original resume.

It acts as the strict middleware between the AI Rewrite Planner (C6) and the actual AI Rewriter (C7), completely blocking hallucinated metrics, invented companies, or unverified skills.

Like all core microservices, it asynchronously processes its payload using Celery.

---

## Complete Architecture Information

### API Endpoints
1. `POST /api/v1/rewrite-plans/{plan_id}/validate`
   - **Purpose**: Queues a validation job. Expects the original `resume_json` and the proposed `rewrite_plan_json`.
   - **Returns**: A `job_id`, `status="queued"`, and `plan_id`.

2. `GET /api/v1/jobs/{job_id}`
   - **Purpose**: Polls the Celery queue.
   - **Returns**: The validation results including `approved_changes`, `rejected_changes`, `evidence_map`, and the critical `gate_passed` boolean.

3. `GET /health`
   - **Purpose**: Returns the liveness state of the microservice.

### Core Logic

The C5 engine operates on a strict **Zero Trust Model**:

#### 1. Contract Validation
The service first validates that the incoming `rewrite_plan_json` strictly adheres to the `rewrite-plan.schema.json` contract using the shared `ai_resume_contracts` package.

#### 2. Span Extraction
The parser (C1) tags almost every piece of text it extracts with a unique `span_id` indicating exactly where it lived in the original PDF. C5 maps out every valid `span_id` in the `resume_json` to build a dictionary of "truth".

#### 3. The 5 Hard Constraints
Every change in the proposed plan must be tagged with one or more of the following constraint flags:
- `preserve_exact`: The text must not be altered.
- `no_metric_invention`: Numbers or metrics cannot be introduced if they aren't in the source.
- `do_not_add`: Proper nouns (companies, frameworks) cannot be added.
- `do_not_amplify`: Adjectives cannot be exaggerated beyond the original text.
- `require_evidence`: **The most critical flag**. The proposed change MUST include a `source_evidence_ref` that matches a valid `span_id` in the original resume.

#### 4. The Gate
If a proposed change requests the `require_evidence` flag, but its `source_evidence_ref` does not exist in the original resume's valid spans, the change is marked as **rejected**. If any change is tagged with an unknown constraint flag, it is also rejected.

The `gate_passed` boolean will only return `True` if **every single change** in the plan is approved. The C7 Rewriter service will refuse to run if `gate_passed` is false.
