"""备份、校验与恢复工具。"""

import hashlib
import json
from datetime import datetime
from pathlib import Path
import re


class BackupManager:
    """基于 CSV 的数据库备份与恢复。"""

    BACKUP_TABLES = [
        "college",
        "users",
        "admin",
        "student",
        "teacher",
        "course",
        "enrollment",
        "announcements",
        "hidden_announcements",
        "makeup_exam",
        "course_adjustment",
        "login_security",
        "security_audit_log",
        "security_alert",
        "student_profile_change",
    ]

    IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

    SERIAL_COLUMNS = {
        "users": "user_id",
        "college": "college_id",
        "admin": "admin_id",
        "course": "course_id",
        "enrollment": "enrollment_id",
        "announcements": "id",
        "makeup_exam": "makeup_id",
        "course_adjustment": "adjustment_id",
        "security_audit_log": "log_id",
        "security_alert": "alert_id",
        "student_profile_change": "change_id",
    }

    def __init__(self, connection_factory, base_dir):
        self.connection_factory = connection_factory
        self.base_dir = Path(base_dir)
        self.backup_root = self.base_dir / "backups"
        self.backup_root.mkdir(parents=True, exist_ok=True)

    def create_backup(self):
        """导出所有关键表到时间戳目录，并生成摘要文件。"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = self.backup_root / f"backup_{timestamp}"
        backup_dir.mkdir(parents=True, exist_ok=True)

        conn = None
        cursor = None
        try:
            conn = self.connection_factory()
            cursor = conn.cursor()
            for table_name in self.BACKUP_TABLES:
                file_path = backup_dir / f"{table_name}.csv"
                with open(file_path, "w", encoding="utf-8-sig", newline="") as file_obj:
                    cursor.copy_expert(
                        f"COPY (SELECT * FROM {table_name}) TO STDOUT WITH CSV HEADER",
                        file_obj,
                    )

            metadata = {
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "tables": self.BACKUP_TABLES,
            }
            metadata_path = backup_dir / "metadata.json"
            metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

            digest_path = self._write_digest_file(backup_dir)
            return True, "备份成功。", str(backup_dir), str(digest_path)
        except Exception as exc:
            return False, f"备份失败: {exc}", None, None
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def verify_backup(self, backup_dir):
        """校验备份目录中文件摘要。"""
        backup_path = Path(backup_dir)
        digest_path = backup_path / "backup.sha256"
        if not digest_path.exists():
            return False, "未找到 backup.sha256 摘要文件。"

        expected = {}
        for line in digest_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            checksum, filename = line.split("  ", 1)
            expected[filename] = checksum

        for filename, checksum in expected.items():
            target = backup_path / filename
            if not target.exists():
                return False, f"缺少备份文件: {filename}"
            current = self._sha256_file(target)
            if current != checksum:
                return False, f"摘要校验失败: {filename}"
        return True, "备份摘要校验通过。"

    def restore_backup(self, backup_dir):
        """先校验摘要，再按顺序恢复数据。"""
        ok, message = self.verify_backup(backup_dir)
        if not ok:
            return False, message

        backup_path = Path(backup_dir)
        conn = None
        cursor = None
        try:
            conn = self.connection_factory()
            cursor = conn.cursor()

            truncate_order = [
                "security_alert",
                "security_audit_log",
                "student_profile_change",
                "login_security",
                "course_adjustment",
                "hidden_announcements",
                "makeup_exam",
                "enrollment",
                "announcements",
                "course",
                "teacher",
                "student",
                "admin",
                "users",
                "college",
            ]
            # openGauss / PGXC 环境不支持 TRUNCATE ... RESTART IDENTITY，
            # 这里先做普通 TRUNCATE，随后使用 _reset_sequences 手动校正序列。
            cursor.execute(
                "TRUNCATE TABLE " + ", ".join(truncate_order) + " CASCADE"
            )

            for table_name in self.BACKUP_TABLES:
                file_path = backup_path / f"{table_name}.csv"
                if not file_path.exists():
                    continue
                with open(file_path, "r", encoding="utf-8-sig", newline="") as file_obj:
                    column_names = self._read_csv_header(file_path)
                    cursor.copy_expert(
                        f"COPY {table_name} ({', '.join(column_names)}) FROM STDIN WITH CSV HEADER",
                        file_obj,
                    )

            self._reset_sequences(cursor)
            conn.commit()
            return True, "数据恢复成功。"
        except Exception as exc:
            if conn:
                conn.rollback()
            return False, f"恢复失败: {exc}"
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def _write_digest_file(self, backup_dir):
        """为备份目录生成 SHA-256 摘要清单。"""
        digest_path = backup_dir / "backup.sha256"
        lines = []
        for path in sorted(backup_dir.iterdir()):
            if path.name == "backup.sha256" or path.is_dir():
                continue
            lines.append(f"{self._sha256_file(path)}  {path.name}")
        digest_path.write_text("\n".join(lines), encoding="utf-8")
        return digest_path

    @staticmethod
    def _sha256_file(path):
        """计算单个文件摘要。"""
        hasher = hashlib.sha256()
        with open(path, "rb") as file_obj:
            while True:
                chunk = file_obj.read(8192)
                if not chunk:
                    break
                hasher.update(chunk)
        return hasher.hexdigest()

    def _reset_sequences(self, cursor):
        """恢复后重置 SERIAL 序列，避免后续插入主键冲突。"""
        for table_name, column_name in self.SERIAL_COLUMNS.items():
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
            if not cursor.fetchone():
                continue

            cursor.execute("SELECT pg_get_serial_sequence(%s, %s)", (table_name, column_name))
            seq_row = cursor.fetchone()
            sequence_name = seq_row[0] if seq_row else None
            if not sequence_name:
                continue

            cursor.execute(
                f"SELECT COALESCE(MAX({column_name}), 1), COALESCE(MAX({column_name}) IS NOT NULL, FALSE) FROM {table_name}"
            )
            max_value, has_rows = cursor.fetchone()
            cursor.execute("SELECT setval(%s, %s, %s)", (sequence_name, max_value, has_rows))

    def _read_csv_header(self, file_path):
        """Read and validate the CSV header so restore can target matching columns explicitly."""
        with open(file_path, "r", encoding="utf-8-sig", newline="") as file_obj:
            header_line = file_obj.readline().strip()

        if not header_line:
            raise ValueError(f"备份文件表头为空: {file_path.name}")

        column_names = [name.strip() for name in header_line.split(",") if name.strip()]
        if not column_names:
            raise ValueError(f"备份文件缺少列定义: {file_path.name}")

        invalid_names = [name for name in column_names if not self.IDENTIFIER_RE.fullmatch(name)]
        if invalid_names:
            raise ValueError(f"备份文件包含非法列名: {', '.join(invalid_names)}")

        return column_names
