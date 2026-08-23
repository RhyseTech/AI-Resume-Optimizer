from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
import datetime
from typing import Any
from uuid import UUID

from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

try:
    from ai_resume_c11.config import settings as c11_settings
except Exception:  # noqa: BLE001
    c11_settings = None  # type: ignore[assignment]

app = FastAPI(title="AI Resume Optimizer C4 Match & Skill Gap", version="0.2.0")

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


DEFAULT_ALIAS_MAP: dict[str, list[str]] = {
    "kubernetes": ["k8s", "kube"],
    "docker": ["containerization", "containers"],
    "aws": ["amazon web services", "amazon aws", "ec2", "s3", "lambda"],
    "gcp": ["google cloud platform", "google cloud"],
    "azure": ["microsoft azure", "azure cloud"],
    "spark": ["apache spark"],
    "airflow": ["apache airflow"],
    "python": ["py", "python3"],
    "sql": ["structured query language"],
    "postgresql": ["postgres"],
    "javascript": ["js"],
    "react": ["reactjs", "react.js"],
    "node.js": ["node js", "nodejs"],
    "tensorflow": ["tf"],
    "pytorch": ["torch"],
    "fastapi": ["fast api"],
    "rest api": ["api development", "server-side api", "backend api"],
    "backend development": ["server-side development", "backend engineering"],
    "data engineering": ["etl", "data pipelines", "pipeline engineering"],
    "machine learning": ["ml", "predictive modeling", "statistical learning"],
    "nlp": ["natural language processing"],
}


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


