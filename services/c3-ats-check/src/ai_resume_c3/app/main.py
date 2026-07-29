from __future__ import annotations

import io
from uuid import UUID

from fastapi.middleware.cors import CORSMiddleware
from ai_resume_c11.config import settings as c11_settings
from fastapi import FastAPI
from pydantic import BaseModel

from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job

app = FastAPI(title="AI Resume Optimizer C3 ATS Check", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=c11_settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)



class ATSRequest(BaseModel):
    resume_json: dict
    raw_file_bytes_b64: str = ""   # base64-encoded raw file for real layout inspection
    raw_file_layout: dict = {}     # pre-computed flags (used when bytes not provided)
    storage_key: str | None = None # key to fetch the raw bytes directly from C11 storage


def _inspect_pdf_layout(content: bytes) -> dict:
    """Inspect actual PDF bytes and return layout flag dict."""
    flags = {
        "multi_column": False,
        "tables": False,
        "images": False,
        "headers_footers": False,
        "non_standard_fonts": False,
    }
    try:
        import pdfplumber  # type: ignore[import]
        standard_font_fragments = {"Helvetica", "Times", "Courier", "Arial", "Calibri", "Georgia"}
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            for page in pdf.pages:
                if page.find_tables():
                    flags["tables"] = True
                if page.images:
                    flags["images"] = True
                words = page.extract_words()
                if words:
                    page_mid = page.width / 2
                    left = sum(1 for w in words if w["x0"] < page_mid - 50)
                    right = sum(1 for w in words if w["x0"] > page_mid + 50)
                    if left > 5 and right > 5:
                        flags["multi_column"] = True
                chars = page.chars
                if chars:
                    fonts = {c.get("fontname", "") for c in chars}
                    if not any(
                        any(s in f for s in standard_font_fragments) for f in fonts
                    ):
                        flags["non_standard_fonts"] = True
    except Exception:  # noqa: BLE001
        pass
    return flags


def _inspect_docx_layout(content: bytes) -> dict:
    """Inspect actual DOCX bytes and return layout flag dict."""
    flags = {
        "multi_column": False,
        "tables": False,
        "images": False,
        "headers_footers": False,
        "non_standard_fonts": False,
    }
    try:
        from docx import Document  # type: ignore[import]
        doc = Document(io.BytesIO(content))
        flags["tables"] = bool(doc.tables)
        flags["images"] = any(
            r.element.tag.endswith("}drawing")
            for p in doc.paragraphs
            for r in p.runs
        )
        if doc.sections:
            hdr = doc.sections[0].header
            flags["headers_footers"] = bool(
                hdr.paragraphs and hdr.paragraphs[0].text.strip()
            )
    except Exception:  # noqa: BLE001
        pass
    return flags


def _score(payload: ATSRequest) -> dict:
    # Resolve layout flags: prefer real-file inspection over pre-computed flags
    layout: dict = {}
    raw = None
    
    if payload.storage_key:
        from ai_resume_c11.storage import LocalDiskAdapter, S3Adapter
        from ai_resume_c11.config import settings
        try:
            if settings.storage_backend == "s3":
                adapter = S3Adapter()
            else:
                adapter = LocalDiskAdapter()
            raw = adapter.get(payload.storage_key)
        except Exception as e:
            print("Failed to load from storage:", e)
            
    if not raw and payload.raw_file_bytes_b64:
        import base64
        raw = base64.b64decode(payload.raw_file_bytes_b64)
        
    if raw:
        # Detect file type by magic bytes
        if raw[:4] == b"%PDF":
            layout = _inspect_pdf_layout(raw)
        elif raw[:4] == b"PK\x03\x04":
            layout = _inspect_docx_layout(raw)
        else:
            layout = payload.raw_file_layout
    else:
        layout = payload.raw_file_layout

    issues: list[str] = []
    
    # Nuanced penalty system (0.0 to 1.0 format_score)
    format_score = 1.0
    
    if layout.get("tables"):
        issues.append("tables (may fail some ATS parsing)")
        format_score -= 0.10
        
    if layout.get("images"):
        issues.append("images or graphics (ATS cannot read them)")
        format_score -= 0.05
        
    if layout.get("non_standard_fonts"):
        issues.append("non-standard fonts")
        format_score -= 0.05
        
    if layout.get("multi_column"):
        issues.append("multi-column layout (modern ATS handles it, but single-column is safer)")
        format_score -= 0.05

    section_types = {s.get("type") for s in payload.resume_json.get("sections", [])}
    missing_sections = {"experience", "education", "skills"} - section_types
    if missing_sections:
        issues.append(f"missing standard sections: {', '.join(sorted(missing_sections))}")
        format_score -= 0.20 * len(missing_sections)

    format_score = max(0.0, min(1.0, format_score))
    parseability_score = float(payload.resume_json.get("parse_confidence", 0.0))

    return {
        "ats_score": round(100 * (0.5 * parseability_score + 0.5 * format_score), 2),
        "format_score": round(100 * format_score, 2),
        "parseability_score": round(100 * parseability_score, 2),
        "issues": issues,
        "layout_flags": layout,
    }


def run_score(payload: dict) -> dict:
    return _score(ATSRequest.model_validate(payload))


@app.get("/health")
def health() -> dict[str, str]:
    return {"service": "c3-ats-check", "status": "ok"}


@app.post("/api/v1/analyses/{analysis_id}/ats-check", status_code=202)
def ats_check(analysis_id: UUID, payload: ATSRequest) -> dict:
    job_id = enqueue("ai_resume_c3.app.main:run_score", payload.model_dump(mode="json"))
    return {"job_id": job_id, "status": "queued", "analysis_id": str(analysis_id)}


@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: UUID) -> dict:
    return get_celery_job(str(job_id))