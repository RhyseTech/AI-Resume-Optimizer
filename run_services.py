"""
run_services.py -- Launch all AI Resume Optimizer services without Docker.
Uses Python subprocess with CREATE_NEW_CONSOLE so each service gets its
own visible cmd window. Works correctly regardless of spaces in the path.

Usage:
    python run_services.py          # start all services
    python run_services.py --stop   # kill previously started services
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
PID_FILE = ROOT / ".running_pids"

# ---------------------------------------------------------------------------
# Load .env.local (or .env) into the environment we pass to child processes
# ---------------------------------------------------------------------------
def load_env() -> dict[str, str]:
    env = os.environ.copy()
    for fname in (".env.local", ".env"):
        fpath = ROOT / fname
        if fpath.exists():
            for line in fpath.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, _, v = line.partition("=")
                    env[k.strip()] = v.strip()
            print(f"[OK] Loaded {fname}")
            break
            
    # Force CORS for both localhost and 127.0.0.1 to avoid browser resolution issues
    env["CORS_ORIGINS"] = "http://localhost:8010,http://127.0.0.1:8010,http://localhost:3000"
    return env

# ---------------------------------------------------------------------------
# Service definitions
# ---------------------------------------------------------------------------
SERVICES = [
    ("C9-Auth",     8009, "ai_resume_c9.app.main:app"),
    ("C1-Parser",   8001, "ai_resume_c1.app.main:app"),
    ("C2-JD",       8002, "ai_resume_c2.app.main:app"),
    ("C3-ATS",      8003, "ai_resume_c3.app.main:app"),
    ("C4-Skills",   8004, "ai_resume_c4.app.main:app"),
    ("C5-Gate",     8005, "ai_resume_c5.app.main:app"),
    ("C6-Planner",  8006, "ai_resume_c6.app.main:app"),
    ("C7-Rewriter", 8007, "ai_resume_c7.app.main:app"),
    ("C8-Reports",  8008, "ai_resume_c8.app.main:app"),
]

FRONTEND_DIR = ROOT / "services" / "c10-frontend"

# CREATE_NEW_CONSOLE: each process gets its own visible cmd window (Windows only)
CREATE_NEW_CONSOLE = 0x00000010

def start_services() -> None:
    env = load_env()
    pids: list[int] = []

    print()
    print("Starting AI Resume Optimizer services...")
    print()

    # Launch API services
    for name, port, module in SERVICES:
        cmd = [sys.executable, "-m", "uvicorn", module,
               "--reload", "--host", "0.0.0.0", "--port", str(port), "--log-level", "info"]
        proc = subprocess.Popen(
            cmd,
            env=env,
            cwd=str(ROOT),
            creationflags=CREATE_NEW_CONSOLE,
        )
        pids.append(proc.pid)
        print(f"  [OK] {name:<14} http://127.0.0.1:{port}/health  (PID {proc.pid})")
        time.sleep(0.3)

    # Launch frontend
    frontend_cmd = [sys.executable, "-m", "http.server", "8010",
                    "--directory", str(FRONTEND_DIR)]
    fproc = subprocess.Popen(
        frontend_cmd,
        env=env,
        cwd=str(ROOT),
        creationflags=CREATE_NEW_CONSOLE,
    )
    pids.append(fproc.pid)
    print(f"  [OK] C10-Frontend    http://localhost:8010            (PID {fproc.pid})")

    # Save PIDs
    PID_FILE.write_text("\n".join(str(p) for p in pids), encoding="utf-8")

    print()
    print("-" * 60)
    print("  All 10 service windows opened.")
    print("  Open your browser: http://localhost:8010")
    print("  To stop all:       python run_services.py --stop")
    print("-" * 60)
    print()
    print("Waiting 15 seconds for services to initialise...")
    time.sleep(15)

    # Health checks
    print()
    print("Health checks:")
    try:
        import urllib.request
        import urllib.error
    except ImportError:
        print("  (urllib not available for health checks)")
        return

    all_up = True
    for name, port, _ in SERVICES:
        url = f"http://127.0.0.1:{port}/health"
        try:
            urllib.request.urlopen(url, timeout=4)
            print(f"  [UP]   :{port}  {name}")
        except Exception:
            print(f"  [WAIT] :{port}  {name}  -- check the cmd window for errors")
            all_up = False

    print()
    if all_up:
        print("  All services are UP. Open http://localhost:8010")
    else:
        print("  Some services still loading -- give them 20-30 more seconds.")
        print("  If a window shows an error, paste it here for help.")
    print()


def stop_services() -> None:
    if not PID_FILE.exists():
        print("No .running_pids file found. Services may not be running.")
        return

    pids = [int(p) for p in PID_FILE.read_text().splitlines() if p.strip().isdigit()]
    stopped = 0

    for pid in pids:
        try:
            # Use taskkill to also kill child processes (the uvicorn reloader spawns children)
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                capture_output=True,
            )
            stopped += 1
        except Exception:
            pass

    PID_FILE.unlink(missing_ok=True)
    print(f"Sent stop signal to {stopped} service(s).")


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Resume Optimizer service launcher")
    parser.add_argument("--stop", action="store_true", help="Stop all running services")
    args = parser.parse_args()

    if args.stop:
        stop_services()
    else:
        start_services()


if __name__ == "__main__":
    main()
