# C1 Resume Parser

The **C1 Resume Parser** is a crucial microservice in the AI Resume Optimizer architecture. It is responsible for accepting raw user resumes (PDF or DOCX), extracting the text intelligently, and structuring that text into a standardized JSON format (`resume_json`).

This service uses an asynchronous worker queue (Celery) to handle potentially heavy parsing tasks and integrates with the **Groq LLM (`llama-3.1-8b-instant`)** to deeply understand and segment the resume into logical sections (e.g., Experience, Education, Skills, Summary).

---

## Complete Architecture Information

### API Endpoints
1. `POST /api/v1/resumes/{resume_id}/parse`
   - **Purpose**: Uploads a PDF or DOCX file, validates it (size, type, magic bytes), and queues it for asynchronous parsing.
   - **Returns**: A `job_id` and a `status="queued"`.

2. `GET /api/v1/jobs/{job_id}`
   - **Purpose**: Polls the status of the Celery task.
   - **Returns**: The parsed `resume_json` once the background task finishes successfully.

3. `GET /health`
   - **Purpose**: A basic liveness probe for orchestration tools like Docker/Kubernetes.

### Key Capabilities
- **Multi-column PDF detection**: Intelligently detects and untangles side-by-side text columns in PDFs to prevent lines from bleeding together.
- **OCR Fallback**: If the PDF is an image (scanned document), it falls back to Tesseract OCR to read the text.
- **AI-Powered Segmentation**: Instead of relying on brittle regex patterns to find headers, it passes the raw text to a fast Groq LLM, forcing it to output a highly structured JSON array of sections.

---

## Line-by-Line Code Explanation (`src/ai_resume_c1/app/main.py`)

### 1. Imports and App Setup (Lines 1 - 25)
```python
from __future__ import annotations
import base64, io, re
from pathlib import Path
from uuid import UUID, uuid4
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
...
app = FastAPI(title="AI Resume Optimizer C1 Resume Parser", version="0.1.0")
```
- **Lines 1-8**: Standard Python library imports for file paths, byte streams, regex, and UUIDs.
- **Lines 9-16**: Internal project imports for validating contracts, Celery background jobs (`enqueue`, `get_job`), security/auth (`require_auth`), and file storage (`object_storage`, `magic_byte_check`).
- **Lines 18-24**: Instantiates the FastAPI application and configures CORS middleware to allow the frontend to communicate with the service.

### 2. PDF Text Extraction (Lines 31 - 101)
```python
def _extract_pdf(content: bytes) -> tuple[str, dict]:
```
- **Lines 31-46**: Defines the `_extract_pdf` function which takes raw file bytes. It initializes a `layout` dictionary to track if the PDF has tables, images, multiple columns, or weird fonts.
- **Lines 48-67**: Opens the PDF in memory using `pdfplumber`. It loops through each page to detect tables and images. It determines if the page is "multi-column" by checking if there are significant clusters of words on both the left and right halves of the page.
- **Lines 68-73**: If it detects multiple columns, it sorts the words by their vertical position (`top`) and horizontal position (`x0`) to extract the text logically top-to-bottom, left-to-right. Otherwise, it uses the standard text extractor.
- **Lines 75-82**: Checks if the fonts used are non-standard (not Arial, Times, Helvetica, etc.) which might indicate an overly stylized resume.
- **Lines 87-101**: **OCR Fallback**. If the entire extraction yields less than 50 characters, it assumes the PDF is a scanned image. It attempts to load `pytesseract` and process the page as an image to recover the text.

### 3. DOCX Text Extraction (Lines 104 - 127)
```python
def _extract_docx(content: bytes) -> tuple[str, dict]:
```
- **Lines 104-127**: Uses `python-docx` to load a Word document from bytes. It checks for tables, images, and headers/footers, and extracts all text paragraph by paragraph.

### 4. Groq LLM Section Detection (Lines 148 - 317)
```python
def _detect_sections(raw_text: str) -> tuple[list[dict], float]:
```
- **Lines 148-161**: Defines fallback regex patterns for finding headers if the AI is unavailable.
- **Lines 172-240**: The fallback naive logic. If no Groq API key is provided, it uses regex to group lines into sections (`summary`, `experience`, `education`, etc.).
- **Lines 242-285**: Initializes the Groq API client. It defines a strict JSON Schema detailing exactly how the parsed resume sections should look (an array of sections, containing entries and exact text spans).
- **Lines 287-301**: Constructs the LLM prompt. It instructs `llama-3.1-8b-instant` to act as an expert parser and forces it to output `json_object` format matching the schema.
- **Lines 302-317**: Parses the LLM's JSON response, injects fallback `span_ids` if the model missed them, and calculates a confidence score. If the LLM crashes or hallucinates invalid JSON, it falls back to treating the entire text as a single "summary" section to prevent catastrophic failure.

### 5. Core Parse Pipeline (Lines 323 - 374)
```python
def _parse(resume_id: UUID, filename: str, content: bytes, user_id: str | None = None) -> dict:
```
- **Lines 323-332**: The orchestrator function. Calls `_extract_text` to get raw text from the file, then passes that text to `_detect_sections` to get structured JSON via the AI.
- **Lines 334-346**: Uploads the original raw PDF/DOCX bytes to the internal MinIO S3 object storage so the file is preserved.
- **Lines 348-356**: Packages the AI's parsed sections into the strict `schema_version: 1.0.0` payload required by the rest of the system. Validates it against the official Pydantic contract.
- **Lines 358-374**: The `run_parse` function acts as the Celery task entry point, unpacking the payload and calling `_parse`.

### 6. API Routing and Endpoints (Lines 381 - 417)
```python
@app.post("/api/v1/resumes/{resume_id}/parse", status_code=202)
```
- **Lines 381-383**: `/health` endpoint for monitoring.
- **Lines 386-411**: The primary API route. Requires JWT authentication (`Depends(require_auth)`). It reads the uploaded file bytes, ensures it is < 5MB, verifies the MIME type, and finally uses `magic_byte_check` to ensure a malicious user didn't rename an `.exe` file to `.pdf`. It then pushes the file to the background task queue and returns a `job_id`.
- **Lines 414-417**: The polling endpoint for the frontend to check if the Celery task (`job_id`) is finished parsing.
