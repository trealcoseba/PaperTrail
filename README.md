# 📄 PaperTrail — University Document Tracking System

> A centralized document-tracking web application built with **Django** and **Supabase PostgreSQL** to provide students, office personnel, and administrators with real-time visibility over university clearances, endorsements, and multi-stage approvals.

---

## 📌 Problem Statement

University students and organizations routinely submit physical documents that require sequential signatures and endorsements across multiple campus offices. Because manual tracking offers no visibility, applicants frequently resort to repeated physical follow-ups—wasting time and causing delays.

**PaperTrail** bridges physical paperwork and digital tracking by pairing printable **QR Digital Receipts** with a real-time **5-Stage Progress Tracker**, automated **SLA Overdue Alerts**, and strict **Role-Based Office Routing**.

---

## ✨ Key Features

### 🔐 Authentication & Role-Based Access Control (RBAC)
* **University ID Format Validation:** Registration and login enforce official university ID formatting (`xx-xxxx-xxx` or `xxxx-xxxxx`) alongside split-screen institutional authentication.
* **Three-Tier Permissions (`student`, `personnel`, `admin`):** Enforced at both the navigation shell and backend route decorators (`@role_required`), with custom `403 Access Restricted` enforcement.
* **Office-Level Stage Jurisdiction:** Assigned personnel can only act on documents currently sitting at their specific campus office, while forwarded documents move to a **Read-Only Live Monitor**.

### 📋 Document Request, Tracking & QR System
* **Dynamic Document Submission:** Students select a workflow template, submit document details, and automatically receive a tracking number (`PT-2026-XXXX`).
* **Printable QR Digital Receipts:** Encodes the document's live tracking URL into a scannable QR code with clean `@media print` formatting for attaching to physical folders.
* **Built-In QR Receipt Scanner:** Supports live webcam scanning and image-file uploads (`html5-qrcode`)—smartly routing office personnel directly to the **Process Stage** screen and students to the **Live Tracker**.
* **Interactive 5-Stage Visual Tracker:** Displays completed, active, and returned stages, exact physical office location, next expected step, and chronological history with per-stage **`duration_hours`** (`Time in Stage`) in Philippine Standard Time (`Asia/Manila`).
* **Student Revise & Resubmit Loop:** Displays office return reasons clearly and allows students to edit and resubmit returned requests back into the active review queue.

### 🏢 Office Operations, Workflows & Analytics
* **Office Processing Portal:** Real-time queue with 5-second background auto-sync, mini 5-step progress indicators, and three stage actions: **Approve & Advance**, **For Signature**, and **Return for Revision**.
* **SLA Processing Time Monitor:** Tracks elapsed days against each workflow's target SLA and flags delayed submissions with interactive dashboard filters and automated overdue alerts.
* **Automated In-App Notifications:** Notifies students on status changes/returns, notifies assigned staff when documents enter their office queue, and sends automated SLA overdue alerts.
* **5-Stage Workflow Builder & Office Directory:** Administrators can register campus offices and configure custom 5-step sequential routing workflows.
* **System Audit Trail & SQL Reports:** Logs sensitive actions with IP addresses and timestamps, and provides **SQL JOIN** (`select_related`) and **SQL SUBQUERY** (`Subquery`) activity reports.
* **Maroon & Gold SaaS UI + Dark Mode:** Unified sidebar app shell with Lucide vector icons, interactive dashboard KPI filters, slide-over quick-preview drawer, and persistent Dark Mode preferences.

---

## 🏗️ Architecture: Vertical Slicing

This project follows the **Vertical Slicing (Package-by-Feature)** pattern, organizing Python apps, templates, and static resources by business capability while placing cross-cutting layout and security utilities in shared modules.

```text
PaperTrail/
│
├── apps/
│   ├── audit_logs/       # 🛡️ System security & activity audit trail
│   ├── documents/        # 📄 Requests, 5-stage tracker, queue, search, QR scanner & SQL reports
│   ├── home/             # 🏠 Role-aware interactive dashboard & logout
│   ├── login/            # 🔐 User authentication (?next= redirect support)
│   ├── notifications/    # 🔔 Automated in-app alerts & smart staff routing
│   ├── offices/          # 🏢 Campus office directory management
│   ├── profile/          # 👤 User profile & Admin role/office assignment
│   ├── register/         # 📝 Student registration with ID format validation
│   ├── user_settings/    # ⚙️ Persistent Dark Mode & notification settings
│   ├── workflows/        # 🛠️ Customizable 5-stage workflow builder
│   └── __init__.py       # Package initialization
│
├── papertrail/           # ⚙️ Core settings (Asia/Manila TZ), root URLs, RBAC decorators & context processor
│
├── static/
│   └── css/
│       └── shared/       # Maroon & Gold institutional design system (design_system.css)
│
├── templates/
│   ├── layouts/          # Shared App Shell layout (app.html)
│   ├── audit_logs/       # Audit trail templates
│   ├── documents/        # Request, tracker, queue, process, revise, search, scan & report templates
│   ├── home/             # Interactive dashboard template
│   ├── login/            # Split-screen login template
│   ├── notifications/    # Notification center template
│   ├── offices/          # Office directory template
│   ├── profile/          # Profile & Admin user management templates
│   ├── register/         # Split-screen registration template
│   ├── user_settings/    # Preferences template
│   ├── workflows/        # Workflow builder template
│   └── 403.html          # Role/jurisdiction access restricted page
│
├── .env                  # Environment variables (Protected credentials)
├── .gitignore            # Git exclusion rules
├── manage.py             # Django CLI
└── requirements.txt      # Python dependencies
```

---

## 🛠️ Tech Stack

* **Backend:** Python 3.x, Django
* **Database:** PostgreSQL (Cloud-hosted on **Supabase**)
* **Database Connectivity:** `psycopg[binary]`, `dj-database-url`, `python-dotenv`
* **Frontend & UI:** Django Template Language (DTL), Custom CSS Design System (Maroon & Gold + Dark Mode), Vanilla JS, Lucide SVG Icons, `html5-qrcode`

---

## 🚀 Getting Started

### 1. Clone the Repository
```bash
git clone https://github.com/trealcoseba/PaperTrail.git
cd PaperTrail
```

### 2. Create and Activate a Virtual Environment
```powershell
# Windows (PowerShell)
python -m venv venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Create a `.env` file in the root directory (alongside `manage.py`):
```env
DATABASE_URL=postgresql://postgres.<PROJECT_REF>:<PASSWORD>@<POOLER_HOST>:5432/postgres
```

### 5. Run Migrations & Start the Server
```powershell
python manage.py migrate
python manage.py runserver
```

*(To test QR code scanning from a phone on the same Wi-Fi/hotspot, run `python manage.py runserver 0.0.0.0:8000` and open `http://<YOUR_LOCAL_IP>:8000/` on your laptop).*

Visit **`http://127.0.0.1:8000/`** in your browser.

---

## 👤 Author

**Lemuel Vincent Alcoseba**
* 🎓 **Program:** BS Computer Science
* 🐙 **GitHub:** [@trealcoseba](https://github.com/trealcoseba)
* 💼 **Project:** PaperTrail — Final Project