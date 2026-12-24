import sys
import os
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime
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


def _resolve_log_path() -> str:
    """Return a writable path for backend.log (install/backend logs dir, or LocalAppData fallback)."""
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(os.path.join(os.path.dirname(sys.executable), "logs"))
    else:
        candidates.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs"))
    local_appdata = os.getenv("LOCALAPPDATA") or os.path.expanduser("~")
    candidates.append(os.path.join(local_appdata, "Guage management software", "logs"))

    for log_dir in candidates:
        try:
            os.makedirs(log_dir, exist_ok=True)
            test_path = os.path.join(log_dir, "backend.log")
            with open(test_path, "a", encoding="utf-8"):
                pass
            return test_path
        except Exception:
            continue
    return os.path.join(os.path.expanduser("~"), "gms_backend.log")


class _TeeStream:
    """Mirror stdout/stderr writes to both the original stream and the rotating log file."""
    def __init__(self, orig_stream, file_handler: RotatingFileHandler, prefix: str = ""):
        self._orig = orig_stream
        self._handler = file_handler
        self._prefix = prefix

    def write(self, data):
        if self._orig is not None:
            try:
                self._orig.write(data)
            except Exception:
                pass
        if data and data.strip():
            try:
                ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                for line in str(data).splitlines():
                    if line.strip():
                        self._handler.stream.write(f"{ts} {self._prefix}{line}\n")
                self._handler.stream.flush()
            except Exception:
                pass

    def flush(self):
        if self._orig is not None:
            try:
                self._orig.flush()
            except Exception:
                pass
        try:
            if self._handler.stream:
                self._handler.stream.flush()
        except Exception:
            pass

    def isatty(self):
        return False

    def __getattr__(self, name):
        return getattr(self._orig, name)


def setup_backend_logging() -> str:
    """Configure rotating file logging (5 MB x 5 backups) for Python, Uvicorn, stdout, and stderr."""
    log_path = _resolve_log_path()
    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(file_handler)

    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access", "fastapi"):
        lg = logging.getLogger(logger_name)
        lg.setLevel(logging.INFO)
        lg.addHandler(file_handler)

    sys.stdout = _TeeStream(sys.stdout, file_handler)
    sys.stderr = _TeeStream(sys.stderr, file_handler, prefix="[STDERR] ")
    print(f"[LOG] Backend file logging initialized: {log_path}")
    return log_path


LOG_FILE_PATH = setup_backend_logging()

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
