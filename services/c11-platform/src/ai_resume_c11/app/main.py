from fastapi.middleware.cors import CORSMiddleware
from ai_resume_c11.config import settings as c11_settings
from fastapi import FastAPI

app = FastAPI(title="AI Resume Optimizer C11 Platform", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=c11_settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)



@app.get("/health")
def health() -> dict[str, str]:
    return {"service": "c11-platform", "status": "ok"}