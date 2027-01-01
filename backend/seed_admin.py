"""Server-side seed script to create the single admin from ADMIN_EMAIL and ADMIN_PASSWORD."""

from app.core.config import settings
from app.core.database import get_cursor, initialize_database, seed_admin_from_env


def main() -> None:
    if not settings.ADMIN_EMAIL or not settings.ADMIN_PASSWORD:
        raise SystemExit(
            "ADMIN_EMAIL and ADMIN_PASSWORD must be set in .env before running seed_admin.py"
        )
    initialize_database()
    with get_cursor() as cursor:
        created = seed_admin_from_env(cursor)
    if created:
        print(f"Admin seeded successfully for {settings.ADMIN_EMAIL}")
    else:
        print(f"Admin {settings.ADMIN_EMAIL} already exists")


if __name__ == "__main__":
    main()
