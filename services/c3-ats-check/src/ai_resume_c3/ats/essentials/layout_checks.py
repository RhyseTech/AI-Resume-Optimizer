from ai_resume_c3.document_model import ExtractedDocument
from ai_resume_c3.ats.essentials.models import CheckResult

def check_layout(doc: ExtractedDocument | None) -> list[CheckResult]:
    checks = []
    if not doc:
        return checks
        
    layout = doc.layout
    
    # 1. Columns
    if layout.layout_type in ["two_column", "sidebar", "multi_column"]:
        if layout.reading_order_risk == "high":
            checks.append(CheckResult(
                "multi_column", "ats_essentials", "fail", 0.0,
                f"Document has a {layout.layout_type} layout that severely breaks extraction reading order.",
                "Switch to a standard single-column layout."
            ))
        else:
            checks.append(CheckResult(
                "multi_column", "ats_essentials", "warning", 0.0,
                f"Document uses a {layout.layout_type} layout. This extracts reasonably well, but can still cause issues in strict ATS.",
                "If applying to highly traditional enterprise companies, consider a single-column version."
            ))
    else:
        checks.append(CheckResult(
            "multi_column", "ats_essentials", "pass", 0.0,
            "Standard single-column layout detected.", ""
        ))
        
    # 2. Tables
    if layout.tables_present:
        if layout.table_risk == "high":
            checks.append(CheckResult(
                "tables", "ats_essentials", "fail", 0.0,
                "Complex content-bearing tables detected with high extraction risk.",
                "Remove tables. Use tabs and spaces for alignment."
            ))
        elif layout.table_risk == "medium":
            checks.append(CheckResult(
                "tables", "ats_essentials", "warning", 0.0,
                "Tables detected. They appear to be extracting linearly, but still pose a moderate ATS risk.",
                "Minimize table usage to ensure perfect compatibility."
            ))
        else:
            checks.append(CheckResult(
                "tables", "ats_essentials", "pass", 0.0,
                "Tables detected but they appear purely decorative/alignment-based and do not trap content.", ""
            ))
    else:
        checks.append(CheckResult(
            "tables", "ats_essentials", "pass", 0.0,
            "No tables detected.", ""
        ))
        
    # 3. Images
    if layout.image_only:
        checks.append(CheckResult(
            "images", "ats_essentials", "fail", 0.0,
            "Document consists entirely of images with no readable text.",
            "Export the resume as a text-based PDF rather than an image or scan."
        ))
    elif layout.images_present:
        checks.append(CheckResult(
            "images", "ats_essentials", "warning", 0.0,
            "Graphics/Images detected. Text inside images cannot be read by an ATS.",
            "Ensure no critical text (e.g. contact info) is only stored inside a graphic."
        ))
    else:
        checks.append(CheckResult(
            "images", "ats_essentials", "pass", 0.0,
            "No images detected.", ""
        ))
        
    # 4. Fonts
    if layout.non_standard_fonts:
        checks.append(CheckResult(
            "fonts", "ats_essentials", "warning", 0.0,
            "Unusual or non-standard fonts detected. This can sometimes cause character mapping extraction failures.",
            "Stick to standard ATS-safe fonts (Arial, Calibri, Times New Roman, Garamond)."
        ))
    else:
        checks.append(CheckResult(
            "fonts", "ats_essentials", "pass", 0.0,
            "Standard fonts detected.", ""
        ))
        
    return checks
