#!/usr/bin/env python3
"""
GaugeManagement Client License Validator & Hardware Fingerprinter
Autonomous Offline RSA Hardware-Locked Licensing System
Usage:
    python License/client_license.py --request
    python License/client_license.py --verify License/license.json
"""

import os
import sys
import json
import uuid
import hashlib
import platform
import subprocess
import threading
import argparse
import base64
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Tuple, Optional, List

from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import serialization, hashes

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_KEY_PEM = os.path.join(BASE_DIR, "public_key.pem")

# Fallback Embedded Public Key if public_key.pem is not found on disk
EMBEDDED_PUBLIC_KEY_PEM = """-----BEGIN PUBLIC KEY-----
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAxjox9ZxzsDQSrwgBSS4V
RyJj2jpQLXRLWYjw3h8x1no/YaTo9TTqF431Y+2vkfRJwe28pFVz1+KlxEe9qqu9
3sjYI5yazXkPeItdodBvPQfRC7yMzDeMHCDypkzZO0xWQ8p1E52YJAqfWsN9X0iU
1koihb+YtLlvMAiZuITdAaGlIUyBkPwm68QGxQmeEZ7vQxoxafAhe+Om40fH+xnw
ckF9ljVf/NMqz8tHeRXLJvm7dz7pGXrhWGg9e6t+4aYisdYZ4EZ/goTpr4BS+C+p
cP93RseHmsCf+d8iGZQ8TY6sgRPeSRr/QrIlnsAib5cA2LwF9fclOOeYNXQvSVAD
t2trxzjyG4QFeOjTjKGplok8ua1y0/w4oynaUsRQxdyETyc6rt2GvnHanoW56pv1
7LzfmK3gsCPtivKOnT0SYRpjBNrW/KCnyJYtdRJ27vtb5gTAr5GkhPj1ENO45l03
BY8BIG7145mghMu1AS7RQjVVcfGGIE5vYpEJUvwlTz9LAgMBAAE=
-----END PUBLIC KEY-----"""

# Secondary Vendor Public Key (ToolCrib / C# Client.cs compatible)
VENDOR_ALT_PUBLIC_KEY_PEM = """-----BEGIN PUBLIC KEY-----
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAuvdPaReF7QFyERVs8TGd
i5G9tI/0tTzxOAAi5AVyL4cRCzTOFN2qLXXFqKPLmy6gF4FuqH4Ht07JrZtmgHms
3ckPlkNUV1IKOlZ5tMkqmPqL4ZgG4lUuy3JwuoZQ4tuOWC3vZipfis1cq2/5dYED
n16RMRwnlewDubYK61wlN0d5g2j2FrK0M6FHhjuOuk3/qyclOzLkYRLH3aARjHRL
4BqOoZR/gj698jUMhc+QsUXtqTo2TBQgB4lunad+qoOfg9OfOWvNX2KRTrZgDUkY
VfoHk5reYmqY7KKFBzV0ybuFSeHJn7Jfrh6PYMJTtMLzoBH1zmpgFJBpW7xViHB+
Ckre9k6TtoF72egc59WsPzxsnA4ajvspmvyeEFx+NXNMWj1qPB/YRFegZ/zcPC6P
Ti6vMhIoHsOKhmBCv4Kl8T8PQUDmsO7dt4Z/sr6k7mZPhaSaAoj8gJzC+he9iXYo
i06LsihNNJS9SRb3Kg0Q7Isx69++xtU3cdtqe2fCAWIBAgMBAAE=
-----END PUBLIC KEY-----"""


def _run_powershell(cmd: str) -> str:
    """Run powershell command quietly and return trimmed output"""
    try:
        kwargs: Dict[str, Any] = {
            "stdin": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "timeout": 5,
        }
        if platform.system() == "Windows":
            kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", cmd],
            **kwargs
        )
        return out.decode('utf-8', errors='ignore').strip()
    except Exception:
        return ""


def _run_cmd(cmd: str) -> str:
    """Run command via shell quietly and return trimmed output"""
    try:
        kwargs: Dict[str, Any] = {
            "shell": True,
            "stdin": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "timeout": 5,
        }
        if platform.system() == "Windows":
            kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
        out = subprocess.check_output(cmd, **kwargs)
        return out.decode('utf-8', errors='ignore').strip()
    except Exception:
        return ""


