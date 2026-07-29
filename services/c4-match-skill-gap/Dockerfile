FROM python:3.12-slim
WORKDIR /app

COPY packages/contracts /app/packages/contracts
RUN pip install --no-cache-dir -e /app/packages/contracts

COPY services/c11-platform /app/services/c11-platform
RUN pip install --no-cache-dir -e /app/services/c11-platform

COPY services/c4-match-skill-gap/requirements.txt /tmp/req.txt
RUN pip install --no-cache-dir -r /tmp/req.txt
# Pre-download the sentence-transformers model at build time
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')" || true

COPY services/c4-match-skill-gap /app/services/c4-match-skill-gap
RUN pip install --no-cache-dir -e /app/services/c4-match-skill-gap

WORKDIR /app/services/c4-match-skill-gap
CMD ["uvicorn", "ai_resume_c4.app.main:app", "--host", "0.0.0.0", "--port", "8004"]
