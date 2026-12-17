"""
Staff Database Access Layer for EduSense Microservices Architecture.
Supports MySQL 8.0 in production and SQLite for offline development and testing.
Provides connection resilience, parameterized queries, and complete transaction management.
"""

import os
import time
import sqlite3
import logging
from typing import Dict, List, Optional, Any
from config import Config

logger = logging.getLogger('edusense.staff_db')

try:
    import pymysql
    import pymysql.cursors
    HAS_PYMYSQL = True
except ImportError:
    HAS_PYMYSQL = False

class StaffDatabase:
    def __init__(self, db_engine: Optional[str] = None):
        self.configured_engine = db_engine or os.environ.get('STAFF_DB_ENGINE', getattr(Config, 'STAFF_DB_ENGINE', 'mysql'))
        self.engine = self.configured_engine
        self.sqlite_path = os.environ.get('STAFF_SQLITE_PATH', ':memory:')
        self._sqlite_conn = None

    def get_connection(self):
        if (self.configured_engine == 'mysql' or self.engine == 'mysql') and HAS_PYMYSQL:
            try:
                conn = pymysql.connect(
                    host=Config.MYSQL_HOST,
                    port=int(Config.MYSQL_PORT),
                    user=Config.MYSQL_USER,
                    password=Config.MYSQL_PASSWORD,
                    database=Config.MYSQL_DATABASE,
                    cursorclass=pymysql.cursors.DictCursor,
                    autocommit=True,
                    connect_timeout=3
                )
                self.engine = 'mysql'
                return conn
            except Exception as e:
                logger.warning(f"Could not connect to MySQL staff_db ({e}). Falling back to SQLite.")

        # SQLite Connection
        if self.sqlite_path == ':memory:':
            if self._sqlite_conn is None:
                self._sqlite_conn = sqlite3.connect(':memory:', check_same_thread=False)
                self._sqlite_conn.row_factory = sqlite3.Row
                self._create_sqlite_schema(self._sqlite_conn)
            return self._sqlite_conn
        else:
            conn = sqlite3.connect(self.sqlite_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._create_sqlite_schema(conn)
            return conn

    def _create_sqlite_schema(self, conn):
        cur = conn.cursor()
        cur.executescript("""
            CREATE TABLE IF NOT EXISTS staffs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                designation TEXT NOT NULL,
                department TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                phone TEXT DEFAULT '',
                role TEXT DEFAULT 'Faculty Advisor',
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS departments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                code TEXT NOT NULL UNIQUE,
                hod TEXT NOT NULL,
                email TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS academic_years (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                year_name TEXT NOT NULL UNIQUE,
                batch TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT,
                description TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS alert_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                email TEXT NOT NULL,
                parent_phone TEXT DEFAULT '',
                channel TEXT DEFAULT 'Email',
                alert_type TEXT DEFAULT 'Academic Risk Warning',
                risk_status TEXT DEFAULT 'At Risk',
                message TEXT NOT NULL,
                sent_status TEXT DEFAULT 'Sent',
                sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS staff_student_mentorship (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                staff_id INTEGER NOT NULL,
                student_id TEXT NOT NULL,
                academic_year TEXT DEFAULT '',
                notes TEXT,
                status TEXT DEFAULT 'Active',
                assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (staff_id, student_id)
            );
            CREATE TABLE IF NOT EXISTS staff_audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                staff_email TEXT NOT NULL,
                action TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                entity_id TEXT,
                details TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # Seed default settings
        defaults = [
            ('attendance_threshold', '75', 'Minimum attendance %'),
            ('marks_threshold', '60', 'Minimum marks threshold'),
            ('assignment_threshold', '70', 'Minimum assignment %'),
            ('gemini_api_key', '', 'Gemini AI API Key'),
            ('smtp_server', 'smtp.gmail.com', 'SMTP Server'),
            ('smtp_port', '587', 'SMTP Port'),
            ('smtp_username', '', 'SMTP User'),
            ('smtp_password', '', 'SMTP Password'),
            ('sender_email', 'alerts@college.edu', 'Sender Email'),
            ('auto_alert_at_risk', '1', 'Automatically send email alert when student is At Risk'),
            ('enable_parent_sms_alerts', '1', 'Dispatch parent SMS/WhatsApp alerts alongside email warnings'),
            ('cc_parent_email', '1', 'Copy parent email on academic risk advisory emails'),
            ('twilio_account_sid', '', 'Twilio Account SID for Parent SMS & WhatsApp alerts'),
            ('twilio_auth_token', '', 'Twilio Auth Token for Parent SMS & WhatsApp alerts'),
            ('twilio_from_number', '', 'Twilio SMS Sender Phone Number'),
            ('twilio_whatsapp_number', '', 'Twilio WhatsApp Sender Number'),
            ('alert_webhook_url', '', 'Optional Webhook URL for SMS/WhatsApp gateway'),
            ('sms_alert_template', 'EduSense Alert: {student_name} ({student_id}) is {status}. Att: {attendance}%, Internal: {internal_marks}/40 (IAT1: {iat1}/50, IAT2: {iat2}/50, MCQ: {mcq}/20). Please contact {department} Faculty Advisor.', 'Default SMS/WhatsApp message template for parents'),
            ('alert_email_subject', '[CRITICAL AT-RISK ALERT] Immediate Academic Intervention Required — {student_name} ({student_id})', 'Default Subject Template for At-Risk Alerts'),
            ('alert_email_template', 'Dear {student_name},\n\nThis is an automated academic advisory notice from EduSense Academic Intelligence System.\n\nACADEMIC STATUS EVALUATION:\n------------------------------------------\nStudent ID   : {student_id}\nStudent Name : {student_name}\nDepartment   : {department}\nAttendance   : {attendance}%\nMarks Avg    : {marks}/100\nRisk Standing: {status}\n\nIDENTIFIED CONCERNS & DEFICITS:\n{reasons}\n\nMANDATORY ACTION REQUIRED:\n  • {recommendation}\n  • Schedule an advising review with your Department Faculty Advisor within 48 hours.\n  • Attend remedial problem-solving sessions and submit all outstanding assignments.\n\nEduSense Academic Monitoring Cell\nDepartment of {department}', 'Default Email Body Template for At-Risk Alerts')
        ]
        cur.executemany("INSERT OR IGNORE INTO settings (setting_key, setting_value, description) VALUES (?, ?, ?)", defaults)

        # Seed default staffs
        cur.execute("SELECT COUNT(*) FROM staffs")
        if cur.fetchone()[0] == 0:
            cur.execute("""
                INSERT INTO staffs (name, designation, department, email, phone, role)
                VALUES ('G. Alisha Evangeline', 'Assistant Professor', 'Artificial Intelligence & Data Science', 'alisha@college.edu', '+91 94441 23456', 'Head Faculty Advisor')
            """)
            cur.execute("""
                INSERT INTO staffs (name, designation, department, email, phone, role)
                VALUES ('Dr. S. Ramesh', 'Professor & HOD', 'Computer Science & Engineering', 'ramesh@college.edu', '+91 94442 34567', 'HOD & Chief Mentor')
            """)

        # Seed default departments
        cur.execute("SELECT COUNT(*) FROM departments")
        if cur.fetchone()[0] == 0:
            cur.execute("INSERT INTO departments (name, code, hod, email) VALUES ('Artificial Intelligence & Data Science', 'AI&DS', 'Dr. G. Evangeline', 'aids@college.edu')")
            cur.execute("INSERT INTO departments (name, code, hod, email) VALUES ('Computer Science & Engineering', 'CSE', 'Dr. S. Ramesh', 'cse@college.edu')")

        # Seed default academic years
        cur.execute("SELECT COUNT(*) FROM academic_years")
        if cur.fetchone()[0] == 0:
            cur.execute("INSERT INTO academic_years (year_name, batch, is_active) VALUES ('III Year (2023 - 2027)', '2023-2027', 1)")
            cur.execute("INSERT INTO academic_years (year_name, batch, is_active) VALUES ('I Year (2026 - 2030)', '2026-2030', 1)")

        conn.commit()

    def _ensure_columns(self):
        alert_cols = [
            ('parent_phone', "TEXT DEFAULT ''", "VARCHAR(30) DEFAULT ''"),
            ('channel', "TEXT DEFAULT 'Email'", "VARCHAR(30) DEFAULT 'Email'"),
            ('alert_type', "TEXT DEFAULT 'Academic Risk Warning'", "VARCHAR(50) DEFAULT 'Academic Risk Warning'"),
            ('risk_status', "TEXT DEFAULT 'At Risk'", "VARCHAR(20) DEFAULT 'At Risk'"),
            ('sent_status', "TEXT DEFAULT 'Sent'", "VARCHAR(20) DEFAULT 'Sent'"),
        ]
        try:
            conn = self.get_connection()
            if self.engine == 'sqlite':
                cur = conn.cursor()
                cur.execute("PRAGMA table_info(alert_logs)")
                existing = {c[1] for c in cur.fetchall()}
                for col_name, sqlite_def, _ in alert_cols:
                    if existing and col_name not in existing:
                        cur.execute(f"ALTER TABLE alert_logs ADD COLUMN {col_name} {sqlite_def}")
                conn.commit()
            else:
                with conn.cursor() as cursor:
                    for col_name, _, mysql_def in alert_cols:
                        cursor.execute(
                            """
                            SELECT count(*) as cnt FROM information_schema.COLUMNS
                            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'alert_logs' AND COLUMN_NAME = %s
                            """,
                            (Config.MYSQL_DATABASE, col_name),
                        )
                        res = cursor.fetchone()
                        if res and (res.get('cnt') == 0 or res.get('count(*)') == 0):
                            cursor.execute(f"ALTER TABLE alert_logs ADD COLUMN `{col_name}` {mysql_def}")
                conn.close()
        except Exception as e:
            logger.debug(f"Ensure alert_logs columns note: {e}")

    def init_db(self, retries=15, delay=2):
        self._ensure_columns()
        for i in range(retries):
            try:
                if (self.configured_engine == 'mysql' or self.engine == 'mysql') and HAS_PYMYSQL:
                    conn = pymysql.connect(
                        host=Config.MYSQL_HOST,
                        port=int(Config.MYSQL_PORT),
                        user=Config.MYSQL_USER,
                        password=Config.MYSQL_PASSWORD,
                        database=Config.MYSQL_DATABASE,
                        cursorclass=pymysql.cursors.DictCursor,
                        autocommit=True,
                        connect_timeout=3
                    )
                    conn.close()
                    self.engine = 'mysql'
                    logger.info("[Staff DB] Initialized MySQL connection successfully.")
                    return True
                else:
                    conn = self.get_connection()
                    logger.info("[Staff DB] Initialized connection successfully.")
                    return True
            except Exception as e:
                logger.warning(f"[Staff DB] Attempt {i+1}/{retries} failed: {e}")
                time.sleep(delay)
        return False

    def _execute(self, query: str, params: tuple = (), fetch_one=False, fetch_all=False):
        conn = self.get_connection()
        try:
            # Handle placeholder difference if using SQLite vs MySQL
            if self.engine == 'sqlite':
                sqlite_query = query.replace('%s', '?')
                # Replace ON DUPLICATE KEY UPDATE with INSERT OR REPLACE where applicable
                if "ON DUPLICATE KEY UPDATE" in sqlite_query:
                    # Generic upsert transformation for settings
                    sqlite_query = sqlite_query.replace("INSERT INTO settings (setting_key, setting_value)", "INSERT OR REPLACE INTO settings (setting_key, setting_value)")
                    sqlite_query = sqlite_query.split("ON DUPLICATE KEY UPDATE")[0].strip()
                cursor = conn.cursor()
                cursor.execute(sqlite_query, params)
                conn.commit()
                if fetch_one:
                    row = cursor.fetchone()
                    return dict(row) if row else None
                if fetch_all:
                    rows = cursor.fetchall()
                    return [dict(r) for r in rows]
                return cursor.lastrowid
            else:
                with conn.cursor() as cursor:
                    cursor.execute(query, params)
                    if fetch_one:
                        return cursor.fetchone()
                    if fetch_all:
                        return cursor.fetchall()
                    return cursor.lastrowid
        finally:
            if self.engine == 'mysql':
                conn.close()

    # --- Settings ---
    def get_settings(self) -> Dict[str, str]:
        sql = "SELECT setting_key, setting_value FROM settings"
        rows = self._execute(sql, fetch_all=True) or []
        return {r['setting_key']: r['setting_value'] for r in rows}

    def save_setting(self, key: str, value: Any, description: Optional[str] = None):
        if self.engine == 'sqlite':
            sql = "INSERT OR REPLACE INTO settings (setting_key, setting_value, description) VALUES (%s, %s, %s)"
        else:
            sql = """
                INSERT INTO settings (setting_key, setting_value, description)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value), description = COALESCE(VALUES(description), description)
            """
        self._execute(sql, (key, str(value), description or ''))

    # --- Staff Operations ---
    def get_staffs(self) -> List[Dict[str, Any]]:
        sql = "SELECT id, name, designation, department, email, phone, role, is_active, created_at FROM staffs ORDER BY id DESC"
        return self._execute(sql, fetch_all=True) or []

    def get_staff_by_id(self, staff_id: int) -> Optional[Dict[str, Any]]:
        sql = "SELECT id, name, designation, department, email, phone, role, is_active FROM staffs WHERE id = %s"
        return self._execute(sql, (staff_id,), fetch_one=True)

    def add_staff(self, name: str, designation: str, department: str, email: str, phone: str = '', role: str = 'Faculty Advisor'):
        sql = "INSERT INTO staffs (name, designation, department, email, phone, role) VALUES (%s, %s, %s, %s, %s, %s)"
        return self._execute(sql, (name, designation, department, email, phone, role))

    def update_staff(self, staff_id: int, name: str, designation: str, department: str, email: str, phone: str = '', role: str = 'Faculty Advisor', is_active: int = 1):
        sql = """
            UPDATE staffs
            SET name = %s, designation = %s, department = %s, email = %s, phone = %s, role = %s, is_active = %s
            WHERE id = %s
        """
        return self._execute(sql, (name, designation, department, email, phone, role, int(is_active), int(staff_id)))

    def delete_staff(self, staff_id: int):
        sql = "DELETE FROM staffs WHERE id = %s"
        self._execute(sql, (staff_id,))

    # --- Departments ---
    def get_departments(self) -> List[Dict[str, Any]]:
        sql = "SELECT id, name, code, hod, email, created_at FROM departments ORDER BY id ASC"
        return self._execute(sql, fetch_all=True) or []

    def add_department(self, name: str, code: str, hod: str, email: str = ''):
        sql = "INSERT INTO departments (name, code, hod, email) VALUES (%s, %s, %s, %s)"
        return self._execute(sql, (name, code, hod, email))

    def update_department(self, dept_id: int, name: str, code: str, hod: str, email: str = ''):
        sql = "UPDATE departments SET name = %s, code = %s, hod = %s, email = %s WHERE id = %s"
        return self._execute(sql, (name, code, hod, email, int(dept_id)))

    def delete_department(self, dept_id: int):
        sql = "DELETE FROM departments WHERE id = %s"
        self._execute(sql, (dept_id,))

    # --- Academic Years ---
    def get_academic_years(self) -> List[Dict[str, Any]]:
        sql = "SELECT id, year_name, batch, is_active, created_at FROM academic_years ORDER BY id DESC"
        return self._execute(sql, fetch_all=True) or []

    def add_academic_year(self, year_name: str, batch: str, is_active: int = 1):
        sql = "INSERT INTO academic_years (year_name, batch, is_active) VALUES (%s, %s, %s)"
        return self._execute(sql, (year_name, batch, is_active))

    def update_academic_year(self, year_id: int, year_name: str, batch: str, is_active: int = 1):
        sql = "UPDATE academic_years SET year_name = %s, batch = %s, is_active = %s WHERE id = %s"
        return self._execute(sql, (year_name, batch, int(is_active), int(year_id)))

    def delete_academic_year(self, year_id: int):
        sql = "DELETE FROM academic_years WHERE id = %s"
        self._execute(sql, (year_id,))

    # --- Mentorship ---
    def assign_mentor(self, staff_id: int, student_id: str, academic_year: str = '2026-2030', notes: str = ''):
        if self.engine == 'sqlite':
            sql = """
                INSERT OR REPLACE INTO staff_student_mentorship (staff_id, student_id, academic_year, notes, status)
                VALUES (%s, %s, %s, %s, 'Active')
            """
        else:
            sql = """
                INSERT INTO staff_student_mentorship (staff_id, student_id, academic_year, notes, status)
                VALUES (%s, %s, %s, %s, 'Active')
                ON DUPLICATE KEY UPDATE notes = VALUES(notes), status = VALUES(status)
            """
        return self._execute(sql, (staff_id, student_id, academic_year, notes))

    def get_mentorships(self) -> List[Dict[str, Any]]:
        sql = """
            SELECT m.id, m.staff_id, s.name as staff_name, s.department as staff_dept,
                   m.student_id, m.academic_year, m.notes, m.status, m.assigned_at
            FROM staff_student_mentorship m
            LEFT JOIN staffs s ON m.staff_id = s.id
            ORDER BY m.assigned_at DESC
        """
        return self._execute(sql, fetch_all=True) or []

    # --- Alerts & Audit Logs ---
    def log_alert(self, student_id: str, email: str, message: str, alert_type: str = 'Academic Risk Warning',
                  risk_status: str = 'At Risk', parent_phone: str = '', channel: str = 'Email', sent_status: str = 'Sent'):
        sql = """
            INSERT INTO alert_logs (student_id, email, parent_phone, channel, alert_type, risk_status, message, sent_status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        return self._execute(sql, (student_id, email or '', parent_phone or '', channel or 'Email', alert_type, risk_status, message, sent_status))

    def get_alert_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        sql = "SELECT id, student_id, email, parent_phone, channel, alert_type, risk_status, message, sent_status, sent_at FROM alert_logs ORDER BY sent_at DESC LIMIT %s"
        return self._execute(sql, (int(limit),), fetch_all=True) or []

    def log_audit(self, staff_email: str, action: str, entity_type: str, entity_id: Optional[str] = None, details: Optional[str] = None):
        sql = "INSERT INTO staff_audit_logs (staff_email, action, entity_type, entity_id, details) VALUES (%s, %s, %s, %s, %s)"
        return self._execute(sql, (staff_email, action, entity_type, entity_id, details))

    def get_audit_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        sql = "SELECT id, staff_email, action, entity_type, entity_id, details, created_at FROM staff_audit_logs ORDER BY created_at DESC LIMIT %s"
        return self._execute(sql, (int(limit),), fetch_all=True) or []

staff_db = StaffDatabase()
