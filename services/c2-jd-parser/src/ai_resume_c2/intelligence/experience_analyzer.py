import re
from typing import Optional, Tuple

def extract_global_experience(raw_text: str) -> Optional[Tuple[float, str]]:
    text_lower = raw_text.lower()
    
    # Matches "5+ years", "3 to 5 years", "minimum 5 years", "5-7 years of experience"
    # It avoids matching "5 years of Python" directly here by checking context if possible, 
    # but global extraction just grabs the first prominent one unless we see a specific skill right next to it.
    
    pattern = re.compile(r"(?:minimum|at least)?\s*(\d+)\s*(?:-|to)?\s*(\d+)?\s*\+?\s*years?(?:\s+of)?(?:\s+(?:professional|industry|relevant))?\s*experience", re.I)
    
    # We look through the first few paragraphs first for the global requirement
    for line in raw_text.splitlines()[:15]:
        m = pattern.search(line)
        if m:
            try:
                val = float(m.group(1))
                return val, line.strip()
            except ValueError:
                pass
                
    m = pattern.search(raw_text)
    if m:
        try:
            val = float(m.group(1))
            return val, m.group(0).strip()
        except ValueError:
            pass
            
    return None

def extract_skill_experience(text: str, skill_name: str) -> Optional[float]:
    # Look for "5+ years of Python" or "Python: 5 years"
    
    # 1. Lookahead: "5 years of [skill]"
    pattern1 = re.compile(rf"(\d+)\s*(?:-|to)?\s*(?:\d+)?\s*\+?\s*years?(?:\s+of)?(?:\s+experience\s+with)?\s+{re.escape(skill_name)}", re.I)
    m1 = pattern1.search(text)
    if m1:
        return float(m1.group(1))
        
    # 2. Lookbehind: "[skill] (5+ years)" or "[skill] experience 5 years"
    pattern2 = re.compile(rf"{re.escape(skill_name)}.*?(?:(?:for|at least|minimum)\s+)?(\d+)\s*(?:-|to)?\s*(?:\d+)?\s*\+?\s*years?", re.I)
    
    # only within a short distance
    m2 = pattern2.search(text)
    if m2:
        # Check distance
        start = m2.start()
        end = m2.end(1)
        if (end - start) < 50: # reasonably close
            return float(m2.group(1))
            
    return None