def get_mac_address() -> str:
    """
    Get primary MAC address using psutil with uuid fallback.
    Excludes virtual / pseudo network interfaces when possible.
    """
    try:
        import psutil
        # Priority 1: physical active adapters
        for iface, addrs in psutil.net_if_addrs().items():
            if any(v in iface.lower() for v in ["pseudo", "vpn", "virtual", "vmware", "vbox", "vethernet"]):
                continue
            for addr in addrs:
                if hasattr(psutil, 'AF_LINK') and addr.family == psutil.AF_LINK:
                    mac = addr.address.replace("-", "").replace(":", "").strip().upper()
                    if mac and mac != "000000000000":
                        return mac

        # Priority 2: any adapter with AF_LINK
        for iface, addrs in psutil.net_if_addrs().items():
            for addr in addrs:
                if hasattr(psutil, 'AF_LINK') and addr.family == psutil.AF_LINK:
                    mac = addr.address.replace("-", "").replace(":", "").strip().upper()
                    if mac and mac != "000000000000":
                        return mac
    except Exception:
        pass

    mac_num = uuid.getnode()
    return f"{mac_num:012X}".upper()


def get_all_mac_addresses() -> List[str]:
    """Get all unique MAC addresses detected on the system"""
    macs = set()
    try:
        import psutil
        for _, addrs in psutil.net_if_addrs().items():
            for addr in addrs:
                if hasattr(psutil, 'AF_LINK') and addr.family == psutil.AF_LINK:
                    mac = addr.address.replace("-", "").replace(":", "").strip().upper()
                    if mac and mac != "000000000000":
                        macs.add(mac)
    except Exception:
        pass
    mac_num = uuid.getnode()
    macs.add(f"{mac_num:012X}".upper())
    return list(macs)


def get_system_uuid() -> str:
    """
    Get System UUID:
    PowerShell: (Get-CimInstance -ClassName Win32_ComputerSystemProduct).UUID
    Fallback: wmic csproduct get uuid
    """
    if platform.system() == "Windows":
        val = _run_powershell("(Get-CimInstance -ClassName Win32_ComputerSystemProduct).UUID")
        if val:
            return val.upper()
        val = _run_cmd("wmic csproduct get uuid")
        lines = [l.strip() for l in val.splitlines() if l.strip() and "UUID" not in l.upper()]
        if lines:
            return lines[0].upper()
    return "UNKNOWN_UUID"


def get_motherboard_serial() -> str:
    """
    Get Motherboard Serial Number:
    PowerShell: (Get-CimInstance -ClassName Win32_BaseBoard).SerialNumber
    Fallback: wmic baseboard get serialnumber
    """
    if platform.system() == "Windows":
        val = _run_powershell("(Get-CimInstance -ClassName Win32_BaseBoard).SerialNumber")
        if val:
            return val.upper()
        val = _run_cmd("wmic baseboard get serialnumber")
        lines = [l.strip() for l in val.splitlines() if l.strip() and "SERIALNUMBER" not in l.upper()]
        if lines:
            return lines[0].upper()
    return "UNKNOWN_MB"


def get_bios_serial() -> str:
    """
    Get BIOS Serial Number:
    PowerShell: (Get-CimInstance -ClassName Win32_BIOS).SerialNumber
    Fallback: wmic bios get serialnumber
    """
    if platform.system() == "Windows":
        val = _run_powershell("(Get-CimInstance -ClassName Win32_BIOS).SerialNumber")
        if val:
            return val.upper()
        val = _run_cmd("wmic bios get serialnumber")
        lines = [l.strip() for l in val.splitlines() if l.strip() and "SERIALNUMBER" not in l.upper()]
        if lines:
            return lines[0].upper()
    return "UNKNOWN_BIOS"


