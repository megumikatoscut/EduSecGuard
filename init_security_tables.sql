-- 安全增强相关表结构与字段扩展。

ALTER TABLE student ADD COLUMN IF NOT EXISTS phone TEXT;
ALTER TABLE student ADD COLUMN IF NOT EXISTS email TEXT;
ALTER TABLE student ADD COLUMN IF NOT EXISTS id_card_no TEXT;

ALTER TABLE teacher ADD COLUMN IF NOT EXISTS phone TEXT;
ALTER TABLE teacher ADD COLUMN IF NOT EXISTS email TEXT;
ALTER TABLE teacher ADD COLUMN IF NOT EXISTS id_card_no TEXT;

CREATE TABLE IF NOT EXISTS login_security (
    security_id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    failed_count INT DEFAULT 0,
    locked_until TIMESTAMP NULL,
    last_failed_at TIMESTAMP NULL
);

CREATE TABLE IF NOT EXISTS security_audit_log (
    log_id SERIAL PRIMARY KEY,
    user_id INT NULL,
    username VARCHAR(50),
    role VARCHAR(20),
    action VARCHAR(100) NOT NULL,
    object_type VARCHAR(50),
    object_id VARCHAR(100),
    result VARCHAR(20) NOT NULL,
    risk_level VARCHAR(20) NOT NULL DEFAULT 'low',
    ip_or_host VARCHAR(100),
    detail TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    prev_hash VARCHAR(64),
    current_hash VARCHAR(64)
);

CREATE TABLE IF NOT EXISTS security_alert (
    alert_id SERIAL PRIMARY KEY,
    username VARCHAR(50),
    role VARCHAR(20),
    alert_type VARCHAR(100) NOT NULL,
    risk_level VARCHAR(20) NOT NULL DEFAULT 'medium',
    description TEXT NOT NULL,
    related_log_id INT NULL,
    status VARCHAR(20) NOT NULL DEFAULT '未处理',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS student_profile_change (
    change_id SERIAL PRIMARY KEY,
    student_id VARCHAR(20) NOT NULL,
    user_id INT NULL,
    username VARCHAR(50) NOT NULL,
    old_phone TEXT,
    old_email TEXT,
    old_id_card_no TEXT,
    new_phone TEXT,
    new_email TEXT,
    new_id_card_no TEXT,
    changed_fields VARCHAR(200),
    status VARCHAR(20) NOT NULL DEFAULT 'applied',
    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    rolled_back_at TIMESTAMP NULL,
    rollback_admin VARCHAR(50),
    rollback_reason TEXT
);

CREATE INDEX IF NOT EXISTS idx_security_audit_created_at ON security_audit_log(created_at);
CREATE INDEX IF NOT EXISTS idx_security_audit_username ON security_audit_log(username);
CREATE INDEX IF NOT EXISTS idx_security_audit_action ON security_audit_log(action);
CREATE INDEX IF NOT EXISTS idx_security_audit_risk_level ON security_audit_log(risk_level);

CREATE INDEX IF NOT EXISTS idx_security_alert_created_at ON security_alert(created_at);
CREATE INDEX IF NOT EXISTS idx_security_alert_risk_level ON security_alert(risk_level);
CREATE INDEX IF NOT EXISTS idx_security_alert_status ON security_alert(status);
CREATE INDEX IF NOT EXISTS idx_student_profile_change_student_id ON student_profile_change(student_id);
CREATE INDEX IF NOT EXISTS idx_student_profile_change_status ON student_profile_change(status);
CREATE INDEX IF NOT EXISTS idx_student_profile_change_changed_at ON student_profile_change(changed_at);
