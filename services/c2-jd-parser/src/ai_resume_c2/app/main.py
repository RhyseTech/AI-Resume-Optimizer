from __future__ import annotations

import json
import os
import re
from uuid import UUID

from ai_resume_contracts import validate_jd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job

app = FastAPI(title="AI Resume Optimizer C2 JD Parser", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class JDParseRequest(BaseModel):
    jd_id: UUID
    raw_text: str = Field(min_length=20)


TITLE_HINTS = [
    "data engineer",
    "software engineer",
    "backend engineer",
    "frontend engineer",
    "full stack engineer",
    "devops engineer",
    "machine learning engineer",
    "ai engineer",
    "product manager",
    "business analyst",
    "data scientist",
    "qa engineer",
    "security engineer",
]

EMPLOYMENT_HINTS = [
    "full-time",
    "part-time",
    "contract",
    "internship",
    "temporary",
    "remote",
    "hybrid",
    "onsite",
]

EDUCATION_HINTS = [
    "bachelor",
    "master",
    "b.tech",
    "b.e.",
    "m.tech",
    "mba",
    "phd",
    "degree",
    "graduate",
]

SECTION_HEADERS = {
    "responsibilities": re.compile(r"^(responsibilities|what you'll do|what you will do|duties|role responsibilities)[\s:]*$", re.I),
    "qualifications": re.compile(r"^(qualifications|requirements|required|what we're looking for|you should have|must have)[\s:]*$", re.I),
    "preferred": re.compile(r"^(preferred qualifications|preferred skills|preferred|good to have|nice to have|bonus)[\s:]*$", re.I),
    "skills": re.compile(r"^(skills|required skills|technical skills|core skills|competencies)[\s:]*$", re.I),
    "about": re.compile(r"^(about the role|role summary|summary|overview)[\s:]*$", re.I),
}

SKILL_PATTERNS = [
    "python", "java", "javascript", "typescript", "sql", "spark", "databricks", "aws",
    "azure", "gcp", "docker", "kubernetes", "terraform", "pandas", "numpy", "scikit-learn",
    "tensorflow", "pytorch", "fastapi", "flask", "django", "react", "node.js", "linux",
    "git", "snowflake", "airflow", "tableau", "power bi", "nosql", "mongodb", "postgresql",
]


def _clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _dedupe_keep_order(items: list[str]) -> list[str]:
    seen = set()
    out = []
    for item in items:
        val = item.strip()
        if val and val.lower() not in seen:
            seen.add(val.lower())
            out.append(val)
    return out


def _rule_extract_basic(raw_text: str) -> dict:
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    text_lower = raw_text.lower()

    title = "Untitled role"
    for line in lines[:10]:
        low = line.lower()
        for hint in TITLE_HINTS:
            if hint in low:
                title = line
                break
        if title != "Untitled role":
            break

    company = None
    company_patterns = [
        re.compile(r"at\s+([A-Z][A-Za-z0-9&.,\-\s]{2,80})"),
        re.compile(r"Company[:\s]+([A-Z][A-Za-z0-9&.,\-\s]{2,80})", re.I),
    ]
    for pattern in company_patterns:
        m = pattern.search(raw_text)
        if m:
            company = m.group(1).strip()
            break

    location = None
    location_patterns = [
        re.compile(r"(?:location|based in|located in)[:\s]+([A-Za-z0-9,.\-\s]{2,80})", re.I),
        re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3}),\s*([A-Z]{2,3})\b"),
    ]
    for pattern in location_patterns:
        m = pattern.search(raw_text)
        if m:
            location = m.group(1).strip()
            break

    exp_years = None
    # Fix: Schema requires experience_years to be a NUMBER, not a string.
    # Handles "5+ years", "3 to 5 years", "minimum 5 years"
    m = re.search(r"(?:minimum|at least)?\s*(\d+)\s*(?:-|to)?\s*(\d+)?\s*\+?\s*years?", text_lower)
    if m:
        try:
            exp_years = float(m.group(1))
        except ValueError:
            pass

    employment_type = None
    for hint in EMPLOYMENT_HINTS:
        if hint in text_lower:
            employment_type = hint.title()
            break

    education = None
    for hint in EDUCATION_HINTS:
        if hint in text_lower:
            education = hint.title()
            break

    return {
        "title": title,
        "company": company,
        "location": location,
        "experience_years": exp_years,
        "education": education,
        "employment_type": employment_type,
    }


