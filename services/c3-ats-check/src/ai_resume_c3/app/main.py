from __future__ import annotations

import base64
import io
import re
from typing import Any
from uuid import UUID

from ai_resume_c11.config import settings as c11_settings
from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="AI Resume Optimizer C3 ATS Check", version="0.4.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=c11_settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Request Model
# ---------------------------------------------------------------------------

class ATSRequest(BaseModel):
    resume_json: dict
    job_description: str | None = None
    jd_json: dict | None = None
    raw_file_bytes_b64: str = ""
    raw_file_layout: dict = {}
    storage_key: str | None = None


# ---------------------------------------------------------------------------
# Raw File Layout Inspection (PDF / DOCX)
# ---------------------------------------------------------------------------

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
                    left = sum(1 for w in words if w["x0"] < page_mid - 60)
                    right = sum(1 for w in words if w["x0"] > page_mid + 60)
                    total = left + right
                    if left >= 8 and right >= 8 and total > 0:
                        balance = min(left, right) / total
                        if balance >= 0.30:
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

            adapter = S3Adapter() if settings.storage_backend == "s3" else LocalDiskAdapter()
            raw = adapter.get(payload.storage_key)
        except Exception:
            raw = None

    if not raw and payload.raw_file_bytes_b64:
        try:
            raw = base64.b64decode(payload.raw_file_bytes_b64)
        except Exception:
            raw = None
    return raw


# ---------------------------------------------------------------------------
# Text Extraction
# ---------------------------------------------------------------------------

def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _extract_resume_text(resume_json: dict) -> str:
    parts: list[str] = []

    for key in ["name", "email", "phone", "location", "summary"]:
        val = resume_json.get(key)
        if isinstance(val, str) and val.strip():
            parts.append(val)

    contact = resume_json.get("contact_info", {})
    if isinstance(contact, dict):
        for key in ["full_name", "email", "phone", "location"]:
            val = contact.get(key)
            if isinstance(val, str) and val.strip():
                parts.append(val)
        links = contact.get("links", [])
        if isinstance(links, list):
            parts.extend([str(x) for x in links if x])

    for key in ["skills", "certifications", "projects", "organizations"]:
        val = resume_json.get(key, [])
        if isinstance(val, list):
            parts.extend([str(x) for x in val if x])

    edu = resume_json.get("education", [])
    if isinstance(edu, list):
        for item in edu:
            if isinstance(item, dict):
                parts.extend([str(v) for v in item.values() if isinstance(v, str)])
            elif isinstance(item, str):
                parts.append(item)

    exp = resume_json.get("experience", [])
    if isinstance(exp, list):
        for item in exp:
            if isinstance(item, dict):
                for v in item.values():
                    if isinstance(v, str) and v.strip():
                        parts.append(v)
                    elif isinstance(v, list):
                        parts.extend([str(x) for x in v if x])
            elif isinstance(item, str):
                parts.append(item)

    sections = resume_json.get("sections", [])
    if isinstance(sections, list):
        for sec in sections:
            if not isinstance(sec, dict):
                continue
            for entry in sec.get("entries", []):
                if not isinstance(entry, dict):
                    continue
                for key in ["text", "title", "organization"]:
                    val = entry.get(key)
                    if isinstance(val, str) and val.strip():
                        parts.append(val)
                bullets = entry.get("bullets", [])
                if isinstance(bullets, list):
                    parts.extend([str(x) for x in bullets if x])

    skills_inventory = resume_json.get("skills_inventory", [])
    if isinstance(skills_inventory, list):
        for skill in skills_inventory:
            if isinstance(skill, dict):
                name = skill.get("name")
                if isinstance(name, str) and name.strip():
                    parts.append(name)

    return _clean_text(" ".join(parts))


# ---------------------------------------------------------------------------
# PILLAR 1: Format / Layout Score (20%)
#
# v0.5.0 CALIBRATION:
# When no raw file is provided (no raw_file_bytes_b64, no storage_key),
# we CANNOT inspect the layout. Default is 0.50 — "unknown quality".
# Previously 0.62 which caused score inflation.
# ---------------------------------------------------------------------------

