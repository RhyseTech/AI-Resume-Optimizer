import os
import pdfplumber
from pathlib import Path

RESUME_DIR = Path("sample_resume")

def extract_default(pdf_path):
    text_parts = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text_parts.append(page.extract_text() or "")
    return "\n".join(text_parts).strip()

def extract_layout(pdf_path):
    text_parts = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text_parts.append(page.extract_text(layout=True) or "")
    return "\n".join(text_parts).strip()

def extract_current(pdf_path):
    text_parts = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            words = page.extract_words()
            is_multi = False
            if words:
                xs = [w["x0"] for w in words]
                page_mid = page.width / 2
                left_words = sum(1 for x in xs if x < page_mid - 50)
                right_words = sum(1 for x in xs if x > page_mid + 50)
                if left_words > 5 and right_words > 5:
                    is_multi = True
            
            if is_multi and words:
                sorted_words = sorted(words, key=lambda w: (round(w["top"] / 10), w["x0"]))
                page_text = " ".join(w["text"] for w in sorted_words)
            else:
                page_text = page.extract_text() or ""
            text_parts.append(page_text)
    return "\n".join(text_parts).strip()

def main():
    resumes = list(RESUME_DIR.glob("*.pdf"))
    for r in resumes:
        print(f"\n=== {r.name} ===")
        current = extract_current(r)
        default = extract_default(r)
        layout = extract_layout(r)
        
        with open(f"services/tests/compare_{r.name}_current.txt", "w", encoding="utf-8", errors="replace") as f:
            f.write(current)
        with open(f"services/tests/compare_{r.name}_default.txt", "w", encoding="utf-8", errors="replace") as f:
            f.write(default)
        with open(f"services/tests/compare_{r.name}_layout.txt", "w", encoding="utf-8", errors="replace") as f:
            f.write(layout)
        
        print(f"Current: {len(current)} chars")
        print(f"Default: {len(default)} chars")
        print(f"Layout:  {len(layout)} chars")

if __name__ == "__main__":
    main()