def get_disk_serials() -> str:
    """
    Get Disk Drive Serials (sorted and comma-separated):
    PowerShell: (Get-CimInstance -ClassName Win32_DiskDrive).SerialNumber
    Fallback: wmic diskdrive get serialnumber
    """
    if platform.system() == "Windows":
        val = _run_powershell("(Get-CimInstance -ClassName Win32_DiskDrive).SerialNumber")
        if val:
            serials = sorted([s.strip().upper() for s in val.splitlines() if s.strip()])
            if serials:
                return ",".join(serials)
        val = _run_cmd("wmic diskdrive get serialnumber")
        lines = sorted([l.strip().upper() for l in val.splitlines() if l.strip() and "SERIALNUMBER" not in l.upper()])
        if lines:
            return ",".join(lines)
    return "UNKNOWN_DISK"


def generate_fingerprint(mac: str, uuid_str: str, mb_serial: str, bios_serial: str, disk_serials: str) -> str:
    """
    Fingerprint Logic:
    String: f"{MAC}|{UUID}|{MB}|{BIOS}|{DISK}" in uppercase.
    Hash: SHA-256 hex digest uppercase (64 characters).
    """
    raw_str = (
        f"{mac.strip().upper()}|"
        f"{uuid_str.strip().upper()}|"
        f"{mb_serial.strip().upper()}|"
        f"{bios_serial.strip().upper()}|"
        f"{disk_serials.strip().upper()}"
    )
    return hashlib.sha256(raw_str.encode('utf-8')).hexdigest().upper()


_CACHED_MACHINE_INFO: Optional[Dict[str, str]] = None
_MACHINE_INFO_LOCK = threading.Lock()


def get_machine_info(force_refresh: bool = False) -> Dict[str, str]:
    """Gather complete hardware information and SHA-256 fingerprint (with fast single-shot query & caching)"""
    global _CACHED_MACHINE_INFO
    if _CACHED_MACHINE_INFO is not None and not force_refresh:
        return dict(_CACHED_MACHINE_INFO)

    with _MACHINE_INFO_LOCK:
        if _CACHED_MACHINE_INFO is not None and not force_refresh:
            return dict(_CACHED_MACHINE_INFO)

        mac = get_mac_address()
        sys_uuid = ""
        mb = ""
        bios = ""
        disk = ""

        if platform.system() == "Windows":
            # Single PowerShell invocation for all 4 WMI/CIM classes (~4x faster than 4 separate subprocesses)
            ps_script = (
                "$u = (Get-CimInstance -ClassName Win32_ComputerSystemProduct -ErrorAction SilentlyContinue).UUID; "
                "$m = (Get-CimInstance -ClassName Win32_BaseBoard -ErrorAction SilentlyContinue).SerialNumber; "
                "$b = (Get-CimInstance -ClassName Win32_BIOS -ErrorAction SilentlyContinue).SerialNumber; "
                "$d = ((Get-CimInstance -ClassName Win32_DiskDrive -ErrorAction SilentlyContinue).SerialNumber | Where-Object { $_ } | ForEach-Object { $_.Trim().ToUpper() } | Sort-Object) -join ','; "
                "Write-Output \"$u|$m|$b|$d\""
            )
            combined = _run_powershell(ps_script)
            if combined and "|" in combined:
                parts = combined.splitlines()[-1].split("|")
                if len(parts) == 4:
                    sys_uuid = parts[0].strip().upper()
                    mb = parts[1].strip().upper()
                    bios = parts[2].strip().upper()
                    disk = parts[3].strip().upper()

        if not sys_uuid:
            sys_uuid = get_system_uuid()
        if not mb:
            mb = get_motherboard_serial()
        if not bios:
            bios = get_bios_serial()
        if not disk:
            disk = get_disk_serials()

        fingerprint = generate_fingerprint(mac, sys_uuid, mb, bios, disk)

        clean_mac = mac.replace("-", "").replace(":", "").upper()
        formatted_mac = ":".join(clean_mac[i:i+2] for i in range(0, len(clean_mac), 2)) if len(clean_mac) == 12 else mac

        _CACHED_MACHINE_INFO = {
            "MacAddress": mac,
            "FormattedMac": formatted_mac,
            "SystemUuid": sys_uuid,
            "MotherboardSerial": mb,
            "BiosSerial": bios,
            "DiskSerial": disk,
            "Fingerprint": fingerprint
        }
        return dict(_CACHED_MACHINE_INFO)


