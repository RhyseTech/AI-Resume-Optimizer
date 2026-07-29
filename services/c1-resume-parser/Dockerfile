FROM python:3.12-slim

WORKDIR /app

# System deps for pdfplumber / python-docx / OCR
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    libglib2.0-0 \
    libsm6 \
    libxrender1 \
    libxext6 \
    && rm -rf /var/lib/apt/lists/*

# Install shared packages first (better layer caching)
COPY packages/contracts /app/packages/contracts
RUN pip install --no-cache-dir -e /app/packages/contracts

COPY services/c11-platform /app/services/c11-platform
RUN pip install --no-cache-dir -e /app/services/c11-platform

# Install service requirements
COPY services/c1-resume-parser/requirements.txt /tmp/req.txt
RUN pip install --no-cache-dir -r /tmp/req.txt

COPY services/c1-resume-parser /app/services/c1-resume-parser
RUN pip install --no-cache-dir -e /app/services/c1-resume-parser

WORKDIR /app/services/c1-resume-parser
CMD ["uvicorn", "ai_resume_c1.app.main:app", "--host", "0.0.0.0", "--port", "8001"]
