from __future__ import annotations

import base64
import io
import json
import re
from pathlib import Path
from uuid import UUID

from ai_resume_contracts import validate_resume
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job
from ai_resume_c11.jwt_auth import UserClaims, require_auth
from ai_resume_c11.storage import magic_byte_check, object_storage
from ai_resume_c11.config import settings

app = FastAPI(title="AI Resume Optimizer C1 Resume Parser", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Fallback Regex Patterns & Hints
# ---------------------------------------------------------------------------
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:(?:\+\d{1,3}[\s-]?)?(?:\(?\d{2,4}\)?[\s-]?)?\d{3,4}[\s-]?\d{4})")
URL_RE = re.compile(r"https?://[^\s)>\]}]+|www\.[^\s)>\]}]+", re.I)
LINKEDIN_RE = re.compile(r"https?://(?:[\w-]+\.)?linkedin\.com/[^\s)>\]}]+", re.I)
GITHUB_RE = re.compile(r"https?://(?:[\w-]+\.)?github\.com/[^\s)>\]}]+", re.I)

_SECTION_PATTERNS = {
    "experience": re.compile(r"^(work\s+experience|experience|employment|professional\s+experience|career)", re.I),
    "education": re.compile(r"^(education|academic|qualifications|degrees?)", re.I),
    "skills": re.compile(r"^(skills?|technical\s+skills?|core\s+competencies|competencies|technologies)", re.I),
    "summary": re.compile(r"^(summary|profile|objective|about\s+me|professional\s+summary)", re.I),
    "projects": re.compile(r"^(projects?|key\s+projects?|portfolio)", re.I),
    "certifications": re.compile(r"^(certifications?|licenses?|credentials)", re.I),
}

SKILL_HINTS = {
    "python", "java", "javascript", "typescript", "sql", "html", "css", "react", "node", "django",
    "flask", "fastapi", "aws", "azure", "gcp", "docker", "kubernetes", "spark", "pandas", "numpy",
    "machine learning", "deep learning", "nlp", "spacy", "tensorflow", "pytorch", "git", "linux"
}

def _dedupe_keep_order(items: list[str]) -> list[str]:
    seen = set()
    out = []
    for item in items:
        v = item.strip()
        if v and v.lower() not in seen:
            seen.add(v.lower())
            out.append(v)
    return out

# ---------------------------------------------------------------------------
# Fallback Extraction Logic (Used if LLM is offline)
# ---------------------------------------------------------------------------
def _extract_entities_rule_based(raw_text: str) -> dict:
    emails = _dedupe_keep_order(EMAIL_RE.findall(raw_text))
    phones = _dedupe_keep_order(PHONE_RE.findall(raw_text))
    urls = _dedupe_keep_order(URL_RE.findall(raw_text))
    linkedin = _dedupe_keep_order(LINKEDIN_RE.findall(raw_text))
    github = _dedupe_keep_order(GITHUB_RE.findall(raw_text))

    return {
        "email": emails[0] if emails else None,
        "phone": phones[0] if phones else None,
        "social_profiles": {
            "linkedin": linkedin[0] if linkedin else None,
            "github": github[0] if github else None,
            "urls": urls,
        },
    }

def _extract_entities_nlp(raw_text: str) -> dict:
    try:
        import spacy  # type: ignore[import]
        try:
            nlp = spacy.load("en_core_web_sm")
        except Exception:
            nlp = spacy.blank("en")
        doc = nlp(raw_text)

        persons = [ent.text for ent in getattr(doc, "ents", []) if ent.label_ == "PERSON"]
        locs = [ent.text for ent in getattr(doc, "ents", []) if ent.label_ in {"GPE", "LOC"}]

        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
        name = persons[0] if persons else (lines[0] if lines else None)
        return {"name": name, "location": locs[0] if locs else None}
    except Exception:  # noqa: BLE001
        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
        return {"name": lines[0] if lines else None, "location": None}

def _extract_skills(text: str) -> list[str]:
    found = []
    lower = text.lower()
    for skill in sorted(SKILL_HINTS, key=len, reverse=True):
        if skill in lower:
            found.append(skill)
    return _dedupe_keep_order(found)


