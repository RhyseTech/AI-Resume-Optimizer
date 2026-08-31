from typing import Literal, Optional, List
from pydantic import BaseModel, Field

class OntologyRelationship(BaseModel):
    type: Literal["EXACT", "ALIAS", "ACRONYM", "PARENT", "CHILD", "RELATED", "FRAMEWORK_OF", "LIBRARY_OF", "PLATFORM_OF", "ECOSYSTEM_OF", "UNKNOWN"]
    target: str

class SkillNode(BaseModel):
    id: str
    canonical_name: str
    aliases: List[str] = Field(default_factory=list)
    acronyms: List[str] = Field(default_factory=list)
    category: str = "unknown"
    relationships: List[OntologyRelationship] = Field(default_factory=list)

class NormalizedSkill(BaseModel):
    raw_term: str
    canonical: str
    skill_id: str
    relationship: Literal["EXACT", "ALIAS", "ACRONYM", "PARENT", "CHILD", "RELATED", "FRAMEWORK_OF", "LIBRARY_OF", "PLATFORM_OF", "ECOSYSTEM_OF", "UNKNOWN"]
    confidence: float
    version: Optional[str] = None
    is_negated: bool = False
    ambiguous: bool = False
    candidates: List[str] = Field(default_factory=list)
    evidence: Optional[str] = None
    source: Optional[str] = None

class MatchResult(BaseModel):
    resume_term: str
    jd_term: str
    resume_skill_id: str
    jd_skill_id: str
    relationship: Literal["EXACT", "ALIAS", "ACRONYM", "PARENT", "CHILD", "RELATED", "FRAMEWORK_OF", "LIBRARY_OF", "PLATFORM_OF", "ECOSYSTEM_OF", "UNKNOWN"]
    confidence: float
