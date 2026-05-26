# EduSecGuard Demo Script

## 1. Preparation

1. Configure `.env` or `db_config.json`.
2. Confirm that the database is reachable.
3. Start the application:

```powershell
python ui_login.py
```

## 2. Demo Flow

### Weak Password Rejection

1. Open registration.
2. Try to register a student account with `123456`.
3. Expected result: the UI rejects the weak password and shows a validation message.

### Valid Registration And Login

1. Register with a password containing both letters and numbers.
2. Log in with the new account.
3. Expected result: registration succeeds, login succeeds, and the password is stored as an Argon2 hash.

### Account Lockout

1. Enter the wrong password five times for the same account.
2. Expected result: the account is temporarily locked, an audit record is created, and a high-risk alert appears.

### Student Unauthorized Access

1. Log in as an administrator.
2. Open the security center.
3. Run the unauthorized-student-access demo action.
4. Expected result: the action is blocked and a high-risk audit event and alert are recorded.

### Teacher Permission Boundary

1. Log in as a teacher.
2. Open grade entry.
3. Confirm that only the teacher's own courses are shown.
4. Attempt to call a grade-edit workflow for another teacher's course.
5. Expected result: RBAC blocks the operation.

### Administrator Audit Trail

1. Log in as an administrator.
2. Modify a student name or college field.
3. Expected result: the business operation succeeds and an audit record is created.

### Security Center

1. Open the security center tab as an administrator.
2. Review overview metrics, audit logs, alerts, and sensitive-data checks.
3. Expected result: each section loads and can be used for the demo.

### Sensitive Detail Access

1. In user management, open the sensitive-detail view.
2. Expected result: full details are shown and the access is recorded as an audit event and medium-risk alert.

### Security Report Export

1. In the security center, click export report.
2. Expected result: a Markdown or CSV report is generated.

### Backup Verification

1. Click one-click backup.
2. Confirm that a timestamped backup directory and `backup.sha256` are created.
3. Run digest verification.
4. Expected result: verification passes for an unchanged backup.

## 3. Recording Notes

- Start with the original login and business pages to show that the academic-management workflow is intact.
- Then switch to security features: lockout, unauthorized access, audit logging, alerts, backup, and report export.
- Focus on the security center overview, audit logs, alerts, and backup result.
