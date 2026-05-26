"""Generate random student accounts for system testing.

Usage:
    python seed_random_students.py
    python seed_random_students.py --count 50 --seed 20260508
"""

from __future__ import annotations

import argparse
import random
import re
from typing import Iterable

from db_helper import DBHelper


DEFAULT_PASSWORD = "Student2026"
DEFAULT_COUNT = 30
DEFAULT_USERNAME_PREFIX = "seedstu"
DEFAULT_STUDENT_ID_PREFIX = "S2026"

SURNAMES = list("赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜")
GIVEN_NAMES = [
    "子涵",
    "梓豪",
    "思远",
    "欣怡",
    "俊杰",
    "语彤",
    "浩然",
    "雨桐",
    "嘉宁",
    "文博",
    "依诺",
    "晨曦",
    "宇航",
    "可欣",
    "皓轩",
    "若曦",
    "景行",
    "安然",
    "明轩",
    "知夏",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Register random student data for testing.")
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT, help="How many students to create.")
    parser.add_argument("--seed", type=int, default=None, help="Optional random seed for reproducible test data.")
    parser.add_argument(
        "--password",
        default=DEFAULT_PASSWORD,
        help="Password assigned to every generated student account.",
    )
    parser.add_argument(
        "--username-prefix",
        default=DEFAULT_USERNAME_PREFIX,
        help="Username prefix used for generated accounts.",
    )
    parser.add_argument(
        "--student-id-prefix",
        default=DEFAULT_STUDENT_ID_PREFIX,
        help="Student ID prefix used for generated accounts.",
    )
    return parser.parse_args()


def require_db_ready(db: DBHelper) -> None:
    if db.config_error:
        raise RuntimeError(db.config_error)


def ensure_base_data(db: DBHelper) -> None:
    ok, msg = db.init_database()
    if not ok:
        raise RuntimeError(msg)
    ok, msg = db.init_colleges()
    if not ok:
        raise RuntimeError(msg)


def get_college_ids(db: DBHelper) -> list[int]:
    colleges = db.get_all_colleges()
    if not colleges:
        raise RuntimeError("未找到学院数据，请先运行 reset_db.py 或完成初始化。")
    return [int(row[0]) for row in colleges]


def get_next_index(db: DBHelper, username_prefix: str) -> int:
    conn = None
    cursor = None
    try:
        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT username FROM users WHERE username LIKE %s", (f"{username_prefix}_%",))
        usernames = [row[0] for row in cursor.fetchall()]
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    max_index = 0
    pattern = re.compile(rf"^{re.escape(username_prefix)}_(\d+)$")
    for username in usernames:
        match = pattern.match(username)
        if match:
            max_index = max(max_index, int(match.group(1)))
    return max_index + 1


def random_name(rng: random.Random) -> str:
    return rng.choice(SURNAMES) + rng.choice(GIVEN_NAMES)


def random_gender(rng: random.Random) -> str:
    return rng.choice(["男", "女"])


def random_phone(rng: random.Random) -> str:
    return "1" + "".join(str(rng.randint(0, 9)) for _ in range(10))


def random_id_card(rng: random.Random, serial: int) -> str:
    tail = f"{serial:03d}"[-3:]
    return f"4401002006{rng.randint(1,12):02d}{rng.randint(1,28):02d}{tail}"


def build_students(
    start_index: int,
    count: int,
    rng: random.Random,
    college_ids: Iterable[int],
    password: str,
    username_prefix: str,
    student_id_prefix: str,
):
    college_list = list(college_ids)
    for serial in range(start_index, start_index + count):
        username = f"{username_prefix}_{serial:04d}"
        student_id = f"{student_id_prefix}{serial:04d}"
        yield {
            "username": username,
            "password": password,
            "role": "student",
            "specific_id": student_id,
            "name": random_name(rng),
            "gender": random_gender(rng),
            "college_id": rng.choice(college_list),
            "phone": random_phone(rng),
            "email": f"{username}@test.local",
            "id_card_no": random_id_card(rng, serial),
        }


def seed_students(
    count: int,
    password: str,
    username_prefix: str,
    student_id_prefix: str,
    seed: int | None = None,
) -> None:
    if count <= 0:
        raise ValueError("count 必须大于 0。")

    db = DBHelper()
    require_db_ready(db)
    ensure_base_data(db)
    ok, message = db.auth_security.validate_password_strength(password)
    if not ok:
        raise ValueError(f"生成学生失败，提供的默认密码不符合规则: {message}")

    rng = random.Random(seed)
    college_ids = get_college_ids(db)
    start_index = get_next_index(db, username_prefix)

    successes = []
    failures = []

    for payload in build_students(
        start_index=start_index,
        count=count,
        rng=rng,
        college_ids=college_ids,
        password=password,
        username_prefix=username_prefix,
        student_id_prefix=student_id_prefix,
    ):
        success, message = db.register(**payload)
        if success:
            successes.append((payload["specific_id"], payload["username"], payload["name"]))
        else:
            failures.append((payload["specific_id"], payload["username"], message))

    print(f"学生生成完成: 成功 {len(successes)} 条, 失败 {len(failures)} 条。")
    print(f"默认密码: {password}")

    if successes:
        print("\n成功创建的账号示例：")
        for student_id, username, name in successes[:10]:
            print(f"- student_id={student_id} username={username} name={name}")
        if len(successes) > 10:
            print(f"... 共 {len(successes)} 个学生账号，已省略其余输出。")

    if failures:
        print("\n失败明细：")
        for student_id, username, message in failures:
            print(f"- student_id={student_id} username={username} error={message}")


if __name__ == "__main__":
    args = parse_args()
    try:
        seed_students(
            count=args.count,
            password=args.password,
            username_prefix=args.username_prefix,
            student_id_prefix=args.student_id_prefix,
            seed=args.seed,
        )
    except Exception as exc:
        print(f"生成学生失败: {exc}")
