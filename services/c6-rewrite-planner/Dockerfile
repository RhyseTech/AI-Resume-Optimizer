FROM python:3.12-slim
WORKDIR /app

COPY packages/contracts /app/packages/contracts
RUN pip install --no-cache-dir -e /app/packages/contracts

COPY services/c11-platform /app/services/c11-platform
RUN pip install --no-cache-dir -e /app/services/c11-platform

COPY services/c6-rewrite-planner/requirements.txt /tmp/req.txt
RUN pip install --no-cache-dir -r /tmp/req.txt

COPY services/c6-rewrite-planner /app/services/c6-rewrite-planner
RUN pip install --no-cache-dir -e /app/services/c6-rewrite-planner

WORKDIR /app/services/c6-rewrite-planner
CMD ["uvicorn", "ai_resume_c6.app.main:app", "--host", "0.0.0.0", "--port", "8006"]
