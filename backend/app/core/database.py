"""MySQL database connection management and schema initialization."""

from contextlib import contextmanager
import os
from typing import Iterator

import pymysql
from pymysql.cursors import DictCursor

from app.core.config import settings

CA = os.getenv("MYSQL_SSL_CA")
SSL_ARGS = (
    {"ssl_ca": CA, "ssl_verify_cert": True, "ssl_verify_identity": True}
    if CA
    else {}
)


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
def get_cursor() -> Iterator[DictCursor]:
    """Context manager yielding a MySQL cursor and closing the connection cleanly."""
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            yield cursor
    finally:
        connection.close()


def initialize_database() -> None:
    """Create the database and all required tables/columns if they do not exist."""
    server_connection = pymysql.connect(
        host=settings.MYSQL_HOST,
        port=settings.MYSQL_PORT,
        user=settings.MYSQL_USER,
        password=settings.MYSQL_PASSWORD,
        autocommit=True,
        charset="utf8mb4",
        **SSL_ARGS,
    )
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
                    password_hash VARCHAR(64) NOT NULL,
                    password_salt VARCHAR(32) NOT NULL
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS labours (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    email VARCHAR(255) NOT NULL UNIQUE,
                    phone VARCHAR(50) NOT NULL,
                    password_hash VARCHAR(64) NOT NULL,
                    password_salt VARCHAR(32) NOT NULL,
                    password_plain VARCHAR(255) NULL,
                    profile_picture MEDIUMTEXT NULL,
                    assigned_work VARCHAR(100) NULL
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS password_reset_tokens (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    email VARCHAR(255) NOT NULL,
                    role VARCHAR(20) NOT NULL,
                    otp_hash VARCHAR(64) NOT NULL,
                    reset_token_hash VARCHAR(64) NULL,
                    expires_at DATETIME NOT NULL,
                    used TINYINT(1) NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_reset_email_role (email, role)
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
