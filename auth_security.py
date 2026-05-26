"""认证安全工具：密码哈希、兼容旧 SHA-256、口令强度与锁定策略。"""

import hashlib
import re
from datetime import datetime, timedelta

try:
    from argon2 import PasswordHasher
    from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
except ImportError:  # pragma: no cover - 依赖缺失时走友好报错
    PasswordHasher = None
    InvalidHashError = VerificationError = VerifyMismatchError = Exception


class AuthSecurity:
    """统一封装认证相关安全逻辑。"""

    MAX_FAILED_ATTEMPTS = 5
    LOCK_MINUTES = 10
    LEGACY_SHA256_PATTERN = re.compile(r"^[a-fA-F0-9]{64}$")
    WEAK_PASSWORDS = {
        "admin",
        "123456",
        "password",
        "000000",
        "qwerty",
        "12345678",
        "11111111",
        "abc123",
    }

    def __init__(self):
        self.password_hasher = PasswordHasher() if PasswordHasher else None

    def validate_password_strength(self, password):
        """校验密码复杂度，返回 (是否通过, 提示信息)。"""
        if len(password) < 8:
            return False, "密码长度不能少于 8 位。"
        if password.lower() in self.WEAK_PASSWORDS:
            return False, "该密码属于常见弱口令，请更换更复杂的密码。"
        if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
            return False, "密码必须同时包含字母和数字。"
        return True, "密码强度合格。"

    @staticmethod
    def hash_legacy_sha256(password):
        """旧版 SHA-256 哈希，供兼容登录升级使用。"""
        return hashlib.sha256(password.encode("utf-8")).hexdigest()

    def hash_password(self, password):
        """生成新版 Argon2 密码哈希。"""
        if not self.password_hasher:
            raise RuntimeError("缺少 argon2-cffi 依赖，无法生成安全密码哈希。")
        return self.password_hasher.hash(password)

    def is_legacy_sha256(self, password_hash):
        """判断是否为旧系统遗留 SHA-256 密码。"""
        if not password_hash:
            return False
        return bool(self.LEGACY_SHA256_PATTERN.fullmatch(password_hash))

    def verify_password(self, password, stored_hash):
        """校验密码，兼容旧 SHA-256 和新版 Argon2。"""
        if not stored_hash:
            return False
        if self.is_legacy_sha256(stored_hash):
            return self.hash_legacy_sha256(password) == stored_hash
        if not self.password_hasher:
            raise RuntimeError("缺少 argon2-cffi 依赖，无法校验新版密码哈希。")
        try:
            return self.password_hasher.verify(stored_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False

    def needs_rehash(self, stored_hash):
        """判断 Argon2 哈希是否需要重算。旧 SHA-256 一律视为需要升级。"""
        if not stored_hash:
            return True
        if self.is_legacy_sha256(stored_hash):
            return True
        if not self.password_hasher:
            return False
        try:
            return self.password_hasher.check_needs_rehash(stored_hash)
        except Exception:
            return False

    @classmethod
    def compute_locked_until(cls, now=None):
        """计算锁定截止时间。"""
        now = now or datetime.now()
        return now + timedelta(minutes=cls.LOCK_MINUTES)
