FROM python:3.12-slim
WORKDIR /app

COPY packages/contracts /app/packages/contracts
RUN pip install --no-cache-dir -e /app/packages/contracts

COPY services/c11-platform /app/services/c11-platform
RUN pip install --no-cache-dir -e /app/services/c11-platform

COPY services/c7-resume-rewriter/requirements.txt /tmp/req.txt
RUN pip install --no-cache-dir -r /tmp/req.txt

COPY services/c7-resume-rewriter /app/services/c7-resume-rewriter
RUN pip install --no-cache-dir -e /app/services/c7-resume-rewriter

WORKDIR /app/services/c7-resume-rewriter
CMD ["uvicorn", "ai_resume_c7.app.main:app", "--host", "0.0.0.0", "--port", "8007"]
