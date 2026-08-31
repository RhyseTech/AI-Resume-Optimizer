import re
from ai_resume_c2.models import Responsibility, SoftSkill

def extract_responsibilities_and_soft_skills(raw_lines: list[str], section: str) -> tuple[list[Responsibility], list[SoftSkill]]:
    responsibilities = []
    soft_skills = []
    
    soft_skill_list = ["communication", "leadership", "stakeholder management", "collaboration", "mentoring", "problem solving", "teamwork", "cross-functional"]
    
    # Action verbs often found at start of responsibilities
    action_pattern = re.compile(r"^(design|develop|build|architect|lead|mentor|manage|collaborate|optimize|maintain|create|work)\b", re.I)
    
    for line in raw_lines:
        line_clean = re.sub(r"^[\-\*\•]\s*", "", line).strip()
        if not line_clean:
            continue
            
        line_lower = line_clean.lower()
        
        # Soft skills
        found_soft = False
        for s in soft_skill_list:
            if s in line_lower:
                req = "preferred" if "preferred" in section.lower() else "required"
                soft_skills.append(SoftSkill(
                    name=s,
                    requirement=req,
                    evidence=line_clean
                ))
                found_soft = True
                
        # Responsibilities
        # Basic heuristic: starts with an action verb, has some length
        m = action_pattern.match(line_clean)
        if m and len(line_clean.split()) > 3:
            action = m.group(1).lower()
            obj = line_clean[m.end():].strip()
            
            # Context split (e.g. "by doing X" or "for Y")
            context = None
            if " by " in obj:
                parts = obj.split(" by ", 1)
                obj = parts[0]
                context = "by " + parts[1]
            elif " for " in obj:
                parts = obj.split(" for ", 1)
                obj = parts[0]
                context = "for " + parts[1]
                
            responsibilities.append(Responsibility(
                action=action,
                object=obj.strip(" .,"),
                context=context.strip(" .,") if context else None,
                evidence=line_clean
            ))
            
    return responsibilities, soft_skills
