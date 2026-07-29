import re
from uuid import UUID

from ai_resume_contracts import validate_jd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job

app = FastAPI(title="AI Resume Optimizer C2 JD Parser", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class JDParseRequest(BaseModel):
    jd_id: UUID
    raw_text: str = Field(min_length=20)


import os
import json
from groq import Groq
import httpx

def _parse(payload: JDParseRequest) -> dict:
    api_key = os.environ.get("GROQ_API_KEY", "")
    required: list[str] = []
    preferred: list[str] = []
    title = "Untitled role"
    responsibilities = []
    
    if api_key and api_key != "your-groq-api-key-here":
        try:
            client = Groq(api_key=api_key, http_client=httpx.Client(verify=False))
            prompt = f"""
            Extract information from this Job Description:
            {payload.raw_text}
            
            Output a JSON object with:
            - "title": string
            - "required_skills": list of strings (extract ONLY the concise skill names, e.g. "Python", "AWS Lambda", not the whole sentence)
            - "preferred_skills": list of strings
            - "responsibilities": list of strings
            """
            
            response = client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="llama-3.1-8b-instant",
                response_format={"type": "json_object"},
                temperature=0.0
            )
            parsed = json.loads(response.choices[0].message.content)
            required = parsed.get("required_skills", [])
            preferred = parsed.get("preferred_skills", [])
            title = parsed.get("title", "Untitled role")
            responsibilities = parsed.get("responsibilities", [])
        except Exception as e:
            print(f"C2 JD Parser LLM Error: {e}")

    result = {"schema_version": "1.0.0", "jd_id": str(payload.jd_id), "title": title,
              "required_skills": required, "preferred_skills": preferred,
              "experience_years": None, "education": None, "responsibilities": responsibilities}
    validate_jd(result)
    return {"jd_json": result}


def run_parse(payload: dict) -> dict:
    return _parse(JDParseRequest.model_validate(payload))


@app.get("/health")
def health() -> dict[str, str]:
    return {"service": "c2-jd-parser", "status": "ok"}


@app.post("/api/v1/jds/parse", status_code=202)
def parse_jd(payload: JDParseRequest) -> dict:
    job_id = enqueue("ai_resume_c2.app.main:run_parse", payload.model_dump(mode="json"))
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: UUID) -> dict:
    return get_celery_job(str(job_id))
