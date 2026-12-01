#!/usr/bin/env python3
"""
GaugeManagement RSA 3072-bit License Generator
Offline RSA Hardware-Locked Licensing System
Usage:
    python License/generate_license.py --generate-keys
    python License/generate_license.py --request License/machine_request.txt --id GMS-10001 --product GaugeManagement --days 365 --out License/license.json
"""

import os
import sys
import json
import base64
import argparse
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Tuple, Optional

from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import serialization, hashes

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRIVATE_KEY_PEM = os.path.join(BASE_DIR, "private_key.pem")
PUBLIC_KEY_PEM = os.path.join(BASE_DIR, "public_key.pem")


def generate_rsa_keys(key_size: int = 3072) -> Tuple[str, str]:
    """
    Generate 3072-bit RSA private/public keypair.
    Save to License/private_key.pem and License/public_key.pem.
    """
    print("\n==========================================")
    print("       GENERATING RSA 3072-BIT KEYS       ")
    print("==========================================")

    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=key_size
    )
    public_key = private_key.public_key()

    priv_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    ).decode('utf-8')

    pub_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode('utf-8')

    os.makedirs(BASE_DIR, exist_ok=True)
    with open(PRIVATE_KEY_PEM, "w", encoding="utf-8") as f:
        f.write(priv_pem)

    with open(PUBLIC_KEY_PEM, "w", encoding="utf-8") as f:
        f.write(pub_pem)

    # Sync public_key.pem to backend/ if backend directory exists
    backend_pub = os.path.join(os.path.dirname(BASE_DIR), "backend", "public_key.pem")
    try:
        os.makedirs(os.path.dirname(backend_pub), exist_ok=True)
        with open(backend_pub, "w", encoding="utf-8") as f:
            f.write(pub_pem)
        print(f"[OK] Synced public key to backend: {backend_pub}")
    except Exception:
        pass

    # Also sync to cwd if different
    cwd_pub = os.path.join(os.getcwd(), "License", "public_key.pem")
    if os.path.abspath(cwd_pub) != os.path.abspath(PUBLIC_KEY_PEM):
        try:
            os.makedirs(os.path.dirname(cwd_pub), exist_ok=True)
            with open(cwd_pub, "w", encoding="utf-8") as f:
                f.write(pub_pem)
        except Exception:
            pass

    print(f"[OK] Private key saved: {PRIVATE_KEY_PEM}")
    print(f"[OK] Public key saved:  {PUBLIC_KEY_PEM}")
    print("\n---------------- PUBLIC KEY ----------------")
    print(pub_pem.strip())
    print("--------------------------------------------\n")
    return priv_pem, pub_pem


def load_private_key() -> rsa.RSAPrivateKey:
    """Load RSA private key from private_key.pem"""
    candidates = [
        PRIVATE_KEY_PEM,
        os.path.join(os.getcwd(), "License", "private_key.pem"),
        os.path.join(os.getcwd(), "private_key.pem"),
        "c:/GMS/License/private_key.pem",
        "c:/GMS/Guage_management-Guage_v1/Guage_management-Guage_v1/License/private_key.pem"
    ]
    key_file = None
    for cand in candidates:
        if cand and os.path.exists(cand):
            key_file = cand
            break

    if not key_file:
        print("[INFO] Private key not found. Generating new 3072-bit RSA keypair...")
        generate_rsa_keys()
        key_file = PRIVATE_KEY_PEM

    with open(key_file, "rb") as f:
        return serialization.load_pem_private_key(f.read(), password=None)


