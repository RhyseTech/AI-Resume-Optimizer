"""
setup_local.py -- One-shot local dev setup for AI Resume Optimizer.

What this script does:
  1. Installs all missing Python packages into the current environment
  2. Creates the SQLite database and all tables (bypasses Alembic)
  3. Writes a ready-to-use .env.local if one does not exist
  4. Prints the commands to start all 9 API services

Usage:
    python setup_local.py
    python setup_local.py --install     # also install/upgrade packages
    python setup_local.py --reset-db    # delete and recreate the database
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
DB_PATH = ROOT / "resume_optimizer.db"
ENV_LOCAL = ROOT / ".env.local"

PACKAGES = [
    "fastapi>=0.115,<1.0",
    "uvicorn[standard]>=0.30,<1.0",
    "pdfplumber>=0.11,<1.0",
    "python-docx>=1.1,<2.0",
    "python-multipart>=0.0.9,<1.0",
    "sentence-transformers>=3.0,<6.0",
    "PyYAML>=6.0",
    "jsonschema>=4.20",
    "pydantic>=2.8,<3.0",
    "pydantic-settings>=2.5,<3.0",
    "pydantic[email]>=2.8,<3.0",
    "PyJWT>=2.9,<3.0",
    "pwdlib[argon2]>=0.2,<1.0",
    "SQLAlchemy>=2.0,<3.0",
    "celery[redis]>=5.4,<6.0",
    "httpx>=0.27,<1.0",
    "redis>=5.0",
    "pytest>=8.0,<9.0",
]

EDITABLE = [
    "packages/contracts",
    "services/c11-platform",
    "services/c1-resume-parser",
    "services/c2-jd-parser",
    "services/c3-ats-check",
    "services/c4-match-skill-gap",
    "services/c5-truth-constraints",
    "services/c6-rewrite-planner",
    "services/c7-resume-rewriter",
    "services/c8-scoring-reports",
    "services/c9-auth",
]

SERVICES = [
    ("C9  Auth",            8009, "ai_resume_c9.app.main:app"),
    ("C1  Resume Parser",   8001, "ai_resume_c1.app.main:app"),
    ("C2  JD Parser",       8002, "ai_resume_c2.app.main:app"),
    ("C3  ATS Check",       8003, "ai_resume_c3.app.main:app"),
    ("C4  Skill Gap",       8004, "ai_resume_c4.app.main:app"),
    ("C5  Truth Gate",      8005, "ai_resume_c5.app.main:app"),
    ("C6  Rewrite Planner", 8006, "ai_resume_c6.app.main:app"),
    ("C7  Rewriter",        8007, "ai_resume_c7.app.main:app"),
    ("C8  Reports",         8008, "ai_resume_c8.app.main:app"),
]


def pip_install(*args: str) -> None:
    """
    Run pip install. We use subprocess.run (not check_call) because pip exits with
    code 1 when it detects dependency conflicts in OTHER installed packages (e.g. airflow,
    embedchain). Those conflicts are not caused by us and don't prevent our packages from
    installing correctly. We only fail if the target package itself could not be installed.
    """
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--quiet",
         "--no-warn-script-location", *args],
        capture_output=True,
        text=True,
    )
    # pip exit code 1 = dependency conflicts (may still have installed successfully)
    # We re-raise only on hard errors (missing package, no matching version, etc.)
    if result.returncode not in (0, 1):
        print(result.stderr[-2000:] if result.stderr else "pip failed (no output)")
        raise RuntimeError(f"pip install failed with exit code {result.returncode}")
    # Surface actual errors (not just conflict warnings)
    if result.returncode == 1:
        stderr = result.stderr or ""
        if "ERROR: Could not find" in stderr or "ERROR: No matching" in stderr or \
           "does not appear to be a Python project" in stderr:
            print(stderr[-3000:])
            raise RuntimeError("pip install failed — see error above")


def install_packages() -> None:
    print("\n[INSTALL] Installing Python packages ...")
    pip_install(*PACKAGES)
    print("[INSTALL] Installing local editable packages ...")
    for rel_path in EDITABLE:
        full = ROOT / rel_path
        if full.exists():
            pip_install("-e", str(full))
            print(f"          installed: {rel_path}")
        else:
            print(f"          WARNING: {rel_path} not found, skipping")
    print("[OK] All packages installed.\n")


def create_sqlite_db(reset: bool = False) -> None:
    if reset and DB_PATH.exists():
        DB_PATH.unlink()
        print(f"[RESET] Deleted {DB_PATH}")

    if DB_PATH.exists():
        print(f"[OK] Database already exists at {DB_PATH}")
        return

    print("[DB] Creating SQLite database and tables ...")
    os.environ.setdefault("DATABASE_URL", f"sqlite:///{DB_PATH}")
    os.environ.setdefault("JWT_SECRET_KEY", "local-dev-secret-key-change-before-prod")
    os.environ.setdefault("CELERY_TASK_ALWAYS_EAGER", "true")
    os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
    os.environ.setdefault("STORAGE_BACKEND", "local")

    try:
        from ai_resume_c11.db import Base, engine  # noqa: PLC0415
        import ai_resume_c11.models  # noqa: F401, PLC0415
        import ai_resume_c9.models   # noqa: F401, PLC0415
        Base.metadata.create_all(bind=engine)
        tables = sorted(Base.metadata.tables.keys())
        print(f"[OK] Created {DB_PATH.name}")
        print(f"     Tables: {', '.join(tables)}")
    except Exception as exc:
        print(f"[ERROR] {exc}")
        print("        Run with --install first.")
        sys.exit(1)


def write_env_local() -> None:
    if ENV_LOCAL.exists():
        print(f"[OK] .env.local already exists -- skipping creation")
        return
    ENV_LOCAL.write_text(
        "# Auto-generated by setup_local.py\n"
        f"DATABASE_URL=sqlite:///{DB_PATH}\n"
        "REDIS_URL=redis://localhost:6379/0\n"
        "CELERY_TASK_ALWAYS_EAGER=true\n"
        "JWT_SECRET_KEY=local-dev-secret-key-change-before-prod\n"
        "JWT_ISSUER=ai-resume-optimizer\n"
        "ACCESS_TOKEN_MINUTES=60\n"
        "REFRESH_TOKEN_DAYS=30\n"
        "MAX_UPLOAD_BYTES=5242880\n"
        "STORAGE_BACKEND=local\n"
        "STORAGE_LOCAL_PATH=./uploads\n"
        "GROQ_API_KEY=your-groq-api-key-here\n"
        "GROQ_MODEL=llama-3.3-70b-versatile\n"
        'CORS_ORIGINS=["http://localhost:8010","http://127.0.0.1:8010"]\n',
        encoding="utf-8",
    )
    print(f"[OK] Created {ENV_LOCAL}")


def print_instructions() -> None:
    groq_ok = ENV_LOCAL.exists() and "your-groq-api-key-here" not in ENV_LOCAL.read_text(encoding="utf-8")

    print("\n" + "=" * 70)
    print("  AI Resume Optimizer -- Ready to run locally")
    print("=" * 70)

    if not groq_ok:
        print()
        print("  ACTION: Edit .env.local and set GROQ_API_KEY")
        print("          Free key: https://console.groq.com/")
        print("          (All features work without it except the AI Rewrite step)")

    print()
    print("  OPTION A -- Launch all services at once (PowerShell):")
    print("     .\\start_all.ps1")
    print()
    print("  OPTION B -- Start each service manually (one terminal per service):")
    print()
    for i, (name, port, module) in enumerate(SERVICES, 1):
        print(f"  [{i:2d}] {name:<22}  uvicorn {module} --reload --port {port}")
    print()
    print("  [10] C10 Frontend              python -m http.server 8010 --directory services/c10-frontend")
    print()
    print("  Then open: http://localhost:8010")
    print("=" * 70)
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Resume Optimizer local setup")
    parser.add_argument("--install",  action="store_true", help="Install packages")
    parser.add_argument("--reset-db", action="store_true", help="Delete and recreate the DB")
    args = parser.parse_args()

    print("\n[SETUP] AI Resume Optimizer -- Local Dev Setup")
    print(f"        Root: {ROOT}")
    print()

    if args.install:
        install_packages()

    write_env_local()
    create_sqlite_db(reset=args.reset_db)
    print_instructions()


if __name__ == "__main__":
    main()
