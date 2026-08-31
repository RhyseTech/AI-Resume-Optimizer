from __future__ import annotations

import base64
import io
import re
import math
from typing import Any
from collections import Counter
from uuid import UUID

from ai_resume_c11.config import settings as c11_settings
from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="AI Resume Optimizer C3 ATS Check", version="0.5.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=c11_settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)


class ATSRequest(BaseModel):
    resume_json: dict
    job_description: str | None = None
    jd_json: dict | None = None
    raw_file_bytes_b64: str = ""
    raw_file_layout: dict = {}
    storage_key: str | None = None


from ai_resume_c3.document_model import ExtractedDocument
from ai_resume_c3.extractors.pdf_extractor import parse_pdf
from ai_resume_c3.extractors.docx_extractor import parse_docx
from ai_resume_c3.analyzers.layout_analyzer import analyze_layout
from ai_resume_c3.analyzers.reading_order import analyze_reading_order
from ai_resume_c3.analyzers.section_identifier import identify_sections
from ai_resume_c3.analyzers.entity_extractor import extract_entities


def _load_raw_bytes(payload: ATSRequest) -> bytes | None:
    if payload.storage_key:
        try:
            from ai_resume_c11.storage import LocalDiskAdapter, S3Adapter
            from ai_resume_c11.config import settings
            adapter = S3Adapter() if settings.storage_backend == "s3" else LocalDiskAdapter()
            raw = adapter.get(payload.storage_key)
            if raw: return raw
        except Exception:
            pass

    if payload.raw_file_bytes_b64:
        try:
            return base64.b64decode(payload.raw_file_bytes_b64)
        except Exception:
            pass
    return None


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _extract_resume_text(resume_json: dict) -> str:
    parts: list[str] = []
    contact = resume_json.get("contact_info", {})
    if isinstance(contact, dict):
        for key in ["full_name", "email", "phone", "location"]:
            if isinstance(contact.get(key), str):
                parts.append(contact[key])
                
    for key in ["skills", "certifications", "projects"]:
        val = resume_json.get(key, [])
        if isinstance(val, list):
            parts.extend([str(x) for x in val if x])

    for item in resume_json.get("education", []):
        if isinstance(item, dict):
            parts.extend([str(v) for v in item.values() if isinstance(v, str)])

    for item in resume_json.get("experience", []):
        if isinstance(item, dict):
            for v in item.values():
                if isinstance(v, str) and v.strip():
                    parts.append(v)
                elif isinstance(v, list):
                    parts.extend([str(x) for x in v if x])

    for sec in resume_json.get("sections", []):
        if not isinstance(sec, dict): continue
        for entry in sec.get("entries", []):
            if not isinstance(entry, dict): continue
            for key in ["text", "title", "organization"]:
                val = entry.get(key)
                if isinstance(val, str) and val.strip():
                    parts.append(val)
            for x in entry.get("bullets", []):
                parts.append(str(x))

    for skill in resume_json.get("skills_inventory", []):
        if isinstance(skill, dict) and isinstance(skill.get("name"), str):
            parts.append(skill["name"])

    return _clean_text(" ".join(parts))


# ---------------------------------------------------------------------------
# ATS Scoring Engine
# ---------------------------------------------------------------------------

