import re
from typing import Literal
from ai_resume_c2.models import EducationRequirement, CertificationRequirement

def extract_education(raw_text: str) -> list[EducationRequirement]:
    education = []
    
    # Matches "Bachelor's degree in Computer Science", "Master's degree", "B.S."
    degree_patterns = {
        "bachelor": r"\b(bachelor'?s?|b\.?s\.?|b\.?a\.?|b\.?e\.?|b\.?tech\.?)\b",
        "master": r"\b(master'?s?|m\.?s\.?|m\.?a\.?|m\.?e\.?|m\.?tech\.?|mba)\b",
        "phd": r"\b(ph\.?d\.?|doctorate)\b"
    }
    
    # Modified to enforce capturing after 'in' or 'in the field of'
    field_pattern = r"\bin\s+([A-Za-z\s]+(?:engineering|science|math|related field|business|management))"
    
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    
    for line in lines:
        line_lower = line.lower()
        req_level = "required"
        if re.search(r"\b(preferred|nice to have|plus|bonus)\b", line_lower):
            req_level = "preferred"
            
        for deg, pat in degree_patterns.items():
            if re.search(pat, line_lower):
                # Try to find field
                field = None
                m_field = re.search(field_pattern, line_lower)
                if m_field:
                    field = m_field.group(1).strip()
                    
                education.append(EducationRequirement(
                    degree_level=deg,
                    field=field,
                    requirement=req_level,
                    evidence=line
                ))
                break # Just extract one degree per line
                
    return education

def extract_certifications(raw_text: str) -> list[CertificationRequirement]:
    certs = []
    
    # Common certifications
    cert_list = [
        "AWS Certified Solutions Architect",
        "AWS Certified Developer",
        "CISSP",
        "PMP",
        "Databricks certification",
        "GCP Professional Cloud Architect",
        "Azure Solutions Architect",
        "Cisco Certified",
        "CCNA"
    ]
    
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    
    for line in lines:
        line_lower = line.lower()
        req_level = "required"
        if re.search(r"\b(preferred|nice to have|plus|bonus)\b", line_lower):
            req_level = "preferred"
            
        for c in cert_list:
            if c.lower() in line_lower:
                certs.append(CertificationRequirement(
                    name=c,
                    requirement=req_level,
                    evidence=line
                ))
                
    return certs
