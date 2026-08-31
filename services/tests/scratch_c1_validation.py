import json
import time
import os
from pathlib import Path
from pprint import pprint
from dotenv import load_dotenv

ROOT = Path(__file__).parent.parent.parent
load_dotenv(ROOT / ".env")

def main():
    import sys
    sys.path.insert(0, str(ROOT / "services" / "c1-resume-parser" / "src"))
    sys.path.insert(0, str(ROOT / "packages" / "contracts" / "src"))
    
    from ai_resume_c1.app.main import _parse
    from uuid import uuid4
    import traceback

    print(f"GROQ_API_KEY set: {bool(os.environ.get('GROQ_API_KEY'))}")

    sample_dir = ROOT / "sample_resume"
    results = {}
    
    for pdf_path in sample_dir.glob("*.pdf"):
        print(f"Processing {pdf_path.name}...")
        try:
            with open(pdf_path, "rb") as f:
                content = f.read()
                
            res = _parse(
                resume_id=uuid4(),
                filename=pdf_path.name,
                content=content,
                user_id="test"
            )
            
            # Count chunks by checking log output indirectly or re-running _chunk_text
            from ai_resume_c1.app.main import _chunk_text, _extract_text
            raw_text, _ = _extract_text(pdf_path.name, content)
            chunks = _chunk_text(raw_text)
            
            results[pdf_path.name] = {
                "success": True,
                "text_length": len(raw_text),
                "num_chunks": len(chunks),
                "chunks_info": [{"start": c[1], "end": c[2], "len": len(c[0])} for c in chunks],
                "parse_result": res,
                "schema_valid": True
            }
        except Exception as e:
            from pydantic import ValidationError
            if isinstance(e, ValidationError):
                schema_valid = False
                err_msg = str(e)
            else:
                schema_valid = False
                err_msg = str(e)
                traceback.print_exc()
                
            results[pdf_path.name] = {
                "success": False,
                "schema_valid": schema_valid,
                "schema_error": err_msg,
                "parse_result": None
            }
            
    with open(ROOT / "services" / "tests" / "c1_validation_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, default=str)
        
    print(f"Done. Wrote results to {ROOT / 'services' / 'tests' / 'c1_validation_results.json'}")

if __name__ == "__main__":
    main()
