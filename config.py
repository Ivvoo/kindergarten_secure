
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-key-change-me")

    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL").replace(
    "postgresql://",
    "postgresql+psycopg2://",
    1
)

    SQLALCHEMY_TRACK_MODIFICATIONS = False
