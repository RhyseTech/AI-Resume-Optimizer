from ai_resume_c3.document_model import ExtractedDocument
from ai_resume_c3.ats.essentials.models import CheckResult, EssentialsReport

from ai_resume_c3.ats.essentials.file_checks import check_file_integrity
from ai_resume_c3.ats.essentials.filename_checks import check_filename
from ai_resume_c3.ats.essentials.layout_checks import check_layout
from ai_resume_c3.ats.essentials.header_footer_checks import check_headers_footers
from ai_resume_c3.ats.essentials.contact_checks import check_contacts
from ai_resume_c3.ats.essentials.link_checks import check_links
from ai_resume_c3.ats.essentials.section_checks import check_sections
from ai_resume_c3.ats.essentials.date_checks import check_dates

def run_ats_essentials(
    raw_bytes: bytes, 
    filename: str | None, 
    doc: ExtractedDocument | None,
    native_sections: dict,
    native_entities: dict
) -> EssentialsReport:
    
    checks: list[CheckResult] = []
    
    # 1. File Integrity & Name (15 pts)
    file_chk = check_file_integrity(raw_bytes, filename)
    name_chk = check_filename(filename)
    checks.extend(file_chk)
    checks.extend(name_chk)
    
    # 2. Layout & Readability (25 pts)
    layout_chk = check_layout(doc)
    checks.extend(layout_chk)
    
    # 3. Contact Info (20 pts)
    contact_chk = check_contacts(native_entities)
    checks.extend(contact_chk)
    
    # 4. Section Headings & Order (20 pts)
    section_chk = check_sections(native_sections, doc)
    checks.extend(section_chk)
    
    # 5. Dates & Links (20 pts)
    date_chk = check_dates(native_entities)
    link_chk = check_links(native_entities)
    hf_chk = check_headers_footers(doc, native_entities)
    checks.extend(date_chk)
    checks.extend(link_chk)
    checks.extend(hf_chk)
    
    # Calculate Score
    score = 100.0
    
    # Weight penalties based on check categories and status
    # File integrity (15 max penalty)
    file_pen = 0.0
    for c in file_chk + name_chk:
        if c.status == "fail": file_pen += 15.0
        elif c.status == "warning": file_pen += 5.0
    score -= min(15.0, file_pen)
    
    # Layout (25 max penalty)
    layout_pen = 0.0
    for c in layout_chk:
        if c.status == "fail": layout_pen += 25.0
        elif c.status == "warning": layout_pen += 10.0
    score -= min(25.0, layout_pen)
    
    # Contact (20 max penalty)
    contact_pen = 0.0
    for c in contact_chk:
        if c.status == "fail": contact_pen += 15.0
        elif c.status == "warning": contact_pen += 5.0
    score -= min(20.0, contact_pen)
    
    # Sections (20 max penalty)
    sec_pen = 0.0
    for c in section_chk:
        if c.status == "fail": sec_pen += 15.0
        elif c.status == "warning": sec_pen += 5.0
    score -= min(20.0, sec_pen)
    
    # Dates/Links (20 max penalty)
    misc_pen = 0.0
    for c in date_chk + link_chk + hf_chk:
        if c.status == "fail": misc_pen += 10.0
        elif c.status == "warning": misc_pen += 5.0
    score -= min(20.0, misc_pen)
    
    score = max(0.0, score)
    
    passed = sum(1 for c in checks if c.status == "pass")
    warnings = sum(1 for c in checks if c.status == "warning")
    failed = sum(1 for c in checks if c.status == "fail")
    
    return EssentialsReport(
        score=score,
        passed=passed,
        warnings=warnings,
        failed=failed,
        checks=checks
    )
