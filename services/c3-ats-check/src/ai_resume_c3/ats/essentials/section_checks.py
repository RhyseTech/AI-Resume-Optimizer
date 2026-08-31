from ai_resume_c3.ats.essentials.models import CheckResult
from ai_resume_c3.document_model import ExtractedDocument

def check_sections(native_sections: dict, doc: ExtractedDocument | None) -> list[CheckResult]:
    checks = []
    
    has_exp = bool(native_sections.get("experience"))
    has_edu = bool(native_sections.get("education"))
    has_skills = bool(native_sections.get("skills"))
    
    missing = []
    if not has_exp: missing.append("Experience")
    if not has_edu: missing.append("Education")
    
    if missing:
        checks.append(CheckResult(
            "core_sections", "ats_essentials", "fail", 0.0,
            f"Missing core section headings: {', '.join(missing)}", 
            "Ensure standard headings like 'Work Experience' and 'Education' are used."
        ))
    else:
        checks.append(CheckResult(
            "core_sections", "ats_essentials", "pass", 0.0,
            "Core sections (Experience, Education) detected.", ""
        ))
        
    if not has_skills:
        checks.append(CheckResult(
            "skills_section", "ats_essentials", "warning", 0.0,
            "No 'Skills' section heading detected.", 
            "Adding a dedicated Skills section helps ATS keyword matching."
        ))
        
    # Fragmented section order
    # Example: If we see Experience -> Education -> Experience again natively
    # Wait, the native_sections dict just has a list of matched text, not their order.
    # We can determine order from doc.blocks if needed.
    
    if doc:
        order = []
        import re
        patterns = {
            "experience": re.compile(r"^(experience|work experience|professional experience|employment|work history|career history)\b", re.I),
            "education": re.compile(r"^(education|academic background|qualifications)\b", re.I),
            "skills": re.compile(r"^(skills|technical skills|core skills|competencies|technologies)\b", re.I),
            "summary": re.compile(r"^(summary|professional summary|profile|objective|career summary)\b", re.I)
        }
        
        for b in doc.blocks:
            first_line = b.lines[0].text.strip() if b.lines else b.text.strip()
            for k, p in patterns.items():
                if p.match(first_line):
                    order.append(k)
                    
        # Check for fragmentation (e.g., [exp, edu, exp])
        fragmented = False
        seen = set()
        last = None
        for sec in order:
            if sec != last:
                if sec in seen:
                    fragmented = True
                    break
                seen.add(sec)
            last = sec
            
        if fragmented:
            checks.append(CheckResult(
                "section_order", "ats_essentials", "warning", 0.0,
                "Section order appears fragmented (e.g., a section is split into multiple non-contiguous parts).", 
                "Group all related content under a single section heading."
            ))
        else:
            checks.append(CheckResult(
                "section_order", "ats_essentials", "pass", 0.0,
                "Logical section ordering detected.", ""
            ))
            
    return checks
