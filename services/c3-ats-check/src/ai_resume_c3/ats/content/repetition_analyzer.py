import re
from collections import Counter
from ai_resume_c3.ats.content.models import ExperienceBullet
from ai_resume_c3.ats.essentials.models import CheckResult

def check_repetition(bullets: list[ExperienceBullet]) -> list[CheckResult]:
    checks = []
    if not bullets:
        return checks
        
    verbs = [b.action_verb for b in bullets if b.action_verb]
    verb_counts = Counter(verbs)
    
    total_bullets = len(bullets)
    
    repeated_verbs = []
    for verb, count in verb_counts.items():
        if verb in ["the", "a", "an", "and", "in", "to", "for", "with"]:
            continue
        # If a verb is used in more than 30% of bullets (min 4 times)
        if count >= 4 and count / total_bullets > 0.3:
            repeated_verbs.append((verb, count))
            
    if repeated_verbs:
        evidence = ", ".join([f"'{v}' ({c} times)" for v, c in repeated_verbs])
        checks.append(CheckResult(
            "repetition_verbs", "content_quality", "warning", 0.0,
            f"Excessive action verb repetition: {evidence}", 
            "Vary your action verbs to keep the resume engaging."
        ))
    else:
        checks.append(CheckResult(
            "repetition_verbs", "content_quality", "pass", 0.0,
            "Good action verb variety.", ""
        ))
        
    return checks