def _norm_skill(s: str) -> str:
    s = _clean_text(s).lower()
    s = re.sub(r"[\(\)\[\]\{\},;:/|]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _all_text_from_resume(resume_json: dict) -> str:
    parts: list[str] = []
    for key in ["name", "email", "phone", "location", "summary"]:
        val = resume_json.get(key)
        if isinstance(val, str) and val.strip():
            parts.append(val)

    for key in ["skills", "education", "certifications", "projects", "organizations"]:
        val = resume_json.get(key, [])
        if isinstance(val, list):
            parts.extend([str(x) for x in val if x])

    exp = resume_json.get("experience", [])
    if isinstance(exp, list):
        for item in exp:
            if isinstance(item, dict):
                for v in item.values():
                    if isinstance(v, str) and v.strip():
                        parts.append(v)
            elif isinstance(item, str):
                parts.append(item)

    sections = resume_json.get("sections", [])
    if isinstance(sections, list):
        for sec in sections:
            if isinstance(sec, dict):
                for entry in sec.get("entries", []):
                    if isinstance(entry, dict):
                        txt = entry.get("text")
                        if isinstance(txt, str) and txt.strip():
                            parts.append(txt)

    return _clean_text(" ".join(parts))


def _all_text_from_jd(jd_json: dict) -> str:
    parts: list[str] = []
    for key in [
        "job_title",
        "title",
        "company",
        "location",
        "experience",
        "education",
        "employment_type",
        "industry",
    ]:
        val = jd_json.get(key)
        if isinstance(val, str) and val.strip():
            parts.append(val)

    for key in [
        "required_skills",
        "preferred_skills",
        "responsibilities",
        "qualifications",
        "preferred_qualifications",
        "keywords",
    ]:
        val = jd_json.get(key, [])
        if isinstance(val, list):
            parts.extend([str(x) for x in val if x])

    return _clean_text(" ".join(parts))


def _parse_years(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).lower()
    m = re.search(r"(\d+(?:\.\d+)?)", s)
    if not m:
        return None
    return float(m.group(1))


def _education_level_rank(value: Any) -> int:
    s = _clean_text(str(value)).lower()
    ranks = [
        ("phd", 5),
        ("doctor", 5),
        ("master", 4),
        ("mba", 4),
        ("m.tech", 4),
        ("mtech", 4),
        ("bachelor", 3),
        ("b.tech", 3),
        ("btech", 3),
        ("be", 3),
        ("graduate", 2),
        ("associate", 1),
        ("high school", 0),
    ]
    for token, rank in ranks:
        if token in s:
            return rank
    return 2 if s else 0


def _extract_resume_skills(resume_json: dict) -> list[str]:
    out = []
    
    # Primary: C1 extracted skills_inventory
    skills_inv = resume_json.get("skills_inventory", [])
    if isinstance(skills_inv, list):
        for item in skills_inv:
            if isinstance(item, dict):
                name = item.get("name")
                if isinstance(name, str) and name.strip():
                    out.append(name.strip())
                    
    # Fallback: legacy skills array
    skills = resume_json.get("skills", [])
    if isinstance(skills, list):
        out.extend([str(x) for x in skills if x])

    # Robust Fallback: Extract bounded chunks from all section text
    # This catches skills like PySpark or Databricks that C1 missed,
    # without causing false positives by preserving phrase boundaries.
    sections = resume_json.get("sections", [])
    if isinstance(sections, list):
        for sec in sections:
            if not isinstance(sec, dict):
                continue
            for entry in sec.get("entries", []):
                if isinstance(entry, dict):
                    txt = entry.get("text", "")
                    if isinstance(txt, str):
                        chunks = re.split(r"[,|;()/•\n\t]", txt)
                        for chunk in chunks:
                            cleaned = re.sub(r"^\s*-\s*", "", chunk).strip()
                            if cleaned and 1 <= len(cleaned) <= 60:
                                out.append(cleaned)

    return _dedupe_keep_order([x.strip() for x in out if x.strip()])


def _extract_jd_skills(jd_json: dict) -> tuple[list[str], list[str]]:
    required = jd_json.get("required_skills", []) or []
    preferred = jd_json.get("preferred_skills", []) or []
    
    def _get_text(item):
        if isinstance(item, dict):
            return str(item.get("name", item.get("text", "")))
        return str(item)
    
    req = _dedupe_keep_order([_get_text(x) for x in required if _get_text(x)])
    pref = _dedupe_keep_order([_get_text(x) for x in preferred if _get_text(x)])
    return req, pref


def _load_alias_map() -> dict[str, list[str]]:
    try:
        from pathlib import Path
        import yaml  # type: ignore[import]

        for candidate in [
            Path("skill_aliases.yaml"),
            Path("config/skill_aliases.yaml"),
            Path("src/ai_resume_c4/skill_aliases.yaml"),
        ]:
            if candidate.exists():
                data = yaml.safe_load(candidate.read_text(encoding="utf-8")) or {}
                if isinstance(data, dict):
                    normalized: dict[str, list[str]] = {}
                    for k, v in data.items():
                        if isinstance(v, list):
                            normalized[str(k).lower()] = [str(x).lower() for x in v if x]
                    return normalized
    except Exception:  # noqa: BLE001
        pass
    return DEFAULT_ALIAS_MAP


ALIAS_MAP = _load_alias_map()


def _alias_candidates(skill: str) -> list[str]:
    k = _norm_skill(skill)
    aliases = ALIAS_MAP.get(k, [])
    reverse = [canon for canon, vals in ALIAS_MAP.items() if k in vals]
    return _dedupe_keep_order([k] + aliases + reverse)


def _exact_match(skill: str, resume_skills: list[str]) -> float:
    skill_n = _norm_skill(skill)
    if not skill_n:
        return 0.0
    for rs in resume_skills:
        if _norm_skill(rs) == skill_n:
            return 1.0
    return 0.0


def _alias_match(skill: str, resume_skills: list[str]) -> float:
    aliases = _alias_candidates(skill)
    if not aliases:
        return 0.0
    for rs in resume_skills:
        rs_n = _norm_skill(rs)
        if rs_n in aliases:
            return 1.0
    return 0.0


def _semantic_model():
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore[import]

        return SentenceTransformer("all-MiniLM-L6-v2")
    except Exception:
        return None


_SEM_MODEL = None


def _semantic_match(skill: str, resume_text: str) -> float:
    global _SEM_MODEL
    if _SEM_MODEL is None:
        _SEM_MODEL = _semantic_model()
    if _SEM_MODEL is None:
        return 0.0
    try:
        import numpy as np  # type: ignore[import]

        model = _SEM_MODEL
        skill_emb = model.encode([skill], convert_to_numpy=True, normalize_embeddings=True)[0]
        text_chunks = [resume_text[i : i + 800] for i in range(0, len(resume_text), 800)] or [resume_text]
        chunk_embs = model.encode(text_chunks, convert_to_numpy=True, normalize_embeddings=True)
        sims = np.dot(chunk_embs, skill_emb)
        return float(max(0.0, min(1.0, float(np.max(sims)))))
    except Exception:
        return 0.0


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
    confidence = max(0.0, min(1.0, confidence))

    if confidence >= 0.85:
        status = "present"
    elif confidence >= 0.65:
        status = "partial"
    elif confidence >= 0.40:
        status = "weak"
    else:
        status = "missing"

    evidence = {
        "exact": bool(exact),
        "alias": bool(alias),
        "semantic": round(semantic, 4),
    }

    return {
        "skill": skill,
        "confidence": round(confidence, 4),
        "status": status,
        "evidence": evidence,
    }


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
        "jan": 1, "january": 1,
        "feb": 2, "february": 2,
        "mar": 3, "march": 3,
        "apr": 4, "april": 4,
        "may": 5,
        "jun": 6, "june": 6,
        "jul": 7, "july": 7,
        "aug": 8, "august": 8,
        "sep": 9, "sept": 9, "september": 9,
        "oct": 10, "october": 10,
        "nov": 11, "november": 11,
        "dec": 12, "december": 12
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


def _extract_resume_experience_years(resume_json: dict, current_date: datetime.date | None = None) -> float | None:
    if current_date is None:
        import datetime
        current_date = datetime.date.today()
        
    intervals: list[tuple[datetime.date, datetime.date]] = []
    
    sections = resume_json.get("sections", [])
    if isinstance(sections, list):
        for sec in sections:
            if isinstance(sec, dict) and sec.get("type") == "experience":
                for entry in sec.get("entries", []):
                    if isinstance(entry, dict):
                        start_str = entry.get("start_date")
                        end_str = entry.get("end_date")
                        
                        start_d = _parse_date(start_str, current_date)
                        end_d = _parse_date(end_str, current_date)
                        
                        # Missing dates -> IGNORED
                        if not start_d or not end_d:
                            continue
                            
                        # start > end -> REJECTED
                        if start_d > end_d:
                            continue
                            
                        # Future start date -> REJECTED
                        if start_d > current_date:
                            continue
                            
                        # Future end date -> CLAMPED
                        if end_d > current_date:
                            end_d = current_date
                            
                        intervals.append((start_d, end_d))
                        
    if intervals:
        intervals.sort(key=lambda x: x[0])
        merged = [intervals[0]]
        for current in intervals[1:]:
            prev = merged[-1]
            if current[0] <= prev[1]:
                # Overlap -> MERGE
                merged[-1] = (prev[0], max(prev[1], current[1]))
            else:
                merged.append(current)
                
        total_days = sum((end - start).days for start, end in merged)
        return round(total_days / 365.25, 2)
        
    # Legacy fallback for older payloads missing structured dates
    candidates: list[float] = []
    for key in ["experience_years", "years_of_experience", "total_experience"]:
        val = resume_json.get(key)
        num = _parse_experience_years(val)
        if num is not None:
            candidates.append(num)

    exp = resume_json.get("experience", [])
    if isinstance(exp, list):
        for item in exp:
            if isinstance(item, dict):
                for k in ["duration", "years", "experience"]:
                    num = _parse_experience_years(item.get(k))
                    if num is not None:
                        candidates.append(num)

    return max(candidates) if candidates else None


def _experience_score(resume_json: dict, jd_json: dict) -> tuple[float, str | None]:
    import datetime
    current_date = datetime.date.today()
    resume_years = _extract_resume_experience_years(resume_json, current_date)
    required_years = None
    for key in ["experience_years", "experience", "min_experience_years", "minimum_experience"]:
        required_years = _parse_experience_years(jd_json.get(key))
        if required_years is not None:
            break

    if required_years is None:
        return 1.0, None
    if resume_years is None:
        return 0.0, f"Resume experience not found for required {required_years:g} years"

    score = min(resume_years / max(required_years, 0.1), 1.0)
    return max(0.0, min(1.0, score)), None


def _education_score(resume_json: dict, jd_json: dict) -> tuple[float, str | None]:
    resume_edu = resume_json.get("education", [])
    jd_edu = jd_json.get("education")

    resume_rank = 0
    if isinstance(resume_edu, list) and resume_edu:
        resume_rank = max(_education_level_rank(x) for x in resume_edu)
    elif isinstance(resume_edu, str):
        resume_rank = _education_level_rank(resume_edu)

    required_rank = _education_level_rank(jd_edu)
    if required_rank == 0:
        return 1.0, None
    if resume_rank == 0:
        return 0.0, "Resume education not found"

    score = min(resume_rank / required_rank, 1.0)
    return max(0.0, min(1.0, score)), None


def _overall_component_breakdown(skill_score: float, semantic_score: float, experience_score: float, education_score: float) -> dict:
    return {
        "skill_weight": 0.35,
        "semantic_weight": 0.35,
        "experience_weight": 0.20,
        "education_weight": 0.10,
        "skill_score": round(skill_score * 100, 2),
        "semantic_score": round(semantic_score * 100, 2),
        "experience_score": round(experience_score * 100, 2),
        "education_score": round(education_score * 100, 2),
    }


def _match(payload: MatchRequest) -> dict:
    resume_json = payload.resume_json or {}
    jd_json = payload.jd_json or {}

    resume_text = _all_text_from_resume(resume_json)
    jd_text = _all_text_from_jd(jd_json)

    jd_required, jd_preferred = _extract_jd_skills(jd_json)
    resume_skills = _extract_resume_skills(resume_json)
    skill_pool = _dedupe_keep_order(jd_required + jd_preferred)

    skill_gap: list[dict] = []
    present_required = 0
    present_preferred = 0
    partial_or_weak_required = 0

    for skill in skill_pool:
        res = _skill_confidence(skill, resume_skills, resume_text)
        is_required = skill in jd_required
        if is_required and res["status"] == "present":
            present_required += 1
        if (not is_required) and res["status"] == "present":
            present_preferred += 1
        if is_required and res["status"] in {"partial", "weak"}:
            partial_or_weak_required += 1

        skill_gap.append(
            {
                "skill": skill,
                "required": is_required,
                "confidence": res["confidence"],
                "status": res["status"],
                "classification": res["status"].title(),
                "evidence": res["evidence"],
            }
        )

    required_total = max(1, len(jd_required))
    preferred_total = max(1, len(jd_preferred))

    required_coverage = present_required / required_total
    preferred_coverage = present_preferred / preferred_total if jd_preferred else 1.0

    # Calculate weighted skill score based on confidence
    req_weighted_sum = sum(x["confidence"] * 1.0 for x in skill_gap if x["required"])
    pref_weighted_sum = sum(x["confidence"] * 0.5 for x in skill_gap if not x["required"])
    
    req_total_weight = len(jd_required) * 1.0
    pref_total_weight = len(jd_preferred) * 0.5
    total_weight = req_total_weight + pref_total_weight
    
    if total_weight > 0:
        skill_score = (req_weighted_sum + pref_weighted_sum) / total_weight
    else:
        skill_score = 1.0

    semantic_score = _semantic_match(jd_text, resume_text) if jd_text and resume_text else 0.0
    experience_score, experience_issue = _experience_score(resume_json, jd_json)
    education_score, education_issue = _education_score(resume_json, jd_json)

    component_breakdown = _overall_component_breakdown(skill_score, semantic_score, experience_score, education_score)

    jd_match_score = (
        0.35 * skill_score
        + 0.35 * semantic_score
        + 0.20 * experience_score
        + 0.10 * education_score
    )

    suggestions: list[str] = []
    missing_required = [x["skill"] for x in skill_gap if x["required"] and x["status"] == "missing"]
    partial_required = [x["skill"] for x in skill_gap if x["required"] and x["status"] == "partial"]
    weak_required = [x["skill"] for x in skill_gap if x["required"] and x["status"] == "weak"]

    if missing_required:
        suggestions.append(f"Add truthful evidence for: {', '.join(missing_required[:8])}.")
    if partial_required:
        suggestions.append(f"Strengthen wording for: {', '.join(partial_required[:8])}.")
    if weak_required:
        suggestions.append(f"Surface hard evidence for: {', '.join(weak_required[:8])}.")
    if experience_issue:
        suggestions.append(experience_issue)
    if education_issue:
        suggestions.append(education_issue)
    if semantic_score < 0.5 and jd_text:
        suggestions.append("Align resume phrasing more closely with the job description language.")

    return {
        "jd_match_score": round(jd_match_score * 100, 2),
        "component_breakdown": {
            **component_breakdown,
            "required_skill_coverage": round(required_coverage * 100, 2),
            "preferred_skill_coverage": round(preferred_coverage * 100, 2),
            "semantic_similarity": round(semantic_score * 100, 2),
            "missing_required_skills": missing_required,
            "partial_required_skills": partial_required,
            "weak_required_skills": weak_required,
        },
        "skill_gap": skill_gap,
        "suggestions": suggestions,
        "matched_required_count": present_required,
        "total_required_count": len(jd_required),
        "matched_preferred_count": present_preferred,
        "total_preferred_count": len(jd_preferred),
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