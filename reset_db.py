"""Reset the project database and bootstrap baseline admin/teacher accounts.

This script will:
1. Drop all project tables for the three-end system
2. Recreate the schema and default college data
3. Register a small set of baseline admin/teacher accounts for testing

Usage:
    python reset_db.py
    python reset_db.py --skip-demo-users
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

from db_helper import DBHelper


APP_TABLES = [
    "security_alert",
    "security_audit_log",
    "student_profile_change",
    "login_security",
    "course_adjustment",
    "hidden_announcements",
    "makeup_exam",
    "announcements",
    "enrollment",
    "course",
    "teacher",
    "student",
    "admin",
    "users",
    "college",
]


@dataclass(frozen=True)
class AccountSpec:
    username: str
    password: str
    role: str
    specific_id: str
    name: str
    gender: str
    college_slot: int
    phone: str = ""
    email: str = ""
    id_card_no: str = ""


DEFAULT_ACCOUNTS = [
    AccountSpec(
        username="admin_root",
        password="Admin2026",
        role="admin",
        specific_id="",
        name="系统管理员",
        gender="男",
        college_slot=0,
        phone="13800000001",
        email="admin_root@test.local",
    ),
    AccountSpec(
        username="teacher_zhang",
        password="Teacher2026",
        role="teacher",
        specific_id="T1001",
        name="张老师",
        gender="男",
        college_slot=18,
        phone="13800001001",
        email="teacher_zhang@test.local",
        id_card_no="440100198801011001",
    ),
    AccountSpec(
        username="teacher_li",
        password="Teacher2026",
        role="teacher",
        specific_id="T1002",
        name="李老师",
        gender="女",
        college_slot=18,
        phone="13800001002",
        email="teacher_li@test.local",
        id_card_no="440100198902022002",
    ),
    AccountSpec(
        username="teacher_wang",
        password="Teacher2026",
        role="teacher",
        specific_id="T1003",
        name="王老师",
        gender="男",
        college_slot=8,
        phone="13800001003",
        email="teacher_wang@test.local",
        id_card_no="440100199003033003",
    ),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Reset all project tables and bootstrap baseline accounts.")
    parser.add_argument(
        "--skip-demo-users",
        action="store_true",
        help="Only rebuild schema and college data, do not register default admin/teacher accounts.",
    )
    return parser.parse_args()


def require_db_ready(db: DBHelper) -> None:
    if db.config_error:
        raise RuntimeError(db.config_error)


def drop_all_project_tables(db: DBHelper) -> None:
    conn = None
    cursor = None
    try:
        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute("DROP TABLE IF EXISTS " + ", ".join(APP_TABLES) + " CASCADE")
        conn.commit()
    except Exception:
        if conn:
            conn.rollback()
        raise
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def get_college_ids(db: DBHelper) -> list[int]:
    colleges = db.get_all_colleges()
    if not colleges:
        raise RuntimeError("学院数据初始化失败，无法继续注册演示账号。")
    return [int(row[0]) for row in colleges]


def bootstrap_accounts(db: DBHelper) -> None:
    college_ids = get_college_ids(db)

    for spec in DEFAULT_ACCOUNTS:
        ok, message = db.auth_security.validate_password_strength(spec.password)
        if not ok:
            raise RuntimeError(f"默认账号 {spec.username} 的密码不符合规则: {message}")
        college_id = college_ids[spec.college_slot % len(college_ids)]
        success, message = db.register(
            username=spec.username,
            password=spec.password,
            role=spec.role,
            specific_id=spec.specific_id,
            name=spec.name,
            gender=spec.gender,
            college_id=college_id,
            phone=spec.phone,
            email=spec.email,
            id_card_no=spec.id_card_no,
        )
        if not success:
            raise RuntimeError(f"注册账号 {spec.username} 失败: {message}")


def print_account_summary() -> None:
    print("\n已创建默认测试账号：")
    for spec in DEFAULT_ACCOUNTS:
        identity = spec.specific_id or "系统自动分配"
        print(
            f"- role={spec.role:<7} username={spec.username:<16} "
            f"password={spec.password:<12} id={identity}"
        )


def reset_database(skip_demo_users: bool = False) -> None:
    db = DBHelper()
    require_db_ready(db)

    print("1/4 正在删除项目业务表...")
    drop_all_project_tables(db)

    print("2/4 正在重建数据库表结构...")
    ok, msg = db.init_database()
    if not ok:
        raise RuntimeError(msg)

    print("3/4 正在初始化学院基础数据...")
    ok, msg = db.init_colleges()
    if not ok:
        raise RuntimeError(msg)

    if skip_demo_users:
        print("4/4 已跳过默认账号注册。")
        print("数据库已重置完成。你现在可以手动注册 admin / teacher / student 账号。")
        return

    print("4/4 正在注册默认 admin / teacher 测试账号...")
    bootstrap_accounts(db)
    print("数据库已重置并完成基础账号初始化。")
    print_account_summary()


if __name__ == "__main__":
    args = parse_args()
    try:
        reset_database(skip_demo_users=args.skip_demo_users)
    except Exception as exc:
        print(f"重置失败: {exc}")