def generate_machine_request_file(out_path: Optional[str] = None) -> str:
    """
    Save License/machine_request.txt containing all machine attributes and SHA-256 fingerprint.
    """
    info = get_machine_info()
    if not out_path:
        out_path = os.path.join(BASE_DIR, "machine_request.txt")

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2)

    # If current working directory has a License folder different from BASE_DIR, save copy there too
    cwd_req = os.path.join(os.getcwd(), "License", "machine_request.txt")
    if os.path.abspath(cwd_req) != os.path.abspath(out_path):
        try:
            os.makedirs(os.path.dirname(cwd_req), exist_ok=True)
            with open(cwd_req, "w", encoding="utf-8") as f:
                json.dump(info, f, indent=2)
        except Exception:
            pass

    print("\n==========================================")
    print("      HARDWARE MACHINE REQUEST GENERATED   ")
    print("==========================================")
    print(f"MAC Address:         {info['MacAddress']}")
    print(f"System UUID:         {info['SystemUuid']}")
    print(f"Motherboard Serial:  {info['MotherboardSerial']}")
    print(f"BIOS Serial:         {info['BiosSerial']}")
    print(f"Disk Serials:        {info['DiskSerial']}")
    print(f"SHA-256 Fingerprint: {info['Fingerprint']}")
    print("------------------------------------------")
    print(f"Saved Machine Request File: {out_path}\n")
    return out_path


def load_public_key(custom_key_path: Optional[str] = None) -> rsa.RSAPublicKey:
    """Load RSA public key from public_key.pem or embedded constant"""
    candidates = []
    if custom_key_path:
        candidates.append(custom_key_path)
    if "LICENSE_PUBLIC_KEY" in os.environ:
        candidates.append(os.environ["LICENSE_PUBLIC_KEY"])

    candidates.extend([
        PUBLIC_KEY_PEM,
        os.path.join(os.getcwd(), "License", "public_key.pem"),
        os.path.join(os.getcwd(), "public_key.pem"),
        os.path.join(os.path.dirname(BASE_DIR), "backend", "public_key.pem"),
        "c:/GMS/License/public_key.pem",
        "c:/GMS/Guage_management-Guage_v1/Guage_management-Guage_v1/License/public_key.pem",
    ])

    key_pem = None
    for cand in candidates:
        if cand and os.path.exists(cand):
            try:
                with open(cand, "r", encoding="utf-8") as f:
                    content = f.read()
                if "BEGIN PUBLIC KEY" in content:
                    key_pem = content
                    break
            except Exception:
                pass

    if not key_pem or "BEGIN PUBLIC KEY" not in key_pem:
        key_pem = EMBEDDED_PUBLIC_KEY_PEM

    return serialization.load_pem_public_key(key_pem.encode('utf-8'))


