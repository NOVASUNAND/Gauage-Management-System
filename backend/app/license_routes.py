from __future__ import annotations
"""
License Management API Endpoints
Provides hardware fetching, license validation, activation, and admin key generation.
"""

import os
import sys
import json
import base64
import smtplib
from email.message import EmailMessage
from typing import Dict, Any, Optional
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db, SessionLocal
from app import models

router = APIRouter(prefix="/api/license", tags=["license"])

_CLIENT_LICENSE_MOD = None
_GENERATE_LICENSE_MOD = None


# Locate License module directory (for client_license.py / generate_license.py)
def _find_license_code_dir() -> str:
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(os.path.join(meipass, "License"))
    candidates.extend([
        os.path.join(os.path.dirname(sys.executable), "License"),
        os.path.join(os.getcwd(), "License"),
        os.path.join(os.path.dirname(os.getcwd()), "License"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "License"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "License"),
        "c:/GMS/License",
        "c:/GMS/Guage_management-Guage_v1/Guage_management-Guage_v1/License",
    ])
    for p in candidates:
        if p and os.path.isdir(p) and os.path.isfile(os.path.join(p, "client_license.py")):
            return p
    return candidates[0] if candidates else os.path.join(os.getcwd(), "License")


# Locate persistent writable License directory (for license.json / machine_request.txt)
def _find_license_dir() -> str:
    if getattr(sys, "frozen", False):
        exe_lic = os.path.join(os.path.dirname(sys.executable), "License")
        try:
            os.makedirs(exe_lic, exist_ok=True)
            return exe_lic
        except Exception:
            pass
        local_appdata = os.getenv("LOCALAPPDATA") or os.path.expanduser("~")
        app_lic = os.path.join(local_appdata, "Guage management software", "License")
        try:
            os.makedirs(app_lic, exist_ok=True)
            return app_lic
        except Exception:
            pass

    dev_candidates = [
        "c:/GMS/License",
        "c:/GMS/Guage_management-Guage_v1/Guage_management-Guage_v1/License",
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "License"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "License"),
        os.path.join(os.getcwd(), "License"),
    ]
    for p in dev_candidates:
        if p and os.path.isdir(p):
            return p
    fallback = os.path.join(os.getcwd(), "License")
    try:
        os.makedirs(fallback, exist_ok=True)
    except Exception:
        pass
    return fallback


def _find_existing_license_file() -> Optional[str]:
    local_appdata = os.getenv("LOCALAPPDATA") or ""
    candidates = [
        os.path.join(os.path.dirname(sys.executable), "License", "license.json"),
        os.path.join(os.path.dirname(sys.executable), "license.json"),
        os.path.join(local_appdata, "Guage management software", "License", "license.json") if local_appdata else "",
        os.path.join(local_appdata, "Guage management software", "license.json") if local_appdata else "",
        os.path.join(os.getcwd(), "License", "license.json"),
        os.path.join(os.getcwd(), "license.json"),
        os.path.join(_find_license_dir(), "license.json"),
    ]
    if not getattr(sys, "frozen", False) and os.path.isdir("c:/GMS"):
        candidates.extend([
            "c:/GMS/License/license.json",
            "c:/GMS/license.json",
            "c:/GMS/Guage_management-Guage_v1/Guage_management-Guage_v1/License/license.json",
        ])
    for p in candidates:
        if p and os.path.isfile(p) and os.path.getsize(p) > 20:
            return p
    return None


def _get_client_license_module():
    """Dynamically load and cache License/client_license.py"""
    global _CLIENT_LICENSE_MOD
    if _CLIENT_LICENSE_MOD is not None:
        return _CLIENT_LICENSE_MOD
    lic_dir = _find_license_code_dir()
    p = os.path.join(lic_dir, "client_license.py")
    if os.path.isfile(p):
        import importlib.util
        spec = importlib.util.spec_from_file_location("client_license", p)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _CLIENT_LICENSE_MOD = mod
            return mod
    try:
        from License import client_license
        _CLIENT_LICENSE_MOD = client_license
        return client_license
    except Exception:
        raise RuntimeError("CRITICAL: License client module not found.")