def _rule_extract_sections(raw_text: str) -> dict:
    lines = [ln.rstrip() for ln in raw_text.splitlines()]
    current = "about"
    buckets = {
        "responsibilities": [],
        "qualifications": [],
        "preferred": [],
        "skills": [],
        "about": [],
    }

    # Patterns for inline match (e.g. "Required: Python, SQL")
    inline_patterns = {
        "qualifications": re.compile(r"^(?:qualifications|requirements|required|must have)[\s:]+(.+)$", re.I),
        "preferred": re.compile(r"^(?:preferred|preferred qualifications|good to have|nice to have)[\s:]+(.+)$", re.I),
        "skills": re.compile(r"^(?:skills|required skills)[\s:]+(.+)$", re.I)
    }

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        matched = None
        # Check full-line header first
        for key, pattern in SECTION_HEADERS.items():
            if pattern.match(stripped):
                matched = key
                break

        if matched:
            current = matched
            continue

        # Check inline header
        inline_matched = False
        for key, pattern in inline_patterns.items():
            m = pattern.match(stripped)
            if m:
                buckets[key].append(m.group(1).strip())
                current = key
                inline_matched = True
                break
                
        if inline_matched:
            continue

        if current:
            buckets[current].append(stripped)

    return buckets


def _extract_raw_skills(lines: list[str], is_required: bool, broad: bool = True) -> list[dict]:
    skills = []
    stop_words = {"bachelor", "master", "degree", "computer", "science", "engineering", 
                  "equivalent", "experience", "minimum", "years", "professional", "software", 
                  "data", "strong", "proficiency", "hands", "on", "must", "know", 
                  "qualifications", "requirements", "preferred", "knowledge", "ability",
                  "this", "that", "there", "these", "those", "hello", "hi", "we", "you", 
                  "they", "he", "she", "it", "are", "is", "am", "be", "been", "was", "were", 
                  "will", "would", "shall", "should", "can", "could", "may", "might", "do",
                  "does", "did", "have", "has", "had", "a", "an", "the", "and", "or", "but",
                  "if", "for", "with", "about", "against", "between", "into", "through",
                  "during", "before", "after", "above", "below", "to", "from", "up", "down",
                  "in", "out", "on", "off", "over", "under", "again", "further", "then",
                  "once", "here", "there", "when", "where", "why", "how", "all", "any",
                  "both", "each", "few", "more", "most", "other", "some", "such", "no",
                  "nor", "not", "only", "own", "same", "so", "than", "too", "very", "can",
                  "will", "just", "don", "should", "now", "design", "build", "maintain", 
                  "create", "develop", "work", "mentor", "optimize", "at", "ii", "role", 
                  "us", "saas", "deep", "expertise", "understanding"}
    
    # strict_pattern extracts Acronyms, C++, .NET, and Compound terms (CI/CD, Node.js)
    strict_pattern = r'\b[a-zA-Z0-9]+(?:[\.\-\/][a-zA-Z0-9]+)+\b|C\+\+|C#|\.NET|\b[A-Z]{2,}\b'
    # broad_pattern adds Capitalized sequences
    broad_pattern = strict_pattern + r'|\b(?:[A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+)*)\b'
    
    pattern = re.compile(broad_pattern if broad else strict_pattern)

    for i, line in enumerate(lines):
        clean_line = re.sub(r'^-\s*|^\*\s*', '', line).strip()
        if not clean_line:
            continue
            
        found = []
        
        # Structural List Context Check
        if "," in clean_line or ":" in clean_line:
            list_line = clean_line.split(":", 1)[-1] if ":" in clean_line else clean_line
            parts = re.split(r',|\band\b', list_line)
            for part in parts:
                term = part.strip()
                term = re.sub(r'[\.\;\)]+$', '', term)
                term = re.sub(r'^[\-\*]\s*', '', term)
                term = re.sub(r'^(or|and)\s+', '', term, flags=re.IGNORECASE).strip()
                if 0 < len(term.split()) <= 3:
                    if not all(w.lower() in stop_words for w in re.sub(r'[^a-zA-Z]', ' ', term).split()):
                        if re.search(r'[A-Z]|\.|#|\+', term):
                            found.append(term)
                else:
                    for m in re.finditer(broad_pattern, term):
                        t = m.group().strip()
                        if m.start() > 0 and not all(w.lower() in stop_words for w in re.sub(r'[^a-zA-Z]', ' ', t).split()):
                            found.append(t)

        # Regex fallback
        for match in pattern.finditer(clean_line):
            term = match.group().strip()
            term = re.sub(r'[\.\;]+$', '', term)
            
            # If broad match and it's the very first word in the line, AND the line is long (a sentence), 
            # it's likely just a capitalized sentence starter (e.g. "Design", "Work").
            # We skip it UNLESS it's a strict tech pattern (like AWS, CI/CD).
            if broad and match.start() == 0 and len(clean_line.split()) > 3:
                if not re.fullmatch(strict_pattern, term):
                    continue
                    
            if not any(term.lower() in t.lower() for t in found):
                if not all(w.lower() in stop_words for w in re.sub(r'[^a-zA-Z]', ' ', term).split()):
                    found.append(term)
                    
        for term in found:
            if len(term) > 1:
                import uuid
                span_id = f"jd-span-{uuid.uuid4().hex[:8]}"
                skills.append({
                    "text": term,
                    "required": is_required,
                    "source_span": {
                        "span_id": span_id,
                        "text": line,
                        "start": 0,
                        "end": 0
                    }
                })
    return skills


