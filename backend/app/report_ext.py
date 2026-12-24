from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import text
from minio import Minio
from dotenv import load_dotenv
import os
import io as _io
import email.utils
import urllib.parse

from .database import get_db
from .storage import MinioStorage

router = APIRouter()


def ensure_reports_new_tables(db: Session):
    try:
        db.execute(text(
            """
            CREATE TABLE IF NOT EXISTS public.reports (
              id SERIAL PRIMARY KEY,
              gauge_id INTEGER NOT NULL,
              title TEXT NOT NULL,
              notes TEXT,
              created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
              company_id INTEGER NOT NULL DEFAULT 1
            )
            """
        ))
        db.execute(text("ALTER TABLE public.reports ADD COLUMN IF NOT EXISTS company_id INTEGER NOT NULL DEFAULT 1"))
        db.execute(text(
            """
            CREATE TABLE IF NOT EXISTS public.report_files (
              id SERIAL PRIMARY KEY,
              report_id INTEGER NOT NULL REFERENCES public.reports(id) ON DELETE CASCADE,
              bucket TEXT,
              object_key TEXT NOT NULL,
              etag TEXT,
              size_bytes BIGINT,
              content_type TEXT,
              original_name TEXT,
              uploaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
              company_id INTEGER NOT NULL DEFAULT 1
            )
            """
        ))
        for alter_stmt in [
            "ALTER TABLE public.reports ADD COLUMN IF NOT EXISTS gauge_id INTEGER",
            "ALTER TABLE public.reports ADD COLUMN IF NOT EXISTS title TEXT",
            "ALTER TABLE public.reports ADD COLUMN IF NOT EXISTS notes TEXT",
            "ALTER TABLE public.reports ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()",
            "ALTER TABLE public.reports ADD COLUMN IF NOT EXISTS company_id INTEGER NOT NULL DEFAULT 1",
            "ALTER TABLE public.report_files ADD COLUMN IF NOT EXISTS bucket TEXT",
            "ALTER TABLE public.report_files ADD COLUMN IF NOT EXISTS object_key TEXT",
            "ALTER TABLE public.report_files ADD COLUMN IF NOT EXISTS etag TEXT",
            "ALTER TABLE public.report_files ADD COLUMN IF NOT EXISTS size_bytes BIGINT",
            "ALTER TABLE public.report_files ADD COLUMN IF NOT EXISTS content_type TEXT",
            "ALTER TABLE public.report_files ADD COLUMN IF NOT EXISTS original_name TEXT",
            "ALTER TABLE public.report_files ADD COLUMN IF NOT EXISTS uploaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()",
            "ALTER TABLE public.report_files ADD COLUMN IF NOT EXISTS company_id INTEGER NOT NULL DEFAULT 1",
        ]:
            try:
                db.execute(text(alter_stmt))
            except Exception:
                pass
        db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass


def _minio_client_from_env() -> Minio:
    try:
        load_dotenv(override=False)
    except Exception:
        pass
    endpoint = os.getenv("MINIO_ENDPOINT", "127.0.0.1:9000")
    access_key = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
    secret_key = os.getenv("MINIO_SECRET_KEY", "minioadmin")
    secure = str(os.getenv("MINIO_SECURE", "false")).lower() == "true"
    return Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)


@router.get("/gauges/{gauge_id}/reports")
def list_reports_for_gauge(gauge_id: int, db: Session = Depends(get_db)):
    ensure_reports_new_tables(db)
    rows = db.execute(text(
        """
        SELECT id, gauge_id, title, notes, created_at
        FROM public.reports
        WHERE gauge_id = :gid
        ORDER BY created_at DESC, id DESC
        """
    ), {"gid": gauge_id}).mappings().all()
    return [{
        "id": r["id"],
        "gauge_id": r.get("gauge_id", gauge_id),
        "title": r.get("title"),
        "notes": r.get("notes"),
        "created_at": str(r.get("created_at") or ""),
    } for r in rows]


