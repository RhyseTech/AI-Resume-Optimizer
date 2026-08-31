import re
from ai_resume_c3.ats.content.models import ExperienceBullet
from ai_resume_c3.ats.essentials.models import CheckResult

def check_spelling_grammar(bullets: list[ExperienceBullet]) -> list[CheckResult]:
    checks = []
    
    # 1. Punctuation consistency
    # Check if bullets end with a period. It's okay if they do or don't, but they should be consistent.
    if bullets:
        ends_with_period = [b.text.endswith(".") for b in bullets if b.text]
        period_count = sum(ends_with_period)
        
        # If mixed
        if 0 < period_count < len(bullets):
            checks.append(CheckResult(
                "punctuation_consistency", "content_quality", "warning", 0.0,
                f"{period_count}/{len(bullets)} bullets end with a period.", 
                "Be consistent. Either end all bullets with a period, or none of them."
            ))
            
    # 2. Spelling / Grammar Heuristics
    # We will flag common resume typos and grammar flags
    typos = {
        "manger": "manager",
        "teh": "the",
        "experince": "experience",
        "lead a team": "led a team"
    }
    
    found_typos = []
    for b in bullets:
        text_lower = b.text.lower()
        for wrong, right in typos.items():
            if re.search(rf"\b{wrong}\b", text_lower):
                found_typos.append(f"'{wrong}' (did you mean '{right}'?)")
                
    if found_typos:
        checks.append(CheckResult(
            "spelling", "content_quality", "fail", 0.0,
            f"Possible spelling/grammar errors detected: {', '.join(found_typos)}", 
            "Proofread your resume carefully."
        ))
        
    if not checks:
        checks.append(CheckResult(
            "spelling_grammar", "content_quality", "pass", 0.0,
            "No obvious spelling, grammar, or punctuation consistency issues found.", ""
        ))
        
    return checks
