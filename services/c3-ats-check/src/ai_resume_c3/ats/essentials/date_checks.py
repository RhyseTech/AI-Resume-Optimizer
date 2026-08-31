from ai_resume_c3.ats.essentials.models import CheckResult
import re

def check_dates(native_entities: dict) -> list[CheckResult]:
    checks = []
    
    dates = native_entities.get("dates", [])
    
    if not dates:
        checks.append(CheckResult(
            "dates", "ats_essentials", "warning", 0.0,
            "No standard date ranges detected (e.g. 'Jan 2020 - Present').", 
            "Include clear dates for all experience and education entries."
        ))
        return checks
        
    # Check for reversed dates (e.g. 2023 - 2020)
    # Simple regex to extract 4 digit years
    reversed_dates = []
    year_pattern = r"(20\d{2}|19\d{2})"
    
    for d in dates:
        years = re.findall(year_pattern, d)
        if len(years) == 2:
            start_year = int(years[0])
            end_year = int(years[1])
            if start_year > end_year:
                reversed_dates.append(d)
                
    if reversed_dates:
        checks.append(CheckResult(
            "date_consistency", "ats_essentials", "fail", 0.0,
            f"Illogical date range detected: {reversed_dates[0]}. Start date is after end date.", 
            "Fix reversed dates so they read chronologically (Past to Present)."
        ))
    else:
        checks.append(CheckResult(
            "date_consistency", "ats_essentials", "pass", 0.0,
            "Dates appear chronologically consistent.", ""
        ))
        
    return checks
