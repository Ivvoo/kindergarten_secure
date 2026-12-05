
import os
from cryptography.fernet import Fernet
from dotenv import load_dotenv

load_dotenv()


def get_cipher():
    key = os.getenv("ENCRYPTION_KEY")

    if not key:
        raise RuntimeError("ENCRYPTION_KEY не найден в файле .env")

    return Fernet(key.encode())


def encrypt_data(value):
    if value is None:
        return None

    cipher = get_cipher()
    return cipher.encrypt(value.encode()).decode()


def decrypt_data(value):
    if value is None:
        return None

    cipher = get_cipher()
    return cipher.decrypt(value.encode()).decode()