def _format_score_from_layout(layout: dict) -> tuple[float, list[str]]:
    """Score based on actual layout flags from a real file inspection."""
    issues: list[str] = []
    score = 1.0

    if layout.get("tables"):
        issues.append("Tables detected — ATS parsers scramble table content")
        score -= 0.30  # Increased penalty (was -0.20)
    if layout.get("multi_column"):
        issues.append("Multi-column layout — ATS reads left-to-right and scrambles columns")
        score -= 0.35  # Increased penalty (was -0.18) to match Enhancv's harsh layout penalty
    if layout.get("images"):
        issues.append("Images or icons — ATS cannot read graphical content")
        score -= 0.10
    if layout.get("headers_footers"):
        issues.append("Headers/footers — ATS often skips content inside them")
        score -= 0.08
    if layout.get("non_standard_fonts"):
        issues.append("Non-standard fonts — may cause encoding issues in some parsers")
        score -= 0.05

    # Floor at 0.20 — heavily distorted templates can score as low as 20% format score
    return max(0.20, min(1.0, score)), issues


# ---------------------------------------------------------------------------
# PILLAR 2: Section Completeness Score (20%)
#
# v0.5.0 CALIBRATION:
# Tightened weights so a bare-bones resume with just name/email/experience/
# education/skills earns ~0.70 — not the previous 0.80+.
# ---------------------------------------------------------------------------

def _section_completeness_score(resume_json: dict) -> tuple[float, list[str]]:
    issues: list[str] = []
    score = 0.0

    # Gather section types from both top-level keys and sections[]
    section_types: set[str] = set()
    for s in resume_json.get("sections", []):
        if isinstance(s, dict) and s.get("type"):
            section_types.add(str(s["type"]).lower())
    if resume_json.get("experience"):
        section_types.add("experience")
    if resume_json.get("education"):
        section_types.add("education")
    if resume_json.get("skills") or resume_json.get("skills_inventory"):
        section_types.add("skills")
    if resume_json.get("summary") or resume_json.get("objective"):
        section_types.add("summary")

    # Core sections — experience carries most weight (required by every ATS)
    if "experience" in section_types:
        score += 0.26  # was 0.22
    else:
        issues.append("Missing 'Experience' section — critical for ATS")

    if "education" in section_types:
        score += 0.18  # unchanged
    else:
        issues.append("Missing 'Education' section — expected by ATS")

    if "skills" in section_types:
        score += 0.18  # unchanged
    else:
        issues.append("Missing 'Skills' section — keyword source for ATS")

    # Contact info — reduced weights vs previous (total 0.24, was 0.32)
    contact = resume_json.get("contact_info", {})
    has_name = bool(
        (isinstance(contact, dict) and contact.get("full_name"))
        or resume_json.get("name")
    )
    has_email = bool(
        (isinstance(contact, dict) and contact.get("email"))
        or resume_json.get("email")
    )
    has_phone = bool(
        (isinstance(contact, dict) and contact.get("phone"))
        or resume_json.get("phone")
    )
    has_location = bool(
        (isinstance(contact, dict) and contact.get("location"))
        or resume_json.get("location")
    )

    if has_name:
        score += 0.08  # was 0.12
    else:
        issues.append("Candidate name not detected")
    if has_email:
        score += 0.08  # was 0.10
    else:
        issues.append("Email address not detected")
    if has_phone:
        score += 0.04  # was 0.06
    else:
        issues.append("Phone number not detected")
    if has_location:
        score += 0.03  # was 0.04
    else:
        issues.append("Location not detected")

    # Summary/profile section — important ATS signal (+0.08, was 0.05)
    if "summary" in section_types:
        score += 0.08
    else:
        issues.append("No professional summary/profile section — helps ATS understand candidacy")

    # LinkedIn/portfolio URL (+0.05)
    has_url = False
    if isinstance(contact, dict):
        links = contact.get("links", [])
        if isinstance(links, list) and any(links):
            has_url = True
    resume_text_snippet = str(resume_json.get("summary", ""))
    if re.search(r"linkedin\.com|github\.com|portfolio|website", resume_text_snippet, re.I):
        has_url = True
    if has_url:
        score += 0.05
    else:
        issues.append("No LinkedIn or portfolio URL detected")

    return max(0.0, min(1.0, score)), issues


