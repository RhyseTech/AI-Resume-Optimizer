from ai_resume_c3.document_model import ExtractedDocument
from ai_resume_c3.ats.content.models import ExperienceBullet, ContentReport, CheckResult
from ai_resume_c3.ats.content.bullet_extractor import extract_experience_bullets
from ai_resume_c3.ats.content.language_analyzer import analyze_language
from ai_resume_c3.ats.content.repetition_analyzer import check_repetition
from ai_resume_c3.ats.content.spelling_grammar import check_spelling_grammar

def run_content_quality(doc: ExtractedDocument | None) -> ContentReport:
    bullets = extract_experience_bullets(doc)
    
    checks: list[CheckResult] = []
    
    if not bullets:
        checks.append(CheckResult(
            "insufficient_content", "content_quality", "fail", 0.0,
            "No measurable experience bullets detected.", "Add detailed bullets under your Experience section."
        ))
        return ContentReport(0.0, 0, 0, 0, 0, 0, 0, 0, checks)
        
    # Analyze mutates bullets in place
    analyze_language(bullets)
    
    rep_checks = check_repetition(bullets)
    checks.extend(rep_checks)
    
    sg_checks = check_spelling_grammar(bullets)
    checks.extend(sg_checks)
    
    # Calculate metrics
    total = len(bullets)
    weak = sum(1 for b in bullets if b.is_weak)
    tech = sum(1 for b in bullets if b.is_technical_task)
    
    # Check language
    if weak > total * 0.3:
        checks.append(CheckResult(
            "weak_language", "content_quality", "fail", 0.0,
            f"{weak}/{total} bullets use weak or passive phrasing (e.g., 'responsible for').", 
            "Start all bullets with strong action verbs (e.g., 'Led', 'Architected')."
        ))
    elif weak > 0:
        checks.append(CheckResult(
            "weak_language", "content_quality", "warning", 0.0,
            f"{weak} bullets use passive phrasing.", 
            "Ensure all bullets highlight achievements, not just duties."
        ))
    else:
        checks.append(CheckResult(
            "weak_language", "content_quality", "pass", 0.0,
            "Strong action-oriented language detected across bullets.", ""
        ))
        
    # Calculate Score
    score = 100.0
    
    # Language (40)
    if weak > total * 0.3:
        score -= 40.0
    elif weak > 0:
        score -= 20.0
        
    # Repetition (30)
    rep_pen = 0.0
    for c in rep_checks:
        if c.status == "warning": rep_pen += 30.0
    score -= min(30.0, rep_pen)
    
    # Spelling (30)
    sg_pen = 0.0
    for c in sg_checks:
        if c.status == "fail": sg_pen += 30.0
        if c.status == "warning": sg_pen += 5.0
    score -= min(15.0, sg_pen)
    
    return ContentReport(
        score=score,
        total_bullets=total,
        achievement_bullets=0,
        responsibility_bullets=0,
        technical_task_bullets=tech,
        quantified_bullets=0,
        outcome_bullets=0,
        weak_bullets=weak,
        checks=checks
    )
