from ai_resume_c3.ats.essentials.models import CheckResult
import re

def check_links(native_entities: dict) -> list[CheckResult]:
    checks = []
    
    links = native_entities.get("links", [])
    
    if not links:
        checks.append(CheckResult(
            "links", "ats_essentials", "warning", 0.0,
            "No LinkedIn or portfolio URLs detected.", 
            "Include your LinkedIn URL."
        ))
        return checks
        
    # Check for obvious placeholders
    placeholder_patterns = [
        r"example\.com", r"yourwebsite\.com", r"linkedin\.com/in/yourname", 
        r"github\.com/username", r"linkedin\.com/in/username"
    ]
    
    placeholders_found = []
    for link in links:
        if any(re.search(p, link, re.I) for p in placeholder_patterns):
            placeholders_found.append(link)
            
    if placeholders_found:
        checks.append(CheckResult(
            "links", "ats_essentials", "fail", 0.0,
            f"Placeholder URL detected: {placeholders_found[0]}", 
            "Replace the placeholder with your actual URL."
        ))
    else:
        checks.append(CheckResult(
            "links", "ats_essentials", "pass", 0.0,
            "Valid links detected.", ""
        ))
        
    return checks