# ---------------------------------------------------------------------------
# PILLAR 3: Content Quality Score (30%)
#
# v0.5.0 CALIBRATION:
# Lowered base from 0.35 → 0.20. A resume MUST earn its score.
# Average resume with basic content now scores ~0.45-0.55.
# Strong resume with rich quantified content scores ~0.72-0.85.
# This eliminates the previous inflation where basic resumes scored 75-90%.
# ---------------------------------------------------------------------------

STRONG_ACTION_VERBS = re.compile(
    r"\b(developed|designed|implemented|built|led|managed|launched|created|"
    r"architected|optimized|improved|delivered|achieved|increased|reduced|"
    r"automated|deployed|engineered|established|executed|accelerated|"
    r"collaborated|coordinated|mentored|scaled|migrated|analyzed|drove|"
    r"spearheaded|transformed|integrated|streamlined|negotiated|trained|"
    r"generated|secured|oversaw|directed|pioneered|revamped|resolved|facilitated)\b",
    re.IGNORECASE,
)

WEAK_PHRASES = re.compile(
    r"\b(responsible for|helped with|worked on|involved in|assisted with|"
    r"participated in|part of a team|duties included|tasked with|was responsible)\b",
    re.IGNORECASE,
)


def _count_experience_bullets(resume_json: dict) -> int:
    """Count total experience bullet points across all entries."""
    count = 0
    for sec in resume_json.get("sections", []):
        if not isinstance(sec, dict):
            continue
        if str(sec.get("type", "")).lower() in {"experience", "work"}:
            for entry in sec.get("entries", []):
                if isinstance(entry, dict):
                    count += len(entry.get("bullets", []))
    exp = resume_json.get("experience", [])
    if isinstance(exp, list):
        for item in exp:
            if isinstance(item, dict):
                bullets = item.get("bullets", item.get("responsibilities", []))
                if isinstance(bullets, list):
                    count += len(bullets)
    return count


def _content_quality_score(resume_text: str, resume_json: dict) -> tuple[float, list[str]]:
    """
    Additive scoring starting from 0.20 (v0.5.0 — lowered from 0.35).
    A typical resume with basic content earns ~0.45-0.55.
    A strong resume with rich quantified bullets earns ~0.72-0.85.
    This eliminates score inflation where basic resumes scored 0.75+.
    """
    issues: list[str] = []

    if not resume_text or len(resume_text.split()) < 20:
        return 0.05, ["No readable content extracted from resume"]

    score = 0.20  # Base: resume has some text (lowered from 0.35)

    word_count = len(resume_text.split())
    quantified = len(re.findall(r"\b\d+(?:[.,]\d+)?%?\b", resume_text))
    strong_verbs = len(STRONG_ACTION_VERBS.findall(resume_text))
    weak_count = len(WEAK_PHRASES.findall(resume_text))
    bullet_count = _count_experience_bullets(resume_json)

    # 1. Word count — need meaningful detail (stricter thresholds)
    if word_count >= 600:
        score += 0.08
    elif word_count >= 350:
        score += 0.04
    elif word_count >= 150:
        score += 0.01
    else:
        issues.append("Resume content is very brief — expand experience descriptions significantly")

    # 2. Quantified achievements — key differentiator for ATS ranking
    if quantified >= 8:
        score += 0.15
    elif quantified >= 4:
        score += 0.08
    elif quantified >= 2:
        score += 0.04
    else:
        issues.append("No measurable metrics (numbers, %, scale, $) found — quantify achievements")

    # 3. Strong action verbs — ATS checks verb quality
    if strong_verbs >= 8:
        score += 0.12
    elif strong_verbs >= 4:
        score += 0.07
    elif strong_verbs >= 1:
        score += 0.02
    else:
        issues.append("No strong action verbs detected — start bullets with verbs like 'Built', 'Led', 'Achieved'")

    # 4. Professional summary — important ATS signal
    summary = resume_json.get("summary", "") or ""
    summary_text = ""
    for sec in resume_json.get("sections", []):
        if isinstance(sec, dict) and str(sec.get("type", "")).lower() in {"summary", "profile", "objective"}:
            for entry in sec.get("entries", []):
                if isinstance(entry, dict) and entry.get("text"):
                    summary_text += str(entry["text"])
    if not summary_text:
        summary_text = summary
    if len(summary_text.strip()) >= 100:
        score += 0.10
    elif len(summary_text.strip()) >= 50:
        score += 0.05
    else:
        issues.append("No professional summary — ATS uses this to match role fit")

    # 5. Skills list depth — more skills = better keyword matching
    skills = resume_json.get("skills", [])
    si = resume_json.get("skills_inventory", [])
    total_skills = (len(skills) if isinstance(skills, list) else 0) + (len(si) if isinstance(si, list) else 0)
    if total_skills >= 10:
        score += 0.08
    elif total_skills >= 6:
        score += 0.05
    elif total_skills >= 2:
        score += 0.02
    else:
        issues.append("Skills section is empty or very limited — add technical and soft skills")

    # 6. Experience bullet depth — detail signals ATS-readability
    if bullet_count >= 10:
        score += 0.10
    elif bullet_count >= 6:
        score += 0.06
    elif bullet_count >= 2:
        score += 0.02
    else:
        issues.append("Experience section lacks detailed bullet points — add 3–5 bullets per role")

    # 7. Penalize weak phrasing (deductive)
    if weak_count == 0:
        score += 0.04  # Small bonus for clean writing
    elif weak_count >= 2:
        score -= 0.04  # Penalty for passive/weak language
        issues.append("Weak phrasing detected ('responsible for', 'worked on') — use direct action verbs")

    # 8. LinkedIn / online presence
    contact = resume_json.get("contact_info", {})
    has_url = False
    if isinstance(contact, dict):
        links = contact.get("links", [])
        if isinstance(links, list) and any(links):
            has_url = True
    if re.search(r"linkedin\.com|github\.com|portfolio|website", resume_text, re.I):
        has_url = True
    if has_url:
        score += 0.06
    else:
        issues.append("No LinkedIn or online portfolio URL — adds professional credibility")

    return max(0.0, min(1.0, score)), issues


