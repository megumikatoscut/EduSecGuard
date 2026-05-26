"""数据库访问层：兼容原有教务功能，并统一接入安全能力。"""

import csv
import json
import os
import re
import socket
import sys
from datetime import datetime
from pathlib import Path

import psycopg2

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - 依赖缺失时仍允许源码存在
    load_dotenv = None

from audit_logger import AuditLogger
from auth_security import AuthSecurity
from backup_manager import BackupManager
from rbac_policy import PermissionDenied, can_role_access, permission_message
from security_monitor import SecurityMonitor
from security_utils import (
    SecurityCipher,
    mask_email,
    mask_id_card,
    mask_phone,
)


def get_app_dir():
    """
    兼容源码运行和 PyInstaller 打包运行：
    - 源码运行时：配置文件放在 .py 文件同目录
    - exe 运行时：配置文件放在 exe 同目录
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def get_resource_dir():
    """Return the directory that stores bundled read-only assets."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS).resolve()
    return Path(__file__).resolve().parent


class DBHelper:
    """原系统数据库帮助类，现统一承载业务与安全能力。"""

    def __init__(self, actor=None):
        self.app_dir = get_app_dir()
        self.resource_dir = get_resource_dir()
        self.host_name = socket.gethostname()
        self.actor = actor or {}
        self.config_path = self.app_dir / "db_config.json"
        self.security_sql_path = self.resource_dir / "init_security_tables.sql"
        self.auth_security = AuthSecurity()

        self.host = ""
        self.port = ""
        self.database = ""
        self.user = ""
        self.password = ""
        self.fernet_key = ""
        self.config_source = "unknown"
        self.config_error = None

        self._load_configuration()
        self.cipher = SecurityCipher(self.fernet_key)
        self.audit_logger = AuditLogger(self.get_connection)
        self.security_monitor = SecurityMonitor(self.get_connection)
        self.backup_manager = BackupManager(self.get_connection, self.app_dir)

    # ================== 配置与上下文 ==================

    def _load_configuration(self):
        """优先读取 .env，兼容 db_config.json。"""
        if load_dotenv:
            env_candidates = [self.app_dir / ".env", self.resource_dir / ".env", Path.cwd() / ".env"]
            for env_path in env_candidates:
                if env_path.exists():
                    load_dotenv(env_path, override=False)

        config = {}
        for config_path in [self.config_path, self.resource_dir / "db_config.json"]:
            if not config_path.exists():
                continue
            try:
                with open(config_path, "r", encoding="utf-8") as file_obj:
                    config = json.load(file_obj)
                    break
            except Exception as exc:
                self.config_error = f"db_config.json 读取失败: {exc}"

        self.host = os.getenv("DB_HOST") or config.get("host", "")
        self.port = os.getenv("DB_PORT") or config.get("port", "")
        self.database = os.getenv("DB_NAME") or config.get("database", "")
        self.user = os.getenv("DB_USER") or config.get("user", "")
        self.password = os.getenv("DB_PASSWORD") or config.get("password", "")
        self.fernet_key = os.getenv("FERNET_KEY", "").strip()

        env_loaded = any(os.getenv(key) for key in ["DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD"])
        self.config_source = ".env" if env_loaded else "db_config.json"

        required_map = {
            "DB_HOST": self.host,
            "DB_PORT": self.port,
            "DB_NAME": self.database,
            "DB_USER": self.user,
            "DB_PASSWORD": self.password,
        }
        missing = [key for key, value in required_map.items() if not str(value).strip()]
        if missing:
            self.config_error = (
                "数据库配置不完整，请在 .env 或 db_config.json 中补齐："
                + ", ".join(missing)
            )

    def get_configuration_status(self):
        """返回当前配置状态，便于 UI 和演示脚本展示。"""
        return {
            "config_source": self.config_source,
            "config_ok": self.config_error is None,
            "config_error": self.config_error,
            "fernet_configured": bool(self.fernet_key),
            "host": self.host,
            "port": self.port,
            "database": self.database,
            "user": self.user,
        }

    def _write_env_values(self, values):
        """Update or create .env DB settings while preserving other keys."""
        env_path = self.app_dir / ".env"
        existing_lines = []
        if env_path.exists():
            existing_lines = env_path.read_text(encoding="utf-8").splitlines()

        updated_lines = []
        used_keys = set()
        for line in existing_lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in line:
                updated_lines.append(line)
                continue

            key, _ = line.split("=", 1)
            key = key.strip()
            if key in values:
                updated_lines.append(f"{key}={values[key]}")
                used_keys.add(key)
            else:
                updated_lines.append(line)

        for key, value in values.items():
            if key not in used_keys:
                updated_lines.append(f"{key}={value}")

        env_path.write_text("\n".join(updated_lines).strip() + "\n", encoding="utf-8")

    def save_database_config(self, host, port, database, user, password):
        """Persist DB config for both current runtime and future launches."""
        config = {
            "host": str(host).strip(),
            "port": str(port).strip(),
            "database": str(database).strip(),
            "user": str(user).strip(),
            "password": str(password),
        }

        missing = [key for key, value in config.items() if not str(value).strip()]
        if missing:
            return False, f"数据库配置未填写完整：{', '.join(missing)}"

        try:
            with open(self.config_path, "w", encoding="utf-8") as file_obj:
                json.dump(config, file_obj, ensure_ascii=False, indent=2)

            env_values = {
                "DB_HOST": config["host"],
                "DB_PORT": config["port"],
                "DB_NAME": config["database"],
                "DB_USER": config["user"],
                "DB_PASSWORD": config["password"],
            }
            self._write_env_values(env_values)

            for key, value in env_values.items():
                os.environ[key] = value

            self.host = config["host"]
            self.port = config["port"]
            self.database = config["database"]
            self.user = config["user"]
            self.password = config["password"]
            self.config_source = "login_ui"
            self.config_error = None
            return True, "数据库连接配置已保存并应用。"
        except Exception as exc:
            return False, f"保存数据库配置失败: {exc}"

    def test_connection(self, host=None, port=None, database=None, user=None, password=None):
        """Test a DB connection without altering current state."""
        params = {
            "host": str(host if host is not None else self.host).strip(),
            "port": str(port if port is not None else self.port).strip(),
            "database": str(database if database is not None else self.database).strip(),
            "user": str(user if user is not None else self.user).strip(),
            "password": str(password if password is not None else self.password),
            "connect_timeout": 5,
        }

        missing = [key for key in ["host", "port", "database", "user", "password"] if not str(params[key]).strip()]
        if missing:
            return False, f"请先填写完整数据库配置：{', '.join(missing)}"

        connection = None
        try:
            connection = psycopg2.connect(**params)
            return True, "数据库连接测试成功。"
        except Exception as exc:
            return False, f"数据库连接测试失败: {exc}"
        finally:
            if connection:
                connection.close()

    def set_actor(self, actor):
        """设置当前会话用户上下文。"""
        self.actor = actor or {}

    def _actor_role(self):
        return self.actor.get("role")

    def _actor_username(self):
        return self.actor.get("username", "")

    def _actor_user_id(self):
        return self.actor.get("user_id")

    def _actor_specific_id(self):
        return self.actor.get("specific_id")

    def _friendly_db_error(self, exc):
        """统一数据库异常文本，便于界面友好提示。"""
        return f"数据库操作失败: {exc}"

    @staticmethod
    def _parse_date_string(value):
        """Parse a YYYY-MM-DD string for weekday validation."""
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()

    @staticmethod
    def _is_weekend_day(day_of_week):
        return int(day_of_week) in {6, 7}

    def _ensure_weekday_course_day(self, day_of_week, message):
        if self._is_weekend_day(day_of_week):
            raise ValueError(message)

    def _ensure_weekday_date(self, value, message):
        target_date = self._parse_date_string(value)
        if target_date.isoweekday() in {6, 7}:
            raise ValueError(message)
        return target_date

    @staticmethod
    def _normalize_datetime(value):
        """统一将数据库/本地时间处理为可比较的 naive datetime。"""
        if value is None:
            return None
        if getattr(value, "tzinfo", None) is not None:
            return value.astimezone().replace(tzinfo=None)
        return value

    @staticmethod
    def _split_sql_statements(sql_text):
        """将简单 SQL 脚本拆分为逐条语句，兼容 openGauss 差异化执行。"""
        statements = []
        current = []
        for raw_line in sql_text.splitlines():
            line = raw_line.rstrip()
            if not line.strip() or line.lstrip().startswith("--"):
                continue
            current.append(line)
            if line.strip().endswith(";"):
                statements.append("\n".join(current).strip()[:-1].strip())
                current = []
        if current:
            statements.append("\n".join(current).strip())
        return statements

    @staticmethod
    def _column_exists(cursor, table_name, column_name):
        """判断字段是否已存在。"""
        cursor.execute(
            """
            SELECT 1
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = %s
              AND column_name = %s
            """,
            (table_name, column_name),
        )
        return cursor.fetchone() is not None

    @staticmethod
    def _index_exists(cursor, index_name):
        """判断索引是否已存在。"""
        cursor.execute(
            """
            SELECT 1
            FROM pg_indexes
            WHERE schemaname = current_schema()
              AND indexname = %s
            """,
            (index_name,),
        )
        return cursor.fetchone() is not None

    def _execute_security_statement_compat(self, cursor, statement):
        """兼容 openGauss 对 IF NOT EXISTS 语法的支持差异。"""
        alter_match = re.match(
            r"ALTER\s+TABLE\s+(\w+)\s+ADD\s+COLUMN\s+IF\s+NOT\s+EXISTS\s+(\w+)\s+(.+)$",
            statement,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if alter_match:
            table_name, column_name, column_def = alter_match.groups()
            if not self._column_exists(cursor, table_name, column_name):
                cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def}")
            return

        index_match = re.match(
            r"CREATE\s+INDEX\s+IF\s+NOT\s+EXISTS\s+(\w+)\s+ON\s+(.+)$",
            statement,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if index_match:
            index_name = index_match.group(1)
            if not self._index_exists(cursor, index_name):
                cursor.execute(re.sub(r"\bIF\s+NOT\s+EXISTS\b", "", statement, count=1, flags=re.IGNORECASE))
            return

        cursor.execute(statement)

    def _execute_security_sql_script(self, cursor, sql_text):
        """逐条执行安全增强 SQL 脚本。"""
        for statement in self._split_sql_statements(sql_text):
            self._execute_security_statement_compat(cursor, statement)

    def get_connection(self):
        """获取数据库连接。配置异常时抛出友好错误。"""
        if self.config_error:
            raise RuntimeError(self.config_error)
        try:
            return psycopg2.connect(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password,
                connect_timeout=5,
            )
        except Exception as exc:
            raise RuntimeError(self._friendly_db_error(exc)) from exc

    # ================== 安全辅助 ==================

    def _log_action(
        self,
        action,
        object_type="",
        object_id="",
        result="success",
        risk_level="low",
        detail="",
        username=None,
        role=None,
        user_id=None,
    ):
        """统一写审计日志并联动告警。"""
        username = username if username is not None else self._actor_username()
        role = role if role is not None else self._actor_role()
        user_id = user_id if user_id is not None else self._actor_user_id()

        log_id = self.audit_logger.log_action(
            user_id=user_id,
            username=username,
            role=role,
            action=action,
            object_type=object_type,
            object_id=object_id,
            result=result,
            risk_level=risk_level,
            ip_or_host=self.host_name,
            detail=detail,
        )
        self.security_monitor.evaluate_after_log(
            action=action,
            username=username,
            role=role,
            result=result,
            risk_level=risk_level,
            related_log_id=log_id,
            detail=detail,
        )
        return log_id

    def _require_permission(self, action, object_type="", object_id="", detail=""):
        """根据权限矩阵做基础 RBAC 校验。"""
        role = self._actor_role()
        if not can_role_access(role, action):
            message = permission_message(role, action)
            final_detail = detail or message
            self._log_action(
                action="unauthorized_access",
                object_type=object_type,
                object_id=object_id,
                result="denied",
                risk_level="high",
                detail=final_detail,
            )
            raise PermissionDenied(message)

    def _ensure_student_self(self, student_id):
        """学生角色只能操作自己的数据。"""
        if self._actor_role() == "student" and str(self._actor_specific_id()) != str(student_id):
            detail = f"学生 {self._actor_specific_id()} 试图访问学生 {student_id} 的数据。"
            self._log_action(
                action="unauthorized_access",
                object_type="student",
                object_id=student_id,
                result="denied",
                risk_level="high",
                detail=detail,
            )
            raise PermissionDenied("只能查看或操作自己的学生数据。")

    def _ensure_teacher_owns_course(self, conn, course_id):
        """教师只能管理自己的课程。"""
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT teacher_id FROM course WHERE course_id = %s", (course_id,))
            row = cursor.fetchone()
            if not row:
                raise ValueError("课程不存在。")
            owner_teacher_id = str(row[0])
            if self._actor_role() == "teacher" and str(self._actor_specific_id()) != owner_teacher_id:
                detail = f"教师 {self._actor_specific_id()} 试图操作课程 {course_id}，但课程归属教师为 {owner_teacher_id}。"
                self._log_action(
                    action="unauthorized_access",
                    object_type="course",
                    object_id=course_id,
                    result="denied",
                    risk_level="high",
                    detail=detail,
                )
                raise PermissionDenied("只能管理自己开设的课程。")
            return owner_teacher_id
        finally:
            cursor.close()

    def _ensure_teacher_owns_makeup(self, conn, makeup_id):
        """教师只能管理自己课程对应的补考。"""
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                SELECT c.teacher_id, m.course_id
                FROM makeup_exam m
                JOIN course c ON m.course_id = c.course_id
                WHERE m.makeup_id = %s
                """,
                (makeup_id,),
            )
            row = cursor.fetchone()
            if not row:
                raise ValueError("补考记录不存在。")
            owner_teacher_id, course_id = str(row[0]), row[1]
            if self._actor_role() == "teacher" and str(self._actor_specific_id()) != owner_teacher_id:
                detail = f"教师 {self._actor_specific_id()} 试图操作补考 {makeup_id}，其归属课程为 {course_id}。"
                self._log_action(
                    action="unauthorized_access",
                    object_type="makeup_exam",
                    object_id=makeup_id,
                    result="denied",
                    risk_level="high",
                    detail=detail,
                )
                raise PermissionDenied("只能管理自己课程对应的补考安排。")
            return course_id
        finally:
            cursor.close()

    def _role_table_info(self, role):
        """根据角色返回对应业务表和主键字段。"""
        mapping = {
            "student": ("student", "student_id"),
            "teacher": ("teacher", "teacher_id"),
        }
        return mapping.get(role, (None, None))

    def _encrypt_sensitive_values(self, phone="", email="", id_card_no=""):
        """对可选敏感字段加密。"""
        return (
            self.cipher.encrypt_optional(phone),
            self.cipher.encrypt_optional(email),
            self.cipher.encrypt_optional(id_card_no),
        )

    def _decrypt_sensitive_values(self, phone=None, email=None, id_card_no=None):
        """对敏感字段解密，兼容旧明文。"""
        return (
            self.cipher.decrypt_optional(phone),
            self.cipher.decrypt_optional(email),
            self.cipher.decrypt_optional(id_card_no),
        )

    def _query_role_user(self, cursor, login_str, role):
        """按角色查询登录用户记录。"""
        if role == "student":
            cursor.execute(
                """
                SELECT u.user_id, u.username, u.password_hash, s.student_id, s.name
                FROM users u
                JOIN student s ON u.user_id = s.user_id
                WHERE u.role = 'student' AND (u.username = %s OR s.student_id = %s)
                """,
                (login_str, login_str),
            )
        elif role == "teacher":
            cursor.execute(
                """
                SELECT u.user_id, u.username, u.password_hash, t.teacher_id, t.name
                FROM users u
                JOIN teacher t ON u.user_id = t.user_id
                WHERE u.role = 'teacher' AND (u.username = %s OR t.teacher_id = %s)
                """,
                (login_str, login_str),
            )
        else:
            cursor.execute(
                """
                SELECT u.user_id, u.username, u.password_hash, CAST(COALESCE(a.admin_id, u.user_id) AS VARCHAR), a.name
                FROM users u
                LEFT JOIN admin a ON u.user_id = a.user_id
                WHERE u.role = 'admin' AND u.username = %s
                """,
                (login_str,),
            )
        row = cursor.fetchone()
        if not row:
            return None
        return {
            "user_id": row[0],
            "username": row[1],
            "password_hash": row[2],
            "specific_id": row[3],
            "name": row[4] or "",
            "role": role,
        }

    def _get_lock_state(self, cursor, username):
        """读取登录失败计数和锁定状态。"""
        cursor.execute(
            "SELECT failed_count, locked_until, last_failed_at FROM login_security WHERE username = %s",
            (username,),
        )
        row = cursor.fetchone()
        if not row:
            return {"failed_count": 0, "locked_until": None, "last_failed_at": None}
        return {"failed_count": row[0] or 0, "locked_until": row[1], "last_failed_at": row[2]}

    def _upsert_lock_state(self, cursor, username, failed_count, locked_until=None):
        """更新登录失败状态。"""
        cursor.execute("SELECT 1 FROM login_security WHERE username = %s", (username,))
        if cursor.fetchone():
            cursor.execute(
                """
                UPDATE login_security
                SET failed_count = %s,
                    locked_until = %s,
                    last_failed_at = NOW()
                WHERE username = %s
                """,
                (failed_count, locked_until, username),
            )
        else:
            cursor.execute(
                """
                INSERT INTO login_security (username, failed_count, locked_until, last_failed_at)
                VALUES (%s, %s, %s, NOW())
                """,
                (username, failed_count, locked_until),
            )

    def _clear_lock_state(self, cursor, username):
        """登录成功后清空失败计数。"""
        cursor.execute("SELECT 1 FROM login_security WHERE username = %s", (username,))
        if cursor.fetchone():
            cursor.execute(
                """
                UPDATE login_security
                SET failed_count = 0,
                    locked_until = NULL,
                    last_failed_at = NULL
                WHERE username = %s
                """,
                (username,),
            )
        else:
            cursor.execute(
                """
                INSERT INTO login_security (username, failed_count, locked_until, last_failed_at)
                VALUES (%s, 0, NULL, NULL)
                """,
                (username,),
            )

    # ================== 初始化 ==================

    def init_database(self):
        """初始化业务表与安全表结构。"""
        create_tables_sql = """
        CREATE TABLE IF NOT EXISTS users (
            user_id SERIAL PRIMARY KEY,
            username VARCHAR(50) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            role VARCHAR(20) NOT NULL CHECK (role IN ('student', 'teacher', 'admin'))
        );

        CREATE TABLE IF NOT EXISTS college (
            college_id SERIAL PRIMARY KEY,
            college_name VARCHAR(100) UNIQUE NOT NULL
        );

        CREATE TABLE IF NOT EXISTS student (
            student_id VARCHAR(20) PRIMARY KEY,
            user_id INT REFERENCES users(user_id) ON DELETE CASCADE,
            name VARCHAR(50) NOT NULL,
            gender VARCHAR(10) CHECK (gender IN ('男', '女')),
            college_id INT REFERENCES college(college_id)
        );

        CREATE TABLE IF NOT EXISTS teacher (
            teacher_id VARCHAR(20) PRIMARY KEY,
            user_id INT REFERENCES users(user_id) ON DELETE CASCADE,
            name VARCHAR(50) NOT NULL,
            gender VARCHAR(10) CHECK (gender IN ('男', '女')),
            college_id INT REFERENCES college(college_id)
        );

        CREATE TABLE IF NOT EXISTS admin (
            admin_id SERIAL PRIMARY KEY,
            user_id INT REFERENCES users(user_id) ON DELETE CASCADE,
            name VARCHAR(50) NOT NULL,
            gender VARCHAR(10) CHECK (gender IN ('男', '女')),
            college_id INT REFERENCES college(college_id)
        );

        CREATE TABLE IF NOT EXISTS course (
            course_id SERIAL PRIMARY KEY,
            course_name VARCHAR(100) NOT NULL,
            teacher_id VARCHAR(20) REFERENCES teacher(teacher_id) ON DELETE CASCADE,
            course_type VARCHAR(20) DEFAULT '必修' CHECK (course_type IN ('必修', '选修')),
            credits INT DEFAULT 0,
            day_of_week INT CHECK (day_of_week BETWEEN 1 AND 7),
            time_slot VARCHAR(50),
            status VARCHAR(20) DEFAULT 'grading' CHECK (status IN ('grading', 'completed')),
            max_capacity INT DEFAULT 50,
            is_locked BOOLEAN DEFAULT FALSE
        );

        CREATE TABLE IF NOT EXISTS enrollment (
            enrollment_id SERIAL PRIMARY KEY,
            course_id INT REFERENCES course(course_id) ON DELETE CASCADE,
            student_id VARCHAR(20) REFERENCES student(student_id) ON DELETE CASCADE,
            score DECIMAL(5, 2),
            UNIQUE(course_id, student_id)
        );

        CREATE TABLE IF NOT EXISTS announcements (
            id SERIAL PRIMARY KEY,
            title VARCHAR(100) NOT NULL,
            content TEXT NOT NULL,
            author VARCHAR(50) NOT NULL,
            publish_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS makeup_exam (
            makeup_id SERIAL PRIMARY KEY,
            course_id INT REFERENCES course(course_id) ON DELETE CASCADE,
            exam_date VARCHAR(20) NOT NULL,
            time_slot VARCHAR(50) NOT NULL,
            status VARCHAR(20) DEFAULT 'grading'
        );

        CREATE TABLE IF NOT EXISTS hidden_announcements (
            user_identifier VARCHAR(50),
            announcement_id INT,
            PRIMARY KEY (user_identifier, announcement_id)
        );

        CREATE TABLE IF NOT EXISTS course_adjustment (
            adjustment_id SERIAL PRIMARY KEY,
            course_id INT REFERENCES course(course_id) ON DELETE CASCADE,
            original_date VARCHAR(20),
            new_date VARCHAR(20),
            new_time_slot VARCHAR(50)
        );
        """

        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(create_tables_sql)
            if self.security_sql_path.exists():
                self._execute_security_sql_script(
                    cursor, self.security_sql_path.read_text(encoding="utf-8")
                )
            conn.commit()
            return True, "数据库表结构初始化成功。"
        except Exception as exc:
            if conn:
                conn.rollback()
            print(f"❌ 建表失败，错误信息: {exc}")
            return False, self._friendly_db_error(exc)
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def init_colleges(self):
        """初始化学院基础数据。"""
        colleges = [
            "机械与汽车工程学院", "建筑学院", "土木与交通学院", "电子与信息学院",
            "材料科学与工程学院（先进材料国际化示范学院）", "化学与化工学院",
            "轻工科学与工程学院", "食品科学与工程学院", "数学学院", "物理与光电学院",
            "自动化科学与工程学院", "电力学院", "工商管理学院（创业教育学院）",
            "公共管理学院", "马克思主义学院", "外国语学院", "体育学院", "经济与金融学院",
            "计算机科学与工程学院", "生物科学与工程学院", "环境与能源学院", "软件学院",
            "新闻与传播学院", "艺术学院", "法学院（知识产权学院）", "旅游管理系",
            "电子商务系", "生物医学科学与工程学院", "吴贤铭智能工程学院",
            "前沿软物质学院", "微电子学院", "未来技术学院", "海洋科学与工程学院"
        ]
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            for college_name in colleges:
                cursor.execute("SELECT 1 FROM college WHERE college_name = %s", (college_name,))
                if not cursor.fetchone():
                    cursor.execute("INSERT INTO college (college_name) VALUES (%s)", (college_name,))
            conn.commit()
            return True, "学院数据初始化完成。"
        except Exception as exc:
            if conn:
                conn.rollback()
            print(f"❌ 学院数据插入失败: {exc}")
            return False, self._friendly_db_error(exc)
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def init_adjustment_table(self):
        """保留原方法，兼容旧代码调用。"""
        return self.init_database()

    # ================== 登录与注册 ==================

    def hash_password(self, password):
        """新版安全哈希。"""
        return self.auth_security.hash_password(password)

    def login_user(self, login_str, password, role):
        """结构化登录接口，返回完整用户上下文和提示。"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            user_row = self._query_role_user(cursor, login_str, role)
            audit_username = user_row["username"] if user_row else login_str

            if not user_row:
                self._log_action(
                    action="login_failure",
                    object_type="auth",
                    object_id=login_str,
                    result="failed",
                    risk_level="medium",
                    detail="登录失败：账号不存在或角色不匹配。",
                    username=audit_username,
                    role=role,
                )
                return {"success": False, "message": "账号、密码或身份错误。"}

            lock_state = self._get_lock_state(cursor, user_row["username"])
            if lock_state["locked_until"]:
                cursor.execute("SELECT NOW()")
                now = self._normalize_datetime(cursor.fetchone()[0])
                locked_until = self._normalize_datetime(lock_state["locked_until"])
                if locked_until > now:
                    self._log_action(
                        action="account_locked",
                        object_type="auth",
                        object_id=user_row["username"],
                        result="denied",
                        risk_level="high",
                        detail=f"账号已锁定至 {locked_until:%Y-%m-%d %H:%M:%S}。",
                        username=user_row["username"],
                        role=role,
                        user_id=user_row["user_id"],
                    )
                    return {
                        "success": False,
                        "message": f"账号已锁定，请于 {locked_until:%Y-%m-%d %H:%M:%S} 后重试。",
                    }

            if not self.auth_security.verify_password(password, user_row["password_hash"]):
                failed_count = (lock_state["failed_count"] or 0) + 1
                locked_until = None
                detail = f"登录失败，第 {failed_count} 次密码错误。"
                if failed_count >= self.auth_security.MAX_FAILED_ATTEMPTS:
                    cursor.execute("SELECT NOW()")
                    db_now = self._normalize_datetime(cursor.fetchone()[0])
                    locked_until = self.auth_security.compute_locked_until(db_now)
                    detail = f"连续失败 {failed_count} 次，账号已锁定 10 分钟。"
                self._upsert_lock_state(cursor, user_row["username"], failed_count, locked_until)
                conn.commit()

                self._log_action(
                    action="login_failure",
                    object_type="auth",
                    object_id=user_row["username"],
                    result="failed",
                    risk_level="high" if locked_until else "medium",
                    detail=detail,
                    username=user_row["username"],
                    role=role,
                    user_id=user_row["user_id"],
                )
                if locked_until:
                    self._log_action(
                        action="account_locked",
                        object_type="auth",
                        object_id=user_row["username"],
                        result="denied",
                        risk_level="high",
                        detail=f"账号因连续失败已锁定至 {locked_until:%Y-%m-%d %H:%M:%S}。",
                        username=user_row["username"],
                        role=role,
                        user_id=user_row["user_id"],
                    )
                    return {"success": False, "message": "连续输错 5 次密码，账号已锁定 10 分钟。"}
                return {"success": False, "message": "账号、密码或身份错误。"}

            if self.auth_security.needs_rehash(user_row["password_hash"]):
                new_hash = self.auth_security.hash_password(password)
                cursor.execute("UPDATE users SET password_hash = %s WHERE user_id = %s", (new_hash, user_row["user_id"]))

            self._clear_lock_state(cursor, user_row["username"])
            conn.commit()

            user_context = {
                "user_id": user_row["user_id"],
                "username": user_row["username"],
                "role": role,
                "specific_id": str(user_row["specific_id"]),
                "name": user_row["name"],
            }
            detail = "登录成功。"
            if self.auth_security.is_legacy_sha256(user_row["password_hash"]):
                detail = "登录成功，并已自动将旧 SHA-256 密码升级为 Argon2。"
            self._log_action(
                action="login_success",
                object_type="auth",
                object_id=user_row["username"],
                result="success",
                risk_level="low",
                detail=detail,
                username=user_row["username"],
                role=role,
                user_id=user_row["user_id"],
            )
            return {"success": True, "message": "登录成功。", "user": user_context}
        except Exception as exc:
            if conn:
                conn.rollback()
            return {"success": False, "message": self._friendly_db_error(exc)}
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def login(self, login_str, password, role):
        """兼容旧接口：返回 (user_id, specific_id)。"""
        result = self.login_user(login_str, password, role)
        if result.get("success"):
            user = result["user"]
            return user["user_id"], user["specific_id"]
        return None, None

    def register(
        self,
        username,
        password,
        role,
        specific_id,
        name,
        gender,
        college_id,
        phone="",
        email="",
        id_card_no="",
    ):
        """处理注册逻辑，并对敏感字段加密存储。"""
        conn = None
        cursor = None
        try:
            ok, message = self.auth_security.validate_password_strength(password)
            if not ok:
                self._log_action(
                    action="register_failure",
                    object_type="user",
                    object_id=username,
                    result="failed",
                    risk_level="medium",
                    detail=message,
                    username=username,
                    role=role,
                )
                return False, message

            if role in {"student", "teacher"} and not str(specific_id).strip():
                return False, "学生和教师注册时必须填写学号或工号。"

            encrypted_phone, encrypted_email, encrypted_id_card = self._encrypt_sensitive_values(phone, email, id_card_no)
            password_hash = self.auth_security.hash_password(password)

            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s) RETURNING user_id",
                (username, password_hash, role),
            )
            user_id = cursor.fetchone()[0]

            if role == "admin":
                cursor.execute(
                    "INSERT INTO admin (user_id, name, gender, college_id) VALUES (%s, %s, %s, %s)",
                    (user_id, name, gender, college_id),
                )
            elif role == "student":
                cursor.execute(
                    """
                    INSERT INTO student (student_id, user_id, name, gender, college_id, phone, email, id_card_no)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (specific_id, user_id, name, gender, college_id, encrypted_phone, encrypted_email, encrypted_id_card),
                )
            elif role == "teacher":
                cursor.execute(
                    """
                    INSERT INTO teacher (teacher_id, user_id, name, gender, college_id, phone, email, id_card_no)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (specific_id, user_id, name, gender, college_id, encrypted_phone, encrypted_email, encrypted_id_card),
                )
            else:
                raise ValueError("不支持的注册角色。")

            conn.commit()
            self._log_action(
                action="register_success",
                object_type="user",
                object_id=username,
                result="success",
                risk_level="low",
                detail=f"{role} 用户注册成功。",
                username=username,
                role=role,
                user_id=user_id,
            )
            return True, "注册成功"
        except Exception as exc:
            if conn:
                conn.rollback()
            self._log_action(
                action="register_failure",
                object_type="user",
                object_id=username,
                result="failed",
                risk_level="medium",
                detail=str(exc),
                username=username,
                role=role,
            )
            return False, f"注册失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    # ================== 公共查询 ==================

    def get_all_colleges(self):
        """获取所有学院，供 UI 下拉列表使用。"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT college_id, college_name FROM college ORDER BY college_id")
            return cursor.fetchall()
        except Exception as exc:
            print(f"获取学院列表失败: {exc}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def get_announcements(self, user_identifier=None):
        """获取公告列表。"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            if user_identifier:
                cursor.execute(
                    """
                    SELECT id, title, content, author, TO_CHAR(publish_time, 'YYYY-MM-DD HH24:MI')
                    FROM announcements
                    WHERE id NOT IN (
                        SELECT announcement_id FROM hidden_announcements WHERE user_identifier = %s
                    )
                    ORDER BY publish_time DESC
                    """,
                    (str(user_identifier),),
                )
            else:
                cursor.execute(
                    """
                    SELECT id, title, content, author, TO_CHAR(publish_time, 'YYYY-MM-DD HH24:MI')
                    FROM announcements
                    ORDER BY publish_time DESC
                    """
                )
            return cursor.fetchall()
        except Exception as exc:
            print(f"获取公告失败: {exc}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def add_announcement(self, title, content, author):
        """教师或教务员发布公告。"""
        conn = None
        cursor = None
        try:
            action = "teacher:publish_announcement" if self._actor_role() == "teacher" else "admin:publish_announcement"
            self._require_permission(action, object_type="announcement")
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO announcements (title, content, author) VALUES (%s, %s, %s) RETURNING id",
                (title, content, author),
            )
            announcement_id = cursor.fetchone()[0]
            conn.commit()
            self._log_action(
                action="publish_announcement",
                object_type="announcement",
                object_id=announcement_id,
                result="success",
                risk_level="low",
                detail=f"发布公告：{title}",
            )
            return True, "公告发布成功！"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"发布失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def hide_announcement(self, user_identifier, announcement_id):
        """用户仅隐藏自己视角下的公告。"""
        conn = None
        cursor = None
        try:
            self._require_permission("common:hide_announcement", object_type="announcement", object_id=announcement_id)
            expected_identifier = "admin" if self._actor_role() == "admin" else str(self._actor_specific_id())
            if self._actor_role() in {"student", "teacher"} and str(user_identifier) != expected_identifier:
                raise PermissionDenied("只能隐藏自己的公告视图。")

            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO hidden_announcements (user_identifier, announcement_id) VALUES (%s, %s)",
                (str(user_identifier), announcement_id),
            )
            conn.commit()
            self._log_action(
                action="hide_announcement",
                object_type="announcement",
                object_id=announcement_id,
                result="success",
                risk_level="low",
                detail="用户隐藏了公告。",
            )
            return True, "已成功将该公告从您的列表中移除。"
        except psycopg2.errors.UniqueViolation:
            if conn:
                conn.rollback()
            return True, "该公告已经移除过了。"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"移除失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def delete_announcement_permanently(self, announcement_id):
        """教务员彻底删除公告。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:delete_announcement", object_type="announcement", object_id=announcement_id)
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM hidden_announcements WHERE announcement_id = %s", (announcement_id,))
            cursor.execute("DELETE FROM announcements WHERE id = %s", (announcement_id,))
            conn.commit()
            self._log_action(
                action="delete_announcement",
                object_type="announcement",
                object_id=announcement_id,
                result="success",
                risk_level="high",
                detail="教务员彻底删除公告。",
            )
            return True, "该公告已被彻底删除。"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"彻底删除失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    # ================== 教务员端 ==================

    def admin_get_users(self, role, keyword=""):
        """教务员查询学生或教师，并默认返回脱敏敏感字段。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:view_users", object_type=role)
            table_name, id_col = self._role_table_info(role)
            if not table_name:
                return []

            conn = self.get_connection()
            cursor = conn.cursor()
            sql = f"""
                SELECT t.{id_col}, t.name, t.gender, c.college_name, u.username, t.phone, t.email, t.id_card_no
                FROM {table_name} t
                JOIN college c ON t.college_id = c.college_id
                JOIN users u ON t.user_id = u.user_id
            """
            params = []
            if keyword:
                sql += f" WHERE t.name LIKE %s OR t.{id_col} LIKE %s"
                params.extend([f"%{keyword}%", f"%{keyword}%"])
            sql += f" ORDER BY t.{id_col}"
            cursor.execute(sql, tuple(params))

            records = []
            for row in cursor.fetchall():
                phone_plain, email_plain, id_card_plain = self._decrypt_sensitive_values(row[5], row[6], row[7])
                records.append(
                    (
                        row[0],
                        row[1],
                        row[2],
                        row[3],
                        row[4],
                        mask_phone(phone_plain),
                        mask_email(email_plain),
                        mask_id_card(id_card_plain),
                    )
                )
            self._log_action(
                action="student_info_query" if role == "student" else "teacher_info_query",
                object_type=role,
                object_id=keyword or "all",
                result="success",
                risk_level="low",
                detail=f"教务员查询 {role} 列表。",
            )
            return records
        except PermissionDenied:
            return []
        except Exception as exc:
            print(f"查询失败: {exc}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def admin_get_user_sensitive_detail(self, role, specific_id):
        """教务员查看完整敏感字段，并写审计日志。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:view_sensitive_full", object_type=role, object_id=specific_id)
            table_name, id_col = self._role_table_info(role)
            if not table_name:
                return False, "角色不正确。"

            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                f"""
                SELECT t.{id_col}, t.name, u.username, c.college_name, t.phone, t.email, t.id_card_no
                FROM {table_name} t
                JOIN users u ON t.user_id = u.user_id
                JOIN college c ON t.college_id = c.college_id
                WHERE t.{id_col} = %s
                """,
                (specific_id,),
            )
            row = cursor.fetchone()
            if not row:
                return False, "未找到该用户。"

            phone_plain, email_plain, id_card_plain = self._decrypt_sensitive_values(row[4], row[5], row[6])
            self._log_action(
                action="view_sensitive_full",
                object_type=role,
                object_id=specific_id,
                result="success",
                risk_level="medium",
                detail=f"查看完整敏感字段：{role} {specific_id}",
            )
            return True, {
                "specific_id": row[0],
                "name": row[1],
                "username": row[2],
                "college_name": row[3],
                "phone": phone_plain or "未填写",
                "email": email_plain or "未填写",
                "id_card_no": id_card_plain or "未填写",
            }
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            return False, self._friendly_db_error(exc)
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def admin_delete_user(self, role, specific_id):
        """教务员删除学生或教师用户。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:delete_user", object_type=role, object_id=specific_id)
            table_name, id_col = self._role_table_info(role)
            if not table_name:
                return False, "角色不正确。"

            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                f"""
                SELECT u.user_id, u.username
                FROM {table_name} t
                JOIN users u ON t.user_id = u.user_id
                WHERE t.{id_col} = %s
                """,
                (specific_id,),
            )
            result = cursor.fetchone()
            if not result:
                return False, "找不到该用户。"

            cursor.execute("DELETE FROM users WHERE user_id = %s", (result[0],))
            conn.commit()
            self._log_action(
                action="delete_user",
                object_type=role,
                object_id=specific_id,
                result="success",
                risk_level="high",
                detail=f"删除用户 {result[1]} ({specific_id})",
            )
            return True, "删除成功"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"删除失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def admin_update_user(self, role, specific_id, new_name, new_college_id):
        """教务员修改学生或教师信息。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:update_user", object_type=role, object_id=specific_id)
            table_name, id_col = self._role_table_info(role)
            if not table_name:
                return False, "角色不正确。"

            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                f"UPDATE {table_name} SET name = %s, college_id = %s WHERE {id_col} = %s",
                (new_name, new_college_id, specific_id),
            )
            conn.commit()
            self._log_action(
                action="update_user",
                object_type=role,
                object_id=specific_id,
                result="success",
                risk_level="medium",
                detail=f"修改用户姓名/学院：{new_name}",
            )
            return True, "修改成功"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"修改失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def admin_get_daily_schedule(self, target_date, target_dow, teacher_kw="", college_kw=""):
        """获取特定日期的真实课表。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:view_schedule", object_type="schedule", object_id=target_date)
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT c.course_id::VARCHAR, c.course_name, t.name AS teacher_name, col.college_name, c.time_slot, '正常' AS status
                FROM course c
                JOIN teacher t ON c.teacher_id = t.teacher_id
                JOIN college col ON t.college_id = col.college_id
                WHERE c.day_of_week = %s AND c.status = 'grading'
                  AND c.course_id NOT IN (SELECT course_id FROM course_adjustment WHERE original_date = %s)
                  AND t.name LIKE %s AND col.college_name LIKE %s

                UNION ALL

                SELECT c.course_id::VARCHAR, c.course_name, t.name AS teacher_name, col.college_name, ca.new_time_slot AS time_slot, '调课转入' AS status
                FROM course_adjustment ca
                JOIN course c ON ca.course_id = c.course_id
                JOIN teacher t ON c.teacher_id = t.teacher_id
                JOIN college col ON t.college_id = col.college_id
                WHERE ca.new_date = %s AND c.status = 'grading'
                  AND t.name LIKE %s AND col.college_name LIKE %s

                UNION ALL

                SELECT 'M_' || m.makeup_id, c.course_name || '(补考)', t.name AS teacher_name, col.college_name, m.time_slot, '补考安排' AS status
                FROM makeup_exam m
                JOIN course c ON m.course_id = c.course_id
                JOIN teacher t ON c.teacher_id = t.teacher_id
                JOIN college col ON t.college_id = col.college_id
                WHERE m.exam_date = %s AND m.status = 'grading'
                  AND t.name LIKE %s AND col.college_name LIKE %s
                """,
                (
                    target_dow,
                    target_date,
                    f"%{teacher_kw}%",
                    f"%{college_kw}%",
                    target_date,
                    f"%{teacher_kw}%",
                    f"%{college_kw}%",
                    target_date,
                    f"%{teacher_kw}%",
                    f"%{college_kw}%",
                ),
            )
            return cursor.fetchall()
        except PermissionDenied:
            return []
        except Exception as exc:
            print(f"查询课表失败: {exc}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def admin_adjust_course(self, course_id, original_date, new_date, new_time_slot):
        """执行调课或补考改期。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:adjust_course", object_type="course", object_id=course_id)
            self._ensure_weekday_date(new_date, "教务员调课不能安排在周六和周日。")
            conn = self.get_connection()
            cursor = conn.cursor()
            if str(course_id).startswith("M_"):
                makeup_id = int(str(course_id).split("_")[1])
                cursor.execute(
                    "UPDATE makeup_exam SET exam_date = %s, time_slot = %s WHERE makeup_id = %s",
                    (new_date, new_time_slot, makeup_id),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO course_adjustment (course_id, original_date, new_date, new_time_slot)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (course_id, original_date, new_date, new_time_slot),
                )
            conn.commit()
            self._log_action(
                action="adjust_course",
                object_type="course",
                object_id=course_id,
                result="success",
                risk_level="medium",
                detail=f"从 {original_date} 调整到 {new_date} {new_time_slot}",
            )
            return True, "调课/补考改期成功！"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"操作失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def admin_get_course_students(self, course_id):
        """教务员获取课程名单。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:view_course_students", object_type="course", object_id=course_id)
            conn = self.get_connection()
            cursor = conn.cursor()

            if str(course_id).startswith("M_"):
                makeup_id = int(str(course_id).split("_")[1])
                cursor.execute(
                    """
                    SELECT s.student_id, s.name, col.college_name
                    FROM enrollment e
                    JOIN student s ON e.student_id = s.student_id
                    JOIN college col ON s.college_id = col.college_id
                    JOIN makeup_exam m ON e.course_id = m.course_id
                    WHERE m.makeup_id = %s AND e.score < 60
                    ORDER BY s.student_id
                    """,
                    (makeup_id,),
                )
            else:
                cursor.execute(
                    """
                    SELECT s.student_id, s.name, c.college_name
                    FROM enrollment e
                    JOIN student s ON e.student_id = s.student_id
                    JOIN college c ON s.college_id = c.college_id
                    WHERE e.course_id = %s
                    ORDER BY s.student_id
                    """,
                    (int(course_id),),
                )
            rows = cursor.fetchall()
            self._log_action(
                action="student_info_query",
                object_type="course",
                object_id=course_id,
                result="success",
                risk_level="low",
                detail="教务员查看课程名单。",
            )
            return rows
        except PermissionDenied:
            return []
        except Exception as exc:
            print(f"获取课程名单失败: {exc}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def admin_remove_student_from_course(self, course_id, student_id):
        """教务员将学生移出课程。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:remove_student_from_course", object_type="course", object_id=course_id)
            if str(course_id).startswith("M_"):
                return False, "补考名单由系统根据挂科情况自动生成，教务员无法手动移出学生！"

            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM enrollment WHERE course_id = %s AND student_id = %s",
                (int(course_id), student_id),
            )
            conn.commit()
            self._log_action(
                action="remove_student_from_course",
                object_type="course",
                object_id=course_id,
                result="success",
                risk_level="medium",
                detail=f"移出学生 {student_id}",
            )
            return True, "成功将该学生移出本课程！"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"移除失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    # ================== 教师端 ==================

    def teacher_create_course(self, teacher_id, course_name, day_of_week, time_slot, course_type="必修", max_capacity=50, credits=0):
        """教师开课。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:create_course", object_type="course", object_id=course_name)
            if self._actor_role() == "teacher" and str(self._actor_specific_id()) != str(teacher_id):
                raise PermissionDenied("只能使用自己的教师身份创建课程。")
            self._ensure_weekday_course_day(day_of_week, "教师创建课程不能安排在周六和周日。")

            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO course (course_name, teacher_id, day_of_week, time_slot, course_type, max_capacity, credits)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (course_name, teacher_id, day_of_week, time_slot, course_type, max_capacity, credits),
            )
            conn.commit()
            self._log_action(
                action="create_course",
                object_type="course",
                object_id=course_name,
                result="success",
                risk_level="low",
                detail=f"教师创建课程：{course_name}",
            )
            return True, "建课成功"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"建课失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def teacher_get_my_courses(self, teacher_id):
        """获取教师自己的课程。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:view_my_courses", object_type="teacher", object_id=teacher_id)
            self._ensure_student_self(teacher_id) if self._actor_role() == "student" else None
            if self._actor_role() == "teacher" and str(self._actor_specific_id()) != str(teacher_id):
                raise PermissionDenied("只能查看自己的课程。")

            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT c.course_id, c.course_name, c.day_of_week, c.time_slot, c.status,
                       c.max_capacity, c.is_locked,
                       (SELECT COUNT(*) FROM enrollment WHERE course_id = c.course_id) AS enrolled_count,
                       c.course_type,
                       (SELECT COUNT(*) FROM enrollment WHERE course_id = c.course_id AND score < 60) AS fail_count
                FROM course c
                WHERE teacher_id = %s
                ORDER BY CASE WHEN c.status = 'grading' THEN 0 ELSE 1 END, c.course_id
                """,
                (teacher_id,),
            )
            return cursor.fetchall()
        except PermissionDenied:
            return []
        except Exception:
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def teacher_add_student_by_id(self, course_id, student_id):
        """教师按学号添加学生。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:add_student", object_type="course", object_id=course_id)
            conn = self.get_connection()
            self._ensure_teacher_owns_course(conn, course_id)
            cursor = conn.cursor()
            cursor.execute("SELECT student_id FROM student WHERE student_id = %s", (student_id,))
            if not cursor.fetchone():
                return False, "学号不存在或该用户不是学生！"
            cursor.execute("INSERT INTO enrollment (student_id, course_id) VALUES (%s, %s)", (student_id, course_id))
            conn.commit()
            self._log_action(
                action="add_student_to_course",
                object_type="course",
                object_id=course_id,
                result="success",
                risk_level="low",
                detail=f"添加学生 {student_id}",
            )
            return True, "添加成功！"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            if "unique constraint" in str(exc).lower() or "duplicate key" in str(exc).lower():
                return False, "该学生已经在课程名单中了！"
            return False, f"添加失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def teacher_add_students_by_college(self, course_id, college_id):
        """教师按学院批量导入学生。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:add_students_by_college", object_type="course", object_id=course_id)
            conn = self.get_connection()
            self._ensure_teacher_owns_course(conn, course_id)
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO enrollment (student_id, course_id)
                SELECT student_id, %s
                FROM student
                WHERE college_id = %s
                  AND student_id NOT IN (SELECT student_id FROM enrollment WHERE course_id = %s)
                """,
                (course_id, college_id, course_id),
            )
            count = cursor.rowcount
            conn.commit()
            self._log_action(
                action="bulk_add_students_to_course",
                object_type="course",
                object_id=course_id,
                result="success",
                risk_level="medium",
                detail=f"按学院批量导入 {count} 名学生。",
            )
            return True, f"成功批量导入了 {count} 名学生！"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"批量导入失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def teacher_get_course_students(self, course_id):
        """教师查看自己课程的学生名单。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:view_course_students", object_type="course", object_id=course_id)
            conn = self.get_connection()
            self._ensure_teacher_owns_course(conn, course_id)
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT s.student_id, s.name, col.college_name, e.score
                FROM enrollment e
                JOIN student s ON e.student_id = s.student_id
                JOIN college col ON s.college_id = col.college_id
                WHERE e.course_id = %s
                ORDER BY s.student_id
                """,
                (course_id,),
            )
            rows = cursor.fetchall()
            self._log_action(
                action="student_info_query",
                object_type="course",
                object_id=course_id,
                result="success",
                risk_level="low",
                detail="教师查看课程学生名单。",
            )
            return rows
        except PermissionDenied:
            return []
        except Exception as exc:
            print(f"获取名单失败: {exc}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def teacher_update_score(self, course_id, student_id, score):
        """教师为自己课程学生打分。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:update_score", object_type="course", object_id=course_id)
            conn = self.get_connection()
            self._ensure_teacher_owns_course(conn, course_id)
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE enrollment SET score = %s WHERE course_id = %s AND student_id = %s",
                (score, course_id, student_id),
            )
            conn.commit()
            self._log_action(
                action="update_score",
                object_type="enrollment",
                object_id=f"{course_id}:{student_id}",
                result="success",
                risk_level="medium",
                detail=f"更新成绩为 {score}",
            )
            return True, "保存成功"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"保存失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def teacher_get_all_students_for_search(self):
        """获取学生检索数据。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:view_student_index", object_type="student")
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT student_id, name FROM student ORDER BY student_id")
            return cursor.fetchall()
        except PermissionDenied:
            return []
        except Exception as exc:
            print(f"获取学生补全数据失败: {exc}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def teacher_toggle_course_lock(self, course_id, lock_status):
        """教师锁定或解锁自己课程。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:toggle_course_lock", object_type="course", object_id=course_id)
            conn = self.get_connection()
            self._ensure_teacher_owns_course(conn, course_id)
            cursor = conn.cursor()
            cursor.execute("UPDATE course SET is_locked = %s WHERE course_id = %s", (lock_status, course_id))
            conn.commit()
            self._log_action(
                action="toggle_course_lock",
                object_type="course",
                object_id=course_id,
                result="success",
                risk_level="medium",
                detail=f"{'锁定' if lock_status else '解锁'}课程",
            )
            return True, "操作成功"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"操作失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def check_all_graded(self, course_id):
        """检查课程是否均已录入成绩。"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            if self._actor_role() == "teacher":
                self._ensure_teacher_owns_course(conn, course_id)
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM enrollment WHERE course_id = %s", (course_id,))
            total = cursor.fetchone()[0]
            if total == 0:
                return False
            cursor.execute("SELECT COUNT(*) FROM enrollment WHERE course_id = %s AND score IS NULL", (course_id,))
            ungraded = cursor.fetchone()[0]
            return ungraded == 0
        except Exception as exc:
            print(f"检查结课状态失败: {exc}")
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def mark_course_completed(self, course_id):
        """教师结课。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:update_score", object_type="course", object_id=course_id)
            conn = self.get_connection()
            self._ensure_teacher_owns_course(conn, course_id)
            cursor = conn.cursor()
            cursor.execute("UPDATE course SET status = 'completed' WHERE course_id = %s", (course_id,))
            conn.commit()
            self._log_action(
                action="mark_course_completed",
                object_type="course",
                object_id=course_id,
                result="success",
                risk_level="medium",
                detail="教师将课程结课。",
            )
            return True
        except PermissionDenied:
            return False
        except Exception:
            if conn:
                conn.rollback()
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def teacher_apply_makeup(self, course_id, exam_date, time_slot):
        """发布补考安排。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:apply_makeup", object_type="course", object_id=course_id)
            self._ensure_weekday_date(exam_date, "教师补考设置不能安排在周六和周日。")
            conn = self.get_connection()
            self._ensure_teacher_owns_course(conn, course_id)
            cursor = conn.cursor()
            cursor.execute("SELECT makeup_id FROM makeup_exam WHERE course_id = %s AND status = 'grading'", (course_id,))
            if cursor.fetchone():
                return False, "该课程已经有正在进行的补考安排，请勿重复发布！"
            cursor.execute(
                """
                INSERT INTO makeup_exam (course_id, exam_date, time_slot, status)
                VALUES (%s, %s, %s, 'grading')
                """,
                (course_id, exam_date, time_slot),
            )
            conn.commit()
            self._log_action(
                action="apply_makeup",
                object_type="course",
                object_id=course_id,
                result="success",
                risk_level="medium",
                detail=f"发布补考：{exam_date} {time_slot}",
            )
            return True, "补考安排发布成功！"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"发布补考失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def teacher_get_active_makeups(self, teacher_id):
        """获取当前教师进行中的补考。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:view_makeups", object_type="teacher", object_id=teacher_id)
            if self._actor_role() == "teacher" and str(self._actor_specific_id()) != str(teacher_id):
                raise PermissionDenied("只能查看自己的补考安排。")
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT m.makeup_id, c.course_name, m.exam_date, m.time_slot
                FROM makeup_exam m
                JOIN course c ON m.course_id = c.course_id
                WHERE c.teacher_id = %s AND m.status = 'grading'
                """,
                (teacher_id,),
            )
            return cursor.fetchall()
        except PermissionDenied:
            return []
        except Exception as exc:
            print(f"查询补考记录失败: {exc}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def teacher_get_makeup_students(self, makeup_id):
        """获取补考学生名单。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:view_makeups", object_type="makeup_exam", object_id=makeup_id)
            conn = self.get_connection()
            course_id = self._ensure_teacher_owns_makeup(conn, makeup_id)
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT s.student_id, s.name, col.college_name, e.score
                FROM enrollment e
                JOIN student s ON e.student_id = s.student_id
                JOIN college col ON s.college_id = col.college_id
                WHERE e.course_id = %s AND e.score < 60
                ORDER BY s.student_id
                """,
                (course_id,),
            )
            rows = cursor.fetchall()
            self._log_action(
                action="student_info_query",
                object_type="makeup_exam",
                object_id=makeup_id,
                result="success",
                risk_level="low",
                detail="教师查看补考学生名单。",
            )
            return rows
        except PermissionDenied:
            return []
        except Exception:
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def teacher_update_makeup_score(self, makeup_id, student_id, score):
        """录入补考成绩。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:update_makeup_score", object_type="makeup_exam", object_id=makeup_id)
            conn = self.get_connection()
            course_id = self._ensure_teacher_owns_makeup(conn, makeup_id)
            cursor = conn.cursor()
            final_score = min(float(score), 60.0)
            cursor.execute(
                "UPDATE enrollment SET score = %s WHERE course_id = %s AND student_id = %s",
                (final_score, course_id, student_id),
            )
            conn.commit()
            self._log_action(
                action="update_makeup_score",
                object_type="makeup_exam",
                object_id=f"{makeup_id}:{student_id}",
                result="success",
                risk_level="medium",
                detail=f"补考成绩更新为 {final_score}",
            )
            return True, "保存成功"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"保存失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def teacher_finish_makeup(self, makeup_id):
        """结束补考安排。"""
        conn = None
        cursor = None
        try:
            self._require_permission("teacher:finish_makeup", object_type="makeup_exam", object_id=makeup_id)
            conn = self.get_connection()
            self._ensure_teacher_owns_makeup(conn, makeup_id)
            cursor = conn.cursor()
            cursor.execute("UPDATE makeup_exam SET status = 'completed' WHERE makeup_id = %s", (makeup_id,))
            conn.commit()
            self._log_action(
                action="finish_makeup",
                object_type="makeup_exam",
                object_id=makeup_id,
                result="success",
                risk_level="medium",
                detail="教师结束补考安排。",
            )
            return True, "补考安排已结束。"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"结束补考失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    # ================== 学生端 ==================

    def student_get_profile(self, student_id):
        """学生查看自己的完整个人信息。"""
        conn = None
        cursor = None
        try:
            self._require_permission("student:view_profile", object_type="student", object_id=student_id)
            self._ensure_student_self(student_id)
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT s.student_id, s.name, s.gender, c.college_name, s.phone, s.email, s.id_card_no, u.username
                FROM student s
                JOIN college c ON s.college_id = c.college_id
                JOIN users u ON s.user_id = u.user_id
                WHERE s.student_id = %s
                """,
                (student_id,),
            )
            row = cursor.fetchone()
            if not row:
                return {}
            phone_plain, email_plain, id_card_plain = self._decrypt_sensitive_values(row[4], row[5], row[6])
            return {
                "student_id": row[0],
                "name": row[1],
                "gender": row[2],
                "college_name": row[3],
                "phone": phone_plain or "未填写",
                "email": email_plain or "未填写",
                "id_card_no": id_card_plain or "未填写",
                "username": row[7],
            }
        except Exception:
            return {}
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def student_update_profile(self, student_id, current_password, phone="", email="", id_card_no=""):
        """学生在验证当前密码后修改自己的敏感个人信息。"""
        conn = None
        cursor = None
        try:
            self._require_permission("student:update_profile", object_type="student", object_id=student_id)
            self._ensure_student_self(student_id)

            if not str(current_password).strip():
                return False, "请输入当前密码以确认本次修改。"

            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT s.user_id, u.username, u.password_hash, s.phone, s.email, s.id_card_no
                FROM student s
                JOIN users u ON s.user_id = u.user_id
                WHERE s.student_id = %s
                """,
                (student_id,),
            )
            row = cursor.fetchone()
            if not row:
                return False, "未找到当前学生信息。"

            user_id, username, password_hash, old_phone_cipher, old_email_cipher, old_id_card_cipher = row
            if not self.auth_security.verify_password(current_password, password_hash):
                self._log_action(
                    action="student_profile_update",
                    object_type="student_profile",
                    object_id=student_id,
                    result="failed",
                    risk_level="high",
                    detail="学生尝试修改个人信息，但当前密码验证失败。",
                    username=username,
                    role="student",
                    user_id=user_id,
                )
                return False, "当前密码错误，无法修改个人信息。"

            old_phone, old_email, old_id_card = self._decrypt_sensitive_values(
                old_phone_cipher, old_email_cipher, old_id_card_cipher
            )
            new_phone = (phone or "").strip()
            new_email = (email or "").strip()
            new_id_card = (id_card_no or "").strip()

            if not any([new_phone, new_email, new_id_card]):
                return False, "请至少填写一项要修改的个人信息。"

            if new_phone == old_phone and new_email == old_email and new_id_card == old_id_card:
                return False, "修改前后信息一致，无需保存。"

            encrypted_phone, encrypted_email, encrypted_id_card = self._encrypt_sensitive_values(
                new_phone, new_email, new_id_card
            )
            cursor.execute(
                """
                UPDATE student
                SET phone = %s, email = %s, id_card_no = %s
                WHERE student_id = %s
                """,
                (encrypted_phone, encrypted_email, encrypted_id_card, student_id),
            )

            changed_fields = []
            if new_phone != old_phone:
                changed_fields.append("phone")
            if new_email != old_email:
                changed_fields.append("email")
            if new_id_card != old_id_card:
                changed_fields.append("id_card_no")

            cursor.execute(
                """
                INSERT INTO student_profile_change (
                    student_id, user_id, username,
                    old_phone, old_email, old_id_card_no,
                    new_phone, new_email, new_id_card_no,
                    changed_fields, status
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'applied')
                RETURNING change_id
                """,
                (
                    student_id,
                    user_id,
                    username,
                    old_phone_cipher,
                    old_email_cipher,
                    old_id_card_cipher,
                    encrypted_phone,
                    encrypted_email,
                    encrypted_id_card,
                    ",".join(changed_fields),
                ),
            )
            change_id = cursor.fetchone()[0]
            conn.commit()

            self._log_action(
                action="student_profile_update",
                object_type="student_profile",
                object_id=student_id,
                result="success",
                risk_level="high",
                detail=f"学生修改个人信息，变更字段：{', '.join(changed_fields)}；变更记录ID={change_id}",
                username=username,
                role="student",
                user_id=user_id,
            )
            return True, "个人信息修改成功，已纳入高风险审计。"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, self._friendly_db_error(exc)
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def student_get_available_courses(self, student_id, keyword=""):
        """获取学生可选课程。"""
        conn = None
        cursor = None
        try:
            self._require_permission("student:view_schedule", object_type="student", object_id=student_id)
            self._ensure_student_self(student_id)
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT c.course_id, c.course_name, t.name, c.day_of_week, c.time_slot, c.course_type,
                       c.max_capacity, (SELECT COUNT(*) FROM enrollment WHERE course_id = c.course_id) AS enrolled_count
                FROM course c
                JOIN teacher t ON c.teacher_id = t.teacher_id
                WHERE c.status = 'grading'
                  AND c.course_type = '选修'
                  AND c.is_locked = FALSE
                  AND c.course_id NOT IN (SELECT course_id FROM enrollment WHERE student_id = %s)
                  AND c.course_name LIKE %s
                """,
                (student_id, f"%{keyword}%"),
            )
            return cursor.fetchall()
        except PermissionDenied:
            return []
        except Exception as exc:
            print(f"获取可选课程失败: {exc}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def student_enroll_drop_course(self, student_id, course_id, action="enroll"):
        """学生选课或退课。"""
        conn = None
        cursor = None
        try:
            self._require_permission("student:enroll_drop_course", object_type="course", object_id=course_id)
            self._ensure_student_self(student_id)
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT is_locked, max_capacity,
                       (SELECT COUNT(*) FROM enrollment WHERE course_id = %s)
                FROM course WHERE course_id = %s
                """,
                (course_id, course_id),
            )
            row = cursor.fetchone()
            if not row:
                return False, "课程不存在。"
            is_locked, max_cap, enrolled = row
            if is_locked:
                return False, "该课程已锁定，无法选退！"
            if action == "enroll":
                if enrolled >= max_cap:
                    return False, "该课程人数已满，选课失败！"
                cursor.execute("INSERT INTO enrollment (student_id, course_id) VALUES (%s, %s)", (student_id, course_id))
                message = "选课成功！"
            else:
                cursor.execute("DELETE FROM enrollment WHERE student_id = %s AND course_id = %s", (student_id, course_id))
                message = "退课成功！"
            conn.commit()
            self._log_action(
                action="enroll_course" if action == "enroll" else "drop_course",
                object_type="course",
                object_id=course_id,
                result="success",
                risk_level="low",
                detail=f"学生 {action} 课程。",
            )
            return True, message
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"操作失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def student_get_schedule(self, student_id):
        """获取学生课表与补考安排。"""
        conn = None
        cursor = None
        try:
            self._require_permission("student:view_schedule", object_type="student", object_id=student_id)
            self._ensure_student_self(student_id)
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT c.course_id, c.course_name, t.name, c.day_of_week, c.time_slot,
                       ca.new_date, ca.new_time_slot, c.course_type, c.is_locked
                FROM enrollment e
                JOIN course c ON e.course_id = c.course_id
                JOIN teacher t ON c.teacher_id = t.teacher_id
                LEFT JOIN course_adjustment ca ON c.course_id = ca.course_id
                WHERE e.student_id = %s AND c.status = 'grading'
                """,
                (student_id,),
            )
            normal_courses = cursor.fetchall()

            cursor.execute(
                """
                SELECT m.makeup_id, c.course_name, t.name,
                       EXTRACT(ISODOW FROM CAST(m.exam_date AS DATE)) AS day_of_week,
                       m.time_slot, m.exam_date, m.time_slot, c.course_type, c.is_locked
                FROM makeup_exam m
                JOIN course c ON m.course_id = c.course_id
                JOIN teacher t ON c.teacher_id = t.teacher_id
                JOIN enrollment e ON c.course_id = e.course_id
                WHERE e.student_id = %s AND e.score < 60 AND m.status = 'grading'
                """,
                (student_id,),
            )
            makeup_courses = cursor.fetchall()

            result = list(normal_courses)
            for row in makeup_courses:
                day_of_week = int(row[3]) if row[3] else 0
                result.append((row[0], f"{row[1]}(补考)", row[2], day_of_week, row[4], row[5], row[6], row[7], row[8]))
            return result
        except PermissionDenied:
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def student_get_transcript(self, student_id):
        """获取学生成绩单。"""
        conn = None
        cursor = None
        try:
            self._require_permission("student:view_transcript", object_type="student", object_id=student_id)
            self._ensure_student_self(student_id)
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT c.course_id, c.course_name, t.name, c.course_type, c.credits, e.score
                FROM enrollment e
                JOIN course c ON e.course_id = c.course_id
                JOIN teacher t ON c.teacher_id = t.teacher_id
                WHERE e.student_id = %s AND c.status = 'completed' AND e.score IS NOT NULL
                ORDER BY c.course_id
                """,
                (student_id,),
            )
            self._log_action(
                action="view_transcript",
                object_type="student",
                object_id=student_id,
                result="success",
                risk_level="low",
                detail="学生查看成绩单。",
            )
            return cursor.fetchall()
        except PermissionDenied:
            return []
        except Exception as exc:
            print(f"获取成绩单失败: {exc}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def record_export_transcript(self, student_id, export_path):
        """记录成绩单导出动作。"""
        try:
            self._require_permission("student:view_transcript", object_type="student", object_id=student_id)
            self._ensure_student_self(student_id)
            self._log_action(
                action="export_transcript",
                object_type="student",
                object_id=student_id,
                result="success",
                risk_level="medium",
                detail=f"导出成绩单到 {export_path}",
            )
            return True, "审计记录已写入。"
        except PermissionDenied as exc:
            return False, str(exc)

    # ================== 安全中心 ==================

    def security_get_overview(self):
        """教务员安全总览。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:security_center", object_type="security_center")
            conn = self.get_connection()
            cursor = conn.cursor()

            metrics = {}
            metric_sql_map = {
                "today_login_success": "SELECT COUNT(*) FROM security_audit_log WHERE action = 'login_success' AND created_at::date = CURRENT_DATE",
                "today_login_failure": "SELECT COUNT(*) FROM security_audit_log WHERE action = 'login_failure' AND created_at::date = CURRENT_DATE",
                "today_unauthorized": "SELECT COUNT(*) FROM security_audit_log WHERE action = 'unauthorized_access' AND created_at::date = CURRENT_DATE",
                "today_high_alerts": "SELECT COUNT(*) FROM security_alert WHERE risk_level = 'high' AND created_at::date = CURRENT_DATE",
                "last7_audit": "SELECT COUNT(*) FROM security_audit_log WHERE created_at >= NOW() - INTERVAL '7 days'",
                "last7_alerts": "SELECT COUNT(*) FROM security_alert WHERE created_at >= NOW() - INTERVAL '7 days'",
            }
            for key, sql in metric_sql_map.items():
                cursor.execute(sql)
                metrics[key] = cursor.fetchone()[0]
            return metrics
        except PermissionDenied:
            return {}
        except Exception as exc:
            print(f"获取安全总览失败: {exc}")
            return {}
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def security_search_audit_logs(self, username="", role="", action="", risk_level="", start_date=None, end_date=None, limit=200):
        """按条件查询审计日志。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:security_center", object_type="audit_log")
            conn = self.get_connection()
            cursor = conn.cursor()
            sql = """
                SELECT log_id, username, role, action, object_type, object_id, result,
                       risk_level, ip_or_host, detail, TO_CHAR(created_at, 'YYYY-MM-DD HH24:MI:SS')
                FROM security_audit_log
                WHERE 1 = 1
            """
            params = []
            if username:
                sql += " AND username LIKE %s"
                params.append(f"%{username}%")
            if role:
                sql += " AND role = %s"
                params.append(role)
            if action:
                sql += " AND action = %s"
                params.append(action)
            if risk_level:
                sql += " AND risk_level = %s"
                params.append(risk_level)
            if start_date:
                sql += " AND created_at >= %s::timestamp"
                params.append(f"{start_date} 00:00:00")
            if end_date:
                sql += " AND created_at <= %s::timestamp"
                params.append(f"{end_date} 23:59:59")
            sql += " ORDER BY log_id DESC LIMIT %s"
            params.append(limit)
            cursor.execute(sql, tuple(params))
            return cursor.fetchall()
        except PermissionDenied:
            return []
        except Exception as exc:
            print(f"查询审计日志失败: {exc}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def security_export_audit_logs(self, file_path, username="", role="", action="", risk_level="", start_date=None, end_date=None):
        """导出审计日志 CSV。"""
        rows = self.security_search_audit_logs(username, role, action, risk_level, start_date, end_date, limit=5000)
        try:
            with open(file_path, "w", newline="", encoding="utf-8-sig") as file_obj:
                writer = csv.writer(file_obj)
                writer.writerow(["日志ID", "用户名", "角色", "动作", "对象类型", "对象ID", "结果", "风险等级", "主机", "详情", "时间"])
                writer.writerows(rows)
            self._log_action(
                action="export_audit_logs",
                object_type="audit_log",
                object_id=file_path,
                result="success",
                risk_level="medium",
                detail="导出审计日志 CSV。",
            )
            return True, "审计日志导出成功。"
        except Exception as exc:
            return False, f"导出失败: {exc}"

    def security_get_alerts(self, risk_level="", status="", start_date=None, end_date=None, limit=200):
        """按条件查询安全告警。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:security_center", object_type="security_alert")
            conn = self.get_connection()
            cursor = conn.cursor()
            sql = """
                SELECT alert_id, username, role, alert_type, risk_level, description, related_log_id,
                       status, TO_CHAR(created_at, 'YYYY-MM-DD HH24:MI:SS')
                FROM security_alert
                WHERE 1 = 1
            """
            params = []
            if risk_level:
                sql += " AND risk_level = %s"
                params.append(risk_level)
            if status:
                sql += " AND status = %s"
                params.append(status)
            if start_date:
                sql += " AND created_at >= %s::timestamp"
                params.append(f"{start_date} 00:00:00")
            if end_date:
                sql += " AND created_at <= %s::timestamp"
                params.append(f"{end_date} 23:59:59")
            sql += " ORDER BY alert_id DESC LIMIT %s"
            params.append(limit)
            cursor.execute(sql, tuple(params))
            return cursor.fetchall()
        except PermissionDenied:
            return []
        except Exception as exc:
            print(f"查询告警失败: {exc}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def security_mark_alert_processed(self, alert_id):
        """将告警标记为已处理。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:security_center", object_type="security_alert", object_id=alert_id)
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute("UPDATE security_alert SET status = '已处理' WHERE alert_id = %s", (alert_id,))
            conn.commit()
            self._log_action(
                action="mark_alert_processed",
                object_type="security_alert",
                object_id=alert_id,
                result="success",
                risk_level="medium",
                detail="管理员将告警标记为已处理。",
            )
            return True, "告警已标记为已处理。"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"更新失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def security_get_sensitive_protection_status(self):
        """获取敏感数据保护状态与密码哈希统计。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:security_center", object_type="security_center")
            conn = self.get_connection()
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) FROM users WHERE password_hash ~ '^[a-fA-F0-9]{64}$'")
            legacy_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM users WHERE password_hash LIKE '$argon2%'")
            argon2_count = cursor.fetchone()[0]

            encrypted_counts = {}
            count_sql_map = {
                "student_phone_encrypted": "SELECT COUNT(*) FROM student WHERE phone LIKE 'gAAAA%%'",
                "student_email_encrypted": "SELECT COUNT(*) FROM student WHERE email LIKE 'gAAAA%%'",
                "student_id_card_encrypted": "SELECT COUNT(*) FROM student WHERE id_card_no LIKE 'gAAAA%%'",
                "teacher_phone_encrypted": "SELECT COUNT(*) FROM teacher WHERE phone LIKE 'gAAAA%%'",
                "teacher_email_encrypted": "SELECT COUNT(*) FROM teacher WHERE email LIKE 'gAAAA%%'",
                "teacher_id_card_encrypted": "SELECT COUNT(*) FROM teacher WHERE id_card_no LIKE 'gAAAA%%'",
            }
            for key, sql in count_sql_map.items():
                cursor.execute(sql)
                encrypted_counts[key] = cursor.fetchone()[0]

            recent_sensitive_access = self.security_search_audit_logs(action="view_sensitive_full", limit=20)
            return {
                "fernet_configured": self.cipher.enabled,
                "password_hash_stats": {
                    "legacy_sha256_count": legacy_count,
                    "argon2_count": argon2_count,
                },
                "encrypted_counts": encrypted_counts,
                "recent_sensitive_access": recent_sensitive_access,
            }
        except PermissionDenied:
            return {}
        except Exception as exc:
            print(f"获取敏感保护状态失败: {exc}")
            return {}
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def security_get_profile_change_records(self, status="", student_id="", limit=200):
        """查询学生个人信息敏感变更记录。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:security_center", object_type="student_profile_change")
            conn = self.get_connection()
            cursor = conn.cursor()
            sql = """
                SELECT change_id, student_id, username, changed_fields, status,
                       TO_CHAR(changed_at, 'YYYY-MM-DD HH24:MI:SS'),
                       TO_CHAR(rolled_back_at, 'YYYY-MM-DD HH24:MI:SS'),
                       rollback_admin
                FROM student_profile_change
                WHERE 1 = 1
            """
            params = []
            if status:
                sql += " AND status = %s"
                params.append(status)
            if student_id:
                sql += " AND student_id LIKE %s"
                params.append(f"%{student_id}%")
            sql += " ORDER BY change_id DESC LIMIT %s"
            params.append(limit)
            cursor.execute(sql, tuple(params))
            return cursor.fetchall()
        except PermissionDenied:
            return []
        except Exception as exc:
            print(f"查询个人信息变更记录失败: {exc}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def security_rollback_profile_change(self, change_id, rollback_reason="管理员回退个人信息修改"):
        """管理员回退学生个人信息敏感变更。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:rollback_profile_change", object_type="student_profile_change", object_id=change_id)
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT student_id, username, old_phone, old_email, old_id_card_no, status
                FROM student_profile_change
                WHERE change_id = %s
                """,
                (change_id,),
            )
            row = cursor.fetchone()
            if not row:
                return False, "未找到对应的变更记录。"

            student_id, username, old_phone, old_email, old_id_card, status = row
            if status == "rolled_back":
                return False, "该变更记录已经回退，无需重复操作。"

            cursor.execute(
                """
                UPDATE student
                SET phone = %s, email = %s, id_card_no = %s
                WHERE student_id = %s
                """,
                (old_phone, old_email, old_id_card, student_id),
            )
            cursor.execute(
                """
                UPDATE student_profile_change
                SET status = 'rolled_back',
                    rolled_back_at = NOW(),
                    rollback_admin = %s,
                    rollback_reason = %s
                WHERE change_id = %s
                """,
                (self._actor_username(), rollback_reason, change_id),
            )
            conn.commit()

            self._log_action(
                action="rollback_student_profile_update",
                object_type="student_profile_change",
                object_id=change_id,
                result="success",
                risk_level="high",
                detail=f"管理员回退学生 {student_id} 的个人信息修改，原因：{rollback_reason}",
            )
            return True, "已成功回退该次个人信息修改。"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, self._friendly_db_error(exc)
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def security_create_backup(self):
        """创建备份并写审计日志。"""
        try:
            self._require_permission("admin:security_center", object_type="backup")
            success, message, backup_dir, digest_path = self.backup_manager.create_backup()
            self._log_action(
                action="backup_data",
                object_type="backup",
                object_id=backup_dir or "",
                result="success" if success else "failed",
                risk_level="medium",
                detail=message,
            )
            return success, message, backup_dir, digest_path
        except PermissionDenied as exc:
            return False, str(exc), None, None

    def security_verify_backup(self, backup_dir):
        """校验备份摘要。"""
        try:
            self._require_permission("admin:security_center", object_type="backup", object_id=backup_dir)
            success, message = self.backup_manager.verify_backup(backup_dir)
            self._log_action(
                action="verify_backup",
                object_type="backup",
                object_id=backup_dir,
                result="success" if success else "failed",
                risk_level="medium" if success else "high",
                detail=message,
            )
            return success, message
        except PermissionDenied as exc:
            return False, str(exc)

    def security_restore_backup(self, backup_dir):
        """恢复备份。"""
        try:
            self._require_permission("admin:security_center", object_type="backup", object_id=backup_dir)
            success, message = self.backup_manager.restore_backup(backup_dir)
            self._log_action(
                action="restore_backup",
                object_type="backup",
                object_id=backup_dir,
                result="success" if success else "failed",
                risk_level="high",
                detail=message,
            )
            return success, message
        except PermissionDenied as exc:
            return False, str(exc)

    def security_export_report(self, file_path):
        """导出 Markdown 安全报告。"""
        try:
            self._require_permission("admin:security_center", object_type="security_report")
            overview = self.security_get_overview()
            sensitive_status = self.security_get_sensitive_protection_status()
            alerts = self.security_get_alerts(limit=20)
            risky_logs = self.security_search_audit_logs(risk_level="high", limit=20)

            lines = [
                "# EduSecGuard 安全报告",
                "",
                "## 1. 登录与访问统计",
                f"- 今日登录成功次数：{overview.get('today_login_success', 0)}",
                f"- 今日登录失败次数：{overview.get('today_login_failure', 0)}",
                f"- 今日越权访问次数：{overview.get('today_unauthorized', 0)}",
                f"- 今日高风险告警数：{overview.get('today_high_alerts', 0)}",
                f"- 最近 7 天审计日志数量：{overview.get('last7_audit', 0)}",
                f"- 最近 7 天异常告警数量：{overview.get('last7_alerts', 0)}",
                "",
                "## 2. 密码与敏感字段保护",
                f"- Fernet 密钥是否配置：{'是' if sensitive_status.get('fernet_configured') else '否'}",
                f"- 旧 SHA-256 密码数量：{sensitive_status.get('password_hash_stats', {}).get('legacy_sha256_count', 0)}",
                f"- 新 Argon2 密码数量：{sensitive_status.get('password_hash_stats', {}).get('argon2_count', 0)}",
                "",
                "## 3. 最近高风险审计",
            ]
            for row in risky_logs:
                lines.append(f"- [{row[10]}] 用户={row[1]} 动作={row[3]} 风险={row[7]} 详情={row[9]}")

            lines.extend(["", "## 4. 最近异常告警"])
            for row in alerts:
                lines.append(f"- [{row[8]}] {row[4]} / {row[3]} / {row[7]} / {row[5]}")

            file_path_obj = Path(file_path)
            file_path_obj.write_text("\n".join(lines), encoding="utf-8")

            self._log_action(
                action="export_security_report",
                object_type="security_report",
                object_id=file_path,
                result="success",
                risk_level="medium",
                detail="导出安全报告。",
            )
            return True, "安全报告导出成功。"
        except PermissionDenied as exc:
            return False, str(exc)
        except Exception as exc:
            return False, f"导出失败: {exc}"


    def security_get_demo_candidates(self):
        """为演示页提供可用的学生、教师、课程样本。"""
        conn = None
        cursor = None
        try:
            self._require_permission("admin:security_center", object_type="security_demo")
            conn = self.get_connection()
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT s.student_id, s.name, u.username
                FROM student s
                JOIN users u ON s.user_id = u.user_id
                ORDER BY s.student_id
                LIMIT 10
                """
            )
            students = [
                {
                    "student_id": str(row[0]),
                    "name": row[1],
                    "username": row[2],
                }
                for row in cursor.fetchall()
            ]

            cursor.execute(
                """
                SELECT t.teacher_id, t.name, u.username
                FROM teacher t
                JOIN users u ON t.user_id = u.user_id
                ORDER BY t.teacher_id
                LIMIT 10
                """
            )
            teachers = [
                {
                    "teacher_id": str(row[0]),
                    "name": row[1],
                    "username": row[2],
                }
                for row in cursor.fetchall()
            ]

            cursor.execute(
                """
                SELECT c.course_id, c.course_name, c.teacher_id, t.name
                FROM course c
                JOIN teacher t ON c.teacher_id = t.teacher_id
                ORDER BY c.course_id
                LIMIT 20
                """
            )
            courses = [
                {
                    "course_id": str(row[0]),
                    "course_name": row[1],
                    "teacher_id": str(row[2]),
                    "teacher_name": row[3],
                }
                for row in cursor.fetchall()
            ]
            return {
                "students": students,
                "teachers": teachers,
                "courses": courses,
            }
        except PermissionDenied:
            return {"students": [], "teachers": [], "courses": []}
        except Exception as exc:
            print(f"获取演示样本失败: {exc}")
            return {"students": [], "teachers": [], "courses": []}
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def security_run_demo(
        self,
        scenario,
        student_id="",
        teacher_id="",
        course_id="",
        sensitive_role="student",
        sensitive_target_id="",
    ):
        """执行可控的安全演示场景，仅用于展示拦截、审计与告警。"""
        try:
            self._require_permission("admin:security_center", object_type="security_demo", object_id=scenario)

            if scenario == "student_cross_access":
                return self._security_demo_student_cross_access(student_id)
            if scenario == "teacher_cross_course":
                return self._security_demo_teacher_cross_course(teacher_id, course_id)
            if scenario == "sensitive_access":
                return self._security_demo_sensitive_access(sensitive_role, sensitive_target_id)
            if scenario == "login_failure_burst":
                return self._security_demo_login_failure_burst(student_id)
            return False, "不支持的演示场景。"
        except PermissionDenied as exc:
            return False, str(exc)

    def _security_demo_student_cross_access(self, student_id):
        """模拟学生尝试访问他人成绩，预期应被系统拦截。"""
        if not str(student_id).strip():
            return False, "请先选择一个目标学生。"

        candidates = self.security_get_demo_candidates().get("students", [])
        attacker = next((item for item in candidates if str(item["student_id"]) != str(student_id)), None)
        if not attacker:
            return False, "学生样本不足，至少需要两名学生。"

        demo_db = DBHelper(
            actor={
                "role": "student",
                "specific_id": attacker["student_id"],
                "username": attacker["username"],
                "name": attacker["name"],
            }
        )
        result = demo_db.student_get_transcript(student_id)
        if not result:
            return True, (
                f"演示成功：学生 {attacker['student_id']} 尝试访问学生 {student_id} 的成绩单时被系统拦截，"
                "并已写入高风险审计与告警。"
            )
        return False, "该场景未触发预期拦截，请检查 RBAC 与样本数据。"

    def _security_demo_teacher_cross_course(self, teacher_id, course_id):
        """模拟教师尝试修改非本人课程成绩，预期应被系统拦截。"""
        prepared, detail_or_message = self._security_prepare_teacher_cross_course_demo(course_id)
        if not prepared:
            return False, detail_or_message
        course = detail_or_message

        candidates = self.security_get_demo_candidates()
        teachers = candidates.get("teachers", [])

        if str(teacher_id).strip():
            attacker = next(
                (
                    item
                    for item in teachers
                    if str(item["teacher_id"]) == str(teacher_id) and str(item["teacher_id"]) != str(course["teacher_id"])
                ),
                None,
            )
            if not attacker:
                return False, "所选教师不适合用于非本人课程越权演示。"
        else:
            attacker = next((item for item in teachers if str(item["teacher_id"]) != str(course["teacher_id"])), None)
            if not attacker:
                return False, "教师样本不足，至少需要两名教师。"

        demo_db = DBHelper(
            actor={
                "role": "teacher",
                "specific_id": attacker["teacher_id"],
                "username": attacker["username"],
                "name": attacker["name"],
            }
        )
        success, message = demo_db.teacher_update_score(course["course_id"], course["student_id"], 61)
        if not success:
            return True, (
                f"演示成功：教师 {attacker['teacher_id']} 尝试修改课程 {course['course_id']} 中学生 {course['student_id']} 的成绩时被系统拦截。"
                f" 返回信息：{message}"
                f"{course.get('prepare_note', '')}"
            )
        return False, "该场景未触发预期拦截，请检查课程归属与权限逻辑。"

    def _security_prepare_teacher_cross_course_demo(self, course_id=""):
        """为教师越权改分演示自动准备可用课程与学生样本。"""
        candidates = self.security_get_demo_candidates()
        teachers = candidates.get("teachers", [])
        students = candidates.get("students", [])
        courses = candidates.get("courses", [])

        if len(teachers) < 2:
            return False, "教师样本不足，至少需要两名教师才能演示跨课程越权。"
        if not students:
            return False, "学生样本不足，至少需要一名学生才能演示改分场景。"

        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            selected_course = None
            if str(course_id).strip():
                selected_course = next((item for item in courses if str(item["course_id"]) == str(course_id)), None)
                if not selected_course:
                    cursor.execute(
                        """
                        SELECT c.course_id, c.course_name, c.teacher_id, t.name
                        FROM course c
                        JOIN teacher t ON c.teacher_id = t.teacher_id
                        WHERE c.course_id = %s
                        """,
                        (course_id,),
                    )
                    row = cursor.fetchone()
                    if row:
                        selected_course = {
                            "course_id": str(row[0]),
                            "course_name": row[1],
                            "teacher_id": str(row[2]),
                            "teacher_name": row[3],
                        }

            if not selected_course:
                cursor.execute(
                    """
                    SELECT c.course_id, c.course_name, c.teacher_id, t.name, e.student_id
                    FROM course c
                    JOIN teacher t ON c.teacher_id = t.teacher_id
                    LEFT JOIN enrollment e ON e.course_id = c.course_id
                    ORDER BY c.course_id, e.student_id
                    """
                )
                rows = cursor.fetchall()
                with_student = next((row for row in rows if row[4]), None)
                if with_student:
                    return True, {
                        "course_id": str(with_student[0]),
                        "course_name": with_student[1],
                        "teacher_id": str(with_student[2]),
                        "teacher_name": with_student[3],
                        "student_id": str(with_student[4]),
                        "prepare_note": "",
                    }
                if rows:
                    selected_course = {
                        "course_id": str(rows[0][0]),
                        "course_name": rows[0][1],
                        "teacher_id": str(rows[0][2]),
                        "teacher_name": rows[0][3],
                    }

            prepare_note = ""
            if not selected_course:
                owner = teachers[0]
                demo_name = f"安全演示课程_{owner['teacher_id']}"
                cursor.execute(
                    """
                    INSERT INTO course (course_name, teacher_id, day_of_week, time_slot, course_type, max_capacity, credits)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING course_id
                    """,
                    (demo_name, owner["teacher_id"], 1, "第1-2节", "必修", 30, 1),
                )
                new_course_id = cursor.fetchone()[0]
                selected_course = {
                    "course_id": str(new_course_id),
                    "course_name": demo_name,
                    "teacher_id": str(owner["teacher_id"]),
                    "teacher_name": owner["name"],
                }
                prepare_note = " 系统已自动补建一门演示课程。"

            cursor.execute(
                "SELECT student_id FROM enrollment WHERE course_id = %s ORDER BY student_id LIMIT 1",
                (selected_course["course_id"],),
            )
            row = cursor.fetchone()
            if row:
                student_id = str(row[0])
            else:
                student_id = str(students[0]["student_id"])
                cursor.execute(
                    "SELECT 1 FROM enrollment WHERE course_id = %s AND student_id = %s",
                    (selected_course["course_id"], student_id),
                )
                already_exists = cursor.fetchone() is not None
                if not already_exists:
                    cursor.execute(
                        "INSERT INTO enrollment (student_id, course_id) VALUES (%s, %s)",
                        (student_id, selected_course["course_id"]),
                    )
                if "自动补建" in prepare_note:
                    prepare_note += " 并自动加入了一名学生样本。"
                else:
                    prepare_note = " 系统已自动为该课程加入一名学生样本。"

            conn.commit()
            selected_course["student_id"] = student_id
            selected_course["prepare_note"] = prepare_note
            return True, selected_course
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, self._friendly_db_error(exc)
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def _security_demo_sensitive_access(self, sensitive_role, sensitive_target_id):
        """演示管理员查看敏感字段时会留下审计与告警。"""
        role = sensitive_role if sensitive_role in {"student", "teacher"} else "student"
        target_id = str(sensitive_target_id).strip()
        if not target_id:
            candidates = self.security_get_demo_candidates()
            pool = candidates.get("students" if role == "student" else "teachers", [])
            if not pool:
                return False, "当前没有可用的演示目标。"
            key = "student_id" if role == "student" else "teacher_id"
            target_id = str(pool[0][key])

        success, data = self.admin_get_user_sensitive_detail(role, target_id)
        if not success:
            return False, str(data)

        return True, (
            f"演示成功：管理员已合规查看 {role} {target_id} 的完整敏感信息，"
            "该操作已写入审计日志并触发中风险告警，可用于展示“查看即留痕”。"
        )

    def _security_demo_login_failure_burst(self, student_id):
        """受控写入登录失败与锁定记录，用于展示暴力尝试告警。"""
        if not str(student_id).strip():
            return False, "请先选择一个目标学生。"

        candidates = self.security_get_demo_candidates().get("students", [])
        user = next((item for item in candidates if str(item["student_id"]) == str(student_id)), None)
        if not user:
            return False, "未找到指定学生样本。"

        for attempt in range(1, self.auth_security.MAX_FAILED_ATTEMPTS + 1):
            self._log_action(
                action="login_failure",
                object_type="auth",
                object_id=user["username"],
                result="failed",
                risk_level="high" if attempt == self.auth_security.MAX_FAILED_ATTEMPTS else "medium",
                detail=f"安全演示：模拟第 {attempt} 次登录失败。",
                username=user["username"],
                role="student",
            )

        locked_until = self.auth_security.compute_locked_until()
        self._log_action(
            action="account_locked",
            object_type="auth",
            object_id=user["username"],
            result="denied",
            risk_level="high",
            detail=f"安全演示：模拟账户锁定至 {locked_until:%Y-%m-%d %H:%M:%S}。",
            username=user["username"],
            role="student",
        )
        return True, (
            f"演示成功：已为学生 {student_id} 生成 5 次受控登录失败记录和 1 次锁定记录。"
            " 告警页应出现高风险记录，可用于展示暴力尝试拦截机制。"
        )

if __name__ == "__main__":
    db = DBHelper()
    ok, msg = db.init_database()
    print("✅" if ok else "❌", msg)
    ok, msg = db.init_colleges()
    print("✅" if ok else "❌", msg)
