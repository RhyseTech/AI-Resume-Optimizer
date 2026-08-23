from ai_resume_c4.app.main import _experience_score, _parse_experience_years, _extract_resume_experience_years
import uuid
from ai_resume_c1.app.main import _parse

def check_jd_var(v):
    return _parse_experience_years(v)

def check_resume_var(v):
    return _extract_resume_experience_years(v)

print("--- 2. JD EXPERIENCE EXTRACTION ---")
for val in [5, 5.0, "5 years", "5+ years", "5-7 years", "3 to 5 years", None]:
    print(f"'{val}' -> {check_jd_var(val)}")

print("\n--- 3. RESUME EXPERIENCE EXTRACTION ---")
with open("sample_resume/Gajendra_DataEngineer_Resume.pdf", "rb") as f:
    resume_json_full = _parse(uuid.uuid4(), "resume.pdf", f.read())["resume_json"]
print(f"Extracted Resume Experience: {check_resume_var(resume_json_full)}")
# What is in the resume? Let's check keys
exp_list = resume_json_full.get("experience", [])
for item in exp_list:
    dur = item.get("duration") or item.get("years") or item.get("experience")
    print(f"  Entry: {item.get('company')} | dur/years/exp key: {dur} -> parsed: {_parse_experience_years(dur)}")
print(f"Total calculated: {check_resume_var(resume_json_full)}")


print("\n--- 4. FALSE POSITIVES ---")
# "Managed a team of 10 engineers for 5 years." -> 10 or 5?
print(f"Managed 10 engineers for 5 years -> {_parse_experience_years('Managed a team of 10 engineers for 5 years.')}")
print(f"Led a project with 20 developers. -> {_parse_experience_years('Led a project with 20 developers.')}")
print(f"Supported 15 production applications for 3 years. -> {_parse_experience_years('Supported 15 production applications for 3 years.')}")
print(f"Built 5 pipelines. -> {_parse_experience_years('Built 5 pipelines.')}")
print(f"Worked with 8 clients over 4 years. -> {_parse_experience_years('Worked with 8 clients over 4 years.')}")

print("\n--- 5. JD EXPERIENCE VARIATIONS ---")
for v in ["5+ years", "5 years", "5-7 years", "3 to 5 years", "Minimum 5 years", "At least 5 years", "3 years preferred", "No experience requirement", "Experience with Python for 5 years"]:
    print(f"'{v}' -> {check_jd_var(v)}")

print("\n--- 6. RESUME EXPERIENCE VARIATIONS ---")
def test_res(data):
    return check_resume_var({"experience": data})

print(f"A. 5 years exactly: {test_res([{'duration': '5 years'}])}")
print(f"B. 7 years: {test_res([{'duration': '7 years'}])}")
print(f"C. 3 years: {test_res([{'duration': '3 years'}])}")
print(f"D. 0 years: {test_res([{'duration': '0 years'}])}")
print(f"E. missing experience: {test_res([{}])}")
print(f"F. overlapping: {test_res([{'duration': '2019-2021'}, {'duration': '2020-2022'}])}")
print(f"G. multiple entries: {test_res([{'duration': '2 years'}, {'duration': '3 years'}])}")
print("It uses max() blindly over duration numbers!")

print("\n--- 7. EXPERIENCE SCORE SEMANTICS ---")
print(f"JD 5, Res 5 -> {_experience_score({'experience_years': 5}, {'experience_years': 5})[0]}")
print(f"JD 5, Res 10 -> {_experience_score({'experience_years': 10}, {'experience_years': 5})[0]}")
print(f"JD 5, Res 3 -> {_experience_score({'experience_years': 3}, {'experience_years': 5})[0]}")
print(f"JD 5, Res 0 -> {_experience_score({'experience_years': 0}, {'experience_years': 5})[0]}")

print("\n--- 8. RANGE REQUIREMENTS ---")
print(f"JD: 5-7, Res 6 -> {_experience_score({'experience_years': 6}, {'experience_years': '5-7 years'})[0]}")
print(f"JD: 5-7, Res 10 -> {_experience_score({'experience_years': 10}, {'experience_years': '5-7 years'})[0]}")
print("Average is 6.0, score for 10 is 1.0 (min(10/6, 1.0) == 1.0). For 6 it is 1.0.")

print("\n--- 9. MISSING DATA ---")
print(f"JD null, Res 5 -> {_experience_score({'experience_years': 5}, {})[0]}")
print(f"JD 5, Res null -> {_experience_score({}, {'experience_years': 5})[0]}")
print(f"Both null -> {_experience_score({}, {})[0]}")

print("\n--- 10. REAL REGRESSION ---")
jd_json_full = {
    "experience_years": "5+ years",
}
res_full, err = _experience_score(resume_json_full, jd_json_full)
print(f"Score: {res_full}, Error: {err}")