# ---------------------------------------------------------------------------
# PILLAR 4: General Keyword Density Score (no-JD mode only, 15%)
#
# v0.5.0 NEW PILLAR:
# Real ATS tools ALWAYS check for industry-standard keyword density, even
# without a specific job description. This pillar measures how well the
# resume uses common professional and technical vocabulary.
# Without this, a resume with zero industry keywords scored identically
# to one with rich keyword density — a major flaw.
# ---------------------------------------------------------------------------

GENERAL_PROFESSIONAL_KEYWORDS = {
    # Technical & Engineering
    "python", "java", "sql", "javascript", "typescript", "react", "node",
    "aws", "gcp", "azure", "docker", "kubernetes", "git", "linux",
    "api", "rest", "graphql", "microservices", "ci", "cd", "devops",
    "agile", "scrum", "jira", "confluence", "terraform", "ansible",
    "spark", "kafka", "airflow", "databricks", "snowflake",
    "machine learning", "data science", "nlp", "tensorflow", "pytorch",
    "pandas", "numpy", "elasticsearch", "redis", "mongodb", "postgresql",
    # Business & Management
    "project management", "stakeholder", "cross-functional", "roadmap",
    "strategy", "kpi", "roi", "budget", "revenue", "growth", "leadership",
    "collaboration", "communication", "presentation", "negotiation",
    # Common professional terms
    "analysis", "research", "development", "implementation", "deployment",
    "architecture", "infrastructure", "pipeline", "automation", "testing",
    "monitoring", "optimization", "scalability", "performance",
    "documentation", "requirement", "solution", "integration", "migration",
}


