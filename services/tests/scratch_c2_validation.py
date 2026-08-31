import json
import uuid
from ai_resume_c2.app.main import _parse, JDParseRequest

jds = {
    "short_data_eng": """Senior Data Engineer

Required:
Python, SQL, PySpark, AWS

5+ years experience.""",
    "short_react": """React Developer.
Required: React, JavaScript, TypeScript.
3+ years."""
}

for name, text in jds.items():
    print(f"=== {name} ===")
    req = JDParseRequest(jd_id=uuid.uuid4(), raw_text=text)
    res = _parse(req)
    print(json.dumps(res, indent=2))
