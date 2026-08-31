import re
from ai_resume_c3.document_model import ExtractedDocument
from ai_resume_c3.ats.content.models import ExperienceBullet

def extract_experience_bullets(doc: ExtractedDocument | None) -> list[ExperienceBullet]:
    if not doc:
        return []
        
    bullets = []
    in_experience = False
    
    exp_pattern = re.compile(r"^(experience|work experience|professional experience|employment|work history|career history)\b", re.I)
    other_section = re.compile(r"^(education|skills|projects|certifications|summary|profile|objective)\b", re.I)
    
    # Very rudimentary section bounding box logic using text sequences
    # A real spatial implementation would use doc.blocks geometry.
    # For now, we rely on linear block ordering.
    
    for block in doc.blocks:
        first_line = block.lines[0].text.strip() if block.lines else block.text.strip()
        
        # Check if entering Experience section
        if exp_pattern.match(first_line) and len(first_line.split()) < 5:
            in_experience = True
            continue
            
        # Check if exiting to another section
        if in_experience and other_section.match(first_line) and len(first_line.split()) < 5:
            in_experience = False
            
        if in_experience:
            # We are in experience. Check if block is a bullet
            text = block.text.strip()
            # Often bullets start with standard bullet chars or are just blocks with decent length
            if len(text.split()) > 4:
                # Remove common bullet markers
                clean_text = re.sub(r"^[\u2022\-\*\xb7\u25e6\u2023\u25cf]\s*", "", text).strip()
                b = ExperienceBullet(
                    text=clean_text,
                    word_count=len(clean_text.split()),
                    character_count=len(clean_text)
                )
                bullets.append(b)
                
    return bullets
