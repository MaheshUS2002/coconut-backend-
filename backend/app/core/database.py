"""Database connection management (MySQL with SSL support and automatic SQLite fallback)."""

from contextlib import contextmanager
import os
import re
import sqlite3
from typing import Any, Iterator

import pymysql
from pymysql.cursors import DictCursor

from app.core.config import settings
from app.core.security import hash_password

CA = os.getenv("MYSQL_SSL_CA")
SSL_ARGS = (
    {"ssl_ca": CA, "ssl_verify_cert": True, "ssl_verify_identity": True}
    if CA
    else {}
)

_USE_SQLITE: bool = False


class _SQLiteCursorAdapter:
    """Adapts PyMySQL `%s` parameterized queries to SQLite `?` with dict rows."""

    def __init__(self, cursor: sqlite3.Cursor) -> None:
        self._cursor = cursor

    @staticmethod
    def _adapt_sql(query: str) -> str:
        adapted = query.replace("%s", "?")
        if "ON DUPLICATE KEY UPDATE" in adapted:
            if "INTO labour_attendance" in adapted:
                adapted = re.sub(
                    r"ON DUPLICATE KEY UPDATE.*",
                    "ON CONFLICT(labour_email, attendance_date) DO UPDATE SET "
                    "work_type = excluded.work_type, status = excluded.status",
                    adapted,
                    flags=re.DOTALL,
                )
            elif "INTO user_screen_permissions" in adapted:
                adapted = re.sub(
                    r"ON DUPLICATE KEY UPDATE.*",
                    "ON CONFLICT(labour_email) DO UPDATE SET "
                    "allowed_screens = excluded.allowed_screens, "
                    "updated_by = excluded.updated_by",
                    adapted,
                    flags=re.DOTALL,
                )
        return adapted

    def execute(self, query: str, params: tuple[Any, ...] | list[Any] | None = None) -> None:
        adapted = self._adapt_sql(query)
        if params is None:
            self._cursor.execute(adapted)
        else:
            self._cursor.execute(adapted, tuple(params))

    def fetchone(self) -> dict[str, Any] | None:
        row = self._cursor.fetchone()
        return dict(row) if row is not None else None

    def fetchall(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._cursor.fetchall()]

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    def close(self) -> None:
        self._cursor.close()


def get_connection() -> pymysql.connections.Connection:
    """Create a new PyMySQL connection configured for dict cursors and UTF-8."""
    return pymysql.connect(
        host=settings.MYSQL_HOST,
        port=settings.MYSQL_PORT,
        user=settings.MYSQL_USER,
        password=settings.MYSQL_PASSWORD,
        database=settings.MYSQL_DATABASE,
        cursorclass=DictCursor,
        autocommit=True,
        charset="utf8mb4",
        **SSL_ARGS,
    )


