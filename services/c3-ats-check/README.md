# C3 ATS Check (With Semantic Matcher)

The **C3 ATS Check** is a FastAPI microservice that evaluates how well a resume can be parsed by an Applicant Tracking System (ATS), and how well the resume content aligns with a specific Job Description (JD). 

It generates a comprehensive score (0 to 100) by combining raw text parseability, layout formatting penalties (like tables or images), strict keyword matching, and semantic similarity scoring (TF-IDF vector math).

Like all core microservices, it asynchronously processes its payload using Celery.

---

## Complete Architecture Information

### API Endpoints
1. `POST /api/v1/analyses/{analysis_id}/ats-check`
   - **Purpose**: Queues an ATS check for a specific resume. It expects the parsed `resume_json` and an optional `job_description` string. It can also take raw bytes (`raw_file_bytes_b64`) or a `storage_key` to fetch the original PDF/DOCX file directly from Object Storage to inspect physical layout traits.
   - **Returns**: A `job_id`, `status="queued"`, and `analysis_id`.

2. `GET /api/v1/jobs/{job_id}`
   - **Purpose**: Polls the Celery background queue to retrieve the processed ATS score.
   - **Returns**: The ATS analysis payload (scores, layout flags, semantic matches, specific issues, and actionable suggestions) when parsing completes.

3. `GET /health`
   - **Purpose**: Returns the liveness state of the microservice.

### Key Capabilities
- **True Layout Inspection**: By loading the raw PDF/DOCX file from MinIO (Object Storage), the service looks at the actual document bytes to detect hidden tables, multi-column layouts, images, and non-standard fonts that break ATS parsers.
- **JD Keyword Matching**: Extracts common tech stack keywords and industry terms from both the Resume and the JD, returning arrays of exactly what keywords were matched and which ones are critically missing.
- **Semantic Vector Similarity (TF-IDF)**: Calculates the cosine similarity of the term frequency-inverse document frequency vectors between the Resume and the JD, generating a mathematical representation of how aligned the two documents are.
- **Actionable AI Suggestions**: Dynamically generates human-readable advice for the candidate (e.g. "Avoid tables for the main content", "Add missing job keywords where truthful: aws, docker").

---

## Line-by-Line Code Explanation (`src/ai_resume_c3/app/main.py`)

### 1. Imports and App Setup (Lines 1 - 24)
```python
import base64, io, math, re
from ai_resume_c11.config import settings as c11_settings
...
app = FastAPI(title="AI Resume Optimizer C3 ATS Check", version="0.2.0")
```
- Sets up the FastAPI application and background job enqueuing.
- Imports `c11_settings` to configure CORS dynamically.

### 2. Request Models (Lines 27 - 32)
```python
class ATSRequest(BaseModel):
    resume_json: dict
    job_description: str | None = None
    ...
```
- Defines the `ATSRequest` model. It requires the `resume_json` and accepts an optional `job_description` string for comparative scoring. It also accepts optional storage keys to fetch the original file for deep physical layout inspection.

### 3. PDF and DOCX Layout Inspection (Lines 35 - 94)
```python
def _inspect_pdf_layout(content: bytes) -> dict:
def _inspect_docx_layout(content: bytes) -> dict:
```
- **`_inspect_pdf_layout`**: Uses `pdfplumber` to open the PDF bytes. It loops through the pages, detecting tables (`page.find_tables()`), images, and non-standard fonts. It detects a `multi_column` layout by calculating if there are dense clusters of text on both the left and right halves of the page.
- **`_inspect_docx_layout`**: Uses `python-docx` to inspect the XML structure of the Word Document for tables, drawing objects (images), and headers/footers.

### 4. Keyword and Semantic Analysis (Lines 118 - 200)
```python
def _extract_keywords(text: str) -> list[str]:
def _similarity_score(resume_text: str, jd_text: str | None) -> float:
```
- **`_extract_keywords`**: Normalizes text and scans it against a dictionary of highly-valued industry keywords (e.g. "machine learning", "continuous integration") and technical skills ("python", "aws", "kubernetes").
- **`_similarity_score`**: An offline TF-IDF implementation. It tokenizes the Resume and JD, builds vocabulary vectors, and calculates the dot product divided by their magnitudes to generate a cosine similarity score (0.0 to 1.0) indicating how semantically similar the documents are.

### 5. Layout Penalties and Issue Generation (Lines 224 - 264)
```python
def _missing_sections_issues(resume_json: dict) -> tuple[list[str], float]:
def _base_format_issues(layout: dict) -> tuple[list[str], float]:
```
- **`_base_format_issues`**: Starts with a `format_score` of 1.0 (100%). It severely penalizes the score for tables (-30%), multi-column layouts (-20%), images (-10%), and weird fonts (-5%). It appends human-readable warning messages to the `issues` array.
- **`_missing_sections_issues`**: Penalizes the score (20%) for missing core sections (`experience`, `education`, `skills`).

### 6. Core Scoring Logic (Lines 267 - 317)
```python
def _score(payload: ATSRequest) -> dict:
```
- Orchestrates the pipeline:
  1. Fetches the physical file from Object Storage and calculates format penalties.
  2. Extracts raw text strings from the nested `resume_json` structure.
  3. Calculates the Keyword Match score and generates lists of matched vs missing keywords.
  4. Calculates the Semantic Similarity TF-IDF score.
- **Line 288**: The final `ats_score` formula applies **strict multiplicative grading** (`parseability_score * format_score`) to simulate catastrophic layout failures. If a JD is present, this strict baseline comprises 60% of the score, combined with:
  - 20% Keyword Matches
  - 20% Semantic Similarity
- **Lines 298-311**: Generates actionable, dynamic suggestions based on the specific penalties triggered.

### 7. API Routes (Lines 324 - 337)
- Handles the actual `/api/v1/analyses/{analysis_id}/ats-check` POST request, sends it to the Celery task queue via `enqueue("ai_resume_c3.app.main:run_score")`, and provides polling endpoints for the frontend.
