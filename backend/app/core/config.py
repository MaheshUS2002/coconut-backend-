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
        self.DB_MODE: str = os.getenv("DB_MODE", "auto").strip().lower()
        self.SQLITE_PATH: str = os.getenv("SQLITE_PATH", "plantation.db").strip()
        self.MYSQL_HOST: str = os.getenv("MYSQL_HOST", "localhost")
        self.MYSQL_PORT: int = int(os.getenv("MYSQL_PORT", "3306"))
        self.MYSQL_USER: str = os.getenv("MYSQL_USER", "root")
        self.MYSQL_PASSWORD: str = os.getenv("MYSQL_PASSWORD", "")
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

        # OTP & Rate Limiting
        self.OTP_EXPIRE_MINUTES: int = int(os.getenv("OTP_EXPIRE_MINUTES", "5"))
        self.OTP_RESEND_COOLDOWN_SECONDS: int = int(
            os.getenv("OTP_RESEND_COOLDOWN_SECONDS", "60")
        )
        self.OTP_MAX_ATTEMPTS: int = int(os.getenv("OTP_MAX_ATTEMPTS", "5"))
        self.LOGIN_RATE_LIMIT_MAX_ATTEMPTS: int = int(
            os.getenv("LOGIN_RATE_LIMIT_MAX_ATTEMPTS", "5")
        )
        self.LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = int(
            os.getenv("LOGIN_RATE_LIMIT_WINDOW_SECONDS", "300")
        )

        # SMTP / Email
        self.GMAIL_SENDER_EMAIL: str = os.getenv("GMAIL_SENDER_EMAIL", "").strip()
        self.GMAIL_APP_PASSWORD: str = (
            os.getenv("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()
        )

        # Gemini / LangChain Assistant
        self.GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
        self.GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

        # Admin Seed (loaded strictly from .env; never hardcoded)
        self.ADMIN_NAME: str = os.getenv("ADMIN_NAME", "Plantation Admin").strip()
        self.ADMIN_EMAIL: str = os.getenv("ADMIN_EMAIL", "").strip().lower()
        self.ADMIN_PHONE: str = os.getenv("ADMIN_PHONE", "9999999999").strip()
        self.ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "")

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
