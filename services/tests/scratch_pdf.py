import io
import sys
from pathlib import Path
import pdfplumber

def test_extract(pdf_path):
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            # simple left-to-right, top-to-bottom grouping
            # A better approach is to sort by x0 first (to separate columns)
            # Or use bounding boxes.
            words = page.extract_words()
            if not words: continue
            
            # Let's try pdfplumber's default extract_text
            text_default = page.extract_text()
            
            # Let's try x-tolerance and y-tolerance
            text_layout = page.extract_text(x_tolerance=2, y_tolerance=3, layout=True)
            
            return text_default, text_layout

if __name__ == "__main__":
    pdf_path = sys.argv[1]
    default, layout = test_extract(pdf_path)
    print("=== DEFAULT ===")
    print(default[:500] if default else "")
    print("\n=== LAYOUT ===")
    print(layout[:500] if layout else "")
