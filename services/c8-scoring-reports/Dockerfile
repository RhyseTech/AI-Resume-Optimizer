FROM python:3.12-slim
WORKDIR /app

COPY packages/contracts /app/packages/contracts
RUN pip install --no-cache-dir -e /app/packages/contracts

COPY services/c11-platform /app/services/c11-platform
RUN pip install --no-cache-dir -e /app/services/c11-platform

# C8 calls C3 + C4 internally
COPY services/c3-ats-check /app/services/c3-ats-check
RUN pip install --no-cache-dir -e /app/services/c3-ats-check
COPY services/c4-match-skill-gap/requirements.txt /tmp/c4req.txt
RUN pip install --no-cache-dir -r /tmp/c4req.txt
COPY services/c4-match-skill-gap /app/services/c4-match-skill-gap
RUN pip install --no-cache-dir -e /app/services/c4-match-skill-gap

COPY services/c8-scoring-reports/requirements.txt /tmp/req.txt
RUN pip install --no-cache-dir -r /tmp/req.txt

COPY services/c8-scoring-reports /app/services/c8-scoring-reports
RUN pip install --no-cache-dir -e /app/services/c8-scoring-reports

WORKDIR /app/services/c8-scoring-reports
CMD ["uvicorn", "ai_resume_c8.app.main:app", "--host", "0.0.0.0", "--port", "8008"]