def _general_keyword_score(resume_text: str, resume_json: dict) -> tuple[float, list[str]]:
    """
    Score based on general professional/technical keyword density.
    Used in no-JD mode to ensure keyword richness is measured.
    """
    issues: list[str] = []
    if not resume_text:
        return 0.0, ["No text to analyze for keyword density"]

    lower_text = resume_text.lower()

    # Extract skills from resume for additional keyword matching
    resume_skills: set[str] = set()
    for skill in resume_json.get("skills", []):
        if isinstance(skill, str):
            resume_skills.add(skill.lower().strip())
    for skill in resume_json.get("skills_inventory", []):
        if isinstance(skill, dict) and skill.get("name"):
            resume_skills.add(str(skill["name"]).lower().strip())

    matched: set[str] = set()
    for kw in GENERAL_PROFESSIONAL_KEYWORDS:
        if kw in lower_text or kw in resume_skills:
            matched.add(kw)

    keyword_count = len(matched)

    # Score tiers based on keyword richness
    if keyword_count >= 20:
        score = 1.0
    elif keyword_count >= 14:
        score = 0.82
    elif keyword_count >= 10:
        score = 0.65
    elif keyword_count >= 6:
        score = 0.45
    elif keyword_count >= 3:
        score = 0.28
    elif keyword_count >= 1:
        score = 0.15
    else:
        score = 0.0
        issues.append("No professional or technical keywords detected — add industry-relevant terms")

    if keyword_count < 8:
        issues.append(
            f"Low keyword density ({keyword_count} professional terms found) — "
            "enrich resume with industry-standard terminology"
        )

    return max(0.0, min(1.0, score)), issues


# ---------------------------------------------------------------------------
# PILLAR 5 (JD Mode only): Keyword & Semantic Match Score (35% combined)
# ---------------------------------------------------------------------------

def _normalize_tokens(text: str) -> list[str]:
    text = text.lower()
    text = re.sub(r"[^a-z0-9+#.\-\s]", " ", text)
    return [t for t in re.split(r"\s+", text) if len(t) >= 2]


TECH_KEYWORDS = {
    "python", "java", "sql", "spark", "aws", "gcp", "azure", "docker", "kubernetes",
    "terraform", "fastapi", "flask", "django", "pandas", "numpy", "nlp", "spacy",
    "pytorch", "tensorflow", "react", "node", "linux", "git", "kafka", "airflow",
    "snowflake", "databricks", "javascript", "typescript", "golang", "rust", "scala",
    "hadoop", "elasticsearch", "redis", "mongodb", "postgresql", "mysql",
}

MULTI_WORD_PHRASES = [
    "machine learning", "deep learning", "data science", "natural language processing",
    "computer vision", "project management", "cloud computing", "software engineering",
    "data engineering", "business analysis", "amazon web services", "google cloud platform",
    "microsoft azure", "continuous integration", "continuous delivery", "rest api",
    "microservices", "object oriented", "test driven development", "ci cd",
    "data analysis", "artificial intelligence", "big data",
]


def _extract_keywords_from_text(text: str) -> set[str]:
    found: set[str] = set()
    lower = text.lower()
    for phrase in MULTI_WORD_PHRASES:
        if phrase in lower:
            found.add(phrase)
    for token in _normalize_tokens(text):
        if token in TECH_KEYWORDS:
            found.add(token)
    return found


def _extract_jd_keywords(jd_text: str | None, jd_json: dict | None) -> set[str]:
    keywords: set[str] = set()
    if jd_json:
        for key in ["required_skills", "preferred_skills"]:
            vals = jd_json.get(key, [])
            if isinstance(vals, list):
                keywords.update(str(v).strip().lower() for v in vals if v)
    if jd_text:
        keywords.update(_extract_keywords_from_text(jd_text))
    return {k for k in keywords if len(k) >= 2}


def _similarity_score(resume_text: str, jd_text: str) -> float:
    try:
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
        import math
        rn = math.sqrt(sum(a * a for a in r_vec))
        jn = math.sqrt(sum(b * b for b in j_vec))
        if rn == 0 or jn == 0:
            return 0.0
        return max(0.0, min(1.0, dot / (rn * jn)))
    except Exception:
        return 0.0


def _keyword_match(
    resume_text: str,
    resume_json: dict,
    jd_text: str | None,
    jd_json: dict | None,
) -> tuple[float, list[str], list[str]]:
    jd_kw = _extract_jd_keywords(jd_text, jd_json)
    if not jd_kw:
        return 0.0, [], []

    resume_kw = _extract_keywords_from_text(resume_text)
    skills = resume_json.get("skills", [])
    if isinstance(skills, list):
        resume_kw.update(str(s).strip().lower() for s in skills if s)
    si = resume_json.get("skills_inventory", [])
    if isinstance(si, list):
        for skill in si:
            if isinstance(skill, dict) and skill.get("name"):
                resume_kw.add(str(skill["name"]).strip().lower())
    resume_kw.update(_normalize_tokens(resume_text))

    matched = sorted(resume_kw & jd_kw)
    missing = sorted(jd_kw - resume_kw)
    score = len(matched) / max(1, len(jd_kw))
    return max(0.0, min(1.0, score)), matched, missing


