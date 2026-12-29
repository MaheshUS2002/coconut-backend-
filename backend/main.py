import hashlib
import os
import secrets
import base64
import smtplib
import ssl
import socket
from email.message import EmailMessage

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pymysql
from pymysql.cursors import DictCursor
from dotenv import load_dotenv


load_dotenv(override=True)

MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "Mahesh@developer123")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "monkey_coconut_management")


class AdminRegister(BaseModel):
    name: str
    email: str
    phone: str
    password: str


class AdminLogin(BaseModel):
    email: str
    password: str


class LabourRegister(BaseModel):
    name: str
    email: str
    phone: str
    password: str


class LabourAdminUpdate(BaseModel):
    name: str
    phone: str
    password: str


class LabourLogin(BaseModel):
    phone: str
    password: str


class LabourMail(BaseModel):
    email: str


class LabourProfileUpdate(BaseModel):
    email: str
    profile_picture: str = ""
    assigned_work: str = ""


class WorkAssignment(BaseModel):
    email: str
    work_type: str
    work_date: str
    location: str = ""


class LabourAttendance(BaseModel):
    email: str
    attendance_date: str
    work_type: str
    status: str = "Present"


class LabourSalary(BaseModel):
    email: str
    amount: float
    payment_date: str
    status: str = "Paid"
    transaction_type: str = "Credited"
    note: str = ""


class FarmRecord(BaseModel):
    farm_name: str
    owner_name: str
    place: str = ""
    advance_amount: float
    advance_date: str
    farm_picture: str = ""


class LabourAdvance(BaseModel):
    email: str
    amount: float
    advance_date: str
    advance_time: str
    note: str = ""


class VehicleRecord(BaseModel):
    vehicle_name: str
    vehicle_number: str
    owner_name: str
    insurance_pdf: str = ""
    insurance_start_date: str = ""
    insurance_close_date: str = ""
    fc_pdf: str = ""
    fc_start_date: str = ""
    fc_close_date: str = ""
    vehicle_picture: str = ""


class VehicleExpense(BaseModel):
    vehicle_id: int
    expense_date: str
    expense_amount: float


class VehicleExpenseIds(BaseModel):
    expense_ids: list[int]


class CoconutDailyUpdate(BaseModel):
    update_date: str
    coconut_amount: float
    daily_expense: float
    market_amount: float


app = FastAPI(title="Plantation Management API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_connection():
    return pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE,
        cursorclass=DictCursor,
        autocommit=True,
        charset="utf8mb4",
    )


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    password_salt = salt or secrets.token_hex(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        password_salt.encode("utf-8"),
        200_000,
    ).hex()
    return password_hash, password_salt


