from ai_resume_c3.document_model import ExtractedDocument
from ai_resume_c3.ats.content.bullet_extractor import extract_experience_bullets
from ai_resume_c3.ats.content.impact_analyzer import analyze_impact

from ai_resume_c3.ats.recruiter.models import (
    RecruiterReport, DimensionScore, LeadershipScore, ImpactScore,
    RecruiterSignal, Evidence
)
from ai_resume_c3.ats.recruiter.timeline import build_career_timeline
from ai_resume_c3.ats.recruiter.signals import (
    analyze_ownership, analyze_leadership, analyze_scope, analyze_complexity
)
from ai_resume_c3.ats.recruiter.seniority import evaluate_seniority

def analyze_recruiter_signals(doc: ExtractedDocument | None, resume_json: dict) -> RecruiterReport:
    # 1. Timeline
    timeline = build_career_timeline(resume_json)
    
    # 2. Extract Bullets
    bullets = extract_experience_bullets(doc)
    
    # 3. Signals (Ownership, Leadership, Scope, Complexity)
    own_level, own_ev = analyze_ownership(bullets)
    ownership = DimensionScore(level=own_level, evidence=own_ev)
    
    lead_level, ppl, tech, proj, ment, ts = analyze_leadership(bullets)
    leadership = LeadershipScore(
        level=lead_level, people_leadership=ppl, technical_leadership=tech,
        project_leadership=proj, mentoring=ment, team_size=ts
    )
    
    scope_level, scope_ev = analyze_scope(bullets)
    scope = DimensionScore(level=scope_level, evidence=scope_ev)
    
    comp_level, comp_ev = analyze_complexity(bullets)
    complexity = DimensionScore(level=comp_level, evidence=comp_ev)
    
    # 4. Impact (reuse C3 content quality impact analyzer)
    analyze_impact(bullets)
    tech_impact = []
    biz_impact = []
    for i, b in enumerate(bullets):
        if b.impact_level == "business_impact":
            biz_impact.append(Evidence(text=b.text, source_index=i))
        elif b.impact_level in ["metric", "activity_metric", "outcome"]:
            tech_impact.append(Evidence(text=b.text, source_index=i))
            
    imp_level = "none"
    if len(biz_impact) >= 2:
        imp_level = "strong"
    elif len(biz_impact) == 1 or len(tech_impact) >= 2:
        imp_level = "moderate"
    elif len(tech_impact) > 0:
        imp_level = "weak"
        
    impact = ImpactScore(level=imp_level, technical=tech_impact, business=biz_impact)
    
    # 5. Seniority
    seniority = evaluate_seniority(resume_json, ownership, leadership, imp_level)
    
    # 6. Progression (derived from roles length and ownership/leadership)
    prog_level = "none"
    if timeline.roles > 1 and (ownership.level in ["moderate", "strong"] or leadership.level in ["moderate", "strong"]):
        prog_level = "moderate"
        
    progression = DimensionScore(level=prog_level, evidence=[])
    
    # 7. Generate High-Level Signals and Warnings
    signals = []
    warnings = []
    
    if timeline.total_years > 0:
        signals.append(RecruiterSignal("total_experience", "positive", "medium", f"{timeline.total_years:.1f} years of professional experience."))
        
    if ts and ts >= 5:
        signals.append(RecruiterSignal("team_size", "positive", "high", f"Managed a team of {ts}+ people."))
        
    if imp_level == "strong":
        signals.append(RecruiterSignal("business_impact", "positive", "high", "Strong evidence of business and operational impact."))
        
    if own_level == "strong":
        signals.append(RecruiterSignal("ownership", "positive", "high", "Demonstrates end-to-end ownership of systems and projects."))
        
    if seniority.alignment == "weak" and len(seniority.signals) > 0:
        warnings.append(RecruiterSignal("seniority_mismatch", "warning", "high", seniority.signals[0]))
        
    if not bullets:
        warnings.append(RecruiterSignal("no_evidence", "warning", "high", "No experience bullets extracted. Cannot verify signals."))
        
    if len(timeline.gaps) > 0:
        for gap in timeline.gaps:
            if gap.duration_months > 6:
                warnings.append(RecruiterSignal("career_gap", "warning", "medium", f"Career gap of {gap.duration_months:.1f} months detected from {gap.start_date} to {gap.end_date}."))

    return RecruiterReport(
        career=timeline,
        seniority=seniority,
        ownership=ownership,
        leadership=leadership,
        scope=scope,
        complexity=complexity,
        impact=impact,
        progression=progression,
        recruiter_signals=signals,
        warnings=warnings
    )
