# AI Resume Optimizer

> **Make your resume clearer, not less truthful.**
>
> An AI-powered, evidence-backed resume analysis and rewriting platform. Every suggested change is traceable to a specific span of text in the original resume. Nothing is invented or amplified — the AI is constrained to surface what is already there, more clearly.

---

## Table of Contents

1. [Overview](#1-overview)
2. [Architecture](#2-architecture)
3. [Component Map](#3-component-map)
4. [Data Flow](#4-data-flow)
5. [Database Schema](#5-database-schema)
6. [API Reference](#6-api-reference)
7. [Shared Contracts Package](#7-shared-contracts-package)
8. [Security Model](#8-security-model)
9. [AI Provider — Groq](#9-ai-provider--groq)
10. [Storage Layer](#10-storage-layer)
11. [Getting Started — Docker (Recommended)](#11-getting-started--docker-recommended)
12. [Getting Started — Local Development](#12-getting-started--local-development)
13. [Environment Variables](#13-environment-variables)
14. [Running Tests](#14-running-tests)
15. [CI Pipeline](#15-ci-pipeline)
16. [Project Structure](#16-project-structure)
17. [Technology Stack](#17-technology-stack)
18. [Roadmap](#18-roadmap)

---

## 1. Overview

The AI Resume Optimizer is a Python microservices monorepo that implements a multi-component pipeline:

```
Upload → Parse → ATS Check → JD Match & Skill Gap →
Rewrite Plan → Truth Gate → AI Rewrite → Score Report → Version History
```

Each component is an independently deployable FastAPI service. All long-running work is executed asynchronously through a shared Celery/Redis job queue. PostgreSQL persists all artifacts. A single-page vanilla-JS frontend (served by nginx) wires the entire pipeline end-to-end.

**Core design principle:** Every AI-generated change must have a `source_evidence_ref` pointing to a real span in the parsed resume. The truth gate rejects any change that cannot be traced back to documented evidence. The rewriter enforces five hard constraints that prevent metric invention, fact amplification, or the addition of credentials never mentioned by the user.

---

## 2. Architecture

```
┌─────────────────────────────────────────────────────────┐
│                     Browser (C10)                        │
│              http://localhost:8010  (nginx)               │
└───────────────────────┬─────────────────────────────────┘
                        │ HTTPS / JWT Bearer
        ┌───────────────┼───────────────────┐
        │               │                   │
   ┌────▼────┐    ┌──────▼──────┐    ┌──────▼──────┐
   │  C9     │    │   C1 / C2   │    │  C3 / C4    │
   │  Auth   │    │  Parsers    │    │  Scoring    │
   │ :8009   │    │ :8001/:8002 │    │ :8003/:8004 │
   └─────────┘    └──────┬──────┘    └──────┬──────┘
                         │                  │
              ┌──────────┼──────────────────┘
              │          │
        ┌─────▼───┐  ┌───▼─────┐
        │  C5 / C6│  │   C7    │
        │ Gate &  │  │Rewriter │
        │ Planner │  │  :8007  │
        │:8005/:06│  └────┬────┘
        └─────────┘       │
                    ┌──────▼──────┐
                    │     C8      │
                    │  Reports &  │
                    │  Versions   │
                    │   :8008     │
                    └──────┬──────┘
                           │
          ┌────────────────┼────────────────┐
          │                │                │
    ┌─────▼─────┐   ┌──────▼──────┐  ┌──────▼──────┐
    │ PostgreSQL│   │    Redis    │  │   Storage   │
    │   :5432   │   │   :6379     │  │ local / S3  │
    └───────────┘   └─────────────┘  └─────────────┘
                           │
                    ┌──────▼──────┐
                    │   Celery    │
                    │   Worker    │
                    └─────────────┘
```

All API services (C1–C9) enqueue tasks into Celery/Redis and return a `job_id` immediately (HTTP 202). The client polls `GET /api/v1/jobs/{job_id}` until `status == "done"`. This pattern keeps every HTTP response under 500 ms regardless of AI processing time.

---

## 3. Component Map

| ID | Service | Port | Responsibility |
|---|---|---|---|
| **C1** | Resume Parser | 8001 | Extract text from PDF/DOCX, detect sections, produce `resume_json` with source spans (uses Groq LLM fallback for hard-to-parse resumes) |
| **C2** | JD Parser | 8002 | Parse job description text into structured `jd_json` using Groq LLM to intelligently extract required and preferred skills |
| **C3** | ATS Check | 8003 | Score resume format/parseability; inspect real file layout for ATS compatibility issues |
| **C4** | Match & Skill Gap | 8004 | JD-match score (0–100) + per-skill classification (Present/Partial/Weak/Missing) using exact, alias, and semantic matching |
| **C5** | Truth Constraint Engine | 8005 | Hard gate: validates a rewrite plan against five truth constraints; rejects changes without evidence |
| **C6** | Rewrite Planner | 8006 | Uses Groq LLM to generate a `RewritePlan` (list of proposed changes with evidence refs and constraint flags) from skill gap analysis |
| **C7** | Resume Rewriter | 8007 | Calls Groq LLM for each approved change; enforces all 5 constraints post-generation; applies changes into `resume_json`; never persists on failure |
| **C8** | Scoring & Reports | 8008 | Re-runs C3+C4 on rewritten content, produces before/after report, persists `ResumeVersion`, exposes version history and rollback |
| **C9** | Auth | 8009 | JWT signup/login/logout/refresh; Argon2 passwords; Redis-backed sliding-window login rate limiter |
| **C10** | Frontend | 8010 | Vanilla JS SPA: auth flow, drag-drop upload, 5-step pipeline progress, score dashboard, before/after diff, evidence links, version history, rollback |
| **C11** | Platform | — | Shared library: Celery queue, PostgreSQL ORM models, persistence helpers, JWT middleware, storage adapters, Alembic migrations |

---

## 4. Data Flow

### Step-by-step pipeline

```
1. User logs in (C9)  →  receives JWT access token + refresh token

2. User uploads resume PDF/DOCX (C1)
   ├── magic-byte check rejects non-PDF/DOCX
   ├── file stored via ObjectStorage (local disk or S3)
   ├── pdfplumber extracts text with multi-column column-sort
   ├── OCR fallback (pytesseract) if < 50 chars extracted
   ├── heading-regex detects sections (experience / education / skills / summary / …)
   └── returns resume_json with source_span on every entry

3. ATS Check (C3)
   ├── inspects real PDF/DOCX bytes for layout flags
   │   (multi_column, tables, images, headers_footers, non_standard_fonts)
   └── returns ats_score 0–100 + issues list

4. JD Parse (C2) + Match (C4)  [optional — only if JD provided]
   ├── C4 checks exact match, alias match (200+ aliases from skill_aliases.yaml),
   │   and semantic similarity (sentence-transformers all-MiniLM-L6-v2)
   └── returns jd_match_score + skill_gap per skill

5. Rewrite Plan (C6)
   └── generates proposed changes with source_evidence_ref + constraint_flags

6. Truth Gate (C5)
   ├── validates every change's source_evidence_ref exists in resume_json
   ├── rejects unknown constraint flags
   └── returns approved_changes + rejected_changes + gate_passed bool

7. AI Rewrite (C7)  [only if gate_passed == true]
   ├── for each approved change:
   │   ├── calls Groq (llama-3.3-70b-versatile, temp=0, json_object mode)
   │   ├── post_validate: all 5 constraints checked against generated text
   │   ├── diff check: must produce a different string (for non-preserve_exact)
   │   └── _apply_change: writes after_text into resume_json via dotted path
   ├── ATOMIC: entire job rejected if any single change fails
   └── returns mutated resume_json + changes diff + token_usage + cost

8. Score Report (C8)
   ├── re-runs C3+C4 internally on rewritten resume_json
   ├── persists ResumeVersion with new scores
   └── returns before/after/delta report

9. Version History / Rollback (C8)
   ├── GET /api/v1/resumes/{id}/versions  →  all versions
   └── POST /api/v1/resumes/{id}/rollback →  creates new version from target
```

### Truth Constraint Enforcement

| Flag | What is blocked |
|---|---|
| `preserve_exact` | Any modification to the source text |
| `no_metric_invention` | New numbers not present in the source |
| `do_not_add` | New proper nouns (companies, tools, institutions) not in the source |
| `do_not_amplify` | Superlative adjectives; numbers larger than the source maximum |
| `require_evidence` | Empty or whitespace-only rewrites |

All five flags are checked **both** at the C5 gate (pre-LLM) and by `post_validate()` in C7 (post-LLM). A change failing either check is rejected and the entire rewrite job is rolled back.

---

## 5. Database Schema

Nine tables managed by Alembic migrations `0001` → `0004`:

```
┌─────────────────┐     ┌──────────────────┐
│   users         │     │  refresh_tokens  │
│─────────────────│     │──────────────────│
│ id (PK UUID)    │────▶│ user_id (FK)     │
│ email (unique)  │     │ token_jti        │
│ password_hash   │     │ expires_at       │
│ is_active       │     │ revoked          │
└─────────────────┘     └──────────────────┘

┌──────────────────┐    ┌──────────────────┐
│ resume_analyses  │    │  rewrite_plans   │
│──────────────────│    │──────────────────│
│ id (PK UUID)     │───▶│ analysis_id (FK) │
│ user_id          │    │ plan_json (JSONB) │
│ resume_id        │    └──────────────────┘
└──────────────────┘

┌──────────────────┐    ┌──────────────────┐
│   resumes        │    │ job_descriptions │
│──────────────────│    │──────────────────│
│ id (PK UUID)     │    │ id (PK UUID)     │
│ user_id          │    │ user_id          │
│ storage_key      │    │ jd_json (JSONB)  │
│ resume_json      │    └──────────────────┘
│ raw_text         │
└──────────────────┘

┌──────────────────────────────────┐
│          resume_versions         │
│──────────────────────────────────│
│ id (PK UUID)                     │
│ resume_id                        │
│ version_number (unique per resume)│
│ content (JSONB)                  │
│ ats_score                        │
│ jd_match_score                   │
│ rewrite_job_id                   │
└──────────────────────────────────┘

┌──────────────────┐    ┌──────────────────┐
│  job_executions  │    │ component_results│
│──────────────────│    │──────────────────│
│ id (Celery ID)   │    │ id (PK UUID)     │
│ task_name        │    │ analysis_id      │
│ status           │    │ component_name   │
│ result (JSONB)   │    │ result_json      │
│ error            │    └──────────────────┘
└──────────────────┘
```

### Migrations

| File | What it creates |
|---|---|
| `0001_wave0_foundation` | `resume_analyses`, `rewrite_plans`, `truth_constraints`, `resume_versions` (initial) |
| `0002_auth` | `users`, `refresh_tokens` |
| `0003_persistence` | `resumes`, `job_descriptions`, `job_executions`, `component_results` |
| `0004_resume_versions` | Adds `rewrite_job_id` column + unique constraint `(resume_id, version_number)` |

---

## 6. API Reference

All services return `application/json`. Mutation endpoints return HTTP 202 with `{"job_id": "...", "status": "queued"}`. Poll `GET /api/v1/jobs/{job_id}` on the same service until `status == "done"`.

### C9 Auth `:8009`

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/auth/signup` | ✗ | Register; returns `access_token` + `refresh_token` |
| `POST` | `/api/v1/auth/login` | ✗ | Login; rate-limited 10/15 min per email |
| `POST` | `/api/v1/auth/refresh` | ✗ | Rotate refresh token; returns new pair |
| `POST` | `/api/v1/auth/logout` | ✗ | Revoke refresh token |
| `GET`  | `/api/v1/auth/session` | ✓ | Validate access token; returns `user_id` + email |

### C1 Resume Parser `:8001`

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/resumes/{resume_id}/parse` | ✓ | Upload PDF/DOCX; returns `job_id` |
| `GET`  | `/api/v1/jobs/{job_id}` | ✓ | Poll job; result contains `resume_json`, `parse_confidence`, `layout_flags` |

### C2 JD Parser `:8002`

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/jds/parse` | ✓ | Parse JD text; body `{"jd_id": "...", "raw_text": "..."}` |

### C3 ATS Check `:8003`

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/analyses/{analysis_id}/ats-check` | ✓ | Body: `resume_json` + optional `raw_file_bytes_b64` |
| `GET`  | `/api/v1/jobs/{job_id}` | ✓ | Poll; result: `ats_score`, `format_score`, `parseability_score`, `issues`, `layout_flags` |

### C4 Match & Skill Gap `:8004`

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/analyses/{analysis_id}/jd-match` | ✓ | Body: `resume_json` + `jd_json` |
| `GET`  | `/api/v1/jobs/{job_id}` | ✓ | Poll; result: `jd_match_score`, `component_breakdown`, `skill_gap[]` |

### C5 Truth Constraint Engine `:8005`

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/rewrite-plans/{plan_id}/validate` | ✓ | Body: `resume_json` + `rewrite_plan_json` |
| `GET`  | `/api/v1/jobs/{job_id}` | ✓ | Poll; result: `approved_changes[]`, `rejected_changes[]`, `gate_passed` |

### C6 Rewrite Planner `:8006`

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/analyses/{analysis_id}/rewrite-plan` | ✓ | Body: `resume_json` + `skill_gap[]` |
| `GET`  | `/api/v1/jobs/{job_id}` | ✓ | Poll; result: `rewrite_plan_json` |

### C7 Resume Rewriter `:8007`

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/analyses/{analysis_id}/rewrite` | ✓ | Body: `user_id`, `resume_json`, `gate_passed`, `approved_changes[]`; rate-limited 3/hour per user |
| `GET`  | `/api/v1/jobs/{job_id}` | ✓ | Poll; result: mutated `resume_json`, `changes[]`, `token_usage`, `groq_estimated_cost_usd` |

### C8 Scoring & Reports `:8008`

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/analyses/{analysis_id}/report` | ✓ | Body: both resume JSONs + scores; persists version |
| `GET`  | `/api/v1/analyses/{analysis_id}/report` | ✓ | Fetch stored report |
| `GET`  | `/api/v1/resumes/{resume_id}/versions` | ✓ | List all versions (oldest→newest) |
| `GET`  | `/api/v1/resumes/{resume_id}/versions/{n}` | ✓ | Fetch a specific version with full content |
| `POST` | `/api/v1/resumes/{resume_id}/rollback` | ✓ | Body: `{"target_version": n}`; creates new version from target |

All services expose `GET /health` (no auth required).

---

## 7. Shared Contracts Package

`packages/contracts` defines the three versioned JSON schemas (Draft 2020-12) shared across all services:

| Schema | Validates |
|---|---|
| `resume.schema.json` | `resume_json` payload from C1 |
| `jd.schema.json` | `jd_json` payload from C2 |
| `rewrite-plan.schema.json` | `RewritePlan` payload from C6 |

Usage:

```python
from ai_resume_contracts import validate_resume, validate_jd, validate_rewrite_plan

validate_resume(payload)          # raises ValueError on schema violation
validate_rewrite_plan(plan_json)  # used by C5 and C6
```

**Contract version:** `1.0.0` — no service should define its own duplicate payload schema.

---

## 8. Security Model

### Authentication
- **Algorithm:** HS256 JWT with `sub` (user_id), `type` (access/refresh), `iss`, `iat`, `exp`, `jti` claims
- **Access token:** 15-minute lifetime (configurable)
- **Refresh token:** 30-day lifetime; single-use rotation; stored in `refresh_tokens` table; revoked on logout
- **Passwords:** Argon2id via `pwdlib` — the recommended algorithm

### Authorization
- All mutation endpoints require `Authorization: Bearer <access_token>`
- Shared `require_auth` FastAPI dependency in `ai_resume_c11.jwt_auth`
- `user_id` from JWT is passed into every Celery job so artifacts are always owner-tagged

### Rate Limiting
- **Login:** 10 attempts / 15 min per email (Redis sliding-window sorted set)
- **Rewrite (C7):** 3 rewrites / 1 hour per user_id (Redis sliding-window sorted set)
- Both fall back to in-process `defaultdict(deque)` if Redis is unavailable

### Upload Security
- **Magic-byte check:** `%PDF` for PDFs, `PK\x03\x04` for DOCX — non-matching files rejected before any processing
- **Size limit:** 5 MB (configurable via `MAX_UPLOAD_BYTES`)
- **MIME type check:** `Content-Type` must match allowed types
- **Extension check:** `.pdf` or `.docx` only

### Secrets Validation
- `JWT_SECRET_KEY` must be ≥ 16 characters; placeholder value triggers a startup warning

---

## 9. AI Provider — Groq

C7 uses [Groq](https://console.groq.com/) with `llama-3.3-70b-versatile`.

| Setting | Default | Description |
|---|---|---|
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Model name |
| `GROQ_API_KEY` | _(required)_ | Your Groq API key |
| `groq_timeout_seconds` | `30` | Per-request timeout |
| `groq_max_retries` | `2` | Retries on transient errors with exponential backoff |
| `groq_cost_per_1k_tokens` | `$0.0006` | For cost estimation in responses |

**Free-plan limits (verify at [Groq rate limits](https://console.groq.com/docs/rate-limits)):**
- 30 requests/minute
- 1,000 requests/day
- 12,000 tokens/minute

These limits must be observed alongside the application-level per-user rate limit (3 rewrites/hour).

Groq is called with `temperature=0` and `response_format: {type: "json_object"}` for deterministic, parseable output.

---

## 10. Storage Layer

Raw resume files are stored via the `ObjectStorage` facade in `ai_resume_c11.storage`.

| Backend | `STORAGE_BACKEND` value | Use case |
|---|---|---|
| `LocalDiskAdapter` | `local` (default) | Development — writes to `./uploads/` |
| `S3Adapter` | `s3` | Production — AWS S3 with `ServerSideEncryption: AES256` |
| Azure Blob | `azure` | Not yet implemented |

**Magic-byte validation is always applied** before any write, regardless of backend. Files failing the check are rejected at the upload endpoint before any parsing occurs.

Each stored file is recorded as `storage_key` on the `resumes` table row.

---

## 11. Getting Started — Docker (Recommended)

### Prerequisites
- Docker Desktop 4.x+
- A Groq API key (get one free at [console.groq.com](https://console.groq.com/))

### Steps

```bash
# 1. Clone and enter the project
cd "AI Resume Optimizer"

# 2. Create your .env from the example
cp .env.example .env

# 3. Edit .env — set your GROQ_API_KEY and a strong JWT_SECRET_KEY
#    Generate a secret: python -c "import secrets; print(secrets.token_hex(32))"
nano .env

# 4. Build and start everything
docker compose up -d

# 5. Migrations run automatically via the migrator service.
#    Check they completed:
docker compose logs migrator

# 6. Open the app
open http://localhost:8010
```

**All service ports:**

| Port | Service |
|---|---|
| 8001 | C1 Resume Parser |
| 8002 | C2 JD Parser |
| 8003 | C3 ATS Check |
| 8004 | C4 Match & Skill Gap |
| 8005 | C5 Truth Constraints |
| 8006 | C6 Rewrite Planner |
| 8007 | C7 Resume Rewriter |
| 8008 | C8 Scoring & Reports |
| 8009 | C9 Auth |
| 8010 | C10 Frontend (nginx) |
| 5432 | PostgreSQL |
| 6379 | Redis |

### Health checks

```bash
for port in 8001 8002 8003 8004 8005 8006 8007 8008 8009; do
  echo -n "Port $port: "; curl -s http://localhost:$port/health | python -m json.tool
done
```

---

## 12. Getting Started — Local Development

Requires Python 3.12+, a running PostgreSQL 16 instance, and a running Redis 7 instance.

```bash
# 1. Install all packages in editable mode
pip install \
  -e packages/contracts \
  -e services/c11-platform \
  -e services/c1-resume-parser \
  -e services/c2-jd-parser \
  -e services/c3-ats-check \
  -e services/c4-match-skill-gap \
  -e services/c5-truth-constraints \
  -e services/c6-rewrite-planner \
  -e services/c7-resume-rewriter \
  -e services/c8-scoring-reports \
  -e services/c9-auth

pip install -r requirements-dev.txt

# 2. Copy and configure .env
cp .env.example .env
# Edit .env: set DATABASE_URL, REDIS_URL, JWT_SECRET_KEY, GROQ_API_KEY

# 3. Apply all migrations
alembic -c services/c11-platform/alembic.ini upgrade head

# 4. Start Celery worker (keep this running in a separate terminal)
cd services/c11-platform
celery -A ai_resume_c11.queue:celery_app worker --loglevel=info

# 5. Start each API service in separate terminals
uvicorn ai_resume_c9.app.main:app  --reload --port 8009
uvicorn ai_resume_c1.app.main:app  --reload --port 8001
uvicorn ai_resume_c2.app.main:app  --reload --port 8002
uvicorn ai_resume_c3.app.main:app  --reload --port 8003
uvicorn ai_resume_c4.app.main:app  --reload --port 8004
uvicorn ai_resume_c5.app.main:app  --reload --port 8005
uvicorn ai_resume_c6.app.main:app  --reload --port 8006
uvicorn ai_resume_c7.app.main:app  --reload --port 8007
uvicorn ai_resume_c8.app.main:app  --reload --port 8008

# 6. Serve the frontend
cd services/c10-frontend
python -m http.server 8010
# or: npx serve . -l 8010
```

**For quick unit tests without any external services** (Celery runs tasks synchronously in-process):

```bash
CELERY_TASK_ALWAYS_EAGER=true pytest services/tests/ -v
```

---

## 13. Environment Variables

Copy `.env.example` to `.env` and fill in the values. All variables are optional in development except where marked **required**.

| Variable | Default | Required | Description |
|---|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://resume_optimizer:resume_optimizer@localhost:5432/resume_optimizer` | ✓ | PostgreSQL connection string (psycopg v3) |
| `REDIS_URL` | `redis://localhost:6379/0` | ✓ | Redis URL for Celery broker and rate limiting |
| `CELERY_TASK_ALWAYS_EAGER` | `false` | — | Set `true` in tests to run tasks synchronously |
| `JWT_SECRET_KEY` | _(placeholder)_ | ✓ | At least 16 chars; rotate before any deployment |
| `JWT_ISSUER` | `ai-resume-optimizer` | — | JWT `iss` claim |
| `ACCESS_TOKEN_MINUTES` | `15` | — | Access token lifetime |
| `REFRESH_TOKEN_DAYS` | `30` | — | Refresh token lifetime |
| `MAX_UPLOAD_BYTES` | `5242880` | — | Max file upload size (5 MB) |
| `GROQ_API_KEY` | _(empty)_ | ✓ for C7 | Your Groq API key |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | — | Groq model name |
| `STORAGE_BACKEND` | `local` | — | `local`, `s3`, or `azure` |
| `STORAGE_LOCAL_PATH` | `./uploads` | — | Directory for local storage |
| `STORAGE_S3_BUCKET` | _(empty)_ | for S3 | AWS S3 bucket name |
| `CORS_ORIGINS` | `["http://localhost:8010"]` | — | Allowed CORS origins (JSON array) |

> ⚠️ **Security:** Never commit a real `GROQ_API_KEY` or `JWT_SECRET_KEY` to source control. The `.env` file is listed in `.gitignore`.

---

## 14. Running Tests

```bash
# All unit + contract tests (no PostgreSQL or Redis needed)
CELERY_TASK_ALWAYS_EAGER=true pytest services/tests/ packages/contracts/tests/ -v

# Adversarial constraint tests for C7
CELERY_TASK_ALWAYS_EAGER=true pytest services/tests/test_c7_adversarial.py -v

# End-to-end pipeline test (C1→C3→C4→C5→C7→C8 in-process)
CELERY_TASK_ALWAYS_EAGER=true pytest services/tests/test_end_to_end_flow.py -v

# Parser accuracy benchmark
CELERY_TASK_ALWAYS_EAGER=true pytest services/tests/test_parser_accuracy.py -v

# Database integration tests (requires running PostgreSQL)
DATABASE_URL=postgresql+psycopg://... pytest services/tests/test_db_integration.py -v

# Lint
ruff check .
```

### Test coverage

| Test file | What it covers |
|---|---|
| `test_c7_adversarial.py` | All 5 constraint flags, dotted-path mutation, gate failures, malformed/identical Groq output, atomicity (second change failure must reject entire job) |
| `test_c7_rewriter.py` | C7 unit tests for evidence extraction and basic rewrite flow |
| `test_db_integration.py` | JobExecution, Resume artifact, ResumeVersion lifecycle (persist/load/rollback), ComponentResult, unique constraint enforcement |
| `test_end_to_end_flow.py` | Full pipeline in-process: parse → ATS → match → gate → rewrite → report |
| `test_parser_accuracy.py` | Synthetic PDF confidence ≥ 0.70, section detection, schema field presence, empty-PDF edge case |
| `test_wave_services.py` | C4 skill scoring formula/thresholds, C5 gate rejection, C8 composite calculation |
| `packages/contracts/tests/` | JSON schema validation for all three contract types |

---

## 15. CI Pipeline

GitHub Actions workflow at `.github/workflows/ci.yml` runs four jobs on every push to `main` / `develop` and on pull requests:

| Job | What runs |
|---|---|
| **Unit & Contract Tests** | Full pytest suite with real Postgres + Redis services; migrations applied first |
| **Adversarial Tests** | `test_c7_adversarial.py` — all constraint violations, provider failures, atomicity |
| **DB Integration Tests** | `test_db_integration.py` — version lifecycle, rollback, unique constraint |
| **Parser Accuracy** | `test_parser_accuracy.py` — synthetic PDF benchmark |
| **Docker Build Smoke** | Builds all images, runs migrations, `curl /health` on all 9 API services |

---

## 16. Project Structure

```
AI Resume Optimizer/
│
├── .env.example                     # Environment variable template
├── .gitignore
├── .github/
│   └── workflows/
│       └── ci.yml                   # GitHub Actions CI pipeline
├── docker-compose.yml               # Full stack: all services + postgres + redis + worker
├── pyproject.toml                   # Pytest config + Ruff lint settings
├── requirements-dev.txt             # Dev dependencies (pytest, httpx, ruff)
│
├── packages/
│   └── contracts/                   # Shared versioned JSON schemas + validators
│       ├── schemas/v1/
│       │   ├── resume.schema.json
│       │   ├── jd.schema.json
│       │   └── rewrite-plan.schema.json
│       └── src/ai_resume_contracts/
│           ├── __init__.py          # validate_resume, validate_jd, validate_rewrite_plan
│           ├── validation.py        # JSON Schema Draft 2020-12 validators
│           └── jobs.py              # JobStore helper
│
└── services/
    ├── c1-resume-parser/            # PDF/DOCX extraction, section detection, OCR
    │   ├── Dockerfile
    │   └── src/ai_resume_c1/app/main.py
    │
    ├── c2-jd-parser/                # Job description text → jd_json
    │   └── Dockerfile
    │
    ├── c3-ats-check/                # ATS compatibility scoring with real file inspection
    │   ├── Dockerfile
    │   └── src/ai_resume_c3/app/main.py
    │
    ├── c4-match-skill-gap/          # JD match scoring + skill gap analysis
    │   ├── Dockerfile
    │   ├── src/ai_resume_c4/
    │   │   ├── app/main.py          # Scoring engine with alias + semantic matching
    │   │   └── skill_aliases.yaml   # 70+ canonical skills, 200+ aliases
    │
    ├── c5-truth-constraints/        # Hard gate: evidence + constraint flag validation
    │   ├── Dockerfile
    │   └── src/ai_resume_c5/app/main.py
    │
    ├── c6-rewrite-planner/          # Rewrite plan generator from skill gaps
    │   ├── Dockerfile
    │   └── src/ai_resume_c6/app/main.py
    │
    ├── c7-resume-rewriter/          # Groq-backed rewriter with 5-constraint enforcement
    │   ├── Dockerfile
    │   └── src/ai_resume_c7/
    │       ├── rewriter.py          # Core logic: validate, call Groq, apply, validate
    │       ├── config.py            # GROQ_* + rate limit settings
    │       ├── rate_limit.py        # In-process fallback limiter
    │       ├── rate_limit_redis.py  # Redis sliding-window limiter
    │       └── app/main.py          # FastAPI routes
    │
    ├── c8-scoring-reports/          # Before/after scoring, version history, rollback
    │   ├── Dockerfile
    │   └── src/ai_resume_c8/app/main.py
    │
    ├── c9-auth/                     # JWT auth: signup/login/refresh/logout
    │   ├── Dockerfile
    │   └── src/ai_resume_c9/
    │       ├── app/main.py          # Auth routes
    │       ├── models.py            # User, RefreshToken
    │       ├── security.py          # JWT issue/decode + Argon2 passwords
    │       └── rate_limit.py        # Redis login rate limiter
    │
    ├── c10-frontend/                # Vanilla JS SPA
    │   └── index.html               # Auth + upload + pipeline + dashboard + diff + rollback
    │
    ├── c11-platform/                # Shared platform library
    │   ├── Dockerfile.worker        # Celery worker (all service tasks)
    │   ├── alembic.ini
    │   ├── migrations/versions/
    │   │   ├── 0001_wave0_foundation.py
    │   │   ├── 0002_auth.py
    │   │   ├── 0003_persistence.py
    │   │   └── 0004_resume_versions.py
    │   └── src/ai_resume_c11/
    │       ├── config.py            # Shared settings with JWT validation
    │       ├── db.py                # SQLAlchemy engine + session
    │       ├── models.py            # All ORM models
    │       ├── persistence.py       # CRUD helpers + version lifecycle
    │       ├── job_backend.py       # Celery task executor + enqueue/get_job
    │       ├── queue.py             # Celery app + broker config
    │       ├── storage.py           # LocalDiskAdapter, S3Adapter, ObjectStorage
    │       └── jwt_auth.py          # Shared require_auth dependency
    │
    └── tests/                       # Cross-service integration tests
        ├── test_c7_adversarial.py
        ├── test_c7_rewriter.py
        ├── test_db_integration.py
        ├── test_end_to_end_flow.py
        ├── test_parser_accuracy.py
        └── test_wave_services.py
```

---

## 17. Technology Stack

### Backend

| Layer | Technology |
|---|---|
| API framework | FastAPI 0.115+ |
| ASGI server | Uvicorn (standard) |
| Async task queue | Celery 5.4+ with Redis broker |
| ORM | SQLAlchemy 2.0+ (mapped_column / Mapped style) |
| Migrations | Alembic 1.13+ |
| Database | PostgreSQL 16 (JSONB for structured payloads) |
| Cache / queue | Redis 7 |
| PDF extraction | pdfplumber 0.11+ |
| DOCX extraction | python-docx 1.1+ |
| OCR fallback | pytesseract + Pillow |
| Skill matching | sentence-transformers 3.0+ (`all-MiniLM-L6-v2`) |
| Alias ontology | PyYAML (skill_aliases.yaml — 200+ aliases) |
| Schema validation | jsonschema (Draft 2020-12) |
| JWT | PyJWT 2.9+ (HS256) |
| Password hashing | pwdlib[argon2] |
| HTTP client | httpx 0.27+ (C7 → Groq) |
| AI provider | Groq (`llama-3.3-70b-versatile`) |
| Storage | boto3 1.35+ (S3); local disk (dev) |
| Settings | pydantic-settings 2.5+ |
| Linting | Ruff 0.6+ |
| Testing | pytest 8.0+ |

### Frontend

| Layer | Technology |
|---|---|
| Framework | Vanilla JS (ES2020) SPA |
| Served by | nginx:alpine |
| Font | Inter (Google Fonts) |
| Design | Dark glassmorphism, HSL color palette, micro-animations |

### Infrastructure

| Component | Technology |
|---|---|
| Containerisation | Docker + Docker Compose v2 |
| CI | GitHub Actions |
| Service discovery | Static ports (8001–8010) |

---

## 18. Roadmap

### Currently production-ready (~90%)
- ✅ Full C1–C9 service pipeline
- ✅ JWT auth with refresh rotation
- ✅ Redis rate limiting on login and rewrite
- ✅ Magic-byte file validation
- ✅ All 5 truth constraints enforced pre- and post-LLM
- ✅ Atomic rewrites (rollback on any failure)
- ✅ Resume version history and rollback
- ✅ Before/after score re-computation on rewritten content
- ✅ Full CI pipeline with 5 job categories
- ✅ Docker Compose with health checks and dependency ordering
- ✅ Groq token usage and cost tracking

### Remaining work
- 🔲 Azure Blob storage adapter
- 🔲 Virus/malware scanning on upload (ClamAV or cloud SaaS)
- 🔲 User-triggered GDPR/CCPA data deletion endpoint
- 🔲 Raw file retention policy and automated deletion workflow
- 🔲 TLS termination in production nginx config
- 🔲 Structured JSON logging middleware on all services
- 🔲 APM / distributed tracing (OpenTelemetry)
- 🔲 Benchmark fixture PDFs for real parser accuracy validation (≥ 89% confidence target)
- 🔲 C1 multi-column and OCR accuracy improvements for complex layouts
- 🔲 C4 experience_years and education matching logic

---

## Contributing

1. Run `ruff check .` before pushing.
2. New service code must import schemas only from `ai_resume_contracts` — never define duplicate payload schemas.
3. New database tables require a new Alembic migration file in `services/c11-platform/migrations/versions/`.
4. All rewrite changes must include a `source_evidence_ref` pointing to a real `span_id` in `resume_json`.
5. Tests that require PostgreSQL must use the `skipif` guard pattern from `test_db_integration.py`.

---

*AI Resume Optimizer — built with the conviction that AI should make you clearer, not fabricate credentials you don't have.*
