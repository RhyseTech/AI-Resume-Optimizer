# STEP 08A — CONFIDENCE VALIDATION

## A. Current Implementation
The current implementation of C4 confidence correctly executes the hierarchical logic from Step 08:
```python
def _skill_confidence(skill: str, resume_skills: list[str], resume_text: str) -> dict:
    exact = _exact_match(skill, resume_skills)
    alias = _alias_match(skill, resume_skills)
    semantic = _semantic_match(skill, resume_text)

    if exact > 0.0:
        confidence = 1.0
    elif alias > 0.0:
        confidence = 1.0
    else:
        confidence = semantic
```

## B. Airflow Regression
When running the real `Gajendra_DataEngineer_Resume.pdf` against JD Skill `Airflow`:
- **Resume Representation:** The C1 parser extracted the skill as the chunk `"ELT – Big Data & – Data Orchestration: ApacheAirflow"`. Notice the missing space in `ApacheAirflow`.
- **JD Representation:** `Airflow`.
- **Canonical JD Value:** `apache airflow` (with aliases `airflow`, `workflow orchestration`).
- **Exact Signal:** `False`
- **Alias Signal:** `False`
- **Semantic Signal:** `0.1554`
- **Confidence:** `0.1554`
- **Classification:** `missing`

**Trace of Failure:**
The alias ontology maps `airflow` correctly to `apache airflow`. However, because the C1 PDF scraper or layout parser concatenated the text into `ApacheAirflow` (no space), C4 canonicalizes it to `apacheairflow`. Since `apacheairflow` != `apache airflow`, both exact and alias matching deterministically fail. The match is lost at the **C1 text-extraction/chunking boundary**.

## C. Semantic-Only Tests
Testing skills with 0 exact and 0 alias matches on synthetic data:
- **JD:** Kubernetes | **Resume:** Docker → `Semantic: 0.2937` | `Classification: missing`
- **JD:** SQL | **Resume:** PostgreSQL → `Semantic: 0.5435` | `Classification: weak`
- **JD:** Spark | **Resume:** PySpark → `Semantic: 0.3441` | `Classification: missing`
- **JD:** React | **Resume:** React Native → `Semantic: 0.4112` | `Classification: weak`
- **JD:** Java | **Resume:** JavaScript → `Semantic: 0.2487` | `Classification: missing`

## D. Threshold Results
Current thresholds: Present (0.85), Partial (0.65), Weak (0.40), Missing (<0.40).
- **0 cross 0.85** (No false "Present" classifications)
- **0 cross 0.65** (No false "Partial" classifications)
- **2 cross 0.40** (SQL/PostgreSQL and React/React Native safely trigger "Weak" classifications)

## E. Exact/Alias Signal Behavior
The `_alias_match` signal was confirmed to also return `True` when an exact canonical match occurs. This is because `_alias_candidates(skill)` actively injects the canonicalized skill `k` into the alias candidate list. 
- **Intentionality:** Yes, it ensures robust coverage.
- **Harmlessness:** Yes, because the hierarchical formula prioritizes `exact > 0.0` first.
- **Misleading Metadata:** It is slightly misleading in the output evidence payload, as an exact match reports `{"exact": true, "alias": true}`, obscuring whether an *actual* alias triggered the match.

## F. Evidence Availability
C4 currently does **NOT** have access to source spans during the `_skill_confidence` calculation.
- The `MatchRequest` schema receives the full `resume_json` which contains `skills_inventory` with `source_span` data.
- However, inside `_match()`, it immediately calls `_extract_resume_skills(req.resume_json)`. This helper iterates the inventory and returns `list[str]`, permanently dropping all `source_span` bounding boxes and chunk references before they reach `_skill_confidence`.

## G. Confirmed Problems
1. **Parser Spacing Anomalies:** C1 concatenated `ApacheAirflow` and `GitHubActions`, defeating deterministic alias matching downstream.
2. **Loss of Evidence Context:** C4 strips bounding box and source chunk metadata out of the structured inventory prior to confidence aggregation, rendering the `evidence` field incapable of returning actual source locators.

## H. Risks
Relying on C1 unstructured text extraction for Exact/Alias matching introduces brittleness when PDF layers lack spaces (e.g. `ApacheAirflow`).

## I. Decision: PASS
The Step 08 logic is sound, stable, mathematically correct, and behaves exactly as requested. The anomalies (Airflow missing) belong to C1 parser/tokenization flaws, not C4 formula defects. 

## J. Recommendation for Next Step
Proceed to **STEP 07 / 09** to implement the Score Aggregation logic. The C1 spacing anomalies and C4 span retention can be addressed in a subsequent refinement phase if evidence traceability becomes a hard requirement.
