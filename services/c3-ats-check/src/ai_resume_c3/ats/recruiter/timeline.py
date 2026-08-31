import re
import datetime
from ai_resume_c3.ats.recruiter.models import CareerTimeline, CareerGap

def _parse_date(date_str: str | None, current_date: datetime.date) -> datetime.date | None:
    if not date_str:
        return None
    s = str(date_str).strip().lower()
    if s in ["present", "current", "now", "till date", "to date"]:
        return current_date
    m_ym = re.match(r"^(\d{4})[-/](0[1-9]|1[0-2])$", s)
    if m_ym:
        return datetime.date(int(m_ym.group(1)), int(m_ym.group(2)), 1)
    months = {
        "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
        "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
        "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10,
        "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12
    }
    m_my = re.match(r"^([a-z]+)[,\s]+(\d{4})$", s)
    if m_my:
        m_name = m_my.group(1)
        y = int(m_my.group(2))
        if m_name in months:
            return datetime.date(y, months[m_name], 1)
    m_y = re.match(r"^(\d{4})$", s)
    if m_y:
        return datetime.date(int(m_y.group(1)), 1, 1)
    return None

def build_career_timeline(resume_json: dict) -> CareerTimeline:
    current_date = datetime.date.today()
    intervals: list[tuple[datetime.date, datetime.date, float]] = []
    
    sections = resume_json.get("sections", [])
    if not isinstance(sections, list):
        return CareerTimeline()
        
    roles = 0
    tenures = []
    
    for sec in sections:
        if isinstance(sec, dict) and sec.get("type") == "experience":
            for entry in sec.get("entries", []):
                if isinstance(entry, dict):
                    roles += 1
                    start_d = _parse_date(entry.get("start_date"), current_date)
                    end_d = _parse_date(entry.get("end_date"), current_date)
                    if not start_d or not end_d or start_d > end_d or start_d > current_date:
                        continue
                    if end_d > current_date:
                        end_d = current_date
                        
                    dur_days = (end_d - start_d).days
                    dur_months = dur_days / 30.44
                    tenures.append(dur_months)
                    intervals.append((start_d, end_d, dur_months))
                    
    timeline = CareerTimeline(roles=roles)
    
    if tenures:
        timeline.average_tenure_months = sum(tenures) / len(tenures)
        timeline.shortest_tenure_months = min(tenures)
        timeline.longest_tenure_months = max(tenures)
        
    if not intervals:
        return timeline
        
    intervals.sort(key=lambda x: x[0])
    merged = [intervals[0]]
    gaps: list[CareerGap] = []
    
    for current in intervals[1:]:
        prev = merged[-1]
        
        # Check for gap
        if current[0] > prev[1]:
            gap_days = (current[0] - prev[1]).days
            if gap_days > 30: # more than a month gap
                gap_months = gap_days / 30.44
                gaps.append(CareerGap(
                    start_date=prev[1].strftime("%Y-%m"),
                    end_date=current[0].strftime("%Y-%m"),
                    duration_months=gap_months
                ))
                
        if current[0] <= prev[1]:
            merged[-1] = (prev[0], max(prev[1], current[1]), 0.0)
        else:
            merged.append(current)
            
    total_days = sum((iv[1] - iv[0]).days for iv in merged)
    timeline.total_years = total_days / 365.25
    timeline.gaps = gaps
    
    return timeline
