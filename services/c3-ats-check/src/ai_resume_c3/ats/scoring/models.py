from pydantic import BaseModel, Field

class ScoreComponent(BaseModel):
    score: float = Field(ge=0, le=100)
    weight: float = Field(ge=0, le=100)
    contribution: float = Field(ge=0, le=100)
    details: dict | None = None

class ResumeQualityBreakdown(BaseModel):
    parseability: ScoreComponent
    ats_essentials: ScoreComponent
    content_quality: ScoreComponent
    recruiter_signals: ScoreComponent

class ResumeQualityScore(BaseModel):
    score: float = Field(ge=0, le=100)
    components: ResumeQualityBreakdown

class JobFitBreakdown(BaseModel):
    required_skills: ScoreComponent
    preferred_skills: ScoreComponent
    responsibilities: ScoreComponent
    experience: ScoreComponent
    role_alignment: ScoreComponent
    education: ScoreComponent
    certifications: ScoreComponent

class JobFitScore(BaseModel):
    score: float = Field(ge=0, le=100)
    components: JobFitBreakdown
    is_applicable: bool = True

class ScoreWaterfall(BaseModel):
    resume_quality_base: float
    job_fit_base: float
    resume_quality_weight: float
    job_fit_weight: float
    pre_constraint_score: float
    critical_requirement_penalty: float
    required_coverage_cap_applied: bool
    final_score: float

class TopFactor(BaseModel):
    description: str
    impact: float
    evidence: str

class RequirementGroup(BaseModel):
    matched: list[dict]
    partial: list[dict]
    missing: list[dict]

class FinalATSReport(BaseModel):
    report_version: str = "1.0.0"
    scoring_model_version: str = "ats-v1"
    
    final_score: float = Field(ge=0, le=100)
    grade: str
    
    resume_quality: ResumeQualityScore
    job_fit: JobFitScore
    
    required_requirements: RequirementGroup
    preferred_requirements: RequirementGroup
    
    constraints: list[str]
    top_strengths: list[TopFactor]
    top_gaps: list[TopFactor]
    priority_actions: list[str]
    
    score_waterfall: ScoreWaterfall
    confidence: dict
