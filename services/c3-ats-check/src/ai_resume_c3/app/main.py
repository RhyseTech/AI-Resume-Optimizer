from __future__ import annotations

import base64
import io
import math
import re
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from ai_resume_c11.config import settings as c11_settings
from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="AI Resume Optimizer C3 ATS Check", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=c11_settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)


class ATSRequest(BaseModel):
    resume_json: dict
    job_description: str | None = None
    raw_file_bytes_b64: str = ""
    raw_file_layout: dict = {}
    storage_key: str | None = None


def _inspect_pdf_layout(content: bytes) -> dict:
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

                words = page.extract_words() or []
                if words:
                    page_mid = page.width / 2
                    left = sum(1 for w in words if w["x0"] < page_mid - 50)
                    right = sum(1 for w in words if w["x0"] > page_mid + 50)
                    if left > 5 and right > 5:
                        flags["multi_column"] = True

                chars = page.chars or []
                if chars:
                    fonts = {c.get("fontname", "") for c in chars}
                    if not any(any(s in f for s in standard_font_fragments) for f in fonts):
                        flags["non_standard_fonts"] = True
    except Exception:  # noqa: BLE001
        pass
    return flags


def _inspect_docx_layout(content: bytes) -> dict:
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
        flags["images"] = any(r.element.tag.endswith("}drawing") for p in doc.paragraphs for r in p.runs)
        if doc.sections:
            hdr = doc.sections[0].header
            flags["headers_footers"] = bool(hdr.paragraphs and hdr.paragraphs[0].text.strip())
    except Exception:  # noqa: BLE001
        pass
    return flags


def _load_raw_bytes(payload: ATSRequest) -> bytes | None:
    raw = None
    if payload.storage_key:
        try:
            from ai_resume_c11.storage import LocalDiskAdapter, S3Adapter
            from ai_resume_c11.config import settings

            if settings.storage_backend == "s3":
                adapter = S3Adapter()
            else:
                adapter = LocalDiskAdapter()
            raw = adapter.get(payload.storage_key)
        except Exception:
            raw = None

    if not raw and payload.raw_file_bytes_b64:
        try:
            raw = base64.b64decode(payload.raw_file_bytes_b64)
        except Exception:
            raw = None

    return raw


def _detect_layout(payload: ATSRequest) -> dict:
    layout = dict(payload.raw_file_layout or {})
    raw = _load_raw_bytes(payload)

    if not raw:
        return layout

    if raw[:4] == b"%PDF":
        return _inspect_pdf_layout(raw)
    if raw[:4] == b"PK\x03\x04":
        return _inspect_docx_layout(raw)
    return layout


def _normalize_tokens(text: str) -> list[str]:
    text = text.lower()
    text = re.sub(r"[^a-z0-9+#.\-\s]", " ", text)
    return [t for t in re.split(r"\s+", text) if t]


def _extract_keywords(text: str) -> list[str]:
    if not text:
        return []
    phrases = [
        "machine learning", "deep learning", "data science", "natural language processing", "computer vision",
        "project management", "cloud computing", "software engineering", "data engineering", "business analysis",
        "amazon web services", "google cloud platform", "microsoft azure", "continuous integration", "continuous delivery",
        "rest api", "microservices", "object oriented", "test driven development", "cicd",
    ]
    lower = text.lower()
    found = []
    for p in phrases:
        if p in lower:
            found.append(p)
    tokens = _normalize_tokens(text)
    tech = {
        "python", "java", "sql", "spark", "aws", "gcp", "azure", "docker", "kubernetes", "terraform",
        "fastapi", "flask", "django", "pandas", "numpy", "nlp", "spacy", "pytorch", "tensorflow",
        "react", "node", "linux", "git", "kafka", "airflow", "snowflake", "databricks",
    }
    for t in tokens:
        if t in tech:
            found.append(t)
    return list(dict.fromkeys(found))


def _similarity_score(resume_text: str, jd_text: str | None) -> float:
    if not jd_text:
        return 0.0

    try:
        import math

        def tf(tokens: list[str]) -> dict[str, float]:
            d: dict[str, float] = {}
            for t in tokens:
                d[t] = d.get(t, 0.0) + 1.0
            n = float(len(tokens) or 1)
            for k in d:
                d[k] /= n
            return d

        r_tokens = _normalize_tokens(resume_text)
        j_tokens = _normalize_tokens(jd_text)
        vocab = sorted(set(r_tokens) | set(j_tokens))
        r_tf = tf(r_tokens)
        j_tf = tf(j_tokens)

        r_vec = [r_tf.get(w, 0.0) for w in vocab]
        j_vec = [j_tf.get(w, 0.0) for w in vocab]
        dot = sum(a * b for a, b in zip(r_vec, j_vec))
        rn = math.sqrt(sum(a * a for a in r_vec))
        jn = math.sqrt(sum(b * b for b in j_vec))
        if rn == 0 or jn == 0:
            return 0.0
        return max(0.0, min(1.0, dot / (rn * jn)))
    except Exception:
        return 0.0