# ---------------------------------------------------------------------------
# Text extraction helpers (PDF / DOCX)
# ---------------------------------------------------------------------------
def _extract_pdf(content: bytes) -> tuple[str, dict]:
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
            if page.find_tables():
                layout["tables"] = True
            if page.images:
                layout["images"] = True

            words = page.extract_words()
            if words:
                xs = [w["x0"] for w in words]
                page_mid = page.width / 2
                left_words = sum(1 for x in xs if x < page_mid - 50)
                right_words = sum(1 for x in xs if x > page_mid + 50)
                if left_words > 5 and right_words > 5:
                    layout["multi_column"] = True

            if layout["multi_column"] and words:
                page_text = page.extract_text(layout=True) or ""
            else:
                page_text = page.extract_text() or ""
                
            chars = page.chars
            if chars:
                fonts = {c.get("fontname", "") for c in chars}
                standard = {"Helvetica", "Times", "Courier", "Arial", "Calibri"}
                if not any(any(s in f for s in standard) for f in fonts):
                    layout["non_standard_fonts"] = True

            raw_text_parts.append(page_text)

    raw_text = "\n".join(raw_text_parts).strip()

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
            pass

    return raw_text, layout


def _extract_docx(content: bytes) -> tuple[str, dict]:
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
# Section detection (Hybrid: LLM + Regex Fallback)
# ---------------------------------------------------------------------------
def _detect_sections_fallback(raw_text: str) -> tuple[list[dict], float]:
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
        
    extraction_ok = bool(raw_text.strip())
    section_types = {s["type"] for s in sections}
    section_coverage = len(section_types & {"experience", "education", "skills"}) / 3
    confidence = round((0.6 if extraction_ok else 0.1) + 0.3 * section_coverage, 3)
    return sections, confidence


