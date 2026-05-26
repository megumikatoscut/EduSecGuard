"""异常访问监测与告警生成逻辑。"""


class SecurityMonitor:
    """基于审计日志触发 security_alert 告警。"""

    def __init__(self, connection_factory):
        self.connection_factory = connection_factory

    def create_alert(
        self,
        username,
        role,
        alert_type,
        risk_level,
        description,
        related_log_id=None,
        status="未处理",
    ):
        """插入一条异常告警。"""
        conn = None
        cursor = None
        try:
            conn = self.connection_factory()
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO security_alert (
                    username, role, alert_type, risk_level, description, related_log_id, status
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING alert_id
                """,
                (username, role, alert_type, risk_level, description, related_log_id, status),
            )
            alert_id = cursor.fetchone()[0]
            conn.commit()
            return alert_id
        except Exception as exc:  # pragma: no cover - 告警失败不能影响主流程
            print(f"[WARN] 安全告警写入失败: {exc}")
            if conn:
                conn.rollback()
            return None
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def evaluate_after_log(self, action, username, role, result, risk_level, related_log_id=None, detail=""):
        """根据审计日志动作触发规则。"""
        if action == "login_failure":
            self._check_failed_login_burst(username, role, related_log_id)
            return
        if action == "account_locked":
            self.create_alert(
                username,
                role,
                "账号锁定",
                "high",
                "账号因连续登录失败已被锁定 10 分钟。",
                related_log_id,
            )
            return
        if action == "unauthorized_access":
            self.create_alert(
                username,
                role,
                "越权访问",
                "high",
                detail or "检测到越权访问行为。",
                related_log_id,
            )
            return
        if action == "student_info_query":
            self._check_student_query_burst(username, role, related_log_id)
            return
        if action == "view_sensitive_full":
            self.create_alert(
                username,
                role,
                "敏感字段查看",
                "medium",
                detail or "管理员查看了完整敏感字段。",
                related_log_id,
            )
            return
        if action in {"delete_user", "restore_backup"}:
            self.create_alert(
                username,
                role,
                "高危管理操作",
                "high",
                detail or f"执行了高危动作：{action}",
                related_log_id,
            )
            return
        if action in {"student_profile_update", "rollback_student_profile_update"}:
            self.create_alert(
                username,
                role,
                "个人信息高风险变更",
                "high",
                detail or f"执行了个人信息高风险操作：{action}",
                related_log_id,
            )
            return
        if action in {"export_audit_logs", "export_security_report", "backup_data", "export_transcript"}:
            self.create_alert(
                username,
                role,
                "批量导出或备份",
                "medium",
                detail or f"执行了批量导出或备份动作：{action}",
                related_log_id,
            )

    def _check_failed_login_burst(self, username, role, related_log_id):
        """10 分钟内登录失败过多触发高风险告警。"""
        if not username:
            return
        conn = None
        cursor = None
        try:
            conn = self.connection_factory()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM security_audit_log
                WHERE username = %s
                  AND action = 'login_failure'
                  AND created_at >= NOW() - INTERVAL '10 minutes'
                """,
                (username,),
            )
            count = cursor.fetchone()[0]
            if count >= 5:
                self.create_alert(
                    username,
                    role,
                    "高频登录失败",
                    "high",
                    "10 分钟内登录失败次数达到 5 次及以上。",
                    related_log_id,
                )
        except Exception as exc:  # pragma: no cover
            print(f"[WARN] 登录失败聚合检测失败: {exc}")
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def _check_student_query_burst(self, username, role, related_log_id):
        """1 分钟内大量查询学生信息触发中高风险告警。"""
        if not username:
            return
        conn = None
        cursor = None
        try:
            conn = self.connection_factory()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM security_audit_log
                WHERE username = %s
                  AND action = 'student_info_query'
                  AND created_at >= NOW() - INTERVAL '1 minute'
                """,
                (username,),
            )
            count = cursor.fetchone()[0]
            if count >= 20:
                self.create_alert(
                    username,
                    role,
                    "高频学生信息查询",
                    "high",
                    "1 分钟内查询学生信息达到 20 次及以上。",
                    related_log_id,
                )
        except Exception as exc:  # pragma: no cover
            print(f"[WARN] 学生信息查询聚合检测失败: {exc}")
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
