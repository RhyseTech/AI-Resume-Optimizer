FROM python:3.12-slim
WORKDIR /app

COPY packages/contracts /app/packages/contracts
RUN pip install --no-cache-dir -e /app/packages/contracts

COPY services/c11-platform /app/services/c11-platform
RUN pip install --no-cache-dir -e /app/services/c11-platform

COPY services/c5-truth-constraints/requirements.txt /tmp/req.txt
RUN pip install --no-cache-dir -r /tmp/req.txt

COPY services/c5-truth-constraints /app/services/c5-truth-constraints
RUN pip install --no-cache-dir -e /app/services/c5-truth-constraints

WORKDIR /app/services/c5-truth-constraints
CMD ["uvicorn", "ai_resume_c5.app.main:app", "--host", "0.0.0.0", "--port", "8005"]
