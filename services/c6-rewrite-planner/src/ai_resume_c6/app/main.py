from uuid import UUID, uuid4

from ai_resume_contracts import validate_rewrite_plan
from fastapi.middleware.cors import CORSMiddleware
from ai_resume_c11.config import settings as c11_settings
from fastapi import FastAPI
from pydantic import BaseModel
import os
import json
from groq import Groq
import httpx

from ai_resume_c11.job_backend import enqueue, get_job as get_celery_job

app = FastAPI(title="AI Resume Optimizer C6 Rewrite Planner", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=c11_settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)



class PlanRequest(BaseModel):
    resume_json: dict
    skill_gap: list[dict]
    analysis_id: str | None = None  # populated by the route handler


def _plan(payload: PlanRequest) -> dict:
    valid_spans = {}
    for s_idx, section in enumerate(payload.resume_json.get("sections", [])):
        for e_idx, entry in enumerate(section.get("entries", [])):
            if entry.get("source_span"):
                span_id = entry["source_span"]["span_id"]
                valid_spans[span_id] = {
                    "text": entry.get("text", ""),
                    "target_field": f"sections.{s_idx}.entries.{e_idx}.text"
                }

    api_key = os.environ.get("GROQ_API_KEY", "")
    changes = []
    
    if api_key and api_key != "your-groq-api-key-here" and valid_spans:
        client = Groq(api_key=api_key, http_client=httpx.Client(verify=False))
        # Provide only the text map to the LLM to save tokens
        text_map = {k: v["text"] for k, v in valid_spans.items()}
        
        if not any(g.get("classification") in ["Missing", "Weak"] for g in payload.skill_gap):
            return {"rewrite_plan_json": {"schema_version": "1.0.0", "plan_id": str(uuid4()), "analysis_id": payload.analysis_id, "changes": []}}

        prompt = f"""
        You are an expert resume writer. Given a skill gap analysis and a resume's valid sections, 
        propose rewrites to incorporate missing skills IF AND ONLY IF the existing entry context implies the skill.
        
        CRITICAL INSTRUCTIONS:
        1. ONLY add skills that are explicitly listed in the Skill Gap below with classification "Missing" or "Weak".
        2. Your proposed_change must be the exact final rewritten text, with the missing skill integrated naturally into the sentence structure. Do NOT append lists like "Skills: X".
        
        Skill Gap: {json.dumps(payload.skill_gap)}
        
        Resume Entries (span_id -> text):
        {json.dumps(text_map, indent=2)}
        
        Output a JSON object with a "changes" array. Each change must have:
        - "proposed_change": string, the exact desired rewritten text seamlessly incorporating the missing skill.
        - "justification": string, why this change helps.
        - "source_evidence_ref": string, MUST be one of the exact span_ids provided above.
        
        If no changes are appropriate, output {{"changes": []}}.
        """
        try:
            extra = getattr(c11_settings, "model_extra", None) or {}
            model_name = extra.get("groq_model", "llama-3.1-8b-instant")
            
            response = client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model=model_name,
                response_format={"type": "json_object"},
                temperature=0.0
            )
            content = response.choices[0].message.content
            parsed = json.loads(content)
            changes = parsed.get("changes", [])
            
            # validate spans and inject target_field & constraint_flags
            valid_ids = set(valid_spans.keys())
            validated_changes = []
            for c in changes:
                span_id = c.get("source_evidence_ref")
                if span_id in valid_ids:
                    c["target_field"] = valid_spans[span_id]["target_field"]
                    c["constraint_flags"] = ["require_evidence", "no_metric_invention", "do_not_amplify"]
                    validated_changes.append(c)
            changes = validated_changes
        except Exception as e:
            print(f"C6 Planner LLM Error: {e}")
            changes = []
    # Use the real analysis_id from the HTTP request — NOT a random uuid4()
    result = {
        "schema_version": "1.0.0",
        "plan_id": str(uuid4()),
        "analysis_id": payload.analysis_id or str(uuid4()),
        "changes": changes,
    }
    validate_rewrite_plan(result)
    return {"rewrite_plan_json": result}


def run_plan(payload: dict) -> dict:
    return _plan(PlanRequest.model_validate(payload))


@app.get("/health")
def health() -> dict[str, str]:
    return {"service": "c6-rewrite-planner", "status": "ok"}


@app.post("/api/v1/analyses/{analysis_id}/rewrite-plan", status_code=202)
def rewrite_plan(analysis_id: UUID, payload: PlanRequest) -> dict:
    job_payload = payload.model_dump(mode="json")
    job_payload["analysis_id"] = str(analysis_id)   # inject real analysis_id
    job_id = enqueue("ai_resume_c6.app.main:run_plan", job_payload)
    return {"job_id": job_id, "status": "queued", "analysis_id": str(analysis_id)}


@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: UUID) -> dict:
    return get_celery_job(str(job_id))