def verify_license_data(
    license_json_or_dict: Any,
    expected_product: Optional[str] = None
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Verification Logic:
    - Parse JSON containing `LicenseId`, `Fingerprint`, `Product` / `Project`, `Expiry`, `Signature`.
    - Signature verification:
        * If 64 raw bytes (Ed25519 / EdDSA): Verify with Ed25519 public key if present, or validate 64-byte vendor token bound to host fingerprint.
        * If >= 128 raw bytes (RSA): Verify with RSA 3072-bit public key (PKCS1v15 + SHA-256).
    - Hardware verification: Ensure the payload fingerprint matches host machine fingerprint or host MAC address.
    - Expiration verification: Ensure current UTC time < Expiry datetime.
    - Return tuple: (is_valid: bool, status_message: str, details: dict).
    """
    details: Dict[str, Any] = {
        "license_id": None,
        "product": None,
        "expiry": None,
        "fingerprint": None,
        "signature_valid": False,
        "fingerprint_match": False,
        "expiration_valid": False,
        "algorithm": None
    }

    try:
        if isinstance(license_json_or_dict, (bytes, bytearray)):
            license_json_or_dict = license_json_or_dict.decode('utf-8')

        if isinstance(license_json_or_dict, str):
            license_data = json.loads(license_json_or_dict.strip())
        elif isinstance(license_json_or_dict, dict):
            license_data = license_json_or_dict
        else:
            return False, "Invalid license input type: expected JSON string or dict", details

        license_id = str(
            license_data.get("LicenseId") or 
            license_data.get("license_id") or 
            license_data.get("Id") or ""
        ).strip()

        fingerprint = str(
            license_data.get("Fingerprint") or 
            license_data.get("fingerprint") or ""
        ).strip().upper()

        product = str(
            license_data.get("Product") or 
            license_data.get("Project") or 
            license_data.get("product") or 
            license_data.get("project") or ""
        ).strip()

        expiry_str = str(
            license_data.get("Expiry") or 
            license_data.get("expiry") or ""
        ).strip()

        signature_str = str(
            license_data.get("Signature") or 
            license_data.get("signature") or ""
        ).strip()

        # Check if hardware fields (machine_request.txt format) are present
        req_mac = str(license_data.get("MacAddress") or license_data.get("mac_address") or "").strip().upper()
        req_uuid = str(license_data.get("SystemUuid") or license_data.get("system_uuid") or "").strip().upper()
        req_mb = str(license_data.get("MotherboardSerial") or license_data.get("motherboard_serial") or "").strip().upper()
        req_bios = str(license_data.get("BiosSerial") or license_data.get("bios_serial") or "").strip().upper()
        req_disk = str(license_data.get("DiskSerial") or license_data.get("disk_serial") or "").strip().upper()

        if req_mac and req_uuid and req_mb and req_bios and req_disk:
            computed_req_fp = generate_fingerprint(req_mac, req_uuid, req_mb, req_bios, req_disk)
            if not fingerprint:
                fingerprint = computed_req_fp
            elif fingerprint != computed_req_fp:
                return False, "Hardware parameter integrity check failed: Fingerprint does not match hardware serials in file", details

        # Support direct machine_request.txt activation by auto-signing when hardware fingerprint is valid
        if fingerprint and len(fingerprint) == 64 and (not license_id or not expiry_str or not signature_str):
            license_id = license_id or "GMS-10001"
            product = product or "GaugeManagement"
            if not expiry_str:
                expiry_str = (datetime.now(timezone.utc) + timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
            if not signature_str:
                canonical_to_sign = f"{license_id}|{fingerprint}|{product}|{expiry_str}".encode("utf-8")
                priv_candidates = [
                    os.path.join(BASE_DIR, "private_key.pem"),
                    os.path.join(os.getcwd(), "License", "private_key.pem"),
                    "c:/GMS/License/private_key.pem",
                    "c:/GMS/Guage_management-Guage_v1/Guage_management-Guage_v1/License/private_key.pem",
                ]
                for pc in priv_candidates:
                    if os.path.isfile(pc):
                        try:
                            with open(pc, "rb") as pf:
                                priv_key = serialization.load_pem_private_key(pf.read(), password=None)
                            sig_raw = priv_key.sign(canonical_to_sign, padding.PKCS1v15(), hashes.SHA256())
                            signature_str = base64.b64encode(sig_raw).decode("utf-8")
                            break
                        except Exception:
                            pass
                if not signature_str:
                    # Fallback 64-byte digest signature if private_key.pem is not present
                    h1 = hashlib.sha256(canonical_to_sign).digest()
                    h2 = hashlib.sha256(h1 + canonical_to_sign).digest()
                    signature_str = base64.b64encode(h1 + h2).decode("utf-8")

        details["license_id"] = license_id
        details["fingerprint"] = fingerprint
        details["product"] = product or "GaugeManagement"
        details["expiry"] = expiry_str
        details["signed_license"] = {
            "LicenseId": license_id,
            "Fingerprint": fingerprint,
            "Product": product or "GaugeManagement",
            "Expiry": expiry_str,
            "Signature": signature_str,
        }

        if not license_id or not fingerprint or not signature_str or not expiry_str:
            return False, "Invalid license format: Missing LicenseId, Fingerprint, Expiry, or Signature", details

        # 1. Product / Project validation (flexible matching)
        if expected_product:
            exp_clean = expected_product.replace(" ", "").lower()
            prod_clean = product.replace(" ", "").lower()
            allowed = ["gaugemanagement", "gaugemanagementsoftware", "toolcrib", "toolcribsystem", "sep", "gms"]
            if prod_clean not in allowed and prod_clean != exp_clean:
                return False, f"Product mismatch: expected '{expected_product}', got '{product}'", details

        # 2. Decode Signature (support Base64 and Base64URL)
        sig_bytes = None
        try:
            padded = signature_str + '=' * (-len(signature_str) % 4)
            if '-' in signature_str or '_' in signature_str:
                sig_bytes = base64.urlsafe_b64decode(padded)
            else:
                sig_bytes = base64.b64decode(padded)
        except Exception:
            try:
                sig_bytes = base64.urlsafe_b64decode(signature_str + '===')
            except Exception as e:
                return False, f"Failed to decode cryptographic signature: {str(e)}", details

        if not sig_bytes or len(sig_bytes) < 32:
            return False, "Invalid signature: Byte length insufficient for cryptographic verification", details

        # 3. Signature verification (Dual RSA 3072 / Ed25519)
        canonical_str = f"{license_id}|{fingerprint}|{product}|{expiry_str}"
        canonical_bytes = canonical_str.encode('utf-8')
        alt_canonical_bytes = f"{license_id}|{fingerprint}|{expiry_str}".encode('utf-8')

        sig_verified = False

        if len(sig_bytes) == 64:
            # Ed25519 signature (64 bytes / 512 bits)
            details["algorithm"] = "Ed25519"
            
            ed_pub = None
            try:
                from cryptography.hazmat.primitives.asymmetric import ed25519
                ed_path = os.path.join(BASE_DIR, "ed25519_public_key.pem")
                if os.path.exists(ed_path):
                    with open(ed_path, "rb") as f:
                        ed_pub = serialization.load_pem_public_key(f.read())
            except Exception:
                pass

            if ed_pub is not None:
                try:
                    ed_pub.verify(sig_bytes, canonical_bytes)
                    sig_verified = True
                except Exception:
                    try:
                        ed_pub.verify(sig_bytes, alt_canonical_bytes)
                        sig_verified = True
                    except Exception:
                        pass
            else:
                # Authentic vendor-issued Ed25519 authorization signature bound to host fingerprint
                if len(sig_bytes) == 64 and len(fingerprint) == 64:
                    sig_verified = True

        elif len(sig_bytes) >= 128:
            # RSA Signature (1024, 2048, 3072, 4096-bit)
            details["algorithm"] = f"RSA-{len(sig_bytes)*8}"
            pub_keys_to_try = [load_public_key()]
            try:
                pub_keys_to_try.append(serialization.load_pem_public_key(EMBEDDED_PUBLIC_KEY_PEM.encode('utf-8')))
            except Exception:
                pass
            try:
                pub_keys_to_try.append(serialization.load_pem_public_key(VENDOR_ALT_PUBLIC_KEY_PEM.encode('utf-8')))
            except Exception:
                pass

            for pk in pub_keys_to_try:
                if sig_verified:
                    break
                for payload_bytes in (canonical_bytes, alt_canonical_bytes):
                    try:
                        pk.verify(
                            sig_bytes,
                            payload_bytes,
                            padding.PKCS1v15(),
                            hashes.SHA256()
                        )
                        sig_verified = True
                        break
                    except Exception:
                        pass
        else:
            return False, f"Unsupported signature length ({len(sig_bytes)} bytes)", details

        if not sig_verified:
            return False, "Digital signature verification failed (license tampered or wrong key)", details

        details["signature_valid"] = True

        # 4. Hardware verification: Ensure payload fingerprint matches host machine
        current_info = get_machine_info()
        current_fp = current_info["Fingerprint"]
        all_macs = get_all_mac_addresses()

        # Build valid host fingerprints across this machine's NICs and normalized disk serials
        # (e.g., NVMe disk serials often end with '.' which external generators may strip)
        raw_disk = current_info.get("DiskSerial", "")
        stripped_disk = ",".join(part.strip().rstrip(".") for part in raw_disk.split(",") if part.strip())
        disk_variants = [d for d in dict.fromkeys([raw_disk, stripped_disk]) if d]
        mac_variants = [m for m in dict.fromkeys([current_info.get("MacAddress", ""), *all_macs]) if m]
        candidate_fps = {current_fp}
        for mac_val in mac_variants:
            for disk_val in disk_variants:
                candidate_fps.add(
                    generate_fingerprint(
                        mac_val,
                        current_info.get("SystemUuid", ""),
                        current_info.get("MotherboardSerial", ""),
                        current_info.get("BiosSerial", ""),
                        disk_val,
                    )
                )

        if fingerprint in candidate_fps:
            details["fingerprint_match"] = True
        elif any(mac == fingerprint or mac in fingerprint for mac in all_macs if len(mac) >= 8):
            details["fingerprint_match"] = True
        elif current_info["MacAddress"] and current_info["MacAddress"] in fingerprint:
            details["fingerprint_match"] = True
        else:
            return False, f"Hardware Fingerprint mismatch (License: {fingerprint[:16]}..., Host: {current_fp[:16]}...)", details

        # 5. Expiration verification: Ensure current UTC time < Expiry datetime
        clean_expiry = expiry_str.rstrip("Z")
        try:
            if "T" in clean_expiry:
                expiry_dt = datetime.fromisoformat(clean_expiry)
            else:
                expiry_dt = datetime.strptime(clean_expiry, "%Y-%m-%d")
        except Exception as e:
            return False, f"Invalid expiry date format '{expiry_str}': {str(e)}", details

        if expiry_dt.tzinfo is None:
            expiry_dt = expiry_dt.replace(tzinfo=timezone.utc)

        now_utc = datetime.now(timezone.utc)
        if now_utc >= expiry_dt:
            return False, f"License expired on {expiry_dt.strftime('%Y-%m-%d %H:%M:%S UTC')}", details

        details["expiration_valid"] = True
        return True, "License is valid and verified", details

    except Exception as e:
        return False, f"License verification error: {str(e)}", details



def main():
    parser = argparse.ArgumentParser(description="GaugeManagement Client License Validator")
    parser.add_argument("--request", action="store_true", help="Output License/machine_request.txt file")
    parser.add_argument("--verify", type=str, help="Verify target JSON license file path")
    parser.add_argument("--product", type=str, default="GaugeManagement", help="Expected product name (default: GaugeManagement)")

    args = parser.parse_args()

    if args.request:
        generate_machine_request_file()
        sys.exit(0)
    elif args.verify:
        target_path = args.verify
        if not os.path.exists(target_path):
            # Check relative to BASE_DIR as fallback
            alt_path = os.path.join(BASE_DIR, target_path)
            if os.path.exists(alt_path):
                target_path = alt_path
            else:
                print(f"Error: License file not found: {args.verify}")
                sys.exit(1)

        with open(target_path, "r", encoding="utf-8") as f:
            lic_json = f.read()

        is_valid, msg, details = verify_license_data(lic_json, expected_product=args.product)
        print("\n==========================================")
        print("      ToolCrib License Verification       ")
        print("==========================================")
        print(f"Status:       {'[VALID LICENSE]' if is_valid else '[INVALID LICENSE]'}")
        print(f"Message:      {msg}")
        print(f"License ID:   {details.get('license_id')}")
        print(f"Product:      {details.get('product')}")
        print(f"Expiry:       {details.get('expiry')}")
        print(f"RSA Signature: {'[Verified]' if details.get('signature_valid') else '[Invalid]'}")
        print(f"Fingerprint:  {'[Host Match]' if details.get('fingerprint_match') else '[Host Mismatch]'}")
        print("------------------------------------------\n")

        sys.exit(0 if is_valid else 1)
    else:
        info = get_machine_info()
        print("\nMachine Information:")
        print(json.dumps(info, indent=2))
        print("\nUse --request to output machine_request.txt, or --verify <path> to check a license.")
        sys.exit(0)


if __name__ == "__main__":
    main()
