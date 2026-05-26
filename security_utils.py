"""敏感字段脱敏与 Fernet 加解密工具。"""

from cryptography.fernet import Fernet, InvalidToken


def mask_student_id(student_id):
    """学号脱敏：保留前 3 位和后 2 位。"""
    value = str(student_id or "").strip()
    if len(value) <= 5:
        return "*" * len(value)
    return f"{value[:3]}{'*' * (len(value) - 5)}{value[-2:]}"


def mask_name(name):
    """姓名脱敏：仅保留姓和最后一个字。"""
    value = str(name or "").strip()
    if len(value) <= 1:
        return value
    if len(value) == 2:
        return f"{value[0]}*"
    return f"{value[0]}{'*' * (len(value) - 2)}{value[-1]}"


def mask_phone(phone):
    """手机号脱敏：保留前三后四。"""
    value = str(phone or "").strip()
    if len(value) < 7:
        return "*" * len(value)
    return f"{value[:3]}****{value[-4:]}"


def mask_email(email):
    """邮箱脱敏：保留首字符和域名。"""
    value = str(email or "").strip()
    if "@" not in value:
        return value[:1] + "***" if value else ""
    name_part, domain_part = value.split("@", 1)
    if len(name_part) <= 1:
        masked_name = "*"
    else:
        masked_name = f"{name_part[0]}***"
    return f"{masked_name}@{domain_part}"


def mask_id_card(id_card):
    """身份证号脱敏：保留前 3 位和后 4 位。"""
    value = str(id_card or "").strip()
    if len(value) <= 7:
        return "*" * len(value)
    return f"{value[:3]}{'*' * (len(value) - 7)}{value[-4:]}"


def is_encrypted_token(value):
    """粗略判断字段值是否像 Fernet 密文。"""
    text = str(value or "")
    return text.startswith("gAAAA")


class SecurityCipher:
    """Fernet 对称加密包装，支持空配置下友好降级。"""

    def __init__(self, key=None):
        self.key = key.strip() if isinstance(key, str) else key
        self.fernet = Fernet(self.key.encode("utf-8") if isinstance(self.key, str) else self.key) if self.key else None

    @property
    def enabled(self):
        """Fernet 是否可用。"""
        return self.fernet is not None

    def encrypt_optional(self, value):
        """对可选字段加密；空值直接返回 None。"""
        text = str(value or "").strip()
        if not text:
            return None
        if not self.enabled:
            raise RuntimeError("未配置 FERNET_KEY，无法保存敏感字段。")
        return self.fernet.encrypt(text.encode("utf-8")).decode("utf-8")

    def decrypt_optional(self, value):
        """对可选字段解密；兼容老数据的明文或空值。"""
        text = str(value or "").strip()
        if not text:
            return ""
        if not self.enabled:
            return text
        if not is_encrypted_token(text):
            return text
        try:
            return self.fernet.decrypt(text.encode("utf-8")).decode("utf-8")
        except (InvalidToken, ValueError):
            return text
