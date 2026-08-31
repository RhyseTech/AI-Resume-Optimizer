import re
from ai_resume_c2.models import JDRequirementModel, TitleRequirement, ExperienceRequirement, Conflict
from ai_resume_c2.intelligence.section_analyzer import analyze_sections
from ai_resume_c2.intelligence.experience_analyzer import extract_global_experience, extract_skill_experience
from ai_resume_c2.intelligence.skill_extractor import extract_skills_from_line
from ai_resume_c2.intelligence.education_analyzer import extract_education, extract_certifications
from ai_resume_c2.intelligence.responsibility_extractor import extract_responsibilities_and_soft_skills
from ai_resume_c2.app.main import _rule_extract_basic, TITLE_HINTS

def _extract_title(raw_text: str) -> TitleRequirement:
    rule_data = _rule_extract_basic(raw_text)
    title_raw = rule_data.get("title", "Untitled role")
    
    title_lower = title_raw.lower()
    norm = title_lower
    for hint in TITLE_HINTS:
        if hint in title_lower:
            norm = hint
            break
            
    seniority = None
    if re.search(r"\b(senior|lead|staff|principal|manager|director|architect|jr|junior|mid-level)\b", title_lower):
        m = re.search(r"\b(senior|lead|staff|principal|manager|director|architect|jr|junior|mid-level)\b", title_lower)
        seniority = m.group(1)
        
    return TitleRequirement(
        raw=title_raw,
        normalized=norm,
        seniority=seniority
    )

def _dedupe_and_resolve_skills(raw_skills: list, conflicts_out: list):
    merged = {}
    for sk in raw_skills:
        key = sk.name.lower()
        if key not in merged:
            merged[key] = sk
        else:
            existing = merged[key]
            existing.occurrence_count += 1
            # Resolve conflicts: Required beats Preferred beats Contextual
            ranks = {"required": 3, "preferred": 2, "contextual": 1}
            er = ranks[existing.requirement]
            nr = ranks[sk.requirement]
            
            if er != nr:
                conflicts_out.append(Conflict(
                    description=f"Contradictory requirement levels for '{sk.name}' ({existing.requirement} vs {sk.requirement}).",
                    evidence=[existing.evidence, sk.evidence]
                ))
                if nr > er:
                    existing.requirement = sk.requirement
                    existing.evidence = sk.evidence # Update evidence to strongest
                    
            if not existing.minimum_years and sk.minimum_years:
                existing.minimum_years = sk.minimum_years
                
    return list(merged.values())

def run_jd_intelligence(raw_text: str) -> JDRequirementModel:
    sections = analyze_sections(raw_text)
    
    title = _extract_title(raw_text)
    
    # Global Experience
    exp_reqs = []
    global_exp = extract_global_experience(raw_text)
    if global_exp:
        exp_reqs.append(ExperienceRequirement(years=global_exp[0], evidence=global_exp[1]))
        
    # Skills
    raw_skills = []
    # Process sections for skills
    for sec_name, lines in sections.items():
        for line in lines:
            extracted = extract_skills_from_line(line, sec_name)
            for sk in extracted:
                # Check for specific skill experience
                sk_exp = extract_skill_experience(line, sk.name)
                if sk_exp:
                    sk.minimum_years = sk_exp
            raw_skills.extend(extracted)
            
    conflicts = []
    merged_skills = _dedupe_and_resolve_skills(raw_skills, conflicts)
    
    req_skills = [s for s in merged_skills if s.requirement == "required"]
    pref_skills = [s for s in merged_skills if s.requirement == "preferred"]
    ctx_skills = [s for s in merged_skills if s.requirement == "contextual"]
    
    # Education & Certs
    edu = extract_education(raw_text)
    certs = extract_certifications(raw_text)
    
    # Responsibilities & Soft Skills
    resps = []
    softs = []
    for sec_name in ["responsibilities", "about", "qualifications"]:
        r, s = extract_responsibilities_and_soft_skills(sections.get(sec_name, []), sec_name)
        resps.extend(r)
        softs.extend(s)
        
    # Domains (Basic)
    domains = []
    for d in ["healthcare", "banking", "fintech", "retail", "e-commerce", "insurance", "telecommunications"]:
        if d in raw_text.lower():
            domains.append(d)
            
    # Quality Checks
    issues = []
    if title.raw == "Untitled role": issues.append("Missing job title.")
    if not req_skills: issues.append("No required technical skills extracted.")
    if not resps: issues.append("No responsibilities extracted.")
    score = 100 - (len(issues) * 20)
    
    return JDRequirementModel(
        job_title=title,
        experience_requirements=exp_reqs,
        required_skills=req_skills,
        preferred_skills=pref_skills,
        contextual_skills=ctx_skills,
        responsibilities=resps,
        soft_skills=softs,
        education=edu,
        certifications=certs,
        domains=domains,
        conflicts=conflicts,
        quality={"score": max(0, score), "issues": issues}
    )
