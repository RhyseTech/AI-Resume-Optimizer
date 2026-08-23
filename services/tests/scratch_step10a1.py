import os
import uuid
import json
from dotenv import load_dotenv

load_dotenv()

from ai_resume_c1.app.main import _parse

def check_sections(res_json, mode_name):
    print(f"\n=== {mode_name} ===")
    sections = res_json.get("sections", [])
    print(f"Total Sections Detected: {len(sections)}")
    
    types = [s.get("type") for s in sections]
    print(f"Section Types: {types}")
    
    exp_sections = [s for s in sections if s.get("type") == "experience"]
    if not exp_sections:
        print("Experience section: ABSENT")
    else:
        for s in exp_sections:
            entries = s.get("entries", [])
            print(f"Experience Section Found. Entries: {len(entries)}")
            for i, e in enumerate(entries):
                print(f"  Entry {i+1}:")
                print(f"    Title: {e.get('title')}")
                print(f"    Org: {e.get('organization')}")
                print(f"    Start: {e.get('start_date')}")
                print(f"    End: {e.get('end_date')}")
                # print(f"    Text: {e.get('text')}")
                print(f"    Bullets Count: {len(e.get('bullets', []))}")


with open("sample_resume/Gajendra_DataEngineer_Resume.pdf", "rb") as f:
    pdf_bytes = f.read()

# Fallback mode (remove api key)
original_key = os.environ.get("GROQ_API_KEY")
if "GROQ_API_KEY" in os.environ:
    del os.environ["GROQ_API_KEY"]
os.environ["GROQ_API_KEY"] = "your-groq-api-key-here" # To force fallback
res_fallback = _parse(uuid.uuid4(), "resume.pdf", pdf_bytes)["resume_json"]
check_sections(res_fallback, "FALLBACK MODE")

# Normal mode (restore api key)
if original_key:
    os.environ["GROQ_API_KEY"] = original_key
    res_normal = _parse(uuid.uuid4(), "resume.pdf", pdf_bytes)["resume_json"]
    check_sections(res_normal, "NORMAL APPLICATION MODE")
else:
    print("\n[LLM PATH NOT AVAILABLE IN CURRENT ENVIRONMENT]")
