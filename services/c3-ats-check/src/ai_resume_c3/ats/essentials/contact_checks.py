from ai_resume_c3.ats.essentials.models import CheckResult
import re

def check_contacts(native_entities: dict) -> list[CheckResult]:
    checks = []
    
    emails = native_entities.get("emails", [])
    phones = native_entities.get("phones", [])
    
    if emails:
        # Check professionalism of first email
        email = emails[0].lower()
        unprofessional_patterns = [r"sexy", r"cute", r"hot", r"crazy", r"boy", r"girl", r"player", r"boss", r"babe"]
        is_unprofessional = any(re.search(p, email) for p in unprofessional_patterns)
        
        if is_unprofessional:
            checks.append(CheckResult(
                "email_contact", "ats_essentials", "warning", 0.0,
                f"Email address '{email}' appears unprofessional.", 
                "Use a professional email containing your first and last name."
            ))
        else:
            checks.append(CheckResult(
                "email_contact", "ats_essentials", "pass", 0.0,
                "Professional email address detected.", ""
            ))
    else:
        checks.append(CheckResult(
            "email_contact", "ats_essentials", "fail", 0.0,
            "No valid email address detected.", 
            "Include your email address clearly at the top of your resume."
        ))
        
    if phones:
        checks.append(CheckResult(
            "phone_contact", "ats_essentials", "pass", 0.0,
            "Phone number detected.", ""
        ))
    else:
        checks.append(CheckResult(
            "phone_contact", "ats_essentials", "fail", 0.0,
            "No valid phone number detected.", 
            "Include your phone number clearly at the top of your resume."
        ))
        
    return checks
