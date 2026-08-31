import re
from ai_resume_c3.ats.content.models import ExperienceBullet

def analyze_impact(bullets: list[ExperienceBullet]) -> None:
    # Look for metrics that are NOT just 4-digit years (19xx-20xx), version numbers, or standard lengths of time without outcome
    
    # Matches numbers, percentages, currency, etc.
    # Exclude standalone years via lookahead/behind (handled manually for safety)
    metric_pattern = re.compile(r"\b(\$?\d+(?:[.,]\d+)?(?:k|m|b|%|ms|s)?)\b", re.I)
    
    outcome_verbs = ["reduced", "increased", "improved", "optimized", "decreased", "grew", "generated", "saved", "accelerated", "cut"]
    outcome_pattern = re.compile(r"\b(" + "|".join(outcome_verbs) + r")\b", re.I)
    
    for b in bullets:
        raw_metrics = metric_pattern.findall(b.text)
        
        valid_metrics = []
        for m in raw_metrics:
            # Filter out years (1990-2030)
            if re.match(r"^(19|20)\d{2}$", m):
                continue
            # Filter out version numbers if context suggests (e.g. v2.0) - rough heuristic
            valid_metrics.append(m)
            
        b.metrics = valid_metrics
        
        has_outcome = bool(outcome_pattern.search(b.text))
        
        if valid_metrics and has_outcome:
            # Business impact or Outcome
            # We can distinguish business impact if there are multiple metrics or specific business terms
            if len(valid_metrics) > 1 or re.search(r"\b(revenue|cost|sales|roi|profit|budget)\b", b.text, re.I):
                b.impact_level = "business_impact"
            else:
                b.impact_level = "outcome"
        elif valid_metrics:
            # Check if it's an activity metric (e.g., "managed 5 people") vs pure metric
            if re.search(r"\b(managed|led|supported|team of)\b", b.text, re.I):
                b.impact_level = "activity_metric"
            else:
                b.impact_level = "metric"
        else:
            b.impact_level = "none"
