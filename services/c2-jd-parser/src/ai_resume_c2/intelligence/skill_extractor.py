import re
import uuid
from typing import Literal
from ai_resume_c2.models import SkillRequirement
from ai_resume_ontology import get_engine

def get_category(skill_name: str) -> str:
    engine = get_engine()
    res = engine.normalize_term(skill_name)
    if res.skill_id != "unknown" and res.skill_id != "ambiguous":
        node = engine.nodes.get(res.skill_id)
        return node.category if node else "unknown"
    return "unknown"

def classify_requirement(line: str, section: str) -> Literal["required", "preferred", "contextual"]:
    line_lower = line.lower()
    
    # 1. Check explicit contextual
    if re.search(r"\b(exposure to|familiarity with|awareness of|helpful to have)\b", line_lower):
        return "contextual"
        
    # 2. Check explicit preferred
    if re.search(r"\b(preferred|nice to have|plus|bonus|desired)\b", line_lower):
        return "preferred"
        
    # 3. Check explicit required
    if re.search(r"\b(required|must have|mandatory|essential|minimum)\b", line_lower):
        return "required"
        
    # 4. Fallback to section header
    if section == "preferred":
        return "preferred"
        
    return "required"

def is_negated(line: str, skill_name: str) -> bool:
    # Look for "X is not required" or "Without X"
    line_lower = line.lower()
    skill_lower = skill_name.lower()
    
    # "X is not required", "not necessary"
    neg_pattern1 = re.compile(rf"{re.escape(skill_lower)}.*?is not (?:required|necessary|mandatory)", re.I)
    if neg_pattern1.search(line_lower):
        return True
        
    # "without X"
    if re.search(rf"\bwithout\b.*?\b{re.escape(skill_lower)}\b", line_lower):
        return True
        
    # "don't require X", "not require X"
    neg_pattern2 = re.compile(rf"(?:don'?t\s+require|not\s+require|no\s+need\s+for|not\s+expecting).*?{re.escape(skill_lower)}", re.I)
    if neg_pattern2.search(line_lower):
        return True
        
    return False

def extract_skills_from_line(line: str, section: str, broad: bool = True) -> list[SkillRequirement]:
    skills = []
    
    # Very similar logic to original `_extract_raw_skills`, but with Intelligence
    # strict_pattern MUST be case-sensitive so \b[A-Z]{2,}\b works correctly
    strict_pattern = re.compile(r'\b[a-zA-Z0-9]+(?:[\.\-\/][a-zA-Z0-9]+)+\b|C\+\+|C#|\.NET|\b[A-Z]{2,}\b')
    
    # Build explicit ontology words pattern
    engine = get_engine()
    all_terms = []
    for node in engine.nodes.values():
        all_terms.append(node.canonical_name)
        all_terms.extend(node.aliases)
        
    ontology_pattern = re.compile(r'\b(' + "|".join([re.escape(t) for t in all_terms]) + r')\b', re.I)
    
    stop_words = {"the", "and", "or", "to", "of", "a", "an", "in", "with", "for", "is", "are", "on", "at"} # truncated for space
    
    # Extract terms
    found_terms = []
    
    # Handle AND/OR groups
    group_type = "none"
    if re.search(r"\b(and)\b", line, re.I):
        group_type = "AND"
    elif re.search(r"\b(or)\b", line, re.I):
        group_type = "OR"
        
    for match in strict_pattern.finditer(line):
        term = match.group().strip()
        term = re.sub(r'[\.\;\,]+$', '', term)
        if term.lower() not in stop_words and len(term) >= 2 and not is_negated(line, term):
            found_terms.append(term)
            
    for match in ontology_pattern.finditer(line):
        term = match.group().strip()
        term = re.sub(r'[\.\;\,]+$', '', term)
        if term.lower() not in stop_words and len(term) >= 2 and not is_negated(line, term):
            found_terms.append(term)
        
    # Create models
    # Dedupe terms
    seen = set()
    unique_terms = []
    for t in found_terms:
        if t.lower() not in seen:
            seen.add(t.lower())
            unique_terms.append(t)
            
    req_level = classify_requirement(line, section)
    
    for t in unique_terms:
        # Avoid creating groups of size 1
        gt = group_type if len(unique_terms) > 1 else "none"
        
        # Check conditionals
        cond = None
        if "if" in line.lower() or "for" in line.lower() or "when" in line.lower():
            cond = line # keep raw line as condition for now
            
        skills.append(SkillRequirement(
            name=t,
            requirement=req_level,
            category=get_category(t),
            evidence=line,
            source_span_id=f"jd-span-{uuid.uuid4().hex[:8]}",
            group_type=gt,
            group_members=[x for x in unique_terms if x != t] if gt != "none" else [],
            condition=cond
        ))
        
    return skills
