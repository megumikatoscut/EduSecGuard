"""生成 Fernet 密钥，便于写入 .env。"""

from cryptography.fernet import Fernet


def main():
    """打印一个新的 Fernet 密钥。"""
    key = Fernet.generate_key().decode("utf-8")
    print("请将以下内容写入 .env：")
    print(f"FERNET_KEY={key}")


if __name__ == "__main__":
    main()
