"""Application configuration loaded from environment variables."""

import os
from functools import lru_cache
from dotenv import load_dotenv

load_dotenv(override=True)


class Settings:
    """Centralized application settings."""

    def __init__(self) -> None:
        self.APP_TITLE: str = os.getenv("APP_TITLE", "Plantation Management API")
        self.APP_VERSION: str = os.getenv("APP_VERSION", "2.0.0")
        self.ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")

        # Database
        self.MYSQL_HOST: str = os.getenv("MYSQL_HOST", "localhost")
        self.MYSQL_PORT: int = int(os.getenv("MYSQL_PORT", "3306"))
        self.MYSQL_USER: str = os.getenv("MYSQL_USER", "root")
        self.MYSQL_PASSWORD: str = os.getenv("MYSQL_PASSWORD", "Mahesh@developer123")
        self.MYSQL_DATABASE: str = os.getenv("MYSQL_DATABASE", "monkey_coconut_management")

        # JWT & Security
        self.JWT_SECRET_KEY: str = os.getenv(
            "JWT_SECRET_KEY",
            "change-this-super-secret-jwt-key-in-production",
        )
        self.JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
        self.JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
            os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "1440")
        )
        self.PASSWORD_RESET_OTP_EXPIRE_MINUTES: int = int(
            os.getenv("PASSWORD_RESET_OTP_EXPIRE_MINUTES", "15")
        )

        # SMTP / Email
        self.GMAIL_SENDER_EMAIL: str = os.getenv("GMAIL_SENDER_EMAIL", "").strip()
        self.GMAIL_APP_PASSWORD: str = (
            os.getenv("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()
        )

        # Gemini / LangChain Assistant
        self.GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
        self.GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

        # CORS
        raw_origins = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        )
        self.CORS_ORIGINS: list[str] = [
            origin.strip() for origin in raw_origins.split(",") if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()


settings = get_settings()
