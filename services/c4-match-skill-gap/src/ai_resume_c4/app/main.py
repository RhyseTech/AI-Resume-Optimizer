from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
import datetime
from typing import Any, Literal
from uuid import UUID

from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

try:
    from ai_resume_c11.config import settings as c11_settings
except Exception:  # noqa: BLE001
    c11_settings = None  # type: ignore[assignment]

from ai_resume_ontology import get_engine

app = FastAPI(title="AI Resume Optimizer C4 Match & Skill Gap", version="0.3.0")

cors_origins = ["*"]
if c11_settings is not None and hasattr(c11_settings, "get_cors_origins_list"):
    try:
        cors_origins = c11_settings.get_cors_origins_list()
    except Exception:  # noqa: BLE001
        cors_origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


class MatchRequest(BaseModel):
    resume_json: dict
    jd_json: dict


def _clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _dedupe_keep_order(items: list[str]) -> list[str]:
    seen = set()
    out = []
    for item in items:
        v = item.strip()
        if v and v.lower() not in seen:
            seen.add(v.lower())
            out.append(v)
    return out


# --- Extraction with Evidence ---

@dataclass
class ResumeSkillEvidence:
    raw_name: str
    normalized_id: str
    location: Literal["experience", "skills", "summary"]
    evidence_text: str

def _extract_resume_skills_with_evidence(resume_json: dict, jd_skills: list[JDSkillRequirement] = None) -> list[ResumeSkillEvidence]:
    out = []
    engine = get_engine()
    
    # 1. Experience & Projects (STRONG)
    sections = resume_json.get("sections", [])
    if isinstance(sections, list):
        for sec in sections:
            if not isinstance(sec, dict):
                continue
            sec_type = sec.get("type", "unknown")
            if sec_type in ["experience", "projects", "employment", "work"]:
                for entry in sec.get("entries", []):
                    if isinstance(entry, dict):
                        # The text/bullets contain the evidence
                        txt_list = []
                        if entry.get("text"):
                            txt_list.append(entry.get("text"))
                        if isinstance(entry.get("bullets"), list):
                            txt_list.extend(entry.get("bullets"))
                            
                        for txt in txt_list:
                            if not isinstance(txt, str):
                                continue
                            # We can extract potential technologies from the text using a regex of all canonical/alias names.
                            # For simplicity and speed, we check word boundaries.
                            if not hasattr(engine, "_regex"):
                                all_terms = []
                                for node in engine.nodes.values():
                                    all_terms.append(node.canonical_name)
                                    all_terms.extend(node.aliases)
                                engine._regex = re.compile(r'\b(' + "|".join([re.escape(t) for t in all_terms]) + r')\b', re.I)
                                
                            for match in engine._regex.finditer(txt):
                                cleaned = match.group(1)
                                res = engine.normalize_term(cleaned, context=txt)
                                skill_id = res.skill_id if res.skill_id not in ["unknown", "ambiguous"] else cleaned.lower()
                                out.append(ResumeSkillEvidence(
                                    raw_name=cleaned,
                                    normalized_id=skill_id,
                                    location="experience",
                                    evidence_text=txt.strip()
                                ))
                                
                            if jd_skills:
                                for jd_sk in jd_skills:
                                    if re.search(r'\b' + re.escape(jd_sk.raw_name) + r'\b', txt, re.I):
                                        out.append(ResumeSkillEvidence(
                                            raw_name=jd_sk.raw_name,
                                            normalized_id=jd_sk.normalized_id,
                                            location="experience",
                                            evidence_text=txt.strip()
                                        ))

    # 2. Skills Inventory (WEAK)
    skills_inv = resume_json.get("skills_inventory", [])
    if isinstance(skills_inv, list):
        for item in skills_inv:
            if isinstance(item, dict):
                name = item.get("name")
                if isinstance(name, str) and name.strip():
                    name_cl = name.strip()
                    res = engine.normalize_term(name_cl)
                    skill_id = res.skill_id if res.skill_id not in ["unknown", "ambiguous"] else name_cl.lower()
                    out.append(ResumeSkillEvidence(
                        raw_name=name_cl,
                        normalized_id=skill_id,
                        location="skills",
                        evidence_text=name_cl
                    ))
                    
    # Legacy fallback
    skills = resume_json.get("skills", [])
    if isinstance(skills, list):
        for name in skills:
            if isinstance(name, str) and name.strip():
                name_cl = name.strip()
                res = engine.normalize_term(name_cl)
                skill_id = res.skill_id if res.skill_id not in ["unknown", "ambiguous"] else name_cl.lower()
                out.append(ResumeSkillEvidence(
                    raw_name=name_cl,
                    normalized_id=skill_id,
                    location="skills",
                    evidence_text=name_cl
                ))
                    
    return out


