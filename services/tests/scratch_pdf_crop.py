import sys
import pdfplumber

def test_crop_extract(pdf_path):
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            words = page.extract_words()
            if not words: continue
            
            page_mid = page.width / 2
            left_words = [w for w in words if w["x0"] < page_mid - 20]
            right_words = [w for w in words if w["x0"] > page_mid + 20]
            
            if len(left_words) > 5 and len(right_words) > 5:
                # Header might span the whole page, let's find the first word that crosses the middle
                header_bottom = 0
                for w in words:
                    if w["x0"] < page_mid and w["x1"] > page_mid:
                        header_bottom = max(header_bottom, w["bottom"])
                
                left_crop = page.crop((0, header_bottom, page_mid, page.height))
                right_crop = page.crop((page_mid, header_bottom, page.width, page.height))
                
                header_crop = page.crop((0, 0, page.width, header_bottom)) if header_bottom > 0 else None
                
                text = ""
                if header_crop: text += header_crop.extract_text() + "\n"
                text += left_crop.extract_text() + "\n\n"
                text += right_crop.extract_text()
                return text
            else:
                return page.extract_text()

if __name__ == "__main__":
    pdf_path = sys.argv[1]
    res = test_crop_extract(pdf_path)
    print("=== CROP EXTRACTION ===")
    print(res[:1000] if res else "")