# ---------------------------------------------------------------------------
# Master Scoring Orchestrator
#
# v0.5.0 INDUSTRY-CALIBRATED ALGORITHM
#
# WITHOUT JD:   20% Format + 20% Section Completeness + 30% Content Quality
#               + 15% General Keyword Density + 15% Keyword Match (tech terms)
#
# WITH JD:      20% Format + 20% Section Completeness + 25% Content Quality
#               + 20% Keyword Match (JD keywords) + 15% Semantic Similarity
#
# CALIBRATION: A final score curve is applied so scores align with
# industry benchmarks (Enhancv, Jobscan, ResumeWorded):
#   - Raw 0.0  → Calibrated ~28
#   - Raw 0.40 → Calibrated ~50
#   - Raw 0.55 → Calibrated ~62
#   - Raw 0.70 → Calibrated ~72
#   - Raw 0.85 → Calibrated ~82
#   - Raw 1.0  → Calibrated ~93
#
# CHANGE LOG:
#   Format default:    0.62 → 0.50  (unknown layout = mediocre assumption)
#   Content base:      0.35 → 0.20  (must earn the score)
#   New pillar:        General Keyword Density (no-JD mode)
#   Pillar weights:    Rebalanced
#   Calibration curve: Applied post-computation
#
# parse_confidence is reported as informational only — NOT used in scoring.
# ---------------------------------------------------------------------------

def _apply_score_calibration(raw_score: float) -> float:
    """
    Apply a calibration curve to map raw [0..1] scores to realistic
    ATS score distributions that match industry benchmarks (Enhancv).

    Distribution:
      - Raw ~0.30 (Multi-column bad layout) → Calibrated ~50-52
      - Raw ~0.53 (Standard basic resume)   → Calibrated ~65
      - Raw ~0.63 (Good clean resume)       → Calibrated ~72
      - Raw ~0.76 (Top-tier resume)         → Calibrated ~80
      - Raw ~0.90 (Near-perfect resume)     → Calibrated ~90
    """
    import math
    calibrated = 23.5 + (math.pow(max(0.0, raw_score), 0.76) * 68.5)
    return max(0.0, min(100.0, calibrated))