@app.on_event("startup")
def initialize_database():
    server_connection = pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        autocommit=True,
        charset="utf8mb4",
    )
    try:
        with server_connection.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{MYSQL_DATABASE}` "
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
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'labours'",
                (MYSQL_DATABASE,),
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
                    note VARCHAR(255) NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'labour_salaries'",
                (MYSQL_DATABASE,),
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
                (MYSQL_DATABASE,),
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
            cursor.execute(
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'vehicles'",
                (MYSQL_DATABASE,),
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
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'farms'",
                (MYSQL_DATABASE,),
            )
            farm_columns = {row["COLUMN_NAME"] for row in cursor.fetchall()}
            if "place" not in farm_columns:
                cursor.execute("ALTER TABLE farms ADD COLUMN place VARCHAR(255) NULL")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/admin/register")
def register_admin(admin: AdminRegister):
    name = admin.name.strip()
    email = admin.email.strip().lower()
    phone = admin.phone.strip()

    if not name or not email or not phone:
        raise HTTPException(status_code=400, detail="Name, email and phone are required")
    if len(admin.password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must contain at least 8 characters",
        )

    password_hash, password_salt = hash_password(admin.password)

    try:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO admins (name, email, phone, password_hash, password_salt)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (name, email, phone, password_hash, password_salt),
                )
    except pymysql.IntegrityError:
        raise HTTPException(status_code=409, detail="An admin with this email already exists")

    return {"message": "Admin registration successful"}


@app.post("/api/admin/login")
def login_admin(admin: AdminLogin):
    email = admin.email.strip().lower()

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT name, password_hash, password_salt FROM admins WHERE email = %s",
                (email,),
            )
            record = cursor.fetchone()

    if record is None:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    password_hash, _ = hash_password(admin.password, record["password_salt"])
    if not secrets.compare_digest(password_hash, record["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    return {
        "access_token": secrets.token_urlsafe(32),
        "name": record["name"],
    }


@app.post("/api/labour/register")
def register_labour(labour: LabourRegister):
    name = labour.name.strip()
    email = labour.email.strip().lower()
    phone = labour.phone.strip()

    if not name or not email or not phone:
        raise HTTPException(status_code=400, detail="Name, email and phone are required")
    if len(labour.password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must contain at least 8 characters",
        )

    password_hash, password_salt = hash_password(labour.password)

    try:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO labours (name, email, phone, password_hash, password_salt, password_plain)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (name, email, phone, password_hash, password_salt, labour.password),
                )
    except pymysql.IntegrityError:
        raise HTTPException(status_code=409, detail="A labour with this email already exists")

    return {"message": "Labour registration successful"}


@app.post("/api/labour/login")
def login_labour(labour: LabourLogin):
    phone = labour.phone.strip()

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT name, email, phone, password_hash, password_salt FROM labours WHERE phone = %s",
                (phone,),
            )
            record = cursor.fetchone()

    if record is None:
        raise HTTPException(status_code=401, detail="Invalid phone number or password")

    password_hash, _ = hash_password(labour.password, record["password_salt"])
    if not secrets.compare_digest(password_hash, record["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    return {
        "access_token": secrets.token_urlsafe(32),
        "name": record["name"],
        "email": record["email"],
        "phone": record["phone"],
    }


@app.post("/api/admin/labours")
def create_labour_by_admin(labour: LabourRegister):
    name = labour.name.strip()
    email = labour.email.strip().lower()
    phone = labour.phone.strip()

    if not name or not email or not phone:
        raise HTTPException(status_code=400, detail="Name, email and phone are required")
    if len(labour.password) < 8:
        raise HTTPException(status_code=400, detail="Password must contain at least 8 characters")

    password_hash, password_salt = hash_password(labour.password)
    try:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO labours (name, email, phone, password_hash, password_salt, password_plain)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (name, email, phone, password_hash, password_salt, labour.password),
                )
    except pymysql.IntegrityError:
        raise HTTPException(status_code=409, detail="A labour with this email already exists")
    return {"message": "Labour account created successfully"}


@app.get("/api/admin/labours")
def list_labours():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, name, email, phone, password_plain FROM labours ORDER BY id DESC"
            )
            records = cursor.fetchall()

    return [
        {
            "id": record["id"],
            "name": record["name"],
            "email": record["email"],
            "phone": record["phone"],
            "password": record["password_plain"] or "Not available",
        }
        for record in records
    ]


@app.put("/api/admin/labours/{labour_id}")
def update_labour_by_admin(labour_id: int, labour: LabourAdminUpdate):
    name = labour.name.strip()
    phone = labour.phone.strip()
    if not name or not phone:
        raise HTTPException(status_code=400, detail="Name and phone number are required")
    if len(labour.password) < 8:
        raise HTTPException(status_code=400, detail="Password must contain at least 8 characters")

    password_hash, password_salt = hash_password(labour.password)
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE labours SET name=%s, phone=%s, password_hash=%s, "
                "password_salt=%s, password_plain=%s WHERE id=%s",
                (name, phone, password_hash, password_salt, labour.password, labour_id),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Labour not found")
    return {"message": "Labour updated successfully"}


@app.delete("/api/admin/labours/{labour_id}")
def delete_labour_by_admin(labour_id: int):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM labours WHERE id=%s", (labour_id,))
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Labour not found")
    return {"message": "Labour deleted successfully"}


@app.post("/api/admin/labours/send-mail")
def send_labour_mail(payload: LabourMail):
    recipient = payload.email.strip().lower()
    sender = os.getenv("GMAIL_SENDER_EMAIL", "").strip()
    app_password = os.getenv("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()

    if not recipient:
        raise HTTPException(status_code=400, detail="A valid labour email address is required")
    if not sender or not app_password:
        raise HTTPException(status_code=500, detail="Gmail sender credentials are not configured")

    email = EmailMessage()
    email["From"] = f"Monkey Coconut Management Team <{sender}>"
    email["To"] = recipient
    email["Subject"] = "Tomorrow Work Reminder"
    email.set_content(
        "Monkey Coconut Management Team..!!\n\n"
        "Tommorow work is there...My dear Boyy ! Get ready .....!"
    )

    try:
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        smtp_ips = list(dict.fromkeys(
            [info[4][0] for info in socket.getaddrinfo("smtp.gmail.com", 465, socket.AF_INET)]
        ))
        sent = False
        last_error = None
        for smtp_ip in smtp_ips:
            try:
                with smtplib.SMTP_SSL(smtp_ip, 465, context=ssl_context, timeout=30) as smtp:
                    smtp.login(sender, app_password)
                    smtp.send_message(email)
                sent = True
                break
            except (smtplib.SMTPException, OSError, TimeoutError) as error:
                last_error = error
        if not sent:
            raise last_error or Exception("Unable to connect to Gmail SMTP")
    except smtplib.SMTPAuthenticationError:
        raise HTTPException(status_code=401, detail="Gmail authentication failed. Check the sender email and app password.")
    except smtplib.SMTPException as error:
        raise HTTPException(status_code=502, detail=f"Unable to send email: {error}")
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Unable to connect to Gmail SMTP: {error}")

    return {"message": "Email sent successfully", "recipient": recipient}


@app.get("/api/labour/profile")
def labour_profile(email: str):
    email = email.strip().lower()
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, name, email, phone, profile_picture, assigned_work "
                "FROM labours WHERE email = %s",
                (email,),
            )
            record = cursor.fetchone()
    if record is None:
        raise HTTPException(status_code=404, detail="Labour not found")
    return record


@app.put("/api/labour/profile")
def update_labour_profile(profile: LabourProfileUpdate):
    email = profile.email.strip().lower()
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE labours SET profile_picture = %s, assigned_work = %s WHERE email = %s",
                (profile.profile_picture, profile.assigned_work, email),
            )
    return {"message": "Profile updated"}


@app.post("/api/admin/work")
def assign_labour_work(assignment: WorkAssignment):
    work_type = assignment.work_type.strip()
    if work_type not in ("Tree Climber", "Coconut Loader"):
        raise HTTPException(status_code=400, detail="Work must be Tree Climber or Coconut Loader")
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO work_assignments (labour_email, work_type, work_date, location) "
                "VALUES (%s, %s, %s, %s)",
                (assignment.email.strip().lower(), work_type, assignment.work_date, assignment.location.strip()),
            )
            cursor.execute(
                "UPDATE labours SET assigned_work = %s WHERE email = %s",
                (work_type, assignment.email.strip().lower()),
            )
    return {"message": "Work assigned"}


@app.get("/api/labour/work")
def labour_work(email: str):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT work_type, work_date, location, created_at "
                "FROM work_assignments WHERE labour_email = %s ORDER BY work_date DESC, id DESC",
                (email.strip().lower(),),
            )
            return cursor.fetchall()


@app.post("/api/labour/attendance")
def save_labour_attendance(attendance: LabourAttendance):
    if attendance.work_type not in ("Tree Climber", "Coconut Loader"):
        raise HTTPException(status_code=400, detail="Work must be Tree Climber or Coconut Loader")
    try:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO labour_attendance "
                    "(labour_email, attendance_date, work_type, status) "
                    "VALUES (%s, %s, %s, %s) "
                    "ON DUPLICATE KEY UPDATE work_type = VALUES(work_type), status = VALUES(status)",
                    (
                        attendance.email.strip().lower(),
                        attendance.attendance_date,
                        attendance.work_type,
                        attendance.status,
                    ),
                )
    except pymysql.Error as error:
        raise HTTPException(status_code=500, detail=f"Unable to save attendance: {error}")
    return {"message": "Attendance saved"}


@app.get("/api/labour/attendance")
def labour_attendance(email: str):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT attendance_date, work_type, status FROM labour_attendance "
                "WHERE labour_email = %s ORDER BY attendance_date DESC",
                (email.strip().lower(),),
            )
            return cursor.fetchall()


@app.post("/api/admin/salary")
def add_labour_salary(salary: LabourSalary):
    if salary.amount < 0:
        raise HTTPException(status_code=400, detail="Salary amount cannot be negative")
    transaction_type = salary.transaction_type.strip().title()
    if transaction_type not in {"Credited", "Debited"}:
        raise HTTPException(status_code=400, detail="Transaction type must be Credited or Debited")
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO labour_salaries (labour_email, amount, payment_date, status, transaction_type, note) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    salary.email.strip().lower(),
                    salary.amount,
                    salary.payment_date,
                    salary.status,
                    transaction_type,
                    salary.note.strip(),
                ),
            )
    return {"message": "Salary added"}


@app.get("/api/labour/salary")
def labour_salary(email: str):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT amount, payment_date, status, transaction_type, note FROM labour_salaries "
                "WHERE labour_email = %s ORDER BY payment_date DESC, id DESC",
                (email.strip().lower(),),
            )
            return cursor.fetchall()


@app.post("/api/admin/farms")
def add_farm(farm: FarmRecord):
    farm_name = farm.farm_name.strip()
    owner_name = farm.owner_name.strip()
    if not farm_name or not owner_name:
        raise HTTPException(status_code=400, detail="Farm name and owner name are required")
    if farm.advance_amount < 0:
        raise HTTPException(status_code=400, detail="Advance amount cannot be negative")
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO farms "
                "(farm_name, owner_name, place, advance_amount, advance_date, farm_picture) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (farm_name, owner_name, farm.place.strip(), farm.advance_amount, farm.advance_date, farm.farm_picture),
            )
    return {"message": "Farm added successfully"}


@app.get("/api/admin/farms")
def list_farms():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, farm_name, owner_name, place, advance_amount, advance_date, farm_picture "
                "FROM farms ORDER BY id DESC"
            )
            records = cursor.fetchall()
    return records


@app.put("/api/admin/farms/{farm_id}")
def edit_farm(farm_id: int, farm: FarmRecord):
    farm_name = farm.farm_name.strip()
    owner_name = farm.owner_name.strip()
    if not farm_name or not owner_name:
        raise HTTPException(status_code=400, detail="Farm name and owner name are required")
    if farm.advance_amount < 0:
        raise HTTPException(status_code=400, detail="Advance amount cannot be negative")
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE farms SET farm_name=%s, owner_name=%s, place=%s, advance_amount=%s, "
                "advance_date=%s, farm_picture=%s WHERE id=%s",
                (farm_name, owner_name, farm.place.strip(), farm.advance_amount, farm.advance_date, farm.farm_picture, farm_id),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Farm not found")
    return {"message": "Farm updated successfully"}


@app.delete("/api/admin/farms/{farm_id}")
def delete_farm(farm_id: int):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM farms WHERE id=%s", (farm_id,))
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Farm not found")
    return {"message": "Farm deleted successfully"}


@app.post("/api/admin/vehicles")
def add_vehicle(vehicle: VehicleRecord):
    vehicle_number = vehicle.vehicle_number.strip().upper()
    vehicle_name = vehicle.vehicle_name.strip()
    owner_name = vehicle.owner_name.strip()
    if not vehicle_number or not vehicle_name or not owner_name:
        raise HTTPException(status_code=400, detail="Vehicle name, number and owner name are required")
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM vehicles WHERE vehicle_number=%s",
                (vehicle_number,),
            )
            if cursor.fetchone():
                raise HTTPException(status_code=409, detail="Vehicle number already exists")
            cursor.execute(
                "INSERT INTO vehicles "
                "(vehicle_name, vehicle_number, owner_name, insurance_pdf, insurance_start_date, "
                "insurance_close_date, fc_pdf, fc_start_date, fc_close_date, vehicle_picture) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    vehicle_name,
                    vehicle_number,
                    owner_name,
                    vehicle.insurance_pdf,
                    vehicle.insurance_start_date,
                    vehicle.insurance_close_date,
                    vehicle.fc_pdf,
                    vehicle.fc_start_date,
                    vehicle.fc_close_date,
                    vehicle.vehicle_picture,
                ),
            )
    return {"message": "Vehicle added successfully", "vehicle_number": vehicle_number}


@app.get("/api/admin/vehicles")
def list_vehicles():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, vehicle_name, vehicle_number, owner_name, insurance_pdf, "
                "insurance_start_date, insurance_close_date, fc_pdf, fc_start_date, "
                "fc_close_date, vehicle_picture, created_at "
                "FROM vehicles ORDER BY id DESC"
            )
            records = cursor.fetchall()
    return records


@app.put("/api/admin/vehicles/{vehicle_id}")
def edit_vehicle(vehicle_id: int, vehicle: VehicleRecord):
    vehicle_name = vehicle.vehicle_name.strip()
    vehicle_number = vehicle.vehicle_number.strip().upper()
    owner_name = vehicle.owner_name.strip()
    if not vehicle_name or not vehicle_number or not owner_name:
        raise HTTPException(status_code=400, detail="Vehicle name, number and owner name are required")
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM vehicles WHERE vehicle_number=%s AND id<>%s",
                (vehicle_number, vehicle_id),
            )
            if cursor.fetchone():
                raise HTTPException(status_code=409, detail="Vehicle number already exists")
            cursor.execute(
                "UPDATE vehicles SET vehicle_name=%s, vehicle_number=%s, owner_name=%s, "
                "insurance_pdf=%s, insurance_start_date=%s, insurance_close_date=%s, "
                "fc_pdf=%s, fc_start_date=%s, fc_close_date=%s, vehicle_picture=%s "
                "WHERE id=%s",
                (
                    vehicle_name,
                    vehicle_number,
                    owner_name,
                    vehicle.insurance_pdf,
                    vehicle.insurance_start_date,
                    vehicle.insurance_close_date,
                    vehicle.fc_pdf,
                    vehicle.fc_start_date,
                    vehicle.fc_close_date,
                    vehicle.vehicle_picture,
                    vehicle_id,
                ),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Vehicle not found")
    return {"message": "Vehicle updated successfully"}


@app.delete("/api/admin/vehicles/{vehicle_id}")
def delete_vehicle(vehicle_id: int):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM vehicles WHERE id=%s", (vehicle_id,))
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Vehicle not found")
    return {"message": "Vehicle deleted successfully"}


@app.post("/api/admin/vehicle-expenses")
def add_vehicle_expense(expense: VehicleExpense):
    if not expense.expense_date:
        raise HTTPException(status_code=400, detail="Expense date is required")
    if expense.expense_amount < 0:
        raise HTTPException(status_code=400, detail="Expense amount cannot be negative")
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id FROM vehicles WHERE id=%s", (expense.vehicle_id,))
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail="Vehicle not found")
            cursor.execute(
                "INSERT INTO vehicle_expenses (vehicle_id, expense_date, expense_amount) "
                "VALUES (%s, %s, %s)",
                (expense.vehicle_id, expense.expense_date, expense.expense_amount),
            )
    return {"message": "Vehicle expense saved successfully"}


@app.get("/api/admin/vehicle-expenses")
def list_vehicle_expenses(vehicle_id: int):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT ve.id, ve.vehicle_id, ve.expense_date, ve.expense_amount, "
                "v.vehicle_name, v.vehicle_number "
                "FROM vehicle_expenses ve "
                "JOIN vehicles v ON v.id = ve.vehicle_id "
                "WHERE ve.vehicle_id=%s "
                "ORDER BY ve.expense_date DESC, ve.id DESC",
                (vehicle_id,),
            )
            records = cursor.fetchall()
    return [
        {
            **record,
            "expense_amount": float(record["expense_amount"]),
        }
        for record in records
    ]


@app.delete("/api/admin/vehicle-expenses/{expense_id}")
def delete_vehicle_expense(expense_id: int):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM vehicle_expenses WHERE id=%s", (expense_id,))
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Vehicle expense not found")
    return {"message": "Vehicle expense deleted successfully"}


@app.post("/api/admin/vehicle-expenses/delete-selected")
def delete_selected_vehicle_expenses(selection: VehicleExpenseIds):
    expense_ids = list(dict.fromkeys(selection.expense_ids))
    if not expense_ids:
        raise HTTPException(status_code=400, detail="No vehicle expenses selected")
    with get_connection() as connection:
        with connection.cursor() as cursor:
            placeholders = ", ".join(["%s"] * len(expense_ids))
            cursor.execute(
                f"DELETE FROM vehicle_expenses WHERE id IN ({placeholders})",
                tuple(expense_ids),
            )
            deleted_count = cursor.rowcount
    return {"message": f"{deleted_count} vehicle expenses deleted successfully"}


@app.post("/api/admin/coconut-daily-updates")
def add_coconut_daily_update(update: CoconutDailyUpdate):
    if not update.update_date:
        raise HTTPException(status_code=400, detail="Date is required")
    if update.coconut_amount < 0 or update.daily_expense < 0 or update.market_amount < 0:
        raise HTTPException(status_code=400, detail="Amounts cannot be negative")
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM coconut_daily_updates WHERE update_date=%s",
                (update.update_date,),
            )
            if cursor.fetchone():
                raise HTTPException(status_code=409, detail="A daily update already exists for this date")
            cursor.execute(
                "INSERT INTO coconut_daily_updates "
                "(update_date, coconut_amount, daily_expense, market_amount, day_profit) "
                "VALUES (%s, %s, %s, %s, %s)",
                (
                    update.update_date,
                    update.coconut_amount,
                    update.daily_expense,
                    update.market_amount,
                    update.market_amount - (update.coconut_amount + update.daily_expense),
                ),
            )
    return {"message": "Daily update saved successfully"}


@app.get("/api/admin/coconut-daily-updates")
def list_coconut_daily_updates():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, update_date, coconut_amount, daily_expense, market_amount, day_profit "
                "FROM coconut_daily_updates "
                "ORDER BY update_date DESC, id DESC"
            )
            records = cursor.fetchall()
    return [
        {
            **record,
            "coconut_amount": float(record["coconut_amount"]),
            "daily_expense": float(record["daily_expense"]),
            "market_amount": float(record["market_amount"]),
            "day_profit": float(record["day_profit"]),
        }
        for record in records
    ]


def serve_vehicle_pdf(vehicle_id: int, document_field: str):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT {document_field} FROM vehicles WHERE id=%s",
                (vehicle_id,),
            )
            record = cursor.fetchone()
    if not record or not record.get(document_field):
        raise HTTPException(status_code=404, detail="PDF not found")

    pdf_data = record[document_field]
    if "," in pdf_data:
        pdf_data = pdf_data.split(",", 1)[1]
    try:
        pdf_bytes = base64.b64decode(pdf_data)
    except Exception as error:
        raise HTTPException(status_code=500, detail="Unable to read saved PDF") from error

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"},
    )


@app.get("/api/admin/vehicles/{vehicle_id}/insurance-pdf")
def get_vehicle_insurance_pdf(vehicle_id: int):
    return serve_vehicle_pdf(vehicle_id, "insurance_pdf")


@app.get("/api/admin/vehicles/{vehicle_id}/fc-pdf")
def get_vehicle_fc_pdf(vehicle_id: int):
    return serve_vehicle_pdf(vehicle_id, "fc_pdf")


@app.get("/api/admin/attendance")
def list_labour_attendance():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT a.attendance_date, a.work_type, a.status, "
                "l.id AS labour_id, l.name AS labour_name, l.email AS labour_email, "
                "l.profile_picture AS labour_profile_picture "
                "FROM labour_attendance a "
                "LEFT JOIN labours l ON l.email = a.labour_email "
                "ORDER BY a.attendance_date DESC, l.name ASC"
            )
            return cursor.fetchall()


@app.get("/api/admin/payments")
def list_labour_payments():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT s.id, s.amount, s.payment_date, s.status, s.transaction_type, s.note, "
                "l.name AS labour_name, l.email AS labour_email, l.profile_picture AS labour_profile_picture "
                "FROM labour_salaries s "
                "LEFT JOIN labours l ON l.email = s.labour_email "
                "ORDER BY s.payment_date DESC, s.id DESC"
            )
            records = cursor.fetchall()
    return [
        {
            **record,
            "amount": float(record["amount"]),
        }
        for record in records
    ]


@app.get("/api/admin/reports")
def admin_reports():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS count FROM labours")
            total_labours = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) AS count FROM farms")
            total_farms = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) AS count FROM labour_attendance")
            attendance_records = cursor.fetchone()["count"]
            cursor.execute(
                "SELECT COUNT(*) AS count FROM labour_attendance WHERE status = 'Present'"
            )
            present_records = cursor.fetchone()["count"]
            cursor.execute("SELECT COALESCE(SUM(amount), 0) AS total FROM labour_salaries")
            total_payments = cursor.fetchone()["total"]
            cursor.execute(
                "SELECT COUNT(*) AS count FROM labour_salaries "
                "WHERE status IN ('Paid', 'Paid Salary')"
            )
            paid_payments = cursor.fetchone()["count"]
            cursor.execute(
                "SELECT COUNT(*) AS count FROM labour_salaries "
                "WHERE status IN ('Pending', 'Expense')"
            )
            pending_payments = cursor.fetchone()["count"]
    return {
        "total_labours": total_labours,
        "total_farms": total_farms,
        "attendance_records": attendance_records,
        "present_records": present_records,
        "total_payments": float(total_payments),
        "paid_payments": paid_payments,
        "pending_payments": pending_payments,
    }


@app.post("/api/admin/advances")
def add_labour_advance(advance: LabourAdvance):
    if advance.amount < 0:
        raise HTTPException(status_code=400, detail="Advance amount cannot be negative")
    if not advance.email.strip():
        raise HTTPException(status_code=400, detail="Labour is required")
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO labour_advances "
                "(labour_email, amount, advance_date, advance_time, note) "
                "VALUES (%s, %s, %s, %s, %s)",
                (
                    advance.email.strip().lower(),
                    advance.amount,
                    advance.advance_date,
                    advance.advance_time,
                    advance.note.strip(),
                ),
            )
    return {"message": "Labour advance added successfully"}


@app.get("/api/admin/advances")
def list_labour_advances():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT a.id, a.amount, a.advance_date, a.advance_time, a.note, "
                "l.name AS labour_name, l.email AS labour_email "
                "FROM labour_advances a "
                "LEFT JOIN labours l ON l.email = a.labour_email "
                "ORDER BY a.advance_date DESC, a.advance_time DESC, a.id DESC"
            )
            records = cursor.fetchall()
    return [
        {
            **record,
            "amount": float(record["amount"]),
        }
        for record in records
    ]


@app.get("/api/labour/advances")
def labour_advances(email: str):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT amount, advance_date, advance_time, note "
                "FROM labour_advances WHERE labour_email = %s "
                "ORDER BY advance_date DESC, advance_time DESC, id DESC",
                (email.strip().lower(),),
            )
            records = cursor.fetchall()
    return [
        {
            **record,
            "amount": float(record["amount"]),
        }
        for record in records
    ]
