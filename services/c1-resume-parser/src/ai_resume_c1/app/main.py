from __future__ import annotations

import base64
import io
import re
from pathlib import Path
from uuid import UUID, uuid4

from ai_resume_contracts import validate_resume
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job
from ai_resume_c11.jwt_auth import UserClaims, require_auth
from ai_resume_c11.storage import magic_byte_check, object_storage, validate_upload
from ai_resume_c11.config import settings

app = FastAPI(title="AI Resume Optimizer C1 Resume Parser", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Text extraction helpers
# ---------------------------------------------------------------------------

def _extract_pdf(content: bytes) -> tuple[str, dict]:
    """
    Extract text from PDF using pdfplumber with multi-column awareness.
    Returns (raw_text, layout_flags).
    layout_flags keys: multi_column, tables, images, headers_footers, non_standard_fonts
    """
    import pdfplumber  # type: ignore[import]

    raw_text_parts: list[str] = []
    layout = {
        "multi_column": False,
        "tables": False,
        "images": False,
        "headers_footers": False,
        "non_standard_fonts": False,
    }

    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            # Detect tables
            if page.find_tables():
                layout["tables"] = True

            # Detect images
            if page.images:
                layout["images"] = True

            # Detect multi-column by inspecting word bounding boxes
            words = page.extract_words()
            if words:
                xs = [w["x0"] for w in words]
                page_mid = page.width / 2
                left_words = sum(1 for x in xs if x < page_mid - 50)
                right_words = sum(1 for x in xs if x > page_mid + 50)
                if left_words > 5 and right_words > 5:
                    layout["multi_column"] = True

            # Multi-column extraction: sort words by (top, x0) to linearise columns
            if layout["multi_column"] and words:
                sorted_words = sorted(words, key=lambda w: (round(w["top"] / 10), w["x0"]))
                page_text = " ".join(w["text"] for w in sorted_words)
            else:
                page_text = page.extract_text() or ""

            # Detect non-standard fonts
            chars = page.chars
            if chars:
                fonts = {c.get("fontname", "") for c in chars}
                standard = {"Helvetica", "Times", "Courier", "Arial", "Calibri"}
                if not any(any(s in f for s in standard) for f in fonts):
                    layout["non_standard_fonts"] = True

            raw_text_parts.append(page_text)

    raw_text = "\n".join(raw_text_parts).strip()

    # OCR fallback if extraction yields < 50 usable chars
    if len(raw_text.replace(" ", "").replace("\n", "")) < 50:
        try:
            from PIL import Image  # type: ignore[import]
            import pytesseract  # type: ignore[import]
            with pdfplumber.open(io.BytesIO(content)) as pdf:
                ocr_parts = []
                for page in pdf.pages:
                    img = page.to_image(resolution=200).original
                    ocr_parts.append(pytesseract.image_to_string(img))
            raw_text = "\n".join(ocr_parts).strip()
        except Exception:  # noqa: BLE001
            pass  # OCR not available — keep what we have

    return raw_text, layout


def _extract_docx(content: bytes) -> tuple[str, dict]:
    """Extract text from DOCX, return (raw_text, layout_flags)."""
    from docx import Document  # type: ignore[import]

    doc = Document(io.BytesIO(content))
    layout = {
        "multi_column": False,
        "tables": bool(doc.tables),
        "images": any(
            r.element.tag.endswith("}drawing")
            for p in doc.paragraphs
            for r in p.runs
        ),
        "headers_footers": bool(
            doc.sections and (
                doc.sections[0].header.paragraphs[0].text.strip()
                if doc.sections[0].header.paragraphs else False
            )
        ),
        "non_standard_fonts": False,
    }
    text = "\n".join(p.text for p in doc.paragraphs).strip()
    return text, layout


def _extract_text(filename: str, content: bytes) -> tuple[str, dict]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        try:
            return _extract_pdf(content)
        except Exception:  # noqa: BLE001
            return "", {}
    if suffix == ".docx":
        try:
            return _extract_docx(content)
        except Exception:  # noqa: BLE001
            return "", {}
    raise ValueError("only PDF and DOCX files are supported")


# ---------------------------------------------------------------------------
# Section detection
# ---------------------------------------------------------------------------

_SECTION_PATTERNS = {
    "experience": re.compile(
        r"^(work\s+experience|experience|employment|professional\s+experience|career)", re.I
    ),
    "education": re.compile(r"^(education|academic|qualifications|degrees?)", re.I),
    "skills": re.compile(
        r"^(skills?|technical\s+skills?|core\s+competencies|competencies|technologies)", re.I
    ),
    "summary": re.compile(
        r"^(summary|profile|objective|about\s+me|professional\s+summary)", re.I
    ),
    "projects": re.compile(r"^(projects?|key\s+projects?|portfolio)", re.I),
    "certifications": re.compile(r"^(certifications?|licenses?|credentials)", re.I),
}


def _detect_sections(raw_text: str) -> tuple[list[dict], float]:
    """
    Parse raw text into structured sections using Groq LLM.
    Returns (sections, parse_confidence).
    """
    import os
    import json
    from groq import Groq
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        extra = getattr(settings, "model_extra", None) or {}
        api_key = extra.get("groq_api_key")
    
    # Fallback to naive logic if no API key is provided or it's the placeholder
    if not api_key or api_key == "your-groq-api-key-here":
        # Fallback naive logic (original implementation)
        lines = raw_text.splitlines()
        sections: list[dict] = []
        current_type = "summary"
        current_lines: list[str] = []
        span_counter = 0

        def _flush(stype: str, content_lines: list[str], counter: int):
            text = "\n".join(content_lines).strip()
            if not text:
                return None, counter
            entry_id = f"{stype}-{counter}"
            span_id = f"span-{counter}"
            entry = {
                "entry_id": entry_id,
                "text": text,
                "source_span": {
                    "span_id": span_id,
                    "start": 0,
                    "end": len(text),
                    "text": text,
                },
            }
            return {"type": stype, "entries": [entry]}, counter + 1

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            detected = None
            for stype, pattern in _SECTION_PATTERNS.items():
                if pattern.match(stripped):
                    detected = stype
                    break
            if detected:
                section, span_counter = _flush(current_type, current_lines, span_counter)
                if section:
                    sections.append(section)
                current_type = detected
                current_lines = []
            else:
                current_lines.append(line)

        section, span_counter = _flush(current_type, current_lines, span_counter)
        if section:
            sections.append(section)

        if not sections:
            sections.append({
                "type": "summary",
                "entries": [{
                    "entry_id": "summary-0",
                    "text": raw_text[:500],
                    "source_span": {"span_id": "span-0", "start": 0, "end": len(raw_text), "text": raw_text[:500]},
                }],
            })
            
        extraction_ok = bool(raw_text)
        section_types = {s["type"] for s in sections}
        section_coverage = len(section_types & {"experience", "education", "skills"}) / 3
        confidence = round((0.6 if extraction_ok else 0.1) + 0.3 * section_coverage, 3)
        return sections, confidence

    # --- Groq LLM Parsing ---
    import httpx
    client = Groq(
        api_key=api_key, 
        http_client=httpx.Client(verify=False)
    )
    schema = {
        "type": "object",
        "properties": {
            "sections": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "type": {"type": "string", "enum": ["experience", "education", "skills", "summary", "projects", "certifications"]},
                        "entries": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "entry_id": {"type": "string"},
                                    "text": {"type": "string"},
                                    "source_span": {
                                        "type": "object",
                                        "properties": {
                                            "span_id": {"type": "string"},
                                            "start": {"type": "integer"},
                                            "end": {"type": "integer"},
                                            "text": {"type": "string"}
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            },
            "confidence_score": {
                "type": "number",
                "description": "A float between 0.0 and 1.0 representing how standard and easily parseable the resume text was. 1.0 means perfect standard sections."
            }
        },
        "required": ["sections", "confidence_score"]
    }
    
    prompt = f"""
You are an expert resume parser. Parse the following raw resume text into structured JSON.
Output ONLY valid JSON matching this schema:
{json.dumps(schema, indent=2)}

Raw text to parse:
\"\"\"{raw_text[:8000]}\"\"\"
"""
    try:
        response = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.1-8b-instant",
            response_format={"type": "json_object"},
            temperature=0.0
        )
        result = json.loads(response.choices[0].message.content)
        sections = result.get("sections", [])
        # Fix missing source_span defaults
        for sec in sections:
            for entry in sec.get("entries", []):
                if "source_span" not in entry:
                    entry["source_span"] = {"span_id": "gen", "start": 0, "end": len(entry.get("text", "")), "text": entry.get("text", "")}
                if "entry_id" not in entry:
                    entry["entry_id"] = "gen"
        confidence = float(result.get("confidence_score", 0.8))
        return sections, confidence
    except Exception as e:
        print("Groq parsing error:", e)
        # Fallback safely
        return [{"type": "summary", "entries": [{"entry_id": "err", "text": raw_text[:500], "source_span": {"span_id": "err", "start": 0, "end": min(500, len(raw_text)), "text": raw_text[:500]}}]}], 0.4


# ---------------------------------------------------------------------------
# Parse logic
# ---------------------------------------------------------------------------

def _parse(
    resume_id: UUID,
    filename: str,
    content: bytes,
    user_id: str | None = None,
) -> dict:
    raw_text, layout_flags = _extract_text(filename, content)
    text = raw_text or "[No text extracted; manual review required]"

    sections, parse_confidence = _detect_sections(text)

    # Store raw file bytes
    storage_key: str | None = None
    try:
        suffix = Path(filename).suffix.lower()
        ct = (
            "application/pdf"
            if suffix == ".pdf"
            else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
        key = f"resumes/{resume_id}{suffix}"
        storage_key = object_storage.put(key, content, ct)
    except Exception:  # noqa: BLE001
        pass  # non-fatal for dev

    payload = {
        "schema_version": "1.0.0",
        "resume_id": str(resume_id),
        "sections": sections,
        "skills_inventory": [],
        "contact_info": {},
        "parse_confidence": parse_confidence,
    }
    validate_resume(payload)

    return {
        "resume_json": payload,
        "raw_text": raw_text,
        "parse_confidence": parse_confidence,
        "layout_flags": layout_flags,
        "user_id": user_id,
        "storage_key": storage_key,
    }


def run_parse(payload: dict) -> dict:
    return _parse(
        UUID(payload["resume_id"]),
        payload["filename"],
        base64.b64decode(payload["content"]),
        user_id=payload.get("user_id"),
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/health")
def health() -> dict[str, str]:
    return {"service": "c1-resume-parser", "status": "ok"}


@app.post("/api/v1/resumes/{resume_id}/parse", status_code=202)
async def parse_resume(
    resume_id: UUID,
    file: UploadFile = File(...),
    claims: UserClaims = Depends(require_auth),
) -> dict:
    content = await file.read()
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="uploaded file exceeds the 5 MB limit")
    if file.content_type not in settings.allowed_upload_types:
        raise HTTPException(status_code=415, detail="only PDF and DOCX uploads are supported")
    try:
        magic_byte_check(content)
    except ValueError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc

    job_id = enqueue(
        "ai_resume_c1.app.main:run_parse",
        {
            "resume_id": str(resume_id),
            "filename": file.filename or "resume.pdf",
            "content": base64.b64encode(content).decode("ascii"),
            "user_id": claims.user_id,
        },
    )
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: UUID) -> dict:
    return get_celery_job(str(job_id))