# --- JD Extraction ---

@dataclass
class JDSkillRequirement:
    raw_name: str
    normalized_id: str
    is_required: bool

def _extract_jd_skills(jd_json: dict) -> list[JDSkillRequirement]:
    engine = get_engine()
    out = []
    
    for key, is_req in [("required_skills", True), ("preferred_skills", False)]:
        items = jd_json.get(key, [])
        for item in items:
            name = ""
            if isinstance(item, dict):
                name = str(item.get("name", item.get("text", "")))
            else:
                name = str(item)
            name = name.strip()
            if name:
                res = engine.normalize_term(name)
                # We always add it, even if unknown, because the user explicitly wrote it in JD
                skill_id = res.skill_id if res.skill_id not in ["unknown", "ambiguous"] else name.lower()
                out.append(JDSkillRequirement(raw_name=name, normalized_id=skill_id, is_required=is_req))
                
    return out


# --- Semantic Engine (For Responsibilities) ---

def _semantic_model():
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore[import]
        return SentenceTransformer("all-MiniLM-L6-v2")
    except Exception:
        return None

_SEM_MODEL = None

def _semantic_match_sentences(query: str, sentences: list[str]) -> tuple[float, str | None]:
    global _SEM_MODEL
    if _SEM_MODEL is None:
        _SEM_MODEL = _semantic_model()
    if _SEM_MODEL is None or not sentences:
        return 0.0, None
    try:
        import numpy as np  # type: ignore[import]
        model = _SEM_MODEL
        q_emb = model.encode([query], convert_to_numpy=True, normalize_embeddings=True)[0]
        s_embs = model.encode(sentences, convert_to_numpy=True, normalize_embeddings=True)
        sims = np.dot(s_embs, q_emb)
        best_idx = np.argmax(sims)
        return float(max(0.0, min(1.0, float(sims[best_idx])))), sentences[best_idx]
    except Exception:
        return 0.0, None


def _get_resume_sentences(resume_json: dict) -> list[str]:
    parts = []
    sections = resume_json.get("sections", [])
    if isinstance(sections, list):
        for sec in sections:
            if isinstance(sec, dict):
                for entry in sec.get("entries", []):
                    if isinstance(entry, dict):
                        if isinstance(entry.get("text"), str):
                            parts.append(entry.get("text"))
                        if isinstance(entry.get("bullets"), list):
                            parts.extend([str(b) for b in entry.get("bullets") if b])
    return parts


# --- Experience ---

def _parse_experience_years(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).lower()
    ranges = re.findall(r"(\d+(?:\.\d+)?)", s)
    if not ranges:
        return None
    if len(ranges) >= 2 and ("-" in s or "to" in s):
        return (float(ranges[0]) + float(ranges[1])) / 2.0
    return float(ranges[0])

def _parse_date(date_str: str | None, current_date: datetime.date) -> datetime.date | None:
    if not date_str:
        return None
    s = str(date_str).strip().lower()
    if s in ["present", "current", "now", "till date", "to date"]:
        return current_date
    m_ym = re.match(r"^(\d{4})[-/](0[1-9]|1[0-2])$", s)
    if m_ym:
        return datetime.date(int(m_ym.group(1)), int(m_ym.group(2)), 1)
    months = {
        "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
        "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
        "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10,
        "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12
    }
    m_my = re.match(r"^([a-z]+)[,\s]+(\d{4})$", s)
    if m_my:
        m_name = m_my.group(1)
        y = int(m_my.group(2))
        if m_name in months:
            return datetime.date(y, months[m_name], 1)
    m_y = re.match(r"^(\d{4})$", s)
    if m_y:
        return datetime.date(int(m_y.group(1)), 1, 1)
    return None

