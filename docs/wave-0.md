# Wave 0 Foundation

## Services

- C11: `uvicorn ai_resume_c11.app.main:app --reload --port 8011`
- C9: `uvicorn ai_resume_c9.app.main:app --reload --port 8009`

Run both commands with `PYTHONPATH=packages/contracts/src;services/c11-platform/src;services/c9-auth/src` after installing the package requirements.

## Database
Ensure PostgreSQL and Redis are running locally on your system, then run:

```text
alembic -c services/c11-platform/alembic.ini upgrade head
```

The migrations create the Section 12 foundation tables plus the C9 `users` and `refresh_tokens` tables.

## Celery worker

With Redis running, start a worker from the repository root:

```text
celery -A ai_resume_c11.queue:celery_app worker --loglevel=INFO
```

Use `CELERY_TASK_ALWAYS_EAGER=true` only for local tests. Production job status is read from the Redis-backed Celery result backend.

## Contract policy

The only published contracts are the versioned files under `packages/contracts/schemas/v1`. Evidence references use the stable `source_span.span_id` value from `resume_json`; rewrite plans must carry that reference and any applicable Section 11 constraint flags.