def _extract_resume_text(resume_json: dict) -> str:
    parts: list[str] = []
    for key in ["name", "email", "phone", "location", "summary"]:
        val = resume_json.get(key)
        if isinstance(val, str) and val.strip():
            parts.append(val)

    for key in ["skills", "education", "certifications", "projects"]:
        val = resume_json.get(key, [])
        if isinstance(val, list):
            parts.extend([str(x) for x in val if x])

    exp = resume_json.get("experience", [])
    if isinstance(exp, list):
        for item in exp:
            if isinstance(item, dict):
                parts.extend([str(v) for v in item.values() if isinstance(v, str)])
            else:
                parts.append(str(item))
    return " ".join(parts)


def _missing_sections_issues(resume_json: dict) -> tuple[list[str], float]:
    issues: list[str] = []
    format_score = 1.0
    section_types = {s.get("type") for s in resume_json.get("sections", []) if isinstance(s, dict)}
    missing_sections = {"experience", "education", "skills"} - section_types

    if missing_sections:
        issues.append(f"missing standard sections: {', '.join(sorted(missing_sections))}")
        format_score -= 0.20 * len(missing_sections)

    return issues, max(0.0, min(1.0, format_score))


def _base_format_issues(layout: dict) -> tuple[list[str], float]:
    issues: list[str] = []
    format_score = 1.0

    if layout.get("tables"):
        issues.append("tables detected (may break ATS parsing)")
        format_score -= 0.30
    if layout.get("images"):
        issues.append("images or graphics detected (ATS cannot read them)")
        format_score -= 0.10
    if layout.get("non_standard_fonts"):
        issues.append("non-standard fonts detected")
        format_score -= 0.05
    if layout.get("multi_column"):
        issues.append("multi-column layout detected (single-column is safer)")
        format_score -= 0.20
    if layout.get("headers_footers"):
        issues.append("headers/footers detected")
        format_score -= 0.10

    return issues, max(0.0, min(1.0, format_score))


def _keyword_match_score(resume_text: str, jd_text: str | None) -> tuple[float, list[str], list[str]]:
    if not jd_text:
        return 0.0, [], []

    resume_kw = set(_extract_keywords(resume_text))
    jd_kw = set(_extract_keywords(jd_text))

    if not jd_kw:
        return 0.0, [], []

    matched = sorted(resume_kw & jd_kw)
    missing = sorted(jd_kw - resume_kw)
    score = len(matched) / max(1, len(jd_kw))
    return max(0.0, min(1.0, score)), matched, missing


def _score(payload: ATSRequest) -> dict:
    layout = _detect_layout(payload)

    issues, format_score = _base_format_issues(layout)
    section_issues, section_format_adjustment = _missing_sections_issues(payload.resume_json)
    issues.extend(section_issues)
    format_score = min(format_score, section_format_adjustment)

    parseability_score = float(payload.resume_json.get("parse_confidence", 0.0))
    parseability_score = max(0.0, min(1.0, parseability_score))

    resume_text = _extract_resume_text(payload.resume_json)
    keyword_score, matched_keywords, missing_keywords = _keyword_match_score(resume_text, payload.job_description)

    semantic_score = _similarity_score(resume_text, payload.job_description)

    if payload.job_description:
        # Strict multiplicative grading for baseline ATS pass/fail
        base_ats = parseability_score * format_score
        # Combine with semantic requirements
        ats_score = (
            0.60 * base_ats
            + 0.20 * keyword_score
            + 0.20 * semantic_score
        )
    else:
        ats_score = parseability_score * format_score

    suggestions: list[str] = []
    if layout.get("multi_column"):
        suggestions.append("Convert the resume to a single-column layout.")
    if layout.get("tables"):
        suggestions.append("Avoid tables for the main content.")
    if layout.get("images"):
        suggestions.append("Remove decorative images and icons.")
    if layout.get("non_standard_fonts"):
        suggestions.append("Use standard ATS-safe fonts like Arial, Calibri, or Times New Roman.")
    if "skills" in section_issues[0] if section_issues else False:
        suggestions.append("Add a clear Skills section.")
    if missing_keywords:
        suggestions.append(f"Add missing job keywords where truthful: {', '.join(missing_keywords[:10])}.")
    if semantic_score < 0.5 and payload.job_description:
        suggestions.append("Align your summary and experience bullets more closely with the job description wording.")

    return {
        "ats_score": round(100 * ats_score, 2),
        "parseability_score": round(100 * parseability_score, 2),
        "format_score": round(100 * format_score, 2),
        "keyword_match_score": round(100 * keyword_score, 2),
        "semantic_similarity_score": round(100 * semantic_score, 2),
        "matched_keywords": matched_keywords,
        "missing_keywords": missing_keywords,
        "issues": issues,
        "suggestions": suggestions,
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