def _extract_resume_experience_years(resume_json: dict, current_date: datetime.date | None = None) -> float | None:
    if current_date is None:
        current_date = datetime.date.today()
    intervals: list[tuple[datetime.date, datetime.date]] = []
    sections = resume_json.get("sections", [])
    if isinstance(sections, list):
        for sec in sections:
            if isinstance(sec, dict) and sec.get("type") == "experience":
                for entry in sec.get("entries", []):
                    if isinstance(entry, dict):
                        start_d = _parse_date(entry.get("start_date"), current_date)
                        end_d = _parse_date(entry.get("end_date"), current_date)
                        if not start_d or not end_d or start_d > end_d or start_d > current_date:
                            continue
                        if end_d > current_date:
                            end_d = current_date
                        intervals.append((start_d, end_d))
    if intervals:
        intervals.sort(key=lambda x: x[0])
        merged = [intervals[0]]
        for current in intervals[1:]:
            prev = merged[-1]
            if current[0] <= prev[1]:
                merged[-1] = (prev[0], max(prev[1], current[1]))
            else:
                merged.append(current)
        total_days = sum((end - start).days for start, end in merged)
        return round(total_days / 365.25, 2)
        
    if "experience_years" in resume_json:
        try:
            return float(resume_json["experience_years"])
        except (ValueError, TypeError):
            pass
            
    return None

def _experience_score(resume_json: dict, jd_json: dict) -> dict:
    current_date = datetime.date.today()
    actual_years = _extract_resume_experience_years(resume_json, current_date)
    
    required_years = None
    for key in ["experience_years", "experience", "min_experience_years", "minimum_experience"]:
        required_years = _parse_experience_years(jd_json.get(key))
        if required_years is not None:
            break
            
    if required_years is None:
        required_years = 0.0
    if actual_years is None:
        actual_years = 0.0
        
    if required_years == 0:
        status = "✅"
    elif actual_years >= required_years:
        status = "✅"
    elif actual_years >= required_years * 0.7:
        status = "⚠️"
    else:
        status = "❌"
        
    return {
        "required_years": required_years,
        "actual_years": actual_years,
        "status": status,
        "score": 1.0 if required_years == 0 else min(actual_years / required_years, 1.0)
    }

# --- Match Logic ---