def _extract_entities_nlp(raw_text: str) -> dict:
    try:
        import spacy  # type: ignore[import]

        try:
            nlp = spacy.load("en_core_web_sm")
        except Exception:
            nlp = spacy.blank("en")

        doc = nlp(raw_text)

        orgs = []
        locs = []
        labels = []

        for ent in getattr(doc, "ents", []):
            if ent.label_ == "ORG":
                orgs.append(ent.text)
            elif ent.label_ in {"GPE", "LOC"}:
                locs.append(ent.text)
            elif ent.label_ in {"NORP", "EVENT", "PRODUCT", "WORK_OF_ART"}:
                labels.append(ent.text)

        return {
            "organizations": _dedupe_keep_order(orgs),
            "locations": _dedupe_keep_order(locs),
            "domain_keywords": _dedupe_keep_order(labels),
        }
    except Exception:
        return {
            "organizations": [],
            "locations": [],
            "domain_keywords": [],
        }


def _extract_from_groq(raw_text: str) -> dict:
    api_key = os.environ.get("GROQ_API_KEY", "")
    out = {
        "title": None,
        "required_skills": [],
        "preferred_skills": [],
        "responsibilities": [],
        "qualifications": [],
        "preferred_qualifications": [],
        "company": None,
        "location": None,
        "experience_years": None,
        "education": None,
        "employment_type": None,
        "industry": None,
        "keywords": [],
    }

    if not api_key or api_key == "your-groq-api-key-here":
        return out

    try:
        import httpx
        from groq import Groq

        client = Groq(api_key=api_key, http_client=httpx.Client(verify=False))
        
        schema = {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "company": {"type": "string"},
                "location": {"type": "string"},
                "experience_years": {"type": "number"},
                "education": {"type": "string"},
                "employment_type": {"type": "string"},
                "required_skills": {"type": "array", "items": {"type": "string"}},
                "preferred_skills": {"type": "array", "items": {"type": "string"}},
                "responsibilities": {"type": "array", "items": {"type": "string"}},
                "qualifications": {"type": "array", "items": {"type": "string"}},
                "preferred_qualifications": {"type": "array", "items": {"type": "string"}},
                "industry": {"type": "string"},
                "keywords": {"type": "array", "items": {"type": "string"}}
            }
        }
        
        prompt = f"""
Extract structured fields from this job description. Even if the description is very short or concise (e.g., "Required: Python, SQL"), you MUST thoroughly extract all skills and requirements.

Return ONLY valid JSON matching this schema:
{json.dumps(schema, indent=2)}

Rules:
- required_skills and preferred_skills must contain only concise skill names. Do NOT leave them empty if skills are mentioned in the text.
- responsibilities and qualifications must be concise bullet-like strings.
- experience_years MUST be a number (e.g. 5) representing minimum required years.

Job Description:
\"\"\"{raw_text[:12000]}\"\"\"
"""
        response = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.1-8b-instant",
            response_format={"type": "json_object"},
            temperature=0.0,
        )
        parsed = json.loads(response.choices[0].message.content)

        for key in out:
            if key in parsed and parsed[key] is not None:
                out[key] = parsed[key]
        return out
    except Exception:
        return out


