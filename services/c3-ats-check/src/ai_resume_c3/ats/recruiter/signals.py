import re
from ai_resume_c3.ats.content.models import ExperienceBullet
from ai_resume_c3.ats.recruiter.models import Evidence

# PART 8 - Ownership
OWNERSHIP_STRONG = re.compile(r"\b(owned|led end-to-end|drove|architected|primary owner|technical owner|spearheaded|founded)\b", re.I)
OWNERSHIP_MODERATE = re.compile(r"\b(established|defined|launched|delivered|built and maintained|created|managed (?:project|platform|system|application))\b", re.I)
OWNERSHIP_WEAK = re.compile(r"\b(assisted|supported|participated|worked with|helped|contributed)\b", re.I)

# PART 14 - Leadership
PEOPLE_LEADERSHIP = re.compile(r"\b(managed (a team|team of|\d+)|hired|performance reviews|direct reports|led a team of)\b", re.I)
TECH_LEADERSHIP = re.compile(r"\b(defined architecture|established (technical )?standards|led design reviews|owned technical direction|tech lead|architected)\b", re.I)
PROJ_LEADERSHIP = re.compile(r"\b(led migration|drove implementation|coordinated delivery|led project|scrum master)\b", re.I)

# PART 15 - Mentoring
MENTORING = re.compile(r"\b(mentored|coached|conducted technical training|onboarded|taught|guided)\b", re.I)
TEAM_SIZE = re.compile(r"\b(?:managed|led|team of) (?:a team of )?(\d+|one|two|three|four|five|six|seven|eight|nine|ten)(?:\+)? (?:engineers|developers|people|members|reports)\b", re.I)

# PART 9/10 - Scope & Scale
SCALE = re.compile(r"\b(\d+(?:[.,]\d+)?(?:k|m|b)\+?)\b", re.I)
SCOPE_DOMAINS = re.compile(r"\b(users|customers|transactions|datasets|pipelines|systems|services|regions|business units|teams|stakeholders)\b", re.I)

# PART 11 - Complexity
COMPLEXITY = re.compile(r"\b(distributed systems|real-time processing|high availability|fault tolerance|multi-region|large-scale data|high throughput|low latency|event-driven architecture|microservices|complex migrations|multi-cloud|security-critical|concurrency|multithreading)\b", re.I)

def analyze_ownership(bullets: list[ExperienceBullet]) -> tuple[str, list[Evidence]]:
    evidence = []
    level_score = 0
    for i, b in enumerate(bullets):
        if OWNERSHIP_STRONG.search(b.text):
            evidence.append(Evidence(text=b.text, source_index=i))
            level_score = max(level_score, 3)
        elif OWNERSHIP_MODERATE.search(b.text):
            evidence.append(Evidence(text=b.text, source_index=i))
            level_score = max(level_score, 2)
        elif OWNERSHIP_WEAK.search(b.text):
            level_score = max(level_score, 1)
            
    levels = ["none", "weak", "moderate", "strong"]
    return levels[level_score], evidence

def analyze_leadership(bullets: list[ExperienceBullet]) -> tuple[str, list[Evidence], list[Evidence], list[Evidence], list[Evidence], int | None]:
    people = []
    tech = []
    proj = []
    ment = []
    team_size = None
    
    number_map = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
    
    for i, b in enumerate(bullets):
        if PEOPLE_LEADERSHIP.search(b.text): people.append(Evidence(text=b.text, source_index=i))
        if TECH_LEADERSHIP.search(b.text): tech.append(Evidence(text=b.text, source_index=i))
        if PROJ_LEADERSHIP.search(b.text): proj.append(Evidence(text=b.text, source_index=i))
        if MENTORING.search(b.text): ment.append(Evidence(text=b.text, source_index=i))
        
        ts_match = TEAM_SIZE.search(b.text)
        if ts_match:
            val = ts_match.group(1).lower()
            size = number_map.get(val)
            if size is None and val.isdigit():
                size = int(val)
            if size:
                team_size = max(team_size or 0, size)
                
    tot = len(people) + len(tech) + len(proj) + len(ment)
    if len(people) > 0 or len(tech) > 0:
        level = "strong"
    elif tot > 1:
        level = "moderate"
    elif tot == 1:
        level = "weak"
    else:
        level = "none"
        
    return level, people, tech, proj, ment, team_size

def analyze_scope(bullets: list[ExperienceBullet]) -> tuple[str, list[Evidence]]:
    evidence = []
    for i, b in enumerate(bullets):
        has_scale = SCALE.search(b.text)
        has_domain = SCOPE_DOMAINS.search(b.text)
        if has_scale and has_domain:
            evidence.append(Evidence(text=b.text, source_index=i))
            
    if len(evidence) >= 3: level = "strong"
    elif len(evidence) >= 1: level = "moderate"
    else: level = "none"
    return level, evidence

def analyze_complexity(bullets: list[ExperienceBullet]) -> tuple[str, list[Evidence]]:
    evidence = []
    for i, b in enumerate(bullets):
        if COMPLEXITY.search(b.text):
            evidence.append(Evidence(text=b.text, source_index=i))
            
    if len(evidence) >= 3: level = "strong"
    elif len(evidence) >= 1: level = "moderate"
    else: level = "none"
    return level, evidence