class ATSScoringEngine:
    def __init__(self, request: ATSRequest):
        self.req = request
        self.resume_json = request.resume_json
        self.resume_text = _extract_resume_text(self.resume_json)
        self.issues = []
        
        self.raw = _load_raw_bytes(request)
        
        self.doc: ExtractedDocument | None = None
        self.resume_text_raw = ""
        self.native_sections = {}
        self.native_entities = {}
        
        if self.raw:
            try:
                if self.raw.startswith(b"%PDF"):
                    self.doc = parse_pdf(self.raw)
                elif self.raw.startswith(b"PK\x03\x04"):
                    self.doc = parse_docx(self.raw)
                    
                if self.doc:
                    analyze_layout(self.doc)
                    analyze_reading_order(self.doc)
                    self.native_sections = identify_sections(self.doc)
                    self.native_entities = extract_entities(self.doc)
                    self.resume_text_raw = self.doc.raw_text
            except Exception as e:
                print(f"Error parsing document: {e}")
                
        if not self.resume_text_raw.strip():
            self.resume_text_raw = self.resume_text

    def _add_check(self, check_id: str, category: str, status: str, score: float, evidence: str, recommendation: str = ""):
        self.issues.append({
            "check_id": check_id,
            "category": category,
            "status": status,
            "score": score,
            "evidence": evidence,
            "recommendation": recommendation
        })

    def score(self) -> dict:
        parse_rate = self._compute_parse_rate()
        
        # 1. ATS Essentials
        from ai_resume_c3.ats.essentials.aggregator import run_ats_essentials
        filename = self.req.storage_key.split("/")[-1] if self.req.storage_key else "resume.pdf"
        essentials_report = run_ats_essentials(self.raw or b"", filename, self.doc, self.native_sections, self.native_entities)
        
        # 2. Content Quality
        from ai_resume_c3.ats.content.aggregator import run_content_quality
        content_report = run_content_quality(self.doc)
        
        # 3. Recruiter Signals
        from ai_resume_c3.ats.recruiter.engine import analyze_recruiter_signals
        recruiter_report = analyze_recruiter_signals(self.doc, self.resume_json)
        
        # 4. JD Match (Calling C4)
        jd_match_result = None
        if self.req.jd_json:
            try:
                from ai_resume_c4.app.main import MatchRequest, _match
                jd_match_result = _match(MatchRequest(resume_json=self.resume_json, jd_json=self.req.jd_json))
            except Exception as e:
                print(f"Error matching JD: {e}")
                
        # 5. Final Aggregation
        from ai_resume_c3.ats.scoring.aggregator import aggregate_scores
        final_report = aggregate_scores(
            parseability_score=parse_rate,
            ats_essentials_score=essentials_report.score,
            content_quality_score=content_report.score,
            recruiter_report=recruiter_report,
            jd_match_result=jd_match_result,
            jd_json=self.req.jd_json
        )
        
        # Map checks into legacy issues structure for backward compatibility
        for chk in essentials_report.checks:
            self._add_check(chk.check_id, chk.category, chk.status, 0.0, chk.evidence, chk.recommendation)
        for chk in content_report.checks:
            self._add_check(chk.check_id, chk.category, chk.status, 0.0, chk.evidence, chk.recommendation)
            
        for factor in final_report.top_gaps:
            self._add_check("score_gap", "final_score", "fail", 0.0, factor.evidence, factor.description)
            
        return {
            "ats_score": final_report.final_score,
            "parseability_score": round(parse_rate, 2),
            "categories": {
                "ats_essentials": final_report.resume_quality.components.ats_essentials.score,
                "sections": 15.0, # Legacy placeholder
                "content_quality": final_report.resume_quality.components.content_quality.score,
                "jd_match": final_report.job_fit.score,
                "recruiter_signals": final_report.resume_quality.components.recruiter_signals.score,
            },
            "matched_keywords": jd_match_result.get("skills", {}).get("matched_required", []) if jd_match_result else [],
            "missing_keywords": jd_match_result.get("skills", {}).get("missing_required", []) if jd_match_result else [],
            "issues": self.issues,
            "scoring_mode": "jd_targeted" if bool(self.req.jd_json or self.req.job_description) else "general_ats",
            "file_inspected": bool(self.raw),
            # NEW Final ATS Report appended here
            "detailed_report": final_report.model_dump()
        }

    def _is_in_raw(self, value: str) -> bool:
        if not value or not isinstance(value, str): return False
        if not self.resume_text_raw: return True
        return value.lower() in self.resume_text_raw.lower()

    def _compute_parse_rate(self) -> float:
        """Measure what % of standard entities were successfully extracted AND present in raw text."""
        # 100 point rubric
        score = 0.0
        
        if not self.resume_text_raw.strip():
            return 0.0
            
        json_types = {str(s.get("type", "")).lower() for s in self.resume_json.get("sections", [])}
        if self.resume_json.get("experience"): json_types.add("experience")
        if self.resume_json.get("education"): json_types.add("education")
        if self.resume_json.get("skills"): json_types.add("skills")

        # 1. Contact (10)
        contact = self.resume_json.get("contact_info") or {}
        email = contact.get("email") or self.resume_json.get("email")
        if email and self._is_in_raw(email): score += 5.0
        
        phone = contact.get("phone") or self.resume_json.get("phone")
        if phone and self._is_in_raw(phone[-4:]): score += 5.0
            
        # 2. Section headings (10)
        expected_sections = [s for s, found in self.native_sections.items() if found] if self.native_sections else ["experience", "education", "skills"]
        if expected_sections:
            matched = sum(1 for s in expected_sections if s in json_types)
            score += (matched / len(expected_sections)) * 10.0
            
        # 3. Experience (30)
        if "experience" in json_types:
            score += 30.0
            
        # 4. Experience bullets (20)
        json_bullets = 0
        for sec in self.resume_json.get("sections", []):
            if sec.get("type", "").lower() == "experience":
                for entry in sec.get("entries", []):
                    json_bullets += len(entry.get("bullets", []))
        for exp in self.resume_json.get("experience", []):
            json_bullets += len(exp.get("bullets", []))
            
        source_bullets = self.native_entities.get("bullets", 0) if self.native_entities else 0
        if source_bullets > 0:
            coverage = min(1.0, json_bullets / source_bullets)
            score += coverage * 20.0
        elif json_bullets > 0:
            score += 20.0 # Grace fallback
            
        # 5. Skills (15)
        skills = self.resume_json.get("skills") or [s.get("name") for s in self.resume_json.get("skills_inventory", [])]
        if skills:
            valid = sum(1 for s in skills if isinstance(s, str) and self._is_in_raw(s))
            score += (valid / max(len(skills), 1)) * 15.0
            
        # 6. Education (5)
        if "education" in json_types:
            score += 5.0
            
        # 7. Dates (5)
        source_dates = len(self.native_entities.get("dates", [])) if self.native_entities else 0
        if source_dates > 0 or json_bullets > 0:
            score += 5.0
            
        # 8. Links (5)
        source_links = len(self.native_entities.get("links", [])) if self.native_entities else 0
        json_links = contact.get("links", []) if isinstance(contact.get("links"), list) else []
        if source_links > 0:
            coverage = min(1.0, len(json_links) / source_links)
            score += coverage * 5.0
        elif len(json_links) > 0:
            score += 5.0

        return max(0.0, min(100.0, score))


def _score(payload: ATSRequest) -> dict:
    engine = ATSScoringEngine(payload)
    return engine.score()


def run_score(payload: dict) -> dict:
    return _score(ATSRequest.model_validate(payload))


@app.get("/api/v1/analyses/{analysis_id}/ats-check", status_code=202)
def ats_check(analysis_id: UUID, payload: ATSRequest) -> dict:
    job_id = enqueue("ai_resume_c3.app.main:run_score", payload.model_dump(mode="json"))
    return {"job_id": job_id, "status": "queued", "analysis_id": str(analysis_id)}

@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: UUID) -> dict:
    return get_celery_job(str(job_id))
