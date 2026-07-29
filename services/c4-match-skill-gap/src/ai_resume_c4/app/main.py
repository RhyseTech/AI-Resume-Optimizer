from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import UUID

import yaml
from fastapi.middleware.cors import CORSMiddleware
from ai_resume_c11.config import settings as c11_settings
from fastapi import FastAPI
from pydantic import BaseModel

from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job

app = FastAPI(title="AI Resume Optimizer C4 Match and Skill Gap", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=c11_settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)


_ALIAS_FILE = Path(__file__).parent.parent / "skill_aliases.yaml"


# ---------------------------------------------------------------------------
# Alias ontology loader
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _load_aliases() -> dict[str, list[str]]:
    """Load canonical→aliases map from YAML, return lowercased."""
    if not _ALIAS_FILE.exists():
        return {}
    with _ALIAS_FILE.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return {k.lower(): [a.lower() for a in v] for k, v in data.get("aliases", {}).items()}


def _build_reverse_alias_map() -> dict[str, str]:
    """Return alias→canonical map for O(1) lookup."""
    result: dict[str, str] = {}
    for canonical, aliases in _load_aliases().items():
        result[canonical] = canonical
        for alias in aliases:
            result[alias] = canonical
    return result


@lru_cache(maxsize=1)
def _reverse_aliases() -> dict[str, str]:
    return _build_reverse_alias_map()


# ---------------------------------------------------------------------------
# Sentence-Transformers (optional, lazy-loaded)
# ---------------------------------------------------------------------------

_ENCODER: Any = None
_ENCODER_TRIED = False


def _get_encoder():
    global _ENCODER, _ENCODER_TRIED
    if _ENCODER_TRIED:
        return _ENCODER
    _ENCODER_TRIED = True
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore[import]
        _ENCODER = SentenceTransformer("all-MiniLM-L6-v2")
    except Exception:  # noqa: BLE001
        _ENCODER = None
    return _ENCODER


def _semantic_similarity(text_a: str, text_b: str) -> float:
    """Cosine similarity via sentence-transformers; returns 0.0 if unavailable."""
    encoder = _get_encoder()
    if encoder is None:
        return 0.0
    try:
        import numpy as np  # type: ignore[import]
        vecs = encoder.encode([text_a, text_b])
        a, b = vecs[0], vecs[1]
        denom = (np.linalg.norm(a) * np.linalg.norm(b))
        if denom == 0:
            return 0.0
        return float(np.dot(a, b) / denom)
    except Exception:  # noqa: BLE001
        return 0.0


# ---------------------------------------------------------------------------
# Resume text extraction
# ---------------------------------------------------------------------------

def _resume_text(resume_json: dict) -> str:
    return " ".join(
        entry.get("text", "") + " " + " ".join(entry.get("bullets", []))
        for section in resume_json.get("sections", [])
        for entry in section.get("entries", [])
    ).lower()


# ---------------------------------------------------------------------------
# Scoring logic
# ---------------------------------------------------------------------------

class MatchRequest(BaseModel):
    resume_json: dict
    jd_json: dict


def _score_skill(
    skill: str, resume_text: str, reverse_map: dict[str, str]
) -> tuple[float, float, float]:
    """
    Return (exact_score, alias_score, semantic_score) for a single skill.
    All values in [0, 1].
    """
    normalized = skill.lower().strip()

    # Exact match
    exact = 1.0 if re.search(rf"\b{re.escape(normalized)}\b", resume_text) else 0.0

    # Alias match — resolve canonical, then check all its aliases
    canonical = reverse_map.get(normalized, normalized)
    aliases = _load_aliases().get(canonical, [])
    alias = 0.0
    for alias_term in aliases:
        if re.search(rf"\b{re.escape(alias_term)}\b", resume_text):
            alias = 1.0
            break

    # Semantic match via sentence-transformers
    if exact == 0.0 and alias == 0.0:
        semantic = _semantic_similarity(normalized, resume_text[:512])
    else:
        semantic = max(exact, alias)

    return exact, alias, semantic


def _score(payload: MatchRequest) -> dict:
    resume_text = _resume_text(payload.resume_json)
    reverse_map = _reverse_aliases()

    required = payload.jd_json.get("required_skills", [])
    preferred = payload.jd_json.get("preferred_skills", [])
    all_skills = required + preferred

    gaps: list[dict] = []
    skill_scores: list[float] = []

    for skill in all_skills:
        exact, alias, semantic = _score_skill(skill, resume_text, reverse_map)

        # Weighted composite — semantic carries less weight to avoid false positives
        score = 0.45 * exact + 0.30 * alias + 0.25 * semantic

        # Classification thresholds (validated against benchmark fixtures)
        if score >= 0.85:
            classification = "Present"
        elif score >= 0.65:
            classification = "Partial"
        elif score >= 0.40:
            classification = "Weak"
        else:
            classification = "Missing"

        evidence_source = "resume_json" if (exact or alias) else (
            "semantic" if semantic > 0.60 else None
        )
        gaps.append({
            "skill": skill,
            "classification": classification,
            "confidence": round(score, 4),
            "exact_match": bool(exact),
            "alias_match": bool(alias),
            "semantic_score": round(semantic, 4),
            "evidence_source": evidence_source,
        })
        skill_scores.append(score)

    # Required-skill separate average for stricter weighting
    req_scores = skill_scores[: len(required)]
    pref_scores = skill_scores[len(required):]

    skill_match = sum(req_scores) / len(req_scores) if req_scores else 0.0
    pref_match = sum(pref_scores) / len(pref_scores) if pref_scores else skill_match
    semantic_sim = skill_match  # approximation without JD embedding
    experience_match = 1.0 if payload.jd_json.get("experience_years") is None else 0.0
    education_match = 1.0 if payload.jd_json.get("education") is None else 0.0
    evidence_confidence = (
        sum(1 for g in gaps if g["evidence_source"]) / len(gaps) if gaps else 0.0
    )

    # Required skills weighted more heavily than preferred
    combined_skill = 0.70 * skill_match + 0.30 * pref_match if pref_scores else skill_match
    jd_match = (
        0.35 * combined_skill
        + 0.25 * semantic_sim
        + 0.20 * experience_match
        + 0.10 * education_match
        + 0.10 * evidence_confidence
    )

    return {
        "jd_match_score": round(100 * jd_match, 2),
        "component_breakdown": {
            "skill_match": round(100 * skill_match, 2),
            "preferred_skill_match": round(100 * pref_match, 2),
            "semantic_similarity": round(100 * semantic_sim, 2),
            "experience_match": round(100 * experience_match, 2),
            "education_match": round(100 * education_match, 2),
            "evidence_weighted_confidence": round(100 * evidence_confidence, 2),
        },
        "skill_gap": gaps,
    }


def run_score(payload: dict) -> dict:
    return _score(MatchRequest.model_validate(payload))


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/health")
def health() -> dict[str, str]:
    return {"service": "c4-match-skill-gap", "status": "ok"}


@app.post("/api/v1/analyses/{analysis_id}/jd-match", status_code=202)
def jd_match(analysis_id: UUID, payload: MatchRequest) -> dict:
    job_id = enqueue("ai_resume_c4.app.main:run_score", payload.model_dump(mode="json"))
    return {"job_id": job_id, "status": "queued", "analysis_id": str(analysis_id)}


@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: UUID) -> dict:
    return get_celery_job(str(job_id))