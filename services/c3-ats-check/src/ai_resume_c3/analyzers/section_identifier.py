import re
from ai_resume_c3.document_model import ExtractedDocument

def identify_sections(doc: ExtractedDocument) -> dict[str, list[str]]:
    # Simple regex based section identification on raw block text
    # Returns a dict of standard_name -> [list of raw headers matched]
    sections_found = {
        "experience": [],
        "education": [],
        "skills": [],
        "summary": []
    }
    
    # Common headers
    patterns = {
        "experience": re.compile(r"^(experience|work experience|professional experience|employment|work history|career history)\b", re.I),
        "education": re.compile(r"^(education|academic background|qualifications)\b", re.I),
        "skills": re.compile(r"^(skills|technical skills|core skills|competencies|technologies)\b", re.I),
        "summary": re.compile(r"^(summary|professional summary|profile|objective|career summary)\b", re.I)
    }
    
    # We look at block text. If a block starts with a heading or is very short and matches a heading.
    for block in doc.blocks:
        # Get first line of block
        first_line = block.lines[0].text.strip() if block.lines else block.text.strip()
        
        # Check patterns
        for sec, pat in patterns.items():
            if pat.match(first_line):
                sections_found[sec].append(first_line)
                
    # Also fallback to full raw text search for inline sections if blocks failed
    for sec, pat in patterns.items():
        if not sections_found[sec]:
            # find all lines in raw text
            for line in doc.raw_text.split("\n"):
                line = line.strip()
                if len(line) < 50 and pat.match(line):
                    sections_found[sec].append(line)
                    
    return sections_found
