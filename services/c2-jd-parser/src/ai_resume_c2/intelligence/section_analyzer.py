import re

SECTION_HEADERS = {
    "responsibilities": re.compile(r"^(responsibilities|what you'll do|what you will do|duties|role responsibilities|key responsibilities)[\s:]*$", re.I),
    "qualifications": re.compile(r"^(qualifications|requirements|required|what we're looking for|you should have|must have|required qualifications|basic qualifications|required skills)[\s:]*$", re.I),
    "preferred": re.compile(r"^(preferred qualifications|preferred skills|preferred|good to have|nice to have|bonus|desired qualifications)[\s:]*$", re.I),
    "skills": re.compile(r"^(skills|technical skills|core skills|competencies)[\s:]*$", re.I),
    "about": re.compile(r"^(about the role|role summary|summary|overview|about us|benefits|company overview|our culture)[\s:]*$", re.I),
}

def analyze_sections(raw_text: str) -> dict[str, list[str]]:
    lines = [ln.rstrip() for ln in raw_text.splitlines()]
    current = "about"
    buckets = {
        "responsibilities": [],
        "qualifications": [],
        "preferred": [],
        "skills": [],
        "about": [],
    }

    inline_patterns = {
        "qualifications": re.compile(r"^(?:qualifications|requirements|required|must have)[\s:]+(.+)$", re.I),
        "preferred": re.compile(r"^(?:preferred|preferred qualifications|good to have|nice to have|bonus)[\s:]+(.+)$", re.I),
        "skills": re.compile(r"^(?:skills|required skills)[\s:]+(.+)$", re.I)
    }

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        matched = None
        for key, pattern in SECTION_HEADERS.items():
            if pattern.match(stripped):
                matched = key
                break

        if matched:
            current = matched
            continue

        inline_matched = False
        for key, pattern in inline_patterns.items():
            m = pattern.match(stripped)
            if m:
                buckets[key].append(m.group(1).strip())
                current = key
                inline_matched = True
                break
                
        if inline_matched:
            continue

        if current:
            buckets[current].append(stripped)

    return buckets
