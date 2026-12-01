import os
import sys
from urllib.parse import urlparse
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv

# Ensure .env is loaded from executable dir ($INSTDIR) first when packaged, then CWD / backend dir
_env_candidates = [
    os.path.join(os.path.dirname(sys.executable), ".env"),
    os.path.join(os.path.dirname(os.path.dirname(sys.executable)), ".env"),
    os.path.join(os.getcwd(), ".env"),
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"),
]
for _p in _env_candidates:
    if _p and os.path.isfile(_p):
        try:
            load_dotenv(_p, override=False)
        except Exception:
            pass

_db_host = (os.getenv("DB_HOST") or "localhost").strip() or "localhost"
_db_port = (os.getenv("DB_PORT") or "5432").strip() or "5432"
_db_name = (os.getenv("DB_NAME") or "gauge_calibration").strip() or "gauge_calibration"
_db_user = (os.getenv("DB_USER") or "postgres").strip() or "postgres"
_db_pass = (os.getenv("DB_PASSWORD") or "root123").strip() or "root123"

_raw_url = (os.getenv("DATABASE_URL") or "").strip()
if not _raw_url or "://:@" in _raw_url or _raw_url.endswith(":/") or _raw_url.endswith("/"):
    DATABASE_URL = f"postgresql+psycopg2://{_db_user}:{_db_pass}@{_db_host}:{_db_port}/{_db_name}"
else:
    DATABASE_URL = _raw_url


def ensure_database_exists() -> bool:
    """Ensure the target PostgreSQL database exists on the host (auto-creates on fresh machines)."""
    try:
        parsed = urlparse(DATABASE_URL)
        target_db = (parsed.path or "").lstrip("/") or _db_name
        if not target_db:
            return False
        admin_url = DATABASE_URL.rsplit("/", 1)[0] + "/postgres"
        admin_engine = create_engine(
            admin_url,
            isolation_level="AUTOCOMMIT",
            pool_pre_ping=True,
            connect_args={"connect_timeout": 3}
        )
        with admin_engine.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :dbname"),
                {"dbname": target_db},
            ).scalar()
            if not exists:
                safe_db_name = target_db.replace('"', '""')
                conn.execute(text(f'CREATE DATABASE "{safe_db_name}"'))
                print(f"[DB] Automatically created PostgreSQL database: {target_db}")
        admin_engine.dispose()
        return True
    except Exception as e:
        print(f"[DB] Auto-create database check note: {e}")
        return False


engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 3}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
