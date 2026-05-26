"""统一审计日志封装，支持简单哈希链防篡改。"""

import hashlib
import json
import socket


class AuditLogger:
    """负责向 security_audit_log 写入审计记录。"""

    def __init__(self, connection_factory):
        self.connection_factory = connection_factory
        self.host_name = socket.gethostname()

    def log_action(
        self,
        user_id=None,
        username="",
        role="",
        action="",
        object_type="",
        object_id="",
        result="success",
        risk_level="low",
        ip_or_host="",
        detail="",
    ):
        """写审计日志；失败时仅打印警告，不阻断主业务。"""
        conn = None
        cursor = None
        try:
            conn = self.connection_factory()
            cursor = conn.cursor()

            cursor.execute(
                "SELECT current_hash FROM security_audit_log ORDER BY log_id DESC LIMIT 1"
            )
            last_row = cursor.fetchone()
            prev_hash = last_row[0] if last_row else ""

            payload = json.dumps(
                {
                    "user_id": user_id,
                    "username": username,
                    "role": role,
                    "action": action,
                    "object_type": object_type,
                    "object_id": str(object_id or ""),
                    "result": result,
                    "risk_level": risk_level,
                    "ip_or_host": ip_or_host or self.host_name,
                    "detail": detail,
                    "prev_hash": prev_hash,
                },
                ensure_ascii=False,
                sort_keys=True,
            )
            current_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()

            cursor.execute(
                """
                INSERT INTO security_audit_log (
                    user_id, username, role, action, object_type, object_id, result,
                    risk_level, ip_or_host, detail, prev_hash, current_hash
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING log_id
                """,
                (
                    user_id,
                    username,
                    role,
                    action,
                    object_type,
                    str(object_id or ""),
                    result,
                    risk_level,
                    ip_or_host or self.host_name,
                    detail,
                    prev_hash,
                    current_hash,
                ),
            )
            log_id = cursor.fetchone()[0]
            conn.commit()
            return log_id
        except Exception as exc:  # pragma: no cover - 审计失败只能降级
            print(f"[WARN] 审计日志写入失败: {exc}")
            if conn:
                conn.rollback()
            return None
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