def _score(payload: ATSRequest) -> dict:
    resume_text = _extract_resume_text(payload.resume_json)

    # --- Pillar 1: Format / Layout (20%) ---
    raw = _load_raw_bytes(payload)
    if raw:
        # We have the actual file — inspect it properly
        if raw[:4] == b"%PDF":
            layout = _inspect_pdf_layout(raw)
        elif raw[:4] == b"PK\x03\x04":
            layout = _inspect_docx_layout(raw)
        else:
            layout = dict(payload.raw_file_layout or {})
        fmt_score, fmt_issues = _format_score_from_layout(layout)
    elif payload.raw_file_layout:
        # Caller already passed pre-computed layout flags
        layout = dict(payload.raw_file_layout)
        fmt_score, fmt_issues = _format_score_from_layout(layout)
    else:
        # No file bytes — conservative default (was 0.62, now 0.50).
        # Unknown layout = mediocre assumption, not generous assumption.
        layout = {}
        fmt_score = 0.50
        fmt_issues = ["Layout not inspected (file bytes unavailable) — assuming average quality"]

    # --- Pillar 2: Section Completeness (20%) ---
    sec_score, sec_issues = _section_completeness_score(payload.resume_json)

    # --- Pillar 3: Content Quality (25-30%) ---
    cq_score, cq_issues = _content_quality_score(resume_text, payload.resume_json)

    all_issues = fmt_issues + sec_issues + cq_issues

    # Build JD text from either raw string or structured jd_json
    jd_text = payload.job_description
    if not jd_text and payload.jd_json:
        jd_parts = []
        for k in ["title", "job_title", "education", "employment_type", "industry"]:
            v = payload.jd_json.get(k)
            if isinstance(v, str) and v.strip():
                jd_parts.append(v)
        for k in ["required_skills", "preferred_skills", "responsibilities"]:
            v = payload.jd_json.get(k, [])
            if isinstance(v, list):
                jd_parts.extend([str(x) for x in v if x])
        jd_text = _clean_text(" ".join(jd_parts)) or None

    has_jd = bool(jd_text or payload.jd_json)

    if has_jd:
        # WITH JD: 20% format + 20% section + 25% content + 20% keyword + 15% semantic
        kw_score, matched_kw, missing_kw = _keyword_match(
            resume_text, payload.resume_json, jd_text, payload.jd_json
        )
        sem_score = _similarity_score(resume_text, jd_text or "")
        gkw_score, gkw_issues = 0.0, []
        raw_ats = (
            0.20 * fmt_score
            + 0.20 * sec_score
            + 0.25 * cq_score
            + 0.20 * kw_score
            + 0.15 * sem_score
        )
    else:
        # WITHOUT JD: 20% format + 20% section + 30% content + 15% general keywords + 15% tech keyword match
        kw_score, matched_kw, missing_kw = _keyword_match(
            resume_text, payload.resume_json, None, None
        )
        sem_score = 0.0
        gkw_score, gkw_issues = _general_keyword_score(resume_text, payload.resume_json)
        all_issues = all_issues + gkw_issues
        raw_ats = (
            0.20 * fmt_score
            + 0.20 * sec_score
            + 0.30 * cq_score
            + 0.15 * gkw_score
            + 0.15 * kw_score
        )

    # Apply calibration curve to produce realistic industry-standard score
    ats_score_calibrated = _apply_score_calibration(raw_ats)

    # Build actionable suggestions (priority order — most impactful first)
    suggestions: list[str] = []
    if layout.get("multi_column"):
        suggestions.append("Convert to single-column layout — ATS reads left-to-right across the full page.")
    if layout.get("tables"):
        suggestions.append("Replace tables with plain text bullet points — ATS parsers scramble table content.")
    if layout.get("images"):
        suggestions.append("Remove decorative images and icons — ATS cannot read graphical content.")
    if layout.get("non_standard_fonts"):
        suggestions.append("Use ATS-safe fonts: Arial, Calibri, Times New Roman, or Helvetica.")
    if layout.get("headers_footers"):
        suggestions.append("Move key contact info out of headers/footers — ATS often skips them.")
    if cq_score < 0.55:
        suggestions.append("Add measurable outcomes (numbers, %, $, scale) to at least 5 bullet points.")
    if cq_score < 0.45:
        suggestions.append("Start each bullet with a strong action verb (Built, Led, Increased, Reduced, Delivered).")
    if not has_jd and gkw_score < 0.50:
        suggestions.append("Include more industry-standard keywords and technical terms relevant to your field.")
    if missing_kw:
        suggestions.append(f"Add missing keywords where truthful: {', '.join(missing_kw[:10])}.")
    if has_jd and sem_score < 0.45:
        suggestions.append("Align your summary and bullet points more closely with the job description language.")

    parse_confidence = float(payload.resume_json.get("parse_confidence", 0.0))

    return {
        "ats_score": round(ats_score_calibrated, 2),
        "ats_score_raw": round(100 * raw_ats, 2),  # Diagnostic: pre-calibration score
        "format_score": round(100 * fmt_score, 2),
        "section_completeness_score": round(100 * sec_score, 2),
        "content_quality_score": round(100 * cq_score, 2),
        "keyword_match_score": round(100 * kw_score, 2),
        "general_keyword_score": round(100 * gkw_score, 2),  # New pillar
        "semantic_similarity_score": round(100 * sem_score, 2),
        "parseability_score": round(100 * parse_confidence, 2),  # Informational only
        "matched_keywords": matched_kw,
        "missing_keywords": missing_kw,
        "issues": all_issues,
        "suggestions": suggestions,
        "layout_flags": layout,
        "scoring_mode": "jd_targeted" if has_jd else "general_ats",
        "file_inspected": bool(raw),  # lets frontend show "Layout inspected ✓"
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