def _get_generate_license_module():
    """Dynamically load and cache License/generate_license.py"""
    global _GENERATE_LICENSE_MOD
    if _GENERATE_LICENSE_MOD is not None:
        return _GENERATE_LICENSE_MOD
    lic_dir = _find_license_code_dir()
    p = os.path.join(lic_dir, "generate_license.py")
    if os.path.isfile(p):
        import importlib.util
        spec = importlib.util.spec_from_file_location("generate_license", p)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _GENERATE_LICENSE_MOD = mod
            return mod
    try:
        from License import generate_license
        _GENERATE_LICENSE_MOD = generate_license
        return generate_license
    except Exception:
        raise RuntimeError("CRITICAL: License generator module not found.")


def _format_mac(mac: str) -> str:
    """Format 12-char hex MAC address with colons (e.g. 1C:69:7A:DF:AB:63)"""
    if not mac:
        return "UNKNOWN"
    clean = mac.replace("-", "").replace(":", "").upper()
    if len(clean) == 12:
        return ":".join(clean[i:i+2] for i in range(0, 12, 2))
    return mac


def _format_hardware_request_text(info: Dict[str, Any]) -> str:
    """Format host machine hardware details in the standard HARDWARE MACHINE REQUEST block."""
    mac_raw = (info.get("MacAddress") or "").replace("-", "").replace(":", "").strip().upper() or "UNKNOWN"
    sys_uuid = (info.get("SystemUuid") or "UNKNOWN_UUID").strip()
    mb = (info.get("MotherboardSerial") or "UNKNOWN_MB").strip()
    bios = (info.get("BiosSerial") or "UNKNOWN_BIOS").strip()
    disk = (info.get("DiskSerial") or "UNKNOWN_DISK").strip()
    fingerprint = (info.get("Fingerprint") or "").strip().upper()
    return "\n".join([
        "==========================================",
        "      HARDWARE MACHINE REQUEST GENERATED   ",
        "==========================================",
        f"MAC Address:         {mac_raw}",
        f"System UUID:         {sys_uuid}",
        f"Motherboard Serial:  {mb}",
        f"BIOS Serial:         {bios}",
        f"Disk Serials:        {disk}",
        f"SHA-256 Fingerprint: {fingerprint}",
        "------------------------------------------",
    ])


def _get_fresh_machine_info(mod) -> Dict[str, Any]:
    """Fetch fresh host hardware info, supporting modules with or without force_refresh."""
    try:
        return mod.get_machine_info(force_refresh=True)
    except TypeError:
        return mod.get_machine_info()


