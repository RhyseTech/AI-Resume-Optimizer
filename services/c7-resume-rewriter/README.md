# C7 Resume Rewriter

Uses Groq `llama-3.3-70b-versatile` through `GROQ_API_KEY` and `GROQ_MODEL`.

The service refuses to call Groq unless C5 returns `gate_passed: true` and every approved change references an existing resume evidence span. It applies a 30-second timeout, two retries with exponential backoff, and a default per-user limit of three rewrites per hour.
