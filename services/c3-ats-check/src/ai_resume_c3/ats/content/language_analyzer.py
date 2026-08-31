import re
from ai_resume_c3.ats.content.models import ExperienceBullet

def analyze_language(bullets: list[ExperienceBullet]) -> None:
    strong_verbs = ["built", "designed", "developed", "architected", "implemented", 
                    "optimized", "automated", "migrated", "reduced", "improved", 
                    "led", "delivered", "engineered", "orchestrated", "streamlined", "created"]
                    
    weak_verbs = ["worked", "helped", "assisted", "handled", "responsible", "involved", "participated", "supported"]
    
    buzzwords = ["results-driven", "team player", "hard-working", "go-getter", 
                 "passionate", "detail-oriented", "dynamic professional", "strategic thinker"]
                 
    strong_pattern = re.compile(r"^(" + "|".join(strong_verbs) + r")\b", re.I)
    weak_pattern = re.compile(r"^(" + "|".join(weak_verbs) + r")\b", re.I)
    duty_pattern = re.compile(r"\b(responsible for|duties included|worked on)\b", re.I)
    
    # Technical task detection
    tech_pattern = re.compile(r"\b(api|database|pipeline|cluster|server|backend|frontend|framework|deployment|infrastructure)\b", re.I)

    for b in bullets:
        # Determine starting verb
        first_word = b.text.split()[0].lower() if b.text else ""
        # strip non-alpha
        first_word = re.sub(r"[^a-z]", "", first_word)
        b.action_verb = first_word
        
        is_weak_start = weak_pattern.match(b.action_verb)
        has_duty_phrase = duty_pattern.search(b.text)
        
        if is_weak_start or has_duty_phrase:
            b.is_weak = True
            
        # Is it a technical task?
        if tech_pattern.search(b.text):
            b.is_technical_task = True