@contextmanager
def get_cursor() -> Iterator[Any]:
    """Context manager yielding a MySQL or SQLite dict cursor and closing cleanly."""
    if _USE_SQLITE:
        conn = sqlite3.connect(settings.SQLITE_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            raw_cursor = conn.cursor()
            yield _SQLiteCursorAdapter(raw_cursor)
            conn.commit()
        finally:
            conn.close()
        return

    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            yield cursor
    finally:
        connection.close()


def seed_admin_from_env(cursor: Any) -> bool:
    """Seed the single admin account from ADMIN_EMAIL and ADMIN_PASSWORD env vars."""
    if not settings.ADMIN_EMAIL or not settings.ADMIN_PASSWORD:
        return False
    cursor.execute(
        "SELECT id FROM admins WHERE email = %s",
        (settings.ADMIN_EMAIL,),
    )
    if cursor.fetchone() is None:
        pwd_hash, pwd_salt = hash_password(settings.ADMIN_PASSWORD)
        cursor.execute(
            """
            INSERT INTO admins (name, email, phone, password_hash, password_salt)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                settings.ADMIN_NAME,
                settings.ADMIN_EMAIL,
                settings.ADMIN_PHONE,
                pwd_hash,
                pwd_salt,
            ),
        )
        return True
    return False


def _migrate_plaintext_passwords(cursor: Any) -> None:
    """Migrate any legacy plaintext passwords to bcrypt hashes and clear password_plain."""
    cursor.execute(
        "SELECT id, password_hash, password_plain FROM labours "
        "WHERE password_plain IS NOT NULL AND password_plain <> ''"
    )
    rows = cursor.fetchall()
    for row in rows:
        plain = row.get("password_plain")
        current_hash = str(row.get("password_hash") or "")
        if plain and not current_hash.startswith("$2"):
            new_hash, _ = hash_password(plain)
            cursor.execute(
                "UPDATE labours SET password_hash = %s, password_salt = '', password_plain = NULL WHERE id = %s",
                (new_hash, row["id"]),
            )
        else:
            cursor.execute(
                "UPDATE labours SET password_plain = NULL WHERE id = %s",
                (row["id"],),
            )


def _initialize_sqlite_schema() -> None:
    """Create all tables in local SQLite when MySQL is not available."""
    conn = sqlite3.connect(settings.SQLITE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        raw = conn.cursor()
        raw.executescript(
            """
            CREATE TABLE IF NOT EXISTS admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                phone TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS labours (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                phone TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL DEFAULT '',
                password_plain TEXT NULL,
                profile_picture TEXT NULL,
                assigned_work TEXT NULL,
                is_verified INTEGER NOT NULL DEFAULT 1,
                is_active INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS password_reset_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL,
                role TEXT NOT NULL,
                purpose TEXT NOT NULL DEFAULT 'reset',
                otp_hash TEXT NOT NULL,
                reset_token_hash TEXT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                expires_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS revoked_tokens (
                jti TEXT PRIMARY KEY,
                expires_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chat_threads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id TEXT NOT NULL UNIQUE,
                user_id INTEGER NOT NULL,
                user_role TEXT NOT NULL,
                title TEXT NOT NULL DEFAULT 'New Chat',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id TEXT NOT NULL,
                sender TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS user_screen_permissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                labour_email TEXT NOT NULL UNIQUE,
                allowed_screens TEXT NOT NULL,
                updated_by TEXT NULL,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS work_assignments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                labour_email TEXT NOT NULL,
                work_type TEXT NOT NULL,
                work_date TEXT NOT NULL,
                location TEXT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS labour_attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                labour_email TEXT NOT NULL,
                attendance_date TEXT NOT NULL,
                work_type TEXT NOT NULL,
                status TEXT NOT NULL,
                UNIQUE(labour_email, attendance_date)
            );
            CREATE TABLE IF NOT EXISTS labour_salaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                labour_email TEXT NOT NULL,
                amount REAL NOT NULL,
                payment_date TEXT NOT NULL,
                status TEXT NOT NULL,
                transaction_type TEXT NOT NULL DEFAULT 'Credited',
                note TEXT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS labour_advances (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                labour_email TEXT NOT NULL,
                amount REAL NOT NULL,
                advance_date TEXT NOT NULL,
                advance_time TEXT NOT NULL,
                note TEXT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS farms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farm_name TEXT NOT NULL,
                owner_name TEXT NOT NULL,
                place TEXT NULL,
                advance_amount REAL NOT NULL,
                advance_date TEXT NOT NULL,
                farm_picture TEXT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS vehicles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_number TEXT NOT NULL UNIQUE,
                vehicle_name TEXT NULL,
                owner_name TEXT NULL,
                insurance_pdf TEXT NULL,
                insurance_start_date TEXT NULL,
                insurance_close_date TEXT NULL,
                fc_pdf TEXT NULL,
                fc_start_date TEXT NULL,
                fc_close_date TEXT NULL,
                vehicle_picture TEXT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS vehicle_expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_id INTEGER NOT NULL,
                expense_date TEXT NOT NULL,
                expense_amount REAL NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(vehicle_id, expense_date, expense_amount)
            );
            CREATE TABLE IF NOT EXISTS coconut_daily_updates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                update_date TEXT NOT NULL UNIQUE,
                coconut_amount REAL NOT NULL,
                daily_expense REAL NOT NULL,
                market_amount REAL NOT NULL,
                day_profit REAL NOT NULL DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        adapter = _SQLiteCursorAdapter(raw)
        _migrate_plaintext_passwords(adapter)
        seed_admin_from_env(adapter)
        conn.commit()
    finally:
        conn.close()


def initialize_database() -> None:
    """Create the database and all required tables/columns, or fall back to SQLite."""
    global _USE_SQLITE

    if settings.DB_MODE == "sqlite":
        _USE_SQLITE = True
        _initialize_sqlite_schema()
        return

    try:
        server_connection = pymysql.connect(
            host=settings.MYSQL_HOST,
            port=settings.MYSQL_PORT,
            user=settings.MYSQL_USER,
            password=settings.MYSQL_PASSWORD,
            connect_timeout=2,
            autocommit=True,
            charset="utf8mb4",
            **SSL_ARGS,
        )
    except pymysql.Error:
        if settings.DB_MODE == "mysql":
            raise
        _USE_SQLITE = True
        _initialize_sqlite_schema()
        return

    _USE_SQLITE = False
    try:
        with server_connection.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{settings.MYSQL_DATABASE}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        server_connection.close()

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS admins (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    email VARCHAR(255) NOT NULL UNIQUE,
                    phone VARCHAR(50) NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    password_salt VARCHAR(64) NOT NULL DEFAULT ''
                )
                """
            )
            cursor.execute("ALTER TABLE admins MODIFY COLUMN password_hash VARCHAR(255) NOT NULL")
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS labours (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    email VARCHAR(255) NOT NULL UNIQUE,
                    phone VARCHAR(50) NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    password_salt VARCHAR(64) NOT NULL DEFAULT '',
                    password_plain VARCHAR(255) NULL,
                    profile_picture MEDIUMTEXT NULL,
                    assigned_work VARCHAR(100) NULL,
                    is_verified TINYINT(1) NOT NULL DEFAULT 1,
                    is_active TINYINT(1) NOT NULL DEFAULT 1
                )
                """
            )
            cursor.execute("ALTER TABLE labours MODIFY COLUMN password_hash VARCHAR(255) NOT NULL")
            cursor.execute(
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'labours'",
                (settings.MYSQL_DATABASE,),
            )
            labour_columns = {row["COLUMN_NAME"] for row in cursor.fetchall()}
            if "profile_picture" not in labour_columns:
                cursor.execute("ALTER TABLE labours ADD COLUMN profile_picture MEDIUMTEXT NULL")
            if "assigned_work" not in labour_columns:
                cursor.execute("ALTER TABLE labours ADD COLUMN assigned_work VARCHAR(100) NULL")
            if "password_plain" not in labour_columns:
                cursor.execute("ALTER TABLE labours ADD COLUMN password_plain VARCHAR(255) NULL")
            if "is_verified" not in labour_columns:
                cursor.execute("ALTER TABLE labours ADD COLUMN is_verified TINYINT(1) NOT NULL DEFAULT 1")
            if "is_active" not in labour_columns:
                cursor.execute("ALTER TABLE labours ADD COLUMN is_active TINYINT(1) NOT NULL DEFAULT 1")

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS password_reset_tokens (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    email VARCHAR(255) NOT NULL,
                    role VARCHAR(20) NOT NULL,
                    purpose VARCHAR(30) NOT NULL DEFAULT 'reset',
                    otp_hash VARCHAR(64) NOT NULL,
                    reset_token_hash VARCHAR(64) NULL,
                    attempts INT NOT NULL DEFAULT 0,
                    expires_at DATETIME NOT NULL,
                    used TINYINT(1) NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_reset_email_role (email, role)
                )
                """
            )
            cursor.execute(
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'password_reset_tokens'",
                (settings.MYSQL_DATABASE,),
            )
            token_columns = {row["COLUMN_NAME"] for row in cursor.fetchall()}
            if "purpose" not in token_columns:
                cursor.execute(
                    "ALTER TABLE password_reset_tokens ADD COLUMN purpose VARCHAR(30) NOT NULL DEFAULT 'reset'"
                )
            if "attempts" not in token_columns:
                cursor.execute(
                    "ALTER TABLE password_reset_tokens ADD COLUMN attempts INT NOT NULL DEFAULT 0"
                )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS revoked_tokens (
                    jti VARCHAR(64) PRIMARY KEY,
                    expires_at DATETIME NOT NULL
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_threads (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    thread_id VARCHAR(128) NOT NULL UNIQUE,
                    user_id INT NOT NULL,
                    user_role VARCHAR(20) NOT NULL,
                    title VARCHAR(255) NOT NULL DEFAULT 'New Chat',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    INDEX idx_chat_owner (user_id, user_role)
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    thread_id VARCHAR(128) NOT NULL,
                    sender VARCHAR(20) NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_chat_thread (thread_id)
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS user_screen_permissions (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    labour_email VARCHAR(255) NOT NULL UNIQUE,
                    allowed_screens TEXT NOT NULL,
                    updated_by VARCHAR(255) NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS work_assignments (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    labour_email VARCHAR(255) NOT NULL,
                    work_type VARCHAR(100) NOT NULL,
                    work_date VARCHAR(20) NOT NULL,
                    location VARCHAR(255) NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS labour_attendance (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    labour_email VARCHAR(255) NOT NULL,
                    attendance_date VARCHAR(20) NOT NULL,
                    work_type VARCHAR(100) NOT NULL,
                    status VARCHAR(20) NOT NULL,
                    UNIQUE KEY unique_labour_attendance (labour_email, attendance_date)
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS labour_salaries (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    labour_email VARCHAR(255) NOT NULL,
                    amount DECIMAL(10,2) NOT NULL,
                    payment_date VARCHAR(20) NOT NULL,
                    status VARCHAR(20) NOT NULL,
                    transaction_type VARCHAR(20) NOT NULL DEFAULT 'Credited',
                    note VARCHAR(255) NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'labour_salaries'",
                (settings.MYSQL_DATABASE,),
            )
            salary_columns = {row["COLUMN_NAME"] for row in cursor.fetchall()}
            if "note" not in salary_columns:
                cursor.execute("ALTER TABLE labour_salaries ADD COLUMN note VARCHAR(255) NULL")
            if "transaction_type" not in salary_columns:
                cursor.execute(
                    "ALTER TABLE labour_salaries "
                    "ADD COLUMN transaction_type VARCHAR(20) NOT NULL DEFAULT 'Credited'"
                )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS labour_advances (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    labour_email VARCHAR(255) NOT NULL,
                    amount DECIMAL(10,2) NOT NULL,
                    advance_date VARCHAR(20) NOT NULL,
                    advance_time VARCHAR(20) NOT NULL,
                    note VARCHAR(255) NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS farms (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    farm_name VARCHAR(255) NOT NULL,
                    owner_name VARCHAR(255) NOT NULL,
                    place VARCHAR(255) NULL,
                    advance_amount DECIMAL(12,2) NOT NULL,
                    advance_date VARCHAR(20) NOT NULL,
                    farm_picture MEDIUMTEXT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'farms'",
                (settings.MYSQL_DATABASE,),
            )
            farm_columns = {row["COLUMN_NAME"] for row in cursor.fetchall()}
            if "place" not in farm_columns:
                cursor.execute("ALTER TABLE farms ADD COLUMN place VARCHAR(255) NULL")

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS vehicles (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    vehicle_number VARCHAR(50) NOT NULL UNIQUE,
                    vehicle_name VARCHAR(255) NULL,
                    owner_name VARCHAR(255) NULL,
                    insurance_pdf MEDIUMTEXT NULL,
                    insurance_start_date VARCHAR(20) NULL,
                    insurance_close_date VARCHAR(20) NULL,
                    fc_pdf MEDIUMTEXT NULL,
                    fc_start_date VARCHAR(20) NULL,
                    fc_close_date VARCHAR(20) NULL,
                    vehicle_picture MEDIUMTEXT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'vehicles'",
                (settings.MYSQL_DATABASE,),
            )
            vehicle_columns = {row["COLUMN_NAME"] for row in cursor.fetchall()}
            vehicle_additions = {
                "vehicle_name": "VARCHAR(255) NULL",
                "owner_name": "VARCHAR(255) NULL",
                "insurance_pdf": "MEDIUMTEXT NULL",
                "insurance_start_date": "VARCHAR(20) NULL",
                "insurance_close_date": "VARCHAR(20) NULL",
                "fc_pdf": "MEDIUMTEXT NULL",
                "fc_start_date": "VARCHAR(20) NULL",
                "fc_close_date": "VARCHAR(20) NULL",
                "vehicle_picture": "MEDIUMTEXT NULL",
            }
            for column_name, column_definition in vehicle_additions.items():
                if column_name not in vehicle_columns:
                    cursor.execute(
                        f"ALTER TABLE vehicles ADD COLUMN {column_name} {column_definition}"
                    )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS vehicle_expenses (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    vehicle_id INT NOT NULL,
                    expense_date VARCHAR(20) NOT NULL,
                    expense_amount DECIMAL(12,2) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY unique_vehicle_expense (vehicle_id, expense_date, expense_amount)
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS coconut_daily_updates (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    update_date VARCHAR(20) NOT NULL UNIQUE,
                    coconut_amount DECIMAL(12,2) NOT NULL,
                    daily_expense DECIMAL(12,2) NOT NULL,
                    market_amount DECIMAL(12,2) NOT NULL,
                    day_profit DECIMAL(12,2) NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'coconut_daily_updates'",
                (settings.MYSQL_DATABASE,),
            )
            coconut_update_columns = {row["COLUMN_NAME"] for row in cursor.fetchall()}
            if "day_profit" not in coconut_update_columns:
                cursor.execute(
                    "ALTER TABLE coconut_daily_updates "
                    "ADD COLUMN day_profit DECIMAL(12,2) NOT NULL DEFAULT 0"
                )
            cursor.execute(
                "UPDATE coconut_daily_updates "
                "SET day_profit = market_amount - (coconut_amount + daily_expense)"
            )
            _migrate_plaintext_passwords(cursor)
            seed_admin_from_env(cursor)
