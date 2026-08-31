from ai_resume_c3.document_model import ExtractedDocument
from ai_resume_c3.ats.essentials.models import CheckResult
import re

def check_headers_footers(doc: ExtractedDocument | None, native_entities: dict) -> list[CheckResult]:
    checks = []
    if not doc:
        return checks
        
    if not doc.headers and not doc.footers:
        checks.append(CheckResult(
            "headers_footers", "ats_essentials", "pass", 0.0,
            "No problematic headers or footers detected.", ""
        ))
        return checks
        
    # We want to know if critical info (email, phone) is exclusively inside the header/footer
    email_in_main = False
    phone_in_main = False
    
    # We can check if any email in native_entities["emails"] is in raw_text blocks (excluding headers)
    # wait, doc.raw_text INCLUDES headers/footers in the DOCX extractor.
    # We should search doc.blocks (which is main body)
    
    main_body_text = "\n".join([b.text for b in doc.blocks])
    
    email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,7}\b"
    phone_pattern = r"\b(?:\+\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"
    
    main_emails = set(re.findall(email_pattern, main_body_text))
    main_phones = set(re.findall(phone_pattern, main_body_text))
    
    all_emails = set(native_entities.get("emails", []))
    all_phones = set(native_entities.get("phones", []))
    
    warnings = []
    if all_emails and not main_emails:
        warnings.append("Email address")
    if all_phones and not main_phones:
        warnings.append("Phone number")
        
    if warnings:
        warn_str = " and ".join(warnings)
        checks.append(CheckResult(
            "headers_footers", "ats_essentials", "warning", 0.0,
            f"{warn_str} found exclusively inside the document Header/Footer. ATS engines often fail to extract this metadata.",
            "Move all contact information into the main body of the document."
        ))
    else:
        # Decorative headers are fine
        checks.append(CheckResult(
            "headers_footers", "ats_essentials", "pass", 0.0,
            "Headers/Footers detected, but critical contact information is safely in the main body.", ""
        ))
        
    return checks
