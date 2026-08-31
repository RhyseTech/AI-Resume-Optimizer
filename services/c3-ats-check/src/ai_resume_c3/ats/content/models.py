from dataclasses import dataclass, field
from typing import Literal
from ai_resume_c3.ats.essentials.models import CheckResult

@dataclass
class ExperienceBullet:
    text: str
    section: str = "experience"
    company: str = ""
    role: str = ""
    word_count: int = 0
    character_count: int = 0
    
    impact_level: Literal["none", "metric", "activity_metric", "outcome", "business_impact"] = "none"
    metrics: list[str] = field(default_factory=list)
    action_verb: str = ""
    is_weak: bool = False
    is_technical_task: bool = False

@dataclass
class ContentReport:
    score: float
    total_bullets: int
    achievement_bullets: int
    responsibility_bullets: int
    technical_task_bullets: int
    quantified_bullets: int
    outcome_bullets: int
    weak_bullets: int
    checks: list[CheckResult]
