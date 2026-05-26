# EduSecGuard Test Plan

## 1. Goals

- Verify that the original academic-management workflows still work.
- Verify that authentication security, RBAC, audit logging, alerts, sensitive-data protection, backup, and restore workflows are available for demonstration.
- Verify that failure cases show clear UI messages instead of crashing the application.

## 2. Environment

- Operating system: Windows
- Python: 3.10 or newer
- UI framework: PyQt5
- Database: PostgreSQL or openGauss-compatible database
- Dependencies: `requirements.txt`

## 3. Functional Tests

### Configuration

- With a complete `.env` or `db_config.json`, the application starts and can connect to the database.
- With missing configuration or an unreachable database, the login page shows an actionable error.

### Login And Password Security

- Weak-password registration is rejected.
- The registration page shows password validity feedback.
- Valid registration stores an Argon2 password hash.
- Legacy SHA-256 accounts are upgraded after successful login.
- Five consecutive failed login attempts lock the account for ten minutes.

### RBAC

- Students can access only their own schedule, grades, and announcements.
- Teachers can view and edit only grades for their own courses.
- Administrators can manage users, course adjustments, announcements, and the security center.
- Unauthorized access is blocked and recorded as a high-risk audit event.

### Sensitive Data Protection

- Phone, email, and ID-card fields can be collected during registration.
- Sensitive fields are stored as Fernet ciphertext when a key is configured.
- Admin list views show masked values by default.
- Viewing full sensitive details creates audit records and security alerts.

### Audit And Alerts

- Successful login, failed login, and lockout events create audit records.
- Grade edits, user deletion, transcript export, backup, and restore operations create audit records.
- High-frequency login failures, unauthorized access, and sensitive-field reads create alerts.

### Backup And Restore

- One-click backup creates a timestamped directory under `backups/`.
- Backup output includes `backup.sha256`.
- Digest verification succeeds for unchanged backups.
- Restore is blocked if the backup digest no longer matches.

### Security Center

- Overview metrics are displayed.
- Audit-log filtering and export work.
- Alerts can be marked as handled.
- Security reports can be exported.

## 4. Regression Tests

- Student: course selection, course withdrawal, schedule view, transcript export.
- Teacher: course creation, student import, grade entry, makeup exam management, announcement publishing.
- Admin: user management, course adjustment, course roster, announcement management.

## 5. Acceptance Criteria

- Key security features can be demonstrated in a prepared environment.
- Core academic workflows have no obvious regressions.
- Error scenarios show dialogs or inline messages without application crashes.
