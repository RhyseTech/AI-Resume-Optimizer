from dataclasses import dataclass, field
from typing import Literal

@dataclass
class Evidence:
    text: str
    section: str = "experience"
    source_index: int = -1

@dataclass
class CareerGap:
    start_date: str
    end_date: str
    duration_months: float

@dataclass
class CareerTimeline:
    total_years: float = 0.0
    roles: int = 0
    average_tenure_months: float = 0.0
    gaps: list[CareerGap] = field(default_factory=list)
    shortest_tenure_months: float | None = None
    longest_tenure_months: float | None = None

@dataclass
class SenioritySignals:
    title_level: Literal["junior", "mid", "senior", "lead", "principal", "manager", "director", "unknown"] = "unknown"
    evidence_level: Literal["junior", "mid", "senior", "lead", "principal", "manager", "director", "unknown"] = "unknown"
    alignment: Literal["strong", "moderate", "weak", "unclear"] = "unclear"
    signals: list[str] = field(default_factory=list)

@dataclass
class DimensionScore:
    level: Literal["none", "weak", "moderate", "strong"] = "none"
    evidence: list[Evidence] = field(default_factory=list)

@dataclass
class LeadershipScore:
    level: Literal["none", "weak", "moderate", "strong"] = "none"
    people_leadership: list[Evidence] = field(default_factory=list)
    technical_leadership: list[Evidence] = field(default_factory=list)
    project_leadership: list[Evidence] = field(default_factory=list)
    mentoring: list[Evidence] = field(default_factory=list)
    team_size: int | None = None

@dataclass
class ImpactScore:
    level: Literal["none", "weak", "moderate", "strong"] = "none"
    technical: list[Evidence] = field(default_factory=list)
    business: list[Evidence] = field(default_factory=list)

@dataclass
class RecruiterSignal:
    signal_id: str
    status: Literal["positive", "neutral", "warning"]
    severity: Literal["low", "medium", "high"]
    evidence: str

@dataclass
class RecruiterReport:
    career: CareerTimeline = field(default_factory=CareerTimeline)
    seniority: SenioritySignals = field(default_factory=SenioritySignals)
    ownership: DimensionScore = field(default_factory=DimensionScore)
    leadership: LeadershipScore = field(default_factory=LeadershipScore)
    scope: DimensionScore = field(default_factory=DimensionScore)
    complexity: DimensionScore = field(default_factory=DimensionScore)
    impact: ImpactScore = field(default_factory=ImpactScore)
    progression: DimensionScore = field(default_factory=DimensionScore)
    recruiter_signals: list[RecruiterSignal] = field(default_factory=list)
    warnings: list[RecruiterSignal] = field(default_factory=list)
