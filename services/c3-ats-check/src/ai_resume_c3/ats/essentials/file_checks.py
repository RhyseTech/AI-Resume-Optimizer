from ai_resume_c3.ats.essentials.models import CheckResult

def check_file_integrity(raw_bytes: bytes, filename: str | None) -> list[CheckResult]:
    checks = []
    
    if not raw_bytes:
        checks.append(CheckResult(
            "file_empty", "ats_essentials", "fail", 0.0, 
            "File is empty (0 bytes).", "Upload a valid resume document."
        ))
        return checks
        
    size_mb = len(raw_bytes) / (1024 * 1024)
    if size_mb > 10.0:
        checks.append(CheckResult(
            "file_size", "ats_essentials", "fail", 0.0,
            f"File is {size_mb:.1f}MB, exceeding typical ATS limit of 10MB.", "Compress the file or reduce image resolution."
        ))
    elif size_mb > 2.0:
        checks.append(CheckResult(
            "file_size", "ats_essentials", "warning", 0.0,
            f"File is {size_mb:.1f}MB. Files over 2MB can be rejected by older ATS systems.", "Compress the file to under 2MB."
        ))
    else:
        checks.append(CheckResult(
            "file_size", "ats_essentials", "pass", 0.0,
            f"File size ({size_mb:.2f}MB) is optimal.", ""
        ))
        
    # Signature Check
    is_pdf = raw_bytes.startswith(b"%PDF")
    is_docx = raw_bytes.startswith(b"PK\x03\x04")
    
    if not is_pdf and not is_docx:
        checks.append(CheckResult(
            "file_format", "ats_essentials", "fail", 0.0,
            "File signature is not a valid PDF or DOCX.", "Export resume as a standard PDF or Word Document."
        ))
    elif filename:
        ext = filename.lower().split('.')[-1]
        if is_pdf and ext != "pdf":
            checks.append(CheckResult(
                "file_extension_mismatch", "ats_essentials", "fail", 0.0,
                f"File is a PDF but has a .{ext} extension.", "Rename the file to end with .pdf"
            ))
        elif is_docx and ext not in ["docx", "doc"]:
            checks.append(CheckResult(
                "file_extension_mismatch", "ats_essentials", "fail", 0.0,
                f"File is a DOCX but has a .{ext} extension.", "Rename the file to end with .docx"
            ))
        else:
            checks.append(CheckResult(
                "file_format", "ats_essentials", "pass", 0.0,
                "Valid PDF/DOCX file signature detected.", ""
            ))
            
    return checks
