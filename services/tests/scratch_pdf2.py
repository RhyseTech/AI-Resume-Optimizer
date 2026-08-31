import sys
import pdfplumber

def test_extract(pdf_path):
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            words = page.extract_words()
            if not words: continue
            
            page_mid = page.width / 2
            left_words = [w for w in words if w["x0"] < page_mid]
            right_words = [w for w in words if w["x0"] >= page_mid]
            
            # check if it's truly multi-column (both sides have substantial text)
            if len(left_words) > 5 and len(right_words) > 5:
                # sort left words
                left_sorted = sorted(left_words, key=lambda w: (round(w["top"] / 5), w["x0"]))
                right_sorted = sorted(right_words, key=lambda w: (round(w["top"] / 5), w["x0"]))
                
                left_text = " ".join(w["text"] for w in left_sorted)
                right_text = " ".join(w["text"] for w in right_sorted)
                
                return left_text + "\n\n" + right_text
            else:
                return page.extract_text()

if __name__ == "__main__":
    pdf_path = sys.argv[1]
    res = test_extract(pdf_path)
    print("=== CUSTOM COLUMN SORT ===")
    print(res[:1000] if res else "")
