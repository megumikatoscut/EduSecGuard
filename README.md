# EduSecGuard

EduSecGuard is a PyQt5 desktop application for academic records management with database security features. It supports student, teacher, and administrator workflows, and includes authentication hardening, RBAC checks, audit logging, security alerts, sensitive-field protection, and backup verification.

## Course Project Statement

This repository is an undergraduate coursework project for the **Computer Security and Data Security** course at **South China University of Technology (SCUT)**. The project is developed for academic learning, course demonstration, and project evaluation purposes. It focuses on applying database security, identity authentication, role-based access control, audit logging, sensitive data protection, and backup recovery mechanisms to an academic records management scenario.

## Features

- Student, teacher, and administrator desktop UI built with PyQt5.
- PostgreSQL/openGauss-compatible database access.
- Argon2 password hashing and legacy password upgrade support.
- Role-based access control for student, teacher, and admin operations.
- Security audit logs and alert records.
- Fernet encryption support for sensitive fields.
- Database backup, digest verification, and restore workflow.
- PyInstaller one-file Windows packaging script.

## Requirements

- Windows is the primary tested platform.
- Python 3.10 or newer.
- PostgreSQL or openGauss-compatible database.

Install Python dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Configuration

This repository intentionally does not track local secrets. Create your local configuration from the examples:

```powershell
Copy-Item .env.example .env
Copy-Item db_config.example.json db_config.json
python scripts\generate_key.py
```

Then edit `.env` or `db_config.json` with your database connection. Prefer `.env` for local development. Set `FERNET_KEY` to the key printed by `scripts\generate_key.py`.

Required environment variables:

```env
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=edusecguard
DB_USER=postgres
DB_PASSWORD=please_change_me
FERNET_KEY=replace_with_generated_fernet_key
```

## Run

Start the desktop app:

```powershell
python ui_login.py
```

The login window initializes required tables on startup. You can also use the database connection controls on the login page to update local database settings.

## Database Initialization

Security-related tables are defined in `init_security_tables.sql`. Core tables are initialized by `DBHelper` during application bootstrap.

For demo data:

```powershell
python seed_random_students.py
```

To reset the database in a local test environment:

```powershell
python reset_db.py
```

Review the script before running it against any shared database.

## Build Windows Executable

Install PyInstaller in your virtual environment, then run:

```powershell
python -m pip install pyinstaller
.\scripts\build_onefile.ps1
```

The script regenerates `build_assets/app_icon.ico`, embeds it into the executable, and writes:

```text
dist\SCUTAcademicPlatform.exe
```

## Project Layout

```text
.
|-- ui_login.py                 # Application entry point and login/register UI
|-- ui_student.py               # Student client UI
|-- ui_teacher.py               # Teacher client UI
|-- ui_admin.py                 # Admin client UI
|-- theme.py                    # SCUT brand theme and reusable UI components
|-- db_helper.py                # Database access and business operations
|-- auth_security.py            # Password and login security
|-- rbac_policy.py              # Role-based access control policy
|-- audit_logger.py             # Audit logging with hash chain
|-- security_monitor.py         # Security alerting and monitoring helpers
|-- backup_manager.py           # Backup, digest, and restore utilities
|-- security_utils.py           # Encryption and masking utilities
|-- admin_security_panel.py     # Admin security center UI component
|-- init_security_tables.sql    # Security table schema
|-- reset_db.py                 # Database reset and bootstrap script
|-- seed_random_students.py     # Random student data generator for testing
|-- check.py                    # Database inspection utility
|-- .env.example                # Environment configuration template
|-- db_config.example.json      # Database configuration template
|-- build_assets/
|   |-- app_icon.ico            # Windows executable icon
|   `-- app_icon.png            # Source icon image
|-- scripts/
|   |-- build_onefile.ps1       # PyInstaller one-file build script
|   |-- generate_app_icon.py    # Application icon generator
|   `-- generate_key.py         # Fernet key generator
|-- requirements.txt            # Python dependencies
|-- README.md
`-- .gitignore
```

## GitHub Publishing Notes

Do not commit local secrets, generated build outputs, virtual environments, backups, or database exports. The included `.gitignore` excludes these paths:

- `.env`, `.env.*`, and `db_config.json`
- `.venv/`, `.venv*/`, `__pycache__/`
- `build/`, `dist/`
- `backups/`
- local IDE files
- large private reference documents under the local reference-PDF folder

Before publishing, run:

```powershell
python -m py_compile ui_login.py db_helper.py ui_admin.py ui_student.py ui_teacher.py admin_security_panel.py audit_logger.py auth_security.py backup_manager.py rbac_policy.py reset_db.py security_monitor.py security_utils.py seed_random_students.py theme.py check.py
```

