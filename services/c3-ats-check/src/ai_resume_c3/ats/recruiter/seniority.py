import re
from ai_resume_c3.ats.recruiter.models import SenioritySignals, DimensionScore, LeadershipScore

def _extract_title_seniority(title: str) -> str:
    title_lower = title.lower()
    if re.search(r"\b(principal|staff|architect|head|vp)\b", title_lower):
        return "principal"
    elif re.search(r"\b(director)\b", title_lower):
        return "director"
    elif re.search(r"\b(manager)\b", title_lower):
        return "manager"
    elif re.search(r"\b(lead)\b", title_lower):
        return "lead"
    elif re.search(r"\b(senior|sr)\b", title_lower):
        return "senior"
    elif re.search(r"\b(junior|jr|associate|intern)\b", title_lower):
        return "junior"
    elif re.search(r"\b(engineer|developer|data scientist|analyst)\b", title_lower):
        return "mid"
    return "unknown"

def evaluate_seniority(resume_json: dict, ownership: DimensionScore, leadership: LeadershipScore, impact_level: str) -> SenioritySignals:
    titles = []
    sections = resume_json.get("sections", [])
    if isinstance(sections, list):
        for sec in sections:
            if isinstance(sec, dict) and sec.get("type") == "experience":
                for entry in sec.get("entries", []):
                    if isinstance(entry, dict) and entry.get("title"):
                        titles.append(entry.get("title"))
                        
    title_level = "unknown"
    if titles:
        # Check most recent title
        title_level = _extract_title_seniority(titles[0])
        
    evidence_level = "junior"
    
    # Simple rule based engine for evidence
    is_strong_owner = ownership.level == "strong"
    has_leadership = leadership.level in ["moderate", "strong"]
    has_impact = impact_level in ["moderate", "strong"]
    
    if is_strong_owner and has_leadership and has_impact:
        evidence_level = "principal" # or lead
    elif is_strong_owner or (has_leadership and has_impact):
        evidence_level = "senior"
    elif impact_level != "none" or ownership.level != "none":
        evidence_level = "mid"
        
    # Check alignment
    levels_map = {"unknown": -1, "junior": 0, "mid": 1, "senior": 2, "lead": 3, "manager": 3, "principal": 4, "director": 4}
    t_val = levels_map.get(title_level, -1)
    e_val = levels_map.get(evidence_level, -1)
    
    alignment = "unclear"
    signals = []
    
    if t_val != -1 and e_val != -1:
        if t_val == e_val:
            alignment = "strong"
        elif abs(t_val - e_val) == 1:
            alignment = "moderate"
        else:
            alignment = "weak"
            
        if t_val > e_val and alignment == "weak":
            signals.append(f"Title ({title_level}) may be inflated compared to evidence ({evidence_level}).")
        elif e_val > t_val and alignment == "weak":
            signals.append(f"Evidence ({evidence_level}) is much stronger than title ({title_level}).")
            
    return SenioritySignals(
        title_level=title_level,
        evidence_level=evidence_level,
        alignment=alignment,
        signals=signals
    )
