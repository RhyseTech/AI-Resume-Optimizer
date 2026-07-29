FROM python:3.12-slim
WORKDIR /app

COPY packages/contracts /app/packages/contracts
RUN pip install --no-cache-dir -e /app/packages/contracts

COPY services/c11-platform /app/services/c11-platform
RUN pip install --no-cache-dir -e /app/services/c11-platform

COPY services/c3-ats-check/requirements.txt /tmp/req.txt
RUN pip install --no-cache-dir -r /tmp/req.txt

COPY services/c3-ats-check /app/services/c3-ats-check
RUN pip install --no-cache-dir -e /app/services/c3-ats-check

WORKDIR /app/services/c3-ats-check
CMD ["uvicorn", "ai_resume_c3.app.main:app", "--host", "0.0.0.0", "--port", "8003"]