def _merge_results(rule_data: dict, nlp_data: dict, llm_data: dict, section_data: dict) -> dict:
    
    def _map_llm_skills(llm_skills: list, is_required: bool) -> list[dict]:
        out = []
        for s in llm_skills:
            if isinstance(s, dict): out.append(s)
            else:
                import uuid
                out.append({
                    "text": str(s),
                    "required": is_required,
                    "source_span": {
                        "span_id": f"jd-span-{uuid.uuid4().hex[:8]}",
                        "text": str(s),
                        "start": 0, "end": 0
                    }
                })
        return out
        
    def _dedupe_skills(skills: list[dict]) -> list[dict]:
        seen = set()
        out = []
        for s in skills:
            t = s["text"].lower().strip()
            if t and t not in seen:
                seen.add(t)
                out.append(s)
        return out

    title = llm_data.get("title") or rule_data.get("title") or "Untitled role"

    def _filter_roles(skills: list[dict], job_title: str) -> list[dict]:
        filtered = []
        role_suffixes = ["engineer", "developer", "manager", "scientist", "analyst", "architect"]
        title_lower = job_title.lower()
        for s in skills:
            t = s["text"].lower()
            # Drop exact title match
            if t == title_lower:
                continue
            # Drop common role phrases (e.g. "Data Engineer")
            if len(t.split()) > 1 and any(t.endswith(suf) for suf in role_suffixes):
                continue
            filtered.append(s)
        return filtered

    required_skills = _dedupe_skills(
        _map_llm_skills(llm_data.get("required_skills") or [], True)
        + _extract_raw_skills(section_data.get("skills", []), True, broad=True)
        + _extract_raw_skills(section_data.get("qualifications", []), True, broad=True)
        + _extract_raw_skills(section_data.get("responsibilities", []), True, broad=False)
        + _extract_raw_skills(section_data.get("about", []), True, broad=False)
    )
    required_skills = _filter_roles(required_skills, title)

    preferred_skills = _dedupe_skills(
        _map_llm_skills(llm_data.get("preferred_skills") or [], False)
        + _extract_raw_skills(section_data.get("preferred", []), False, broad=True)
    )
    preferred_skills = _filter_roles(preferred_skills, title)
    responsibilities = _dedupe_keep_order(
        (llm_data.get("responsibilities") or [])
        + section_data.get("responsibilities", [])
    )

    qualifications = _dedupe_keep_order(
        (llm_data.get("qualifications") or [])
        + section_data.get("qualifications", [])
    )

    preferred_qualifications = _dedupe_keep_order(
        (llm_data.get("preferred_qualifications") or [])
        + section_data.get("preferred", [])
    )

    keywords = _dedupe_keep_order(
        (llm_data.get("keywords") or [])
        + nlp_data.get("domain_keywords", [])
        + [s["text"] for s in required_skills]
        + [s["text"] for s in preferred_skills]
    )

    company = llm_data.get("company") or rule_data.get("company")
    location = llm_data.get("location") or rule_data.get("location")
    experience_years = llm_data.get("experience_years") if llm_data.get("experience_years") is not None else rule_data.get("experience_years")
    education = llm_data.get("education") or rule_data.get("education")
    employment_type = llm_data.get("employment_type") or rule_data.get("employment_type")
    industry = llm_data.get("industry")

    company = company or (nlp_data["organizations"][0] if nlp_data["organizations"] else None)
    location = location or (nlp_data["locations"][0] if nlp_data["locations"] else None)

    return {
        "job_title": title,
        "company": company,
        "location": location,
        "experience": experience_years,
        "required_skills": required_skills,
        "preferred_skills": preferred_skills,
        "education": education,
        "employment_type": employment_type,
        "responsibilities": responsibilities,
        "qualifications": qualifications,
        "preferred_qualifications": preferred_qualifications,
        "industry": industry,
        "keywords": keywords,
    }


def _parse(payload: JDParseRequest) -> dict:
    raw_text = _clean_text(payload.raw_text)

    rule_data = _rule_extract_basic(raw_text)
    section_data = _rule_extract_sections(raw_text)
    nlp_data = _extract_entities_nlp(raw_text)
    llm_data = _extract_from_groq(raw_text)

    merged = _merge_results(rule_data, nlp_data, llm_data, section_data)
    
    from ai_resume_c2.intelligence.engine import run_jd_intelligence
    detailed_model = run_jd_intelligence(raw_text)

    result = {
        "schema_version": "1.0.0",
        "jd_id": str(payload.jd_id),
        "title": merged["job_title"],
        "company": merged["company"],
        "location": merged["location"],
        "experience_years": merged["experience"],
        "education": merged["education"],
        "employment_type": merged["employment_type"],
        "required_skills": merged["required_skills"],
        "preferred_skills": merged["preferred_skills"],
        "responsibilities": merged["responsibilities"],
        "qualifications": merged["qualifications"],
        "preferred_qualifications": merged["preferred_qualifications"],
        "industry": merged["industry"],
        "keywords": merged["keywords"],
        "detailed_model": detailed_model.model_dump()
    }

    validate_jd(result)
    return {"jd_json": result}


def run_parse(payload: dict) -> dict:
    return _parse(JDParseRequest.model_validate(payload))


@app.get("/health")
def health() -> dict[str, str]:
    return {"service": "c2-jd-parser", "status": "ok"}


@app.post("/api/v1/jds/parse", status_code=202)
def parse_jd(payload: JDParseRequest) -> dict:
    job_id = enqueue("ai_resume_c2.app.main:run_parse", payload.model_dump(mode="json"))
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: UUID) -> dict:
    return get_celery_job(str(job_id))
