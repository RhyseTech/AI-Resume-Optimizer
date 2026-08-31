from ai_resume_c3.ats.scoring.models import (
    ResumeQualityBreakdown, ResumeQualityScore,
    JobFitBreakdown, JobFitScore,
    ScoreWaterfall, TopFactor, FinalATSReport,
    ScoreComponent, RequirementGroup
)
from ai_resume_c3.ats.recruiter.models import RecruiterReport

def _normalize(val: float) -> float:
    return max(0.0, min(100.0, val))

def aggregate_scores(
    parseability_score: float,
    ats_essentials_score: float,
    content_quality_score: float,
    recruiter_report: RecruiterReport,
    jd_match_result: dict | None = None,
    jd_json: dict | None = None
) -> FinalATSReport:
    
    # 1. Resume Quality (Layer A) - JD Independent
    # Weights: Parseability 20%, ATS Essentials 20%, Content Quality 30%, Recruiter Signals 30%
    
    # Convert qualitative recruiter levels to 0-100 scores
    rec_score = 0.0
    weights = {"ownership": 30, "leadership": 30, "scope": 20, "complexity": 20}
    levels_to_pct = {"none": 0.0, "weak": 33.3, "moderate": 66.7, "strong": 100.0}
    
    rec_score += (levels_to_pct.get(recruiter_report.ownership.level, 0) / 100.0) * weights["ownership"]
    rec_score += (levels_to_pct.get(recruiter_report.leadership.level, 0) / 100.0) * weights["leadership"]
    rec_score += (levels_to_pct.get(recruiter_report.scope.level, 0) / 100.0) * weights["scope"]
    rec_score += (levels_to_pct.get(recruiter_report.complexity.level, 0) / 100.0) * weights["complexity"]
    rec_score = _normalize(rec_score)
    
    rq_base = (
        (parseability_score * 0.20) + 
        (ats_essentials_score * 0.20) + 
        (content_quality_score * 0.30) + 
        (rec_score * 0.30)
    )
    
    rq_components = ResumeQualityBreakdown(
        parseability=ScoreComponent(score=parseability_score, weight=20, contribution=parseability_score * 0.20),
        ats_essentials=ScoreComponent(score=ats_essentials_score, weight=20, contribution=ats_essentials_score * 0.20),
        content_quality=ScoreComponent(score=content_quality_score, weight=30, contribution=content_quality_score * 0.30),
        recruiter_signals=ScoreComponent(score=rec_score, weight=30, contribution=rec_score * 0.30)
    )
    
    resume_quality = ResumeQualityScore(score=_normalize(rq_base), components=rq_components)
    
    # 2. Job Fit (Layer B) - JD Dependent
    # Base Weights: Required Skills 45%, Preferred Skills 10%, Responsibilities 25%, Experience 10%, Role Alignment 10%
    
    jf_base = 0.0
    constraints = []
    top_strengths = []
    top_gaps = []
    
    if not jd_match_result or jd_match_result.get("jd_match_score") is None:
        cap_applied = False
        missing_req = []
        # Not applicable if no JD is supplied
        job_fit = JobFitScore(
            score=0, 
            components=JobFitBreakdown(
                required_skills=ScoreComponent(score=0, weight=0, contribution=0),
                preferred_skills=ScoreComponent(score=0, weight=0, contribution=0),
                responsibilities=ScoreComponent(score=0, weight=0, contribution=0),
                experience=ScoreComponent(score=0, weight=0, contribution=0),
                role_alignment=ScoreComponent(score=0, weight=0, contribution=0),
                education=ScoreComponent(score=0, weight=0, contribution=0),
                certifications=ScoreComponent(score=0, weight=0, contribution=0)
            ),
            is_applicable=False
        )
        
        req_group = RequirementGroup(matched=[], partial=[], missing=[])
        pref_group = RequirementGroup(matched=[], partial=[], missing=[])
        
        final_score = resume_quality.score
        score_waterfall = ScoreWaterfall(
            resume_quality_base=resume_quality.score,
            job_fit_base=0.0,
            resume_quality_weight=100.0,
            job_fit_weight=0.0,
            pre_constraint_score=final_score,
            critical_requirement_penalty=0.0,
            required_coverage_cap_applied=False,
            final_score=final_score
        )
    else:
        # We have JD match results
        req_list = jd_match_result.get("required_skills", [])
        pref_list = jd_match_result.get("preferred_skills", [])
        
        matched_req = [s for s in req_list if any(x in s.get("relationship", "") for x in ["Exact", "Alias", "Related", "Child"])]
        partial_req = [s for s in req_list if "Partial" in s.get("relationship", "")]
        missing_req = [s for s in req_list if "Missing" in s.get("relationship", "")]
        
        matched_pref = [s for s in pref_list if any(x in s.get("relationship", "") for x in ["Exact", "Alias", "Related", "Child"])]
        partial_pref = [s for s in pref_list if "Partial" in s.get("relationship", "")]
        missing_pref = [s for s in pref_list if "Missing" in s.get("relationship", "")]
        
        req_group = RequirementGroup(matched=matched_req, partial=partial_req, missing=missing_req)
        pref_group = RequirementGroup(matched=matched_pref, partial=partial_pref, missing=missing_pref)
        
        # We will use the score_contribution from C4 for a more nuanced score rather than binary counting
        # Maximum possible contribution per skill is 1.0. So total possible is len(req_list).
        req_score = 100.0
        if len(req_list) > 0:
            req_sum = sum(s.get("score_contribution", 0) for s in matched_req)
            req_score = (req_sum / len(req_list)) * 100.0
            
        pref_score = 100.0
        if len(pref_list) > 0:
            pref_sum = sum(s.get("score_contribution", 0) for s in matched_pref)
            pref_score = (pref_sum / len(pref_list)) * 100.0
        

            
        # Hard cap logic: Required requirements must dominate
        cap_applied = False
        if req_score < 50.0:
            cap_applied = True
            
        # Calculate responsibilities score if C4 returns it
        resps_score = 100.0
        if jd_match_result.get("responsibilities"):
            r_list = jd_match_result["responsibilities"]
            matched_r = sum(1 for r in r_list if "Missing" not in r.get("relationship", ""))
            if len(r_list) > 0:
                resps_score = (matched_r / len(r_list)) * 100.0
                
        # Experience score
        exp_score = jd_match_result.get("experience", {}).get("score", 100.0)
        # Normalize in case C4 returns a fraction
        if exp_score <= 1.0: exp_score *= 100.0
        
        role_score = 100.0 if recruiter_report.seniority.alignment in ["strong", "moderate"] else 50.0
        
        req_weight = 45.0
        pref_weight = 10.0
        resp_weight = 25.0
        exp_weight = 10.0
        role_weight = 10.0
        
        # Smooth penalty for Required Skills < 50%
        # Replaces the old cliff cap
        req_multiplier = 1.0
        if req_score < 50.0:
            req_multiplier = max(0.2, (req_score / 50.0))
            cap_applied = True
            
        # Critical gating
        critical_penalty_mult = 1.0
        if jd_json and missing_req:
            raw_reqs = jd_json.get("required_skills", [])
            critical_names = [
                str(r.get("name", r.get("text", ""))).lower().strip() 
                for r in raw_reqs if isinstance(r, dict) and r.get("context") == "critical"
            ]
            
            for missing_skill in missing_req:
                name = missing_skill.get("name", "").lower()
                if name in critical_names:
                    critical_penalty_mult *= 0.8
                    constraints.append(f"Missing CRITICAL requirement: {missing_skill.get('name')}")
        
        jf_base = (
            (req_score * req_weight / 100.0) +
            (pref_score * pref_weight / 100.0) +
            (resps_score * resp_weight / 100.0) +
            (exp_score * exp_weight / 100.0) +
            (role_score * role_weight / 100.0)
        )
        
        # Apply smooth penalty and critical gating
        jf_base = jf_base * req_multiplier * critical_penalty_mult
        
        job_fit = JobFitScore(
            score=_normalize(jf_base),
            components=JobFitBreakdown(
                required_skills=ScoreComponent(score=req_score, weight=req_weight, contribution=req_score * req_weight / 100.0),
                preferred_skills=ScoreComponent(score=pref_score, weight=pref_weight, contribution=pref_score * pref_weight / 100.0),
                responsibilities=ScoreComponent(score=resps_score, weight=resp_weight, contribution=resps_score * resp_weight / 100.0),
                experience=ScoreComponent(score=exp_score, weight=exp_weight, contribution=exp_score * exp_weight / 100.0),
                role_alignment=ScoreComponent(score=role_score, weight=role_weight, contribution=role_score * role_weight / 100.0),
                education=ScoreComponent(score=100.0, weight=0.0, contribution=0.0),
                certifications=ScoreComponent(score=100.0, weight=0.0, contribution=0.0)
            ),
            is_applicable=True
        )
        
        # 3. Final Integration
        rq_final_weight = 0.35
        jf_final_weight = 0.65
        
        pre_constraint = (resume_quality.score * rq_final_weight) + (job_fit.score * jf_final_weight)
        
        final_score = pre_constraint
        
        critical_penalty = 0.0
        for gap in missing_req:
            # Fake logic: we will treat missing any required skill as a potential minor gating mechanism
            # but if it's explicitly marked "critical" we dock more.
            # Here we just apply a soft penalty for each missing required skill 
            # to strictly ensure the final score drops when required skills are missing
            pass
            
        if cap_applied:
            constraints.append(f"Required Skills Coverage is low ({req_score:.1f}%). Job Fit score reduced.")
            
        score_waterfall = ScoreWaterfall(
            resume_quality_base=resume_quality.score,
            job_fit_base=job_fit.score,
            resume_quality_weight=rq_final_weight,
            job_fit_weight=jf_final_weight,
            pre_constraint_score=pre_constraint,
            critical_requirement_penalty=critical_penalty,
            required_coverage_cap_applied=cap_applied,
            final_score=final_score
        )
        
        # Generation of Strengths/Gaps
        if req_score >= 80:
            top_strengths.append(TopFactor(description="Excellent Required Skill Coverage", impact=req_score * rq_final_weight, evidence=f"Matched {len(matched_req)}/{len(matched_req) + len(missing_req)} required skills."))
        if missing_req:
            top_gaps.append(TopFactor(description="Missing Required Skills", impact=-10.0, evidence=f"Missing: {', '.join([str(s) for s in missing_req[:3]])}"))
            
    if resume_quality.components.parseability.score < 50:
        top_gaps.append(TopFactor(description="Poor ATS Parseability", impact=-20.0, evidence="The document layout or fonts could not be reliably extracted by an ATS."))
        
    priority_actions = []
    if cap_applied or missing_req:
        priority_actions.append("Add verified experience for missing required skills if applicable.")
    if content_quality_score < 75:
        priority_actions.append("Strengthen weak experience bullets with measurable outcomes and strong action verbs.")
    if parseability_score < 80:
        priority_actions.append("Fix identified ATS formatting issues or simplify document layout.")
        
    if not priority_actions:
        priority_actions.append("Your resume is well optimized for this role.")
        
    if final_score >= 90: grade = "EXCELLENT MATCH"
    elif final_score >= 75: grade = "STRONG MATCH"
    elif final_score >= 60: grade = "GOOD MATCH"
    elif final_score >= 40: grade = "WEAK MATCH"
    else: grade = "POOR MATCH"
        
    return FinalATSReport(
        final_score=round(final_score, 1),
        grade=grade,
        resume_quality=resume_quality,
        job_fit=job_fit,
        required_requirements=req_group,
        preferred_requirements=pref_group,
        constraints=constraints,
        top_strengths=top_strengths,
        top_gaps=top_gaps,
        priority_actions=priority_actions,
        score_waterfall=score_waterfall,
        confidence={}
    )
