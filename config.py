
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")

    if not SECRET_KEY:
        raise RuntimeError("SECRET_KEY не найден в файле .env")

    DATABASE_URL = os.getenv("DATABASE_URL")

    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL не найден в файле .env")

    SQLALCHEMY_DATABASE_URI = DATABASE_URL.replace(
        "postgresql://",
        "postgresql+psycopg2://",
        1
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Защита cookie сессии
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = os.getenv(
        "SESSION_COOKIE_SECURE", "False"
    ).lower() == "true"
    SESSION_COOKIE_SAMESITE = "Lax"

    # Время жизни сессии
    PERMANENT_SESSION_LIFETIME = 1800
