FROM python:3.12-slim
WORKDIR /app

COPY packages/contracts /app/packages/contracts
RUN pip install --no-cache-dir -e /app/packages/contracts

COPY services/c11-platform /app/services/c11-platform
RUN pip install --no-cache-dir -e /app/services/c11-platform

COPY services/c9-auth/requirements.txt /tmp/req.txt
RUN pip install --no-cache-dir -r /tmp/req.txt

COPY services/c9-auth /app/services/c9-auth
RUN pip install --no-cache-dir -e /app/services/c9-auth

WORKDIR /app/services/c9-auth
CMD ["uvicorn", "ai_resume_c9.app.main:app", "--host", "0.0.0.0", "--port", "8009"]