def _chunk_text(text: str, max_chars: int = 4000, overlap: int = 500) -> list[tuple[str, int, int]]:
    if len(text) <= max_chars:
        return [(text, 0, len(text))]
        
    chunks = []
    start = 0
    while start < len(text):
        end = start + max_chars
        if end >= len(text):
            chunks.append((text[start:], start, len(text)))
            break
            
        split_point = text.rfind("\n\n", start, end)
        if split_point == -1 or split_point <= start + (max_chars // 2):
            split_point = text.rfind("\n", start, end)
            
        if split_point == -1 or split_point <= start + (max_chars // 2):
            split_point = end
            
        chunks.append((text[start:split_point].strip(), start, split_point))
        
        next_start = split_point - overlap
        if next_start <= start:
            next_start = split_point
        start = next_start
        
    return chunks

def _merge_intermediate_results(results: list[tuple[dict, int, int]]) -> dict:
    merged = {
        "experience": [],
        "education": [],
        "skills": [],
        "certifications": [],
        "projects": [],
        "summary": [],
        "contact_info": {}
    }
    
    exp_seen = {}
    for res, c_start, c_end in results:
        for exp in res.get("experience", []):
            key = (
                (exp.get("title") or "").lower().strip(),
                (exp.get("organization") or "").lower().strip(),
                (exp.get("start_date") or "").lower().strip(),
                (exp.get("end_date") or "").lower().strip()
            )
            if key not in exp_seen:
                exp["__source_start"] = c_start
                exp["__source_end"] = c_end
                exp_seen[key] = exp
            else:
                exp_seen[key]["__source_end"] = max(exp_seen[key].get("__source_end", c_end), c_end)
                existing_bullets = exp_seen[key].get("bullets", [])
                new_bullets = exp.get("bullets", [])
                for b in new_bullets:
                    if b not in existing_bullets:
                        existing_bullets.append(b)
                exp_seen[key]["bullets"] = existing_bullets
                
        for edu in res.get("education", []):
            merged["education"].append((edu, c_start, c_end))
        for skill in res.get("skills", []):
            merged["skills"].append((skill, c_start, c_end))
        for cert in res.get("certifications", []):
            merged["certifications"].append((cert, c_start, c_end))
        for proj in res.get("projects", []):
            merged["projects"].append((proj, c_start, c_end))
            
        summ = res.get("summary", "")
        if summ and isinstance(summ, str):
            merged["summary"].append((summ, c_start, c_end))
            
        if not merged["contact_info"] and res.get("contact_info"):
            merged["contact_info"] = res.get("contact_info")

    merged["experience"] = list(exp_seen.values())
    
    # deduplicate simple lists while preserving first seen bounds
    def _dedup_list(items):
        seen = {}
        for text, start, end in items:
            if text not in seen:
                seen[text] = (text, start, end)
        return list(seen.values())

    merged["skills"] = _dedup_list(merged["skills"])
    merged["education"] = _dedup_list(merged["education"])
    merged["certifications"] = _dedup_list(merged["certifications"])
    merged["projects"] = _dedup_list(merged["projects"])
    
    # join summary text, span from first to last
    if merged["summary"]:
        merged_summ_text = "\n".join([s[0] for s in merged["summary"]]).strip()
        min_start = min(s[1] for s in merged["summary"])
        max_end = max(s[2] for s in merged["summary"])
        merged["summary"] = [(merged_summ_text, min_start, max_end)]
    
    return merged

def _map_to_final_schema(merged: dict, raw_text: str) -> tuple[list[dict], float, dict, list[dict]]:
    sections = []
    span_counter = 0
    
    def _create_span(start: int, end: int, search_texts: list[str] = None) -> dict:
        nonlocal span_counter
        span_id = f"span-{span_counter}"
        span_counter += 1
        
        if start < 0 or start >= len(raw_text) or end <= start or end > len(raw_text):
            return {"span_id": span_id, "start": 0, "end": 0, "text": ""}
            
        ref_start = start
        ref_end = end
        
        if search_texts:
            chunk_text = raw_text[start:end]
            found_start = -1
            for text in search_texts:
                if not text: continue
                idx = chunk_text.find(text)
                if idx != -1 and (found_start == -1 or idx < found_start):
                    found_start = idx
            if found_start != -1:
                ref_start = start + found_start
                
            if len(search_texts) > 1 and search_texts[-1]:
                idx = chunk_text.rfind(search_texts[-1])
                if idx != -1:
                    ref_end = start + idx + len(search_texts[-1])
                    
            if ref_end <= ref_start:
                ref_start, ref_end = start, end 
                
        text = raw_text[ref_start:ref_end]
        return {"span_id": span_id, "start": ref_start, "end": ref_end, "text": text}
        
    if merged.get("experience"):
        entries = []
        for i, exp in enumerate(merged["experience"]):
            text_repr = f"{exp.get('title')} at {exp.get('organization')}\n{exp.get('start_date')} - {exp.get('end_date')}"
            for b in exp.get("bullets", []):
                text_repr += f"\n- {b}"
                
            start = exp.get("__source_start", 0)
            end = exp.get("__source_end", len(raw_text))
            
            search_terms = [exp.get("title") or "", exp.get("organization") or ""]
            if exp.get("bullets"):
                search_terms.append(exp.get("bullets")[-1])
                
            entries.append({
                "entry_id": f"exp-{i}",
                "text": text_repr.strip(),
                "title": exp.get("title") or "",
                "organization": exp.get("organization") or "",
                "start_date": exp.get("start_date") or "",
                "end_date": exp.get("end_date") or "",
                "bullets": exp.get("bullets") or [],
                "source_span": _create_span(start, end, search_terms)
            })
        sections.append({"type": "experience", "entries": entries})

    if merged.get("education"):
        entries = []
        for i, (text_repr, start, end) in enumerate(merged["education"]):
            entries.append({
                "entry_id": f"edu-{i}",
                "text": str(text_repr),
                "source_span": _create_span(start, end, [str(text_repr)])
            })
        sections.append({"type": "education", "entries": entries})
        
    if merged.get("projects"):
        entries = []
        for i, (text_repr, start, end) in enumerate(merged["projects"]):
            entries.append({
                "entry_id": f"proj-{i}",
                "text": str(text_repr),
                "source_span": _create_span(start, end, [str(text_repr)])
            })
        sections.append({"type": "projects", "entries": entries})

    if merged.get("certifications"):
        entries = []
        for i, (text_repr, start, end) in enumerate(merged["certifications"]):
            entries.append({
                "entry_id": f"cert-{i}",
                "text": str(text_repr),
                "source_span": _create_span(start, end, [str(text_repr)])
            })
        sections.append({"type": "certifications", "entries": entries})
        
    if merged.get("skills"):
        entries = []
        text_repr = ", ".join([s[0] for s in merged["skills"]])
        start = min(s[1] for s in merged["skills"]) if merged["skills"] else 0
        end = max(s[2] for s in merged["skills"]) if merged["skills"] else len(raw_text)
        entries.append({
            "entry_id": "skills-0",
            "text": text_repr,
            "source_span": _create_span(start, end)
        })
        sections.append({"type": "skills", "entries": entries})
        
    if merged.get("summary"):
        summ_text, start, end = merged["summary"][0]
        entries = [{
            "entry_id": "summary-0",
            "text": summ_text,
            "source_span": _create_span(start, end, [summ_text[:50]])
        }]
        sections.append({"type": "summary", "entries": entries})

    skills_inventory = []
    for i, (skill, start, end) in enumerate(merged.get("skills", [])):
        skills_inventory.append({
            "name": skill,
            "source_section": "skills",
            "source_span": _create_span(start, end, [skill])
        })
        
    contact_info = merged.get("contact_info")
    if not isinstance(contact_info, dict):
        contact_info = {}
    
    # Calculate confidence based on extracted sections
    extraction_ok = bool(raw_text.strip())
    section_types = {s["type"] for s in sections}
    section_coverage = len(section_types & {"experience", "education", "skills"}) / 3
    confidence = round((0.6 if extraction_ok else 0.1) + 0.3 * section_coverage, 3)

    return sections, confidence, contact_info, skills_inventory


def _detect_sections(raw_text: str) -> tuple[list[dict], float, dict, list[dict]]:
    """
    Parse raw text into structured sections using chunked LLM extraction and deterministic merge.
    Returns (sections, parse_confidence, contact_info, skills_inventory).
    If LLM fails or is disabled, falls back to legacy regex safely.
    """
    import os
    import json
    import time
    
    extra = getattr(settings, "model_extra", {}) if settings is not None else {}
    api_key = os.environ.get("GROQ_API_KEY") or (extra.get("groq_api_key") if isinstance(extra, dict) else None)
    model_name = os.environ.get("GROQ_MODEL") or (extra.get("groq_model") if isinstance(extra, dict) else None) or "llama-3.3-70b-versatile"
    
    if not api_key or api_key == "your-groq-api-key-here":
        sections, conf = _detect_sections_fallback(raw_text)
        return sections, conf, {}, []

    chunks = _chunk_text(raw_text)
    
    intermediate_schema = {
        "type": "object",
        "properties": {
            "experience": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "organization": {"type": "string"},
                        "start_date": {"type": "string"},
                        "end_date": {"type": "string"},
                        "bullets": {"type": "array", "items": {"type": "string"}}
                    }
                }
            },
            "education": {"type": "array", "items": {"type": "string"}},
            "skills": {"type": "array", "items": {"type": "string"}},
            "certifications": {"type": "array", "items": {"type": "string"}},
            "projects": {"type": "array", "items": {"type": "string"}},
            "summary": {"type": "string"},
            "contact_info": {
                "type": "object",
                "properties": {
                    "full_name": {"type": "string"},
                    "email": {"type": "string"},
                    "phone": {"type": "string"},
                    "location": {"type": "string"},
                    "links": {"type": "array", "items": {"type": "string"}}
                }
            }
        }
    }
    
    results = []
    all_failed = True
    
    try:
        import httpx
        from groq import Groq
        
        client = Groq(
            api_key=api_key, 
            http_client=httpx.Client(verify=False)
        )
        
        for i, (chunk, c_start, c_end) in enumerate(chunks):
            prompt = f"""
Extract structured information from the following resume text chunk. Output valid JSON matching the schema.
Schema:
{json.dumps(intermediate_schema)}

IMPORTANT INSTRUCTIONS:
- Extract ALL experience entries. Do not omit any jobs, no matter how many there are.
- Identify actual employment entries.
- Preserve the employer/organization and title.
- Extract start/end dates when present. Represent current employment according to existing text (e.g. 'Present').
- Preserve meaningful bullets. Do NOT convert experience into total years.
- Only extract information present in this chunk. Do not hallucinate.
- If information is not in this chunk, leave it empty.

Resume Chunk {i+1}/{len(chunks)}:
\"\"\"{chunk}\"\"\"
"""
            success = False
            for attempt in range(2): # Max 2 attempts per chunk
                try:
                    kwargs = {
                        "messages": [{"role": "user", "content": prompt}],
                        "model": model_name,
                        "temperature": 0.0
                    }
                    if attempt == 0:
                        kwargs["response_format"] = {"type": "json_object"}
                    else:
                        prompt += "\nOutput ONLY valid JSON. Do not include markdown blocks or any preamble."
                        kwargs["messages"] = [{"role": "user", "content": prompt}]
                        
                    response = client.chat.completions.create(**kwargs)
                    content = response.choices[0].message.content
                    
                    if attempt == 1:
                        import re
                        match = re.search(r'```json(.*?)```', content, re.DOTALL)
                        if match:
                            content = match.group(1).strip()
                        else:
                            start_idx = content.find('{')
                            end_idx = content.rfind('}')
                            if start_idx != -1 and end_idx != -1:
                                content = content[start_idx:end_idx+1]
                                
                    # Attempt to parse to validate it's JSON
                    json.loads(content)
                    results.append((content, c_start, c_end))
                    success = True
                    break
                except Exception as e:
                    print(f"LLM parsing error for chunk {i+1} attempt {attempt+1}:", e)
                    time.sleep(1)
            
            if not success:
                # To prevent returning incomplete/partial resume silently,
                # any single chunk failure causes the whole document to fallback.
                all_failed = True
                break
        else:
            # Only execute if the for-loop didn't break (i.e. all chunks succeeded)
            all_failed = False

    except Exception as e:
        print("LLM parsing setup error:", e)
        
    if all_failed:
        sections, conf = _detect_sections_fallback(raw_text)
        return sections, conf, {}, []

    parsed_results = []
    for r, start, end in results:
        try:
            parsed = json.loads(r)
            parsed_results.append((parsed, start, end))
        except Exception:
            pass

    merged = _merge_intermediate_results(parsed_results)
    return _map_to_final_schema(merged, raw_text)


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
    
    if not raw_text.strip():
        parse_confidence = 0.1
        sections = [{"type": "summary", "entries": [{"entry_id": "summary-0", "text": "[No text extracted; manual review required]", "source_span": {"span_id": "span-0", "start": 0, "end": 43, "text": "[No text extracted; manual review required]"}}]}]
        contact_info = {}
        skills_inventory = []
        text = "[No text extracted; manual review required]"
    else:
        text = raw_text
        sections, parse_confidence, contact_info, skills_inventory = _detect_sections(text)

    # --- Offline Fallback Extraction ---
    if contact_info is None or skills_inventory is None:
        rule_data = _extract_entities_rule_based(text)
        nlp_data = _extract_entities_nlp(text)
        raw_skills = _extract_skills(text)
        
        contact_info = {
            "full_name": nlp_data.get("name"),
            "email": rule_data.get("email"),
            "phone": rule_data.get("phone"),
            "location": nlp_data.get("location"),
            "links": rule_data.get("social_profiles", {}).get("urls", [])
        }
        
        skills_inventory = []
        for i, skill in enumerate(raw_skills):
            skills_inventory.append({
                "name": skill,
                "source_section": "summary",
                "source_span": {"span_id": f"fb-skill-{i}", "start": 0, "end": len(skill), "text": skill}
            })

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

    # Ensure empty strings for missing contact info fields to satisfy schema expectations if needed,
    # though optional fields can just be omitted. The schema actually permits omission.
    payload = {
        "schema_version": "1.0.0",
        "resume_id": str(resume_id),
        "sections": sections,
        "skills_inventory": skills_inventory,
        "contact_info": {k: v for k, v in contact_info.items() if v is not None},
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