def _match(payload: MatchRequest) -> dict:
    resume_json = payload.resume_json or {}
    jd_json = payload.jd_json or {}
    engine = get_engine()

    jd_skills = _extract_jd_skills(jd_json)
    resume_skills_ev = _extract_resume_skills_with_evidence(resume_json, jd_skills)
    resume_sentences = _get_resume_sentences(resume_json)

    # Output Categories
    required_out = []
    preferred_out = []
    
    total_req_points = 0.0
    earned_req_points = 0.0
    total_pref_points = 0.0
    earned_pref_points = 0.0

    # 1. Match Skills
    for jd_sk in jd_skills:
        best_rel = "MISSING"
        best_ev_strength = "NONE"
        best_evidence_text = None
        best_conf = 0.0
        
        # Rank relationships: EXACT > ALIAS > CHILD > RELATED > MISSING
        rel_rank = {"EXACT": 4, "ALIAS": 4, "CHILD": 3, "RELATED": 2, "MISSING": 0, "UNKNOWN": 0}
        
        for res_sk in resume_skills_ev:
            if jd_sk.normalized_id == res_sk.normalized_id:
                rel = "EXACT"
            else:
                match_result = engine.compare_skills(res_sk.normalized_id, jd_sk.normalized_id)
                rel = match_result.relationship
                
            if rel_rank.get(rel, 0) > rel_rank.get(best_rel, 0):
                best_rel = rel
                
            if rel in ["EXACT", "ALIAS", "CHILD", "RELATED"]:
                ev_str = "STRONG" if res_sk.location == "experience" else "WEAK"
                if best_ev_strength == "NONE" or (ev_str == "STRONG" and best_ev_strength == "WEAK"):
                    best_ev_strength = ev_str
                    best_evidence_text = res_sk.evidence_text
                    
        # Calculate Skill Score component based on sensitivity requirements
        # Keyword stuffing (WEAK) should yield a fraction.
        # Strong evidence yields full weight.
        skill_score = 0.0
        if best_rel in ["EXACT", "ALIAS"]:
            skill_score = 1.0 if best_ev_strength == "STRONG" else 0.3
        elif best_rel == "CHILD":
            skill_score = 0.9 if best_ev_strength == "STRONG" else 0.25
        elif best_rel == "RELATED":
            skill_score = 0.5 if best_ev_strength == "STRONG" else 0.1
            
        icon = "❌"
        if skill_score > 0.7:
            icon = "✅"
        elif skill_score > 0:
            icon = "⚠️"
            
        out_obj = {
            "name": jd_sk.raw_name,
            "relationship": f"{icon} {best_rel.title()}" if best_rel != "MISSING" else f"{icon} Missing",
            "evidence": best_ev_strength,
            "evidence_text": best_evidence_text,
            "score_contribution": skill_score
        }
        
        if jd_sk.is_required:
            required_out.append(out_obj)
            total_req_points += 1.0
            earned_req_points += skill_score
        else:
            preferred_out.append(out_obj)
            total_pref_points += 1.0
            earned_pref_points += skill_score

    # 2. Match Responsibilities
    resp_out = []
    jd_resp = jd_json.get("responsibilities", [])
    earned_resp_points = 0.0
    total_resp_points = 0.0
    
    for r in jd_resp:
        r_text = ""
        if isinstance(r, dict):
            r_text = f"{r.get('action', '')} {r.get('object', '')}".strip()
        else:
            r_text = str(r)
            
        if not r_text:
            continue
            
        total_resp_points += 1.0
        sim, best_sent = _semantic_match_sentences(r_text, resume_sentences)
        
        if sim >= 0.75:
            status = "✅ Strong"
            pts = 1.0
        elif sim >= 0.60:
            status = "⚠️ Partial"
            pts = 0.5
        else:
            status = "❌ Missing"
            pts = 0.0
            
        earned_resp_points += pts
        resp_out.append({
            "description": r_text,
            "match": status,
            "evidence": best_sent if pts > 0 else None
        })

    # 3. Match Experience
    exp_match = _experience_score(resume_json, jd_json)
    
    # 4. Final Aggregation
    req_score = earned_req_points / total_req_points if total_req_points > 0 else 1.0
    pref_score = earned_pref_points / total_pref_points if total_pref_points > 0 else 1.0
    resp_score = earned_resp_points / total_resp_points if total_resp_points > 0 else 1.0
    exp_score = exp_match["score"]
    
    # Weights for the final scalar (JD MATCH 82)
    # Required: 45%, Preferred: 15%, Resp: 25%, Exp: 15%
    final_score = (req_score * 0.45) + (pref_score * 0.15) + (resp_score * 0.25) + (exp_score * 0.15)

    return {
        "jd_match_score": round(final_score * 100),
        "required_skills": required_out,
        "preferred_skills": preferred_out,
        "responsibilities": resp_out,
        "experience": exp_match
    }

def run_match(payload: dict) -> dict:
    return _match(MatchRequest.model_validate(payload))

_score = _match

@app.get("/health")
def health() -> dict[str, str]:
    return {"service": "c4-match-skill-gap", "status": "ok"}

@app.post("/api/v1/analyses/{analysis_id}/jd-match", status_code=202)
def jd_match(analysis_id: UUID, payload: MatchRequest) -> dict:
    job_id = enqueue("ai_resume_c4.app.main:run_match", payload.model_dump(mode="json"))
    return {"job_id": job_id, "status": "queued", "analysis_id": str(analysis_id)}

@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: UUID) -> dict:
    return get_celery_job(str(job_id))