# C2 JD Parser (Hybrid Architecture)

The **C2 JD Parser** is a robust FastAPI microservice that extracts and structures job descriptions (JDs) into a standardized JSON format (`jd_json`). 

It employs a **Hybrid Parsing Strategy**:
1. It uses a **Groq/OpenAI-compatible LLM** (`llama-3.1-8b-instant`) to intelligently extract complex data like Required Skills, Responsibilities, and Experience.
2. It uses offline **Regex and SpaCy (NLP)** models to extract entities (Companies, Locations, Organizations) and standard sections.
3. It merges the results, using the LLM as the primary source of truth, and falling back to the offline models if the LLM misses data or is unavailable.

All output is asynchronously processed by Celery and strictly validated against `jd.schema.json`.

---

## Complete Architecture Information

### API Endpoints
1. `POST /api/v1/jds/parse`
   - **Purpose**: Accepts raw job description text and queues it for asynchronous processing.
   - **Returns**: A `job_id` and `status="queued"`.

2. `GET /api/v1/jobs/{job_id}`
   - **Purpose**: Polls the Celery background queue to retrieve the processed result.
   - **Returns**: The parsed `jd_json` payload when parsing completes.

3. `GET /health`
   - **Purpose**: Returns the liveness state of the microservice.

### Key Capabilities
- **LLM extraction via strict JSON Schema**: Instructs `llama-3.1-8b-instant` to separate "Required Skills" from "Preferred Skills" and strictly outputs valid JSON.
- **Offline NLP Fallback**: Uses `en_core_web_sm` (SpaCy) to detect Company names and Locations without requiring API calls.
- **Generic Client Architecture**: Built using standard `httpx` and `Groq` clients, making it trivial to swap to GPT-4, Gemini, or local models in the future.

---

## Line-by-Line Code Explanation (`src/ai_resume_c2/app/main.py`)

### 1. Imports, App Setup, and Base Models (Lines 1 - 26)
```python
import json, os, re
from uuid import UUID
from ai_resume_contracts import validate_jd
...
app = FastAPI(title="AI Resume Optimizer C2 JD Parser", version="0.2.0")

class JDParseRequest(BaseModel):
    jd_id: UUID
    raw_text: str = Field(min_length=20)
```
- Sets up the FastAPI application and background job enqueuing.
- Imports `validate_jd` to enforce the strict `jd.schema.json` contract.
- Defines `JDParseRequest` ensuring input text is at least 20 characters long.

### 2. Fallback Rules and Constants (Lines 29 - 80)
- Defines multiple Regex dictionaries and hint lists (`TITLE_HINTS`, `EMPLOYMENT_HINTS`, `SECTION_HEADERS`) used by the offline fallback mechanism to identify common JD structures when the LLM is unavailable.

### 3. Rule-Based and NLP Extraction (Lines 82 - 204)
```python
def _rule_extract_basic(raw_text: str) -> dict:
def _rule_extract_sections(raw_text: str) -> dict:
def _extract_entities_nlp(raw_text: str) -> dict:
```
- **`_rule_extract_basic`**: Uses Regex to find Job Titles, Companies (e.g. looking for "at [Company]"), and smartly parses string experience ranges (e.g. "5-7 Years") into strict numbers (`float`) to satisfy the schema.
- **`_rule_extract_sections`**: Iterates line-by-line looking for headers like "Responsibilities" or "Qualifications" to group the text.
- **`_extract_entities_nlp`**: Attempts to load SpaCy's `en_core_web_sm` model. If successful, it extracts Geographic Locations (`GPE`, `LOC`) and Organizations (`ORG`).

### 4. LLM Extraction (Lines 207 - 269)
```python
def _extract_from_groq(raw_text: str) -> dict:
```
- Checks for `GROQ_API_KEY`. If absent, gracefully returns an empty dictionary, allowing the fallback NLP code to take over.
- Provides a strict JSON schema to the LLM (lines 231-246) enforcing that `experience_years` must be a Number, and skills must be arrays of strings.
- Calls `llama-3.1-8b-instant` with `response_format={"type": "json_object"}`.

### 5. Merging Logic (Lines 272 - 325)
```python
def _merge_results(rule_data: dict, nlp_data: dict, llm_data: dict, section_data: dict) -> dict:
```
- Deduplicates and intelligently merges the data. For example, if the LLM finds the Company name, it uses it. If the LLM misses it, it falls back to the NLP `Organizations` output.
- Ensures all skill arrays are perfectly ordered and deduplicated.

### 6. Core Parse Pipeline (Lines 328 - 355)
```python
def _parse(payload: JDParseRequest) -> dict:
```
- Orchestrates the entire flow: Cleans the text, runs all extractors (Rule, NLP, LLM), and merges the results.
- Constructs the final dictionary mapping (`job_title` -> `title`).
- **Line 354**: Calls `validate_jd(result)`. This acts as a firewall, immediately rejecting the payload and crashing the background job if the data violates the strict `jd.schema.json` format, preventing corrupt data from poisoning downstream microservices.

### 7. API Routes (Lines 362 - 379)
- Handles the actual `/api/v1/jds/parse` POST request, validates file properties, and pushes the job to Celery.
