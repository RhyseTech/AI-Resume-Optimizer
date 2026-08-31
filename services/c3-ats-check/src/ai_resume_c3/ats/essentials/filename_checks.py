import re
from ai_resume_c3.ats.essentials.models import CheckResult

def check_filename(filename: str | None) -> list[CheckResult]:
    if not filename:
        return []
        
    name = filename.lower()
    
    # Unprofessional indicators
    unprofessional = re.compile(r"(final_final|untitled|document|copy|draft|v[0-9]{2,})")
    if unprofessional.search(name):
        return [CheckResult(
            "filename_professionalism", "ats_essentials", "fail", 0.0,
            f"Filename '{filename}' appears unprofessional or like a rough draft.", 
            "Rename to a professional format (e.g., Firstname_Lastname_Resume.pdf)."
        )]
        
    # Generic indicators
    if name in ["resume.pdf", "cv.pdf", "resume.docx", "cv.docx"]:
        return [CheckResult(
            "filename_professionalism", "ats_essentials", "warning", 0.0,
            f"Filename '{filename}' is too generic.", 
            "Include your name in the file name so recruiters can easily identify it."
        )]
        
    return [CheckResult(
        "filename_professionalism", "ats_essentials", "pass", 0.0,
        f"Filename '{filename}' looks professional.", ""
    )]
