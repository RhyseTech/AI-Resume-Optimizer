@echo off
title ARO-C7-Rewriter
SET CORS_ORIGINS=http://localhost:8010,http://127.0.0.1:8010
SET MAX_UPLOAD_BYTES=5242880
SET REDIS_URL=redis://localhost:6379/0
SET JWT_ISSUER=ai-resume-optimizer
SET GROQ_API_KEY=your-groq-api-key-here
SET ACCESS_TOKEN_MINUTES=60
SET DATABASE_URL=sqlite:///./resume_optimizer.db
SET CELERY_TASK_ALWAYS_EAGER=true
SET JWT_SECRET_KEY=local-dev-secret-key-change-before-prod
SET GROQ_MODEL=llama-3.3-70b-versatile
SET STORAGE_LOCAL_PATH=./uploads
SET REFRESH_TOKEN_DAYS=30
SET STORAGE_BACKEND=local
cd /d "R:\Company Portal\products\2.Carrer_Copilot\AI Resume Optimizer"
uvicorn ai_resume_c7.app.main:app --reload --port 8007
pause