@router.get("/gauges/{gauge_id}/reports/{report_id}/files/{file_id}/stream")
def stream_report_file(
        gauge_id: int,
        report_id: int,
        file_id: int,
        download: int = 0,
        view: int = 0,
        request: Request = None,
        db: Session = Depends(get_db)
):
    ensure_reports_new_tables(db)
    row = db.execute(text(
        """
        SELECT rf.object_key, rf.original_name, rf.content_type
        FROM public.report_files rf
        JOIN public.reports r ON r.id = rf.report_id
        WHERE rf.id = :fid AND rf.report_id = :rid AND r.gauge_id = :gid
        LIMIT 1
        """
    ), {"fid": file_id, "rid": report_id, "gid": gauge_id}).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="File not found")

    storage = MinioStorage()
    key = row["object_key"]

    try:
        data = storage.get_bytes(key)
        size = len(data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Failed to fetch object: {str(e)}")

    fname = row.get("original_name") or "report-file"

    # Determine content type
    ctype = (row.get("content_type") or "application/octet-stream").strip() or "application/octet-stream"
    file_ext = fname.lower().split('.')[-1] if '.' in fname else ''

    # Fix content type based on extension
    if file_ext == 'pdf':
        ctype = "application/pdf"
    elif file_ext in ['jpg', 'jpeg']:
        ctype = "image/jpeg"
    elif file_ext == 'png':
        ctype = "image/png"
    elif file_ext == 'gif':
        ctype = "image/gif"
    elif file_ext in ['txt', 'log']:
        ctype = "text/plain"
    elif file_ext == 'html' or file_ext == 'htm':
        ctype = "text/html"
    elif file_ext == 'csv':
        ctype = "text/csv"
    elif file_ext == 'json':
        ctype = "application/json"
    elif file_ext == 'xml':
        ctype = "application/xml"

    # Determine if we should force download
    force_download = str(download) in ("1", "true", "True")
    view_mode = str(view) in ("1", "true", "True")

    # Safe file types that can be previewed inline
    safe_preview_types = [
        'application/pdf',
        'image/jpeg', 'image/png', 'image/gif', 'image/webp', 'image/svg+xml',
        'text/plain', 'text/html', 'text/csv', 'text/xml',
        'application/json', 'application/xml'
    ]

    safe_preview_extensions = ['pdf', 'jpg', 'jpeg', 'png', 'gif', 'txt', 'html', 'htm', 'csv', 'json', 'xml']

    # Decide disposition
    if force_download:
        disp = "attachment"
    elif view_mode or file_ext in safe_preview_extensions or ctype in safe_preview_types:
        disp = "inline"
    else:
        disp = "attachment"

    # Encode filename for Content-Disposition header
    try:
        encoded_fname = urllib.parse.quote(fname, safe='')
        content_disp = f'{disp}; filename="{encoded_fname}"; filename*=UTF-8\'\'{encoded_fname}'
    except Exception:
        safe_fname = "".join([c if ord(c) < 128 else "_" for c in fname])
        content_disp = f'{disp}; filename="{safe_fname}"'

    headers = {
        "Content-Disposition": content_disp,
        "Accept-Ranges": "bytes",
        "Cache-Control": "public, max-age=3600",
    }

    if size and size > 0:
        headers["Content-Length"] = str(size)

    if file_ext == 'pdf' or ctype == 'application/pdf':
        headers["X-Content-Type-Options"] = "nosniff"
        headers["Content-Type"] = "application/pdf"

    return StreamingResponse(_io.BytesIO(data), media_type=ctype, headers=headers)


@router.delete("/gauges/{gauge_id}/reports/{report_id}", status_code=204)
def delete_report(gauge_id: int, report_id: int, db: Session = Depends(get_db)):
    ensure_reports_new_tables(db)
    rpt = db.execute(text("SELECT id FROM public.reports WHERE id = :rid AND gauge_id = :gid"),
                     {"rid": report_id, "gid": gauge_id}).mappings().first()
    if not rpt:
        raise HTTPException(status_code=404, detail="Report not found")
    storage = MinioStorage()
    files = db.execute(text("SELECT object_key FROM public.report_files WHERE report_id = :rid"),
                       {"rid": report_id}).mappings().all()
    for f in files:
        if f.get("object_key"):
            storage.remove(f["object_key"])
    db.execute(text("DELETE FROM public.report_files WHERE report_id = :rid"), {"rid": report_id})
    db.execute(text("DELETE FROM public.reports WHERE id = :rid"), {"rid": report_id})
    db.commit()
    return None


@router.get("/gauges/{gauge_id}/reports/zip")
def download_reports_zip(gauge_id: int, db: Session = Depends(get_db)):
    ensure_reports_new_tables(db)
    rows = db.execute(text(
        """
        SELECT rf.object_key, rf.original_name, r.id AS report_id, r.title AS report_title
        FROM public.report_files rf
        JOIN public.reports r ON r.id = rf.report_id
        WHERE r.gauge_id = :gid
        ORDER BY r.id, rf.id
        """
    ), {"gid": gauge_id}).mappings().all()
    if not rows:
        raise HTTPException(status_code=404, detail="No files found for this gauge")
    import zipfile
    storage = MinioStorage()
    mem = _io.BytesIO()
    with zipfile.ZipFile(mem, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for r in rows:
            key = r.get("object_key") or ""
            name = r.get("original_name") or os.path.basename(key or "file")
            folder_raw = (r.get("report_title") or f"report_{r.get('report_id')}")
            folder = str(folder_raw).replace("\\", "/").strip().strip("/")
            while folder.startswith("../"):
                folder = folder[3:]
            if not folder:
                folder = f"report_{r.get('report_id')}"
            arcname = f"{folder}/{name}"
            if arcname.startswith("/"):
                arcname = arcname.lstrip("/")

            try:
                data = storage.get_bytes(key)
            except Exception:
                data = b""
            zf.writestr(arcname, data)
    mem.seek(0)
    headers = {"Content-Disposition": f"attachment; filename=gauge_{gauge_id}_reports.zip"}
    return StreamingResponse(mem, media_type="application/zip", headers=headers)