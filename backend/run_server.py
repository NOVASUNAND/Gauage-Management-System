import sys
import os
from dotenv import load_dotenv

# Ensure stdout and stderr are never None and always use UTF-8 with replacement on Windows pipes
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8", errors="replace")
elif hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8", errors="replace")
elif hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

# When running as a packaged executable, switch working directory to the executable's folder
# if the current directory does not contain .env
if getattr(sys, "frozen", False):
    exe_dir = os.path.dirname(sys.executable)
    if exe_dir and os.path.isdir(exe_dir) and not os.path.isfile(os.path.join(os.getcwd(), ".env")):
        try:
            os.chdir(exe_dir)
        except Exception:
            pass

# Load .env from multiple locations (prioritizing executable dir when frozen)
env_candidates = [
    os.path.join(os.path.dirname(sys.executable), ".env"),
    os.path.join(os.path.dirname(os.path.dirname(sys.executable)), ".env"),
    os.path.join(os.getcwd(), ".env"),
    os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"),
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"),
]
for p in env_candidates:
    if p and os.path.isfile(p):
        try:
            load_dotenv(p, override=False)
        except Exception:
            pass

from app.main import app
import uvicorn

if __name__ == "__main__":
    raw_port = (os.environ.get("BACKEND_PORT") or os.environ.get("PORT") or "5655").strip()
    try:
        port = int(raw_port) if raw_port else 5655
    except Exception:
        port = 5655
    host = (os.environ.get("HOST") or "127.0.0.1").strip() or "127.0.0.1"
    uvicorn.run(app, host=host, port=port, log_level="info", use_colors=False)
