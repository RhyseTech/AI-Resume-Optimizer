FROM python:3.12-slim
WORKDIR /app

COPY packages/contracts /app/packages/contracts
RUN pip install --no-cache-dir -e /app/packages/contracts

COPY services/c11-platform /app/services/c11-platform
RUN pip install --no-cache-dir -e /app/services/c11-platform

COPY services/c2-jd-parser/requirements.txt /tmp/req.txt
RUN pip install --no-cache-dir -r /tmp/req.txt

COPY services/c2-jd-parser /app/services/c2-jd-parser
RUN pip install --no-cache-dir -e /app/services/c2-jd-parser

WORKDIR /app/services/c2-jd-parser
CMD ["uvicorn", "ai_resume_c2.app.main:app", "--host", "0.0.0.0", "--port", "8002"]