def _ensure_license_requests_table(db: Session) -> None:
    """Create license_requests table if it does not already exist."""
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS public.license_requests (
            id SERIAL PRIMARY KEY,
            mac_address TEXT,
            system_uuid TEXT,
            motherboard_serial TEXT,
            bios_serial TEXT,
            disk_serials TEXT,
            fingerprint TEXT NOT NULL,
            request_text TEXT NOT NULL,
            admin_email TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            emailed BOOLEAN NOT NULL DEFAULT FALSE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """))
    db.commit()


class CompanyInfoInput(BaseModel):
    company_name: Optional[str] = None
    project_name: Optional[str] = None
    contact_number: Optional[str] = None
    email_id: Optional[str] = None
    company_address: Optional[str] = None


class ValidateLicenseRequest(BaseModel):
    license_key: str
    company_info: Optional[CompanyInfoInput] = None


class ActivateLicenseRequest(BaseModel):
    license_key: str
    company_info: Optional[CompanyInfoInput] = None


class AdminGenerateLicenseRequest(BaseModel):
    fingerprint: str
    license_id: Optional[str] = "GMS-10001"
    product: Optional[str] = "GaugeManagement"
    days: Optional[int] = 365
    company_name: Optional[str] = "CMTI"
    request_id: Optional[int] = None


class SendToAdminRequest(BaseModel):
    admin_email: Optional[str] = None
    hardware: Optional[Dict[str, Any]] = None
    request_text: Optional[str] = None


@router.get("/status")
def get_license_status(request: Request):
    """Check current license status and return hardware parameters, synced with PostgreSQL database."""
    mod = _get_client_license_module()

    # 1. Locate license file on disk
    lic_dir = _find_license_dir()
    lic_path = _find_existing_license_file()

    lic_content = None
    if lic_path and os.path.isfile(lic_path) and os.path.getsize(lic_path) > 20:
        try:
            with open(lic_path, "r", encoding="utf-8") as f:
                lic_content = f.read().strip()
        except Exception:
            lic_content = None

    # 2. Check Database system_license table if disk file missing or for dual persistence
    db_lic = None
    db = None
    try:
        db = SessionLocal()
        db_lic = db.query(models.SystemLicense).filter(models.SystemLicense.is_active == True).order_by(models.SystemLicense.id.desc()).first()
        if not lic_content and db_lic and db_lic.license_json:
            lic_content = db_lic.license_json
            # Sync back to disk
            try:
                os.makedirs(lic_dir, exist_ok=True)
                sync_target = os.path.join(lic_dir, "license.json")
                with open(sync_target, "w", encoding="utf-8") as f:
                    f.write(lic_content)
            except Exception:
                pass
    except Exception as db_err:
        if db is not None:
            try:
                db.rollback()
            except Exception:
                pass
        print(f"[WARNING] Database check for system_license: {db_err}")
    finally:
        if db is not None:
            try:
                db.close()
            except Exception:
                pass

    if not lic_content:
        request.app.state.is_licensed = False
        cached_info = getattr(mod, "_CACHED_MACHINE_INFO", None)
        if cached_info:
            info = dict(cached_info)
            formatted_mac = _format_mac(info.get("MacAddress", ""))
        else:
            fast_mac = mod.get_mac_address()
            formatted_mac = _format_mac(fast_mac)
            info = {
                "MacAddress": fast_mac,
                "FormattedMac": formatted_mac,
            }
        return {
            "is_licensed": False,
            "status": "License not activated",
            "days_remaining": 0,
            "message": "Software access restricted. Please activate a valid license key.",
            "details": {},
            "hardware": {
                **info,
                "FormattedMac": formatted_mac
            }
        }

    info = mod.get_machine_info()
    formatted_mac = _format_mac(info.get("MacAddress", ""))

    try:
        is_valid, msg, details = mod.verify_license_data(lic_content, expected_product=None)
        request.app.state.is_licensed = bool(is_valid)

        # Compute days remaining and formatted status
        days_remaining = 0
        expiry_date_short = None
        expiry_raw = details.get("expiry") if isinstance(details, dict) else None
        if expiry_raw:
            try:
                clean_exp = str(expiry_raw).rstrip("Z")
                if "T" in clean_exp:
                    exp_dt = datetime.fromisoformat(clean_exp)
                else:
                    exp_dt = datetime.strptime(clean_exp, "%Y-%m-%d")
                if exp_dt.tzinfo is None:
                    exp_dt = exp_dt.replace(tzinfo=timezone.utc)
                expiry_date_short = exp_dt.strftime("%Y-%m-%d")
                delta_seconds = (exp_dt - datetime.now(timezone.utc)).total_seconds()
                if delta_seconds > 0:
                    days_remaining = max(0, int((delta_seconds + 86399) // 86400))
                else:
                    days_remaining = 0
            except Exception:
                pass

        if is_valid:
            status_str = f"License active until {expiry_date_short}" if expiry_date_short else "License Active & Verified"
        elif expiry_date_short and ("expired" in (msg or "").lower() or days_remaining == 0):
            status_str = f"License expired on {expiry_date_short}"
        else:
            status_str = msg or "License Inactive / Activation Required"

        # If valid on disk and not yet in DB, sync into database
        if is_valid and not db_lic:
            sync_db = None
            try:
                sync_db = SessionLocal()
                parsed_lic = json.loads(lic_content)
                new_db_lic = models.SystemLicense(
                    license_id=details.get("license_id") or "GMS-10001",
                    product=details.get("product") or "GaugeManagement",
                    fingerprint=details.get("fingerprint") or info.get("Fingerprint", ""),
                    mac_address=info.get("MacAddress", ""),
                    expiry=details.get("expiry"),
                    signature=parsed_lic.get("Signature", ""),
                    license_json=lic_content,
                    hardware_params=json.dumps(info),
                    company_name="SEP",
                    client_name="GMS",
                    is_active=True
                )
                sync_db.add(new_db_lic)
                sync_db.commit()
            except Exception as sync_err:
                if sync_db is not None:
                    try:
                        sync_db.rollback()
                    except Exception:
                        pass
                print(f"[WARNING] Syncing license to DB failed: {sync_err}")
            finally:
                if sync_db is not None:
                    try:
                        sync_db.close()
                    except Exception:
                        pass

        return {
            "is_licensed": is_valid,
            "status": status_str,
            "days_remaining": days_remaining,
            "message": "License is valid and verified" if is_valid else msg,
            "details": details or {},
            "hardware": {
                **info,
                "FormattedMac": formatted_mac
            }
        }
    except Exception as e:
        request.app.state.is_licensed = False
        return {
            "is_licensed": False,
            "status": "License not activated",
            "days_remaining": 0,
            "message": "Software access restricted. Please activate a valid license key.",
            "details": {},
            "hardware": {
                **info,
                "FormattedMac": formatted_mac
            }
        }


@router.get("/fetch-hardware")
@router.post("/fetch-hardware")
def fetch_hardware_parameters():
    """
    Fetch fresh host machine hardware parameters (MAC, UUID, Motherboard, BIOS, Disk, SHA-256 Fingerprint),
    format the HARDWARE MACHINE REQUEST GENERATED block, and update machine_request.txt.
    """
    mod = _get_client_license_module()
    info = _get_fresh_machine_info(mod)
    formatted_mac = _format_mac(info.get("MacAddress", ""))
    request_text = _format_hardware_request_text(info)

    # Save formatted request to machine_request.txt
    lic_dir = _find_license_dir()
    save_targets = [os.path.join(lic_dir, "machine_request.txt")]
    if os.path.isdir("c:/GMS"):
        save_targets.append("c:/GMS/License/machine_request.txt")
    for req_file in save_targets:
        try:
            os.makedirs(os.path.dirname(req_file), exist_ok=True)
            with open(req_file, "w", encoding="utf-8") as f:
                f.write(request_text + "\n")
        except Exception:
            pass

    return {
        "success": True,
        "hardware": {
            **info,
            "FormattedMac": formatted_mac
        },
        "request_text": request_text,
        "request_json": json.dumps(info, indent=2)
    }


@router.get("/download-request")
def download_machine_request():
    """Download machine_request.txt file containing the formatted hardware request block."""
    mod = _get_client_license_module()
    info = _get_fresh_machine_info(mod)
    formatted_mac = _format_mac(info.get("MacAddress", ""))
    info["FormattedMac"] = formatted_mac

    content = _format_hardware_request_text(info) + "\n"

    lic_dir = _find_license_dir()
    req_file = os.path.join(lic_dir, "machine_request.txt")
    save_targets = [req_file]
    if os.path.isdir("c:/GMS"):
        save_targets.append("c:/GMS/License/machine_request.txt")
    for tgt in save_targets:
        try:
            os.makedirs(os.path.dirname(tgt), exist_ok=True)
            with open(tgt, "w", encoding="utf-8") as f:
                f.write(content)
        except Exception:
            pass
    return Response(
        content=content,
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": "attachment; filename=machine_request.txt"
        }
    )


@router.post("/send-to-admin")
def send_hardware_request_to_admin(payload: Optional[SendToAdminRequest] = None):
    """
    Save the fetched host hardware machine request to PostgreSQL for admin license generation,
    and email it to the configured admin address when SMTP credentials are present.
    """
    mod = _get_client_license_module()
    live_info = _get_fresh_machine_info(mod)
    hw = dict(live_info)
    if payload and isinstance(payload.hardware, dict):
        for k in ("MacAddress", "SystemUuid", "MotherboardSerial", "BiosSerial", "DiskSerial", "Fingerprint"):
            if payload.hardware.get(k):
                hw[k] = str(payload.hardware[k]).strip()

    request_text = (payload.request_text.strip() if (payload and payload.request_text and payload.request_text.strip()) else _format_hardware_request_text(hw))

    db = None
    admin_email = (payload.admin_email.strip() if (payload and payload.admin_email and payload.admin_email.strip()) else "")
    request_id = None
    emailed = False
    email_note = ""

    try:
        db = SessionLocal()
        _ensure_license_requests_table(db)

        if not admin_email:
            admin_row = db.execute(text(
                "SELECT email FROM public.users WHERE LOWER(role) = 'admin' AND COALESCE(email, '') <> '' ORDER BY id ASC LIMIT 1"
            )).first()
            if admin_row and admin_row[0]:
                admin_email = str(admin_row[0]).strip()
            else:
                comp_row = db.execute(text(
                    "SELECT email FROM public.companies WHERE COALESCE(email, '') <> '' ORDER BY id ASC LIMIT 1"
                )).first()
                if comp_row and comp_row[0]:
                    admin_email = str(comp_row[0]).strip()

        mac_clean = (hw.get("MacAddress") or "").replace("-", "").replace(":", "").strip().upper()
        fp_clean = (hw.get("Fingerprint") or "").strip().upper()

        # Attempt SMTP email if configured in environment
        smtp_host = os.getenv("EMAIL_HOST", "smtp.gmail.com")
        smtp_port = int(os.getenv("EMAIL_PORT", "587"))
        smtp_user = os.getenv("EMAIL_USER")
        smtp_pass = os.getenv("EMAIL_PASS")
        email_from = os.getenv("EMAIL_FROM", smtp_user or "")

        if admin_email and smtp_user and smtp_pass and email_from:
            try:
                msg = EmailMessage()
                msg["Subject"] = f"GMS Hardware Machine Request - MAC {mac_clean}"
                msg["From"] = email_from
                msg["To"] = admin_email
                msg.set_content(
                    "Please generate a GMS license using the following client machine hardware request:\n\n"
                    + request_text
                )
                with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                    server.ehlo()
                    server.starttls()
                    server.ehlo()
                    server.login(smtp_user, smtp_pass)
                    server.send_message(msg)
                emailed = True
                email_note = f"Emailed to {admin_email}"
            except Exception as mail_err:
                email_note = f"SMTP send skipped ({mail_err})"
        else:
            email_note = "Saved to Admin License Requests queue"

        inserted = db.execute(text("""
            INSERT INTO public.license_requests
                (mac_address, system_uuid, motherboard_serial, bios_serial, disk_serials, fingerprint, request_text, admin_email, status, emailed)
            VALUES
                (:mac, :uuid, :mb, :bios, :disk, :fp, :req_text, :admin_email, 'pending', :emailed)
            RETURNING id
        """), {
            "mac": mac_clean,
            "uuid": hw.get("SystemUuid") or "",
            "mb": hw.get("MotherboardSerial") or "",
            "bios": hw.get("BiosSerial") or "",
            "disk": hw.get("DiskSerial") or "",
            "fp": fp_clean,
            "req_text": request_text,
            "admin_email": admin_email or None,
            "emailed": emailed,
        }).first()
        db.commit()
        if inserted:
            request_id = int(inserted[0])
    except Exception as db_err:
        if db is not None:
            try:
                db.rollback()
            except Exception:
                pass
        raise HTTPException(status_code=500, detail=f"Failed to submit license request to admin: {db_err}")
    finally:
        if db is not None:
            try:
                db.close()
            except Exception:
                pass

    return {
        "success": True,
        "request_id": request_id,
        "saved_to_admin": True,
        "emailed": emailed,
        "admin_email": admin_email or None,
        "hardware": {
            **hw,
            "FormattedMac": _format_mac(hw.get("MacAddress", ""))
        },
        "request_text": request_text,
        "message": (
            f"Hardware details sent to admin ({admin_email}) and queued for license generation (Request #{request_id})."
            if emailed
            else f"Hardware details saved & queued for Admin License Generation (Request #{request_id})."
        ),
        "note": email_note,
    }


@router.get("/admin/requests")
def list_admin_license_requests():
    """List client hardware machine requests submitted for admin license generation."""
    db = None
    try:
        db = SessionLocal()
        _ensure_license_requests_table(db)
        rows = db.execute(text("""
            SELECT id, mac_address, system_uuid, motherboard_serial, bios_serial,
                   disk_serials, fingerprint, request_text, admin_email, status, emailed, created_at
            FROM public.license_requests
            ORDER BY id DESC
            LIMIT 50
        """)).mappings().all()
        items = []
        for r in rows:
            item = dict(r)
            if item.get("created_at") is not None:
                try:
                    item["created_at"] = item["created_at"].isoformat()
                except Exception:
                    item["created_at"] = str(item["created_at"])
            items.append(item)
        return {"success": True, "requests": items}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load license requests: {e}")
    finally:
        if db is not None:
            try:
                db.close()
            except Exception:
                pass


@router.post("/validate")
def validate_license(payload: ValidateLicenseRequest):
    """
    Validate encrypted/JSON license string against RSA public key, hardware fingerprint, and expiration date.
    """
    key_str = payload.license_key.strip()
    if not key_str:
        raise HTTPException(status_code=400, detail="License key string is empty")

    mod = _get_client_license_module()
    is_valid, msg, details = mod.verify_license_data(key_str, expected_product=None)

    return {
        "valid": is_valid,
        "message": msg,
        "details": details,
        "company_info": payload.company_info.dict() if payload.company_info else None
    }


@router.post("/activate")
def activate_license(payload: ActivateLicenseRequest, request: Request):
    """
    Activate license:
    1. Cryptographically verify signature, fingerprint, and expiry.
    2. Write license to PostgreSQL database system_license table.
    3. Write license to License/license.json.
    4. Update company information if provided.
    5. Unlock system access in memory.
    """
    key_str = payload.license_key.strip()
    if not key_str:
        raise HTTPException(status_code=400, detail="License key string cannot be empty")

    mod = _get_client_license_module()
    is_valid, msg, details = mod.verify_license_data(key_str, expected_product=None)

    if not is_valid:
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "message": f"License verification failed: {msg}",
                "details": details
            }
        )

    # Parse formatting and ensure signed license fields are included (even when activating from machine_request.txt)
    try:
        parsed = json.loads(key_str)
        if isinstance(parsed, dict) and isinstance(details.get("signed_license"), dict):
            for k, v in details["signed_license"].items():
                if not parsed.get(k) and v:
                    parsed[k] = v
        content_to_write = json.dumps(parsed, indent=2)
    except Exception:
        if isinstance(details.get("signed_license"), dict):
            parsed = dict(details["signed_license"])
            content_to_write = json.dumps(parsed, indent=2)
        else:
            content_to_write = key_str
            parsed = {}

    info = mod.get_machine_info()
    c_name = payload.company_info.company_name.strip() if (payload.company_info and payload.company_info.company_name) else "SEP"
    proj_name = payload.company_info.project_name.strip() if (payload.company_info and payload.company_info.project_name) else "GMS"
    cust_email = payload.company_info.email_id.strip() if (payload.company_info and payload.company_info.email_id) else ""

    # 1. Store in PostgreSQL database (system_license table)
    db = None
    try:
        db = SessionLocal()
        # Deactivate existing active licenses
        db.query(models.SystemLicense).filter(models.SystemLicense.is_active == True).update({"is_active": False})
        
        new_lic = models.SystemLicense(
            license_id=details.get("license_id") or parsed.get("LicenseId") or "GMS-10001",
            product=details.get("product") or parsed.get("Product") or parsed.get("Project") or "GaugeManagement",
            fingerprint=details.get("fingerprint") or parsed.get("Fingerprint") or info.get("Fingerprint", ""),
            mac_address=info.get("MacAddress", ""),
            expiry=details.get("expiry") or parsed.get("Expiry"),
            signature=parsed.get("Signature", ""),
            license_json=content_to_write,
            hardware_params=json.dumps(info),
            company_name=c_name,
            client_name=proj_name,
            customer_email=cust_email,
            is_active=True
        )
        db.add(new_lic)
        db.commit()
        print(f"[OK] Stored active license in PostgreSQL database: {new_lic.license_id}")
    except Exception as db_err:
        if db is not None:
            try:
                db.rollback()
            except Exception:
                pass
        print(f"[WARNING] Saving license to database: {db_err}")
    finally:
        if db is not None:
            try:
                db.close()
            except Exception:
                pass

    # 2. Save to license.json in all relevant directories
    lic_dir = _find_license_dir()
    lic_path = os.path.join(lic_dir, "license.json")
    try:
        os.makedirs(lic_dir, exist_ok=True)
        with open(lic_path, "w", encoding="utf-8") as f:
            f.write(content_to_write)


        # Sync to cwd/License/license.json and other standard locations
        extra_paths = [
            os.path.join(os.getcwd(), "License", "license.json"),
            os.path.join(os.getcwd(), "license.json"),
            os.path.join(os.path.dirname(sys.executable), "License", "license.json"),
            os.path.join(os.path.dirname(sys.executable), "license.json"),
        ]
        if os.path.isdir("c:/GMS"):
            extra_paths.extend([
                "c:/GMS/License/license.json",
                "c:/GMS/Guage_management-Guage_v1/Guage_management-Guage_v1/License/license.json",
            ])
        for ep in extra_paths:
            try:
                if os.path.abspath(ep) != os.path.abspath(lic_path):
                    os.makedirs(os.path.dirname(ep), exist_ok=True)
                    with open(ep, "w", encoding="utf-8") as f:
                        f.write(content_to_write)
            except Exception:
                pass
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to write license file: {str(e)}")

    # Update company details if provided
    if payload.company_info and payload.company_info.company_name:
        comp_db = None
        try:
            comp_db = SessionLocal()
            c_name = payload.company_info.company_name.strip()
            existing_company = comp_db.query(models.Company).filter(models.Company.name == c_name).first()
            if not existing_company:
                new_c = models.Company(
                    name=c_name,
                    address=payload.company_info.company_address or "",
                    phone=payload.company_info.contact_number or "",
                    email=payload.company_info.email_id or f"contact@{c_name.lower().replace(' ', '')}.com",
                    is_active=True
                )
                comp_db.add(new_c)
                comp_db.commit()
            else:
                if payload.company_info.company_address:
                    existing_company.address = payload.company_info.company_address
                if payload.company_info.contact_number:
                    existing_company.phone = payload.company_info.contact_number
                if payload.company_info.email_id:
                    existing_company.email = payload.company_info.email_id
                comp_db.commit()
        except Exception as e:
            if comp_db is not None:
                try:
                    comp_db.rollback()
                except Exception:
                    pass
            print(f"[WARNING] Company info update failed (non-fatal): {e}")
        finally:
            if comp_db is not None:
                try:
                    comp_db.close()
                except Exception:
                    pass

    # Mark app unlocked
    request.app.state.is_licensed = True
    expiry_str = details.get("expiry") or parsed.get("Expiry")
    if expiry_str:
        try:
            clean_exp = str(expiry_str).rstrip("Z")
            if "T" in clean_exp:
                exp_dt = datetime.fromisoformat(clean_exp)
            else:
                exp_dt = datetime.strptime(clean_exp, "%Y-%m-%d")
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=timezone.utc)
            request.app.state.license_expiry_dt = exp_dt
        except Exception:
            pass

    return {
        "success": True,
        "message": "License successfully activated! System unlocked.",
        "details": details
    }


@router.post("/admin/generate")
def admin_generate_license(payload: AdminGenerateLicenseRequest):
    """
    Admin License Generator:
    Generates a 3072-bit RSA digital signature over client hardware fingerprint.
    """
    gen_mod = _get_generate_license_module()
    fingerprint = payload.fingerprint.strip().upper()

    if not fingerprint or len(fingerprint) != 64:
        raise HTTPException(status_code=400, detail="Invalid machine fingerprint. Must be a 64-character SHA-256 hex string.")

    now_utc = datetime.now(timezone.utc)
    days = payload.days if payload.days and payload.days > 0 else 365
    expires_at = now_utc + timedelta(days=days)
    expiry_str = expires_at.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    license_id = (payload.license_id or "GMS-10001").strip()
    product = (payload.product or "GaugeManagement").strip()

    canonical_str = f"{license_id}|{fingerprint}|{product}|{expiry_str}"
    data_bytes = canonical_str.encode("utf-8")

    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.primitives import hashes

    priv_key = gen_mod.load_private_key()
    signature_bytes = priv_key.sign(
        data_bytes,
        padding.PKCS1v15(),
        hashes.SHA256()
    )
    sig_b64 = base64.b64encode(signature_bytes).decode("utf-8")

    license_dict = {
        "LicenseId": license_id,
        "Fingerprint": fingerprint,
        "Product": product,
        "Expiry": expiry_str,
        "Signature": sig_b64
    }

    license_json = json.dumps(license_dict, indent=2)

    req_db = None
    try:
        req_db = SessionLocal()
        _ensure_license_requests_table(req_db)
        if payload.request_id:
            req_db.execute(
                text("UPDATE public.license_requests SET status = 'generated' WHERE id = :rid"),
                {"rid": payload.request_id},
            )
        else:
            req_db.execute(
                text("UPDATE public.license_requests SET status = 'generated' WHERE fingerprint = :fp AND status = 'pending'"),
                {"fp": fingerprint},
            )
        req_db.commit()
    except Exception:
        if req_db is not None:
            try:
                req_db.rollback()
            except Exception:
                pass
    finally:
        if req_db is not None:
            try:
                req_db.close()
            except Exception:
                pass

    return {
        "success": True,
        "license_dict": license_dict,
        "license_json": license_json,
        "issued_at": now_utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        "expires_at": expiry_str
    }


@router.post("/deactivate")
@router.delete("/deactivate")
def deactivate_license(request: Request):
    """Deactivate current license in PostgreSQL and remove license.json files from disk."""
    db = None
    try:
        db = SessionLocal()
        db.query(models.SystemLicense).update({"is_active": False})
        db.commit()
    except Exception:
        if db is not None:
            try:
                db.rollback()
            except Exception:
                pass
    finally:
        if db is not None:
            try:
                db.close()
            except Exception:
                pass

    lic_dir = _find_license_dir()
    paths_to_remove = [
        os.path.join(lic_dir, "license.json"),
        os.path.join(os.getcwd(), "License", "license.json"),
        os.path.join(os.getcwd(), "license.json"),
        os.path.join(os.path.dirname(sys.executable), "License", "license.json"),
        os.path.join(os.path.dirname(sys.executable), "license.json"),
        "c:/GMS/License/license.json",
        "c:/GMS/license.json",
        "c:/GMS/Guage_management-Guage_v1/Guage_management-Guage_v1/License/license.json",
        "c:/GMS/Guage_management-Guage_v1/Guage_management-Guage_v1/backend/License/license.json",
    ]
    for p in paths_to_remove:
        try:
            if os.path.isfile(p):
                os.remove(p)
        except Exception:
            pass

    request.app.state.is_licensed = False
    request.app.state.license_expiry_dt = None
    return {"success": True, "message": "License deactivated. System returned to License Activation screen."}
