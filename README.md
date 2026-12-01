# Gauge Management Software (GMS)

A desktop and web-based **Gauge Inventory & Calibration Management System** built with **React + Vite + Ant Design**, **Python (FastAPI) + PostgreSQL**, and **Tauri** for Windows packaging, featuring **hardware-locked RSA-3072 licensing**.

---

## Key Features

- **Gauge & Equipment Management:** Add, edit, import (`equipment_dummy_import.csv`), and track gauges and calibration schedules.
- **Calibration Reports & Labels:** Upload/view calibration certificates and generate QR/barcode labels.
- **Role-Based Access Control:** Separate workflows for **Administrators** and **Operators** (approvals, tool checkout requests, inventory views).
- **Hardware-Locked Licensing:** Binds activation to the host machine's physical identifiers (MAC ID, Disk Serial, Motherboard Serial, BIOS Serial, System UUID, and SHA-256 Fingerprint).
- **All-in-One Windows Installer:** Packages the frontend, backend sidecar (`sth-backend`), and configuration wizard into a single `.exe` setup.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | React 18, Vite 5, Ant Design 5, Recharts, PDF.js (`frontend/`) |
| **Backend** | Python, FastAPI, PostgreSQL (`backend/`) |
| **Desktop Shell & Installer** | Tauri v2 + NSIS (`src-tauri/`) |
| **Database** | PostgreSQL (`schema.sql`, `Guage_dump_data.sql`) |

---

## Project Structure

```text
c:\GMS\
├── Guage_management-Guage_v1\Guage_management-Guage_v1\
│   ├── backend\            # FastAPI backend & hardware licensing logic
│   ├── frontend\           # React + Vite + Ant Design UI
│   ├── src-tauri\          # Tauri desktop app & NSIS installer config
│   ├── License\            # License storage directory
│   ├── schema.sql          # PostgreSQL database schema
│   └── configure-env.bat   # Environment configuration helper
├── Guage_dump_data.sql     # Sample/seed database dump
├── unlock_and_clean_gms.bat # One-click uninstall & license reset helper
├── EXE_SETUP_AND_INSTALLATION_GUIDE.md
├── Gauge_Management_Setup_Guide.pdf
└── Gauge_Management_Setup_Guide.docx
```

---

## Prerequisites (For Development)

- **Node.js** (v18+ recommended)
- **Python 3.10+**
- **PostgreSQL & pgAdmin** (default DB: `gauge_calibration`, port `5432`)
- **Rust / Cargo** (only required if building the Tauri `.exe` installer)

---

## Quick Start (Development)

### 1. Database Setup
1. Ensure PostgreSQL is running on `localhost:5432`.
2. Create the `gauge_calibration` database and load `schema.sql` (or `Guage_dump_data.sql`).
3. Configure `.env` with your PostgreSQL credentials (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`).

### 2. Run Backend
```bash
cd Guage_management-Guage_v1/Guage_management-Guage_v1/backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
# Start the FastAPI server (default port: 5655)
```

### 3. Run Frontend
```bash
cd Guage_management-Guage_v1/Guage_management-Guage_v1/frontend
npm install
npm run dev
```
The frontend runs at `http://localhost:3009`.

### 4. Build Desktop Installer (Tauri)
```bash
cd Guage_management-Guage_v1/Guage_management-Guage_v1
npm install
npx tauri build
```

---

## End-User Installation & Licensing

For step-by-step instructions on installing the `.exe`, configuring PostgreSQL, activating the hardware license, and uninstalling, see:
- [EXE_SETUP_AND_INSTALLATION_GUIDE.md](EXE_SETUP_AND_INSTALLATION_GUIDE.md)
- [Gauge_Management_Setup_Guide.pdf](Gauge_Management_Setup_Guide.pdf)
- [Gauge_Management_Setup_Guide.docx](Gauge_Management_Setup_Guide.docx)

### Default Login Accounts (After License Activation)

| Role | Username | Password |
| :--- | :--- | :--- |
| **Admin** | `admin` | `adminpassword` |
| **Operator 1** | `operator1` | `operatorpassword` |
| **Operator 2** | `operator2` | `operatorpassword` |

---

## Reset / Clean Uninstall

If you need to clear an existing installation or reset the cached license state on Windows, run:
```bat
unlock_and_clean_gms.bat
```
