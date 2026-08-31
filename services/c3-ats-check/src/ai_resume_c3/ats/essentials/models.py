from dataclasses import dataclass
from typing import Literal

@dataclass
class CheckResult:
    check_id: str
    category: str
    status: Literal["pass", "warning", "fail"]
    score: float
    evidence: str
    recommendation: str = ""

@dataclass
class EssentialsReport:
    score: float
    passed: int
    warnings: int
    failed: int
    checks: list[CheckResult]
