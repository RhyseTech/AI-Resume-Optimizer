from pydantic import BaseModel, Field
from typing import Literal, Optional, Any

class TitleRequirement(BaseModel):
    raw: str
    normalized: str
    seniority: str | None = None
    aliases: list[str] = Field(default_factory=list)

class ExperienceRequirement(BaseModel):
    years: float
    minimum: bool = True
    evidence: str

class SkillRequirement(BaseModel):
    name: str
    requirement: Literal["required", "preferred", "contextual"]
    category: str = "unknown"  # technology, tool, platform, concept, language, database
    evidence: str
    source_span_id: str | None = None
    occurrence_count: int = 1
    minimum_years: float | None = None
    group_type: Literal["none", "AND", "OR"] = "none"
    group_members: list[str] = Field(default_factory=list)
    condition: str | None = None

class Responsibility(BaseModel):
    action: str
    object: str
    context: str | None = None
    evidence: str
    
class SoftSkill(BaseModel):
    name: str
    requirement: Literal["required", "preferred", "contextual"]
    evidence: str

class EducationRequirement(BaseModel):
    degree_level: str
    field: str | None = None
    requirement: Literal["required", "preferred", "contextual"]
    evidence: str

class CertificationRequirement(BaseModel):
    name: str
    requirement: Literal["required", "preferred", "contextual"]
    evidence: str
    
class Conflict(BaseModel):
    description: str
    evidence: list[str]

class JDQuality(BaseModel):
    score: int = 100
    issues: list[str] = Field(default_factory=list)

class JDRequirementModel(BaseModel):
    job_title: TitleRequirement | None = None
    seniority: dict | None = None
    experience_requirements: list[ExperienceRequirement] = Field(default_factory=list)
    required_skills: list[SkillRequirement] = Field(default_factory=list)
    preferred_skills: list[SkillRequirement] = Field(default_factory=list)
    contextual_skills: list[SkillRequirement] = Field(default_factory=list)
    responsibilities: list[Responsibility] = Field(default_factory=list)
    soft_skills: list[SoftSkill] = Field(default_factory=list)
    education: list[EducationRequirement] = Field(default_factory=list)
    certifications: list[CertificationRequirement] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    conflicts: list[Conflict] = Field(default_factory=list)
    quality: JDQuality = Field(default_factory=JDQuality)
