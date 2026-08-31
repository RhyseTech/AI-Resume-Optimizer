import asyncio
import os
import glob
from uuid import uuid4
from ai_resume_c3.ats.scoring.engine import process_resume
from ai_resume_c11.models import Resume

async def run_resumes():
    resumes = glob.glob("sample_resume/*.pdf")
    for r in resumes:
        with open(r, "rb") as f:
            pdf_bytes = f.read()
        
        resume_id = uuid4()
        # Mock what the parse and C3 engines do
        # We need the full C3 engine
        from ai_resume_c3.app.main import analyze_resume
        # Actually, analyze_resume takes an UploadFile, let's just use process_resume directly
        
        # wait, analyze_resume needs a FastAPI UploadFile. 
        # C3 is an HTTP endpoint. It's easier to use the HTTP endpoint locally? 
        # No, I can use the python SDK or just run a script that imports it.
        # But wait, to extract the resume JSON from PDF, we need C1 parser. Where is the parser?
        # Our C3 has `parse_pdf` built in! We saw `services/c3-ats-check/src/ai_resume_c3/ats/parsing/parser.py`.
        pass

if __name__ == "__main__":
    asyncio.run(run_resumes())