def generate_license_from_request(
    machine_request_file: str,
    license_id: str = "GMS-10001",
    product: str = "GaugeManagement",
    days: int = 365,
    out_file: Optional[str] = None
) -> Dict[str, Any]:
    """
    License Signing:
    - Read `Fingerprint` from machine request JSON.
    - Calculate ISO-8601 UTC expiry string (`YYYY-MM-DDTHH:MM:SS.ffffffZ`).
    - Construct string: `LicenseId|Fingerprint|Product|Expiry`.
    - Sign string with `License/private_key.pem` using RSA PKCS1v15 + SHA-256.
    - Output Base64-encoded signature inside formatted JSON license file. Default product: "GaugeManagement".
    """
    if not os.path.exists(machine_request_file):
        alt = os.path.join(BASE_DIR, machine_request_file)
        if os.path.exists(alt):
            machine_request_file = alt
        else:
            raise FileNotFoundError(f"Machine request file not found at '{machine_request_file}' or '{alt}'")

    with open(machine_request_file, "r", encoding="utf-8") as f:
        content = f.read()

    fingerprint = None
    try:
        request_data = json.loads(content)
        fingerprint = str(request_data.get("Fingerprint", "")).strip().upper()
    except Exception:
        import re
        json_match = re.search(r'(\{[\s\S]*"Fingerprint"[\s\S]*\})', content)
        if json_match:
            try:
                request_data = json.loads(json_match.group(1))
                fingerprint = str(request_data.get("Fingerprint", "")).strip().upper()
            except Exception:
                pass
        if not fingerprint:
            m = re.search(r'(?:Fingerprint|SHA-256)[:=\s]+([A-Fa-f0-9]{64})', content, re.IGNORECASE)
            if m:
                fingerprint = m.group(1).upper()

    if not fingerprint or len(fingerprint) != 64:
        raise ValueError(f"Invalid machine fingerprint in request: '{fingerprint}'. Must be a 64-char SHA-256 hex string.")

    # Calculate ISO-8601 UTC expiry string (YYYY-MM-DDTHH:MM:SS.ffffffZ)
    now_utc = datetime.now(timezone.utc)
    expires_at = (now_utc + timedelta(days=days)) if days > 0 else (now_utc + timedelta(days=3650))
    expiry_str = expires_at.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    # Construct canonical string: LicenseId|Fingerprint|Product|Expiry
    data_to_sign = f"{license_id.strip()}|{fingerprint}|{product.strip()}|{expiry_str}"
    data_bytes = data_to_sign.encode("utf-8")

    # Sign string with License/private_key.pem using RSA PKCS1v15 + SHA-256
    priv_key = load_private_key()
    signature_bytes = priv_key.sign(
        data_bytes,
        padding.PKCS1v15(),
        hashes.SHA256()
    )
    signature_b64 = base64.b64encode(signature_bytes).decode("utf-8")

    license_dict = {
        "LicenseId": license_id.strip(),
        "Fingerprint": fingerprint,
        "Product": product.strip(),
        "Expiry": expiry_str,
        "Signature": signature_b64
    }

    license_json = json.dumps(license_dict, indent=2)

    if not out_file:
        out_file = os.path.join(BASE_DIR, "license.json")

    os.makedirs(os.path.dirname(os.path.abspath(out_file)), exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(license_json)

    # Sync to cwd/License/license.json if different
    cwd_lic = os.path.join(os.getcwd(), "License", "license.json")
    if os.path.abspath(cwd_lic) != os.path.abspath(out_file):
        try:
            os.makedirs(os.path.dirname(cwd_lic), exist_ok=True)
            with open(cwd_lic, "w", encoding="utf-8") as f:
                f.write(license_json)
        except Exception:
            pass

    print("\n==========================================")
    print("      GaugeManagement License Generator    ")
    print("==========================================")
    print(f"License ID:   {license_id}")
    print(f"Product:      {product}")
    print(f"Fingerprint:  {fingerprint}")
    print(f"Validity:     {days if days > 0 else 'Perpetual'} days (Expires: {expiry_str})")
    print("------------------------------------------")
    print(f"Saved License File: {out_file}\n")
    print("LICENSE DATA JSON:")
    print(license_json)
    print("------------------------------------------\n")

    return license_dict


def main():
    parser = argparse.ArgumentParser(description="GaugeManagement RSA License Generator")
    parser.add_argument("--generate-keys", action="store_true", help="Generate 3072-bit RSA private/public keypair")
    parser.add_argument("--request", type=str, help="Path to machine_request.txt file")
    parser.add_argument("--id", type=str, default="GMS-10001", help="License ID (default: GMS-10001)")
    parser.add_argument("--product", type=str, default="GaugeManagement", help="Product Name (default: GaugeManagement)")
    parser.add_argument("--days", type=int, default=365, help="Validity duration in days (default: 365)")
    parser.add_argument("--out", type=str, default="License/license.json", help="Output path for license JSON file")

    args = parser.parse_args()

    if args.generate_keys:
        generate_rsa_keys()
        if not args.request:
            return

    if args.request:
        generate_license_from_request(
            machine_request_file=args.request,
            license_id=args.id,
            product=args.product,
            days=args.days,
            out_file=args.out
        )
    else:
        print("Usage:")
        print("  python License/generate_license.py --generate-keys")
        print("  python License/generate_license.py --request License/machine_request.txt --id GMS-10001 --product GaugeManagement --days 365 --out License/license.json")


if __name__ == "__main__":
    main()
