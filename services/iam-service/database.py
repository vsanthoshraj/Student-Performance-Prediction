"""
IAM Database Access Layer for EduSense Microservices Architecture.
Supports MySQL 8.0 in production and SQLite for offline development and testing.
Provides secure password hashing (PBKDF2/Werkzeug) with backward-compatible legacy fallback,
user registration, and service account authentication.
"""

import os
import time
import sqlite3
import logging
from typing import Dict, List, Tuple, Optional, Any
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config

logger = logging.getLogger('edusense.iam_db')

try:
    import pymysql
    import pymysql.cursors
    HAS_PYMYSQL = True
except ImportError:
    HAS_PYMYSQL = False

class IAMDatabase:
    def __init__(self, db_engine: Optional[str] = None):
        self.configured_engine = db_engine or os.environ.get('IAM_DB_ENGINE', getattr(Config, 'IAM_DB_ENGINE', 'mysql'))
        self.engine = self.configured_engine
        self.sqlite_path = os.environ.get('IAM_SQLITE_PATH', ':memory:')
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
                logger.warning(f"Could not connect to MySQL iam_db ({e}). Falling back to SQLite.")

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
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'student',
                student_id TEXT DEFAULT NULL,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS service_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                service_name TEXT UNIQUE NOT NULL,
                api_key TEXT UNIQUE NOT NULL,
                secret_key TEXT NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS active_tokens (
                token_id TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                role TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # Seed default accounts
        cur.execute("SELECT COUNT(*) FROM users")
        if cur.fetchone()[0] == 0:
            default_users = [
                ('admin', generate_password_hash('admin123'), 'staff', None, 'System Administrator', 'admin@college.edu'),
                ('staff', generate_password_hash('staff123'), 'staff', None, 'Faculty Mentor', 'staff@college.edu'),
                ('staff@college.edu', generate_password_hash('staff123'), 'staff', None, 'G. Alisha Evangeline, AP/ADS', 'alisha@college.edu'),
                ('faculty', generate_password_hash('faculty123'), 'staff', None, 'Faculty In-Charge', 'faculty@college.edu')
            ]
            cur.executemany("INSERT INTO users (username, password, role, student_id, name, email) VALUES (?, ?, ?, ?, ?, ?)", default_users)

        cur.execute("SELECT COUNT(*) FROM service_accounts")
        if cur.fetchone()[0] == 0:
            default_services = [
                ('staff_backend', 'srv_staff_key_998877', 'sec_staff_secret_998877', 'Staff Backend Service'),
                ('student_backend', 'srv_student_key_112233', 'sec_student_secret_112233', 'Student Backend Service'),
                ('staff_frontend', 'srv_staff_ui_445566', 'sec_staff_ui_secret_445566', 'Staff Frontend Web Service'),
                ('student_frontend', 'srv_student_ui_778899', 'sec_student_ui_secret_778899', 'Student Frontend Web Service')
            ]
            cur.executemany("INSERT INTO service_accounts (service_name, api_key, secret_key, description) VALUES (?, ?, ?, ?)", default_services)

        # Seed default student accounts with Roll Number as Username and DOB as Password
        cur.execute("SELECT COUNT(*) FROM users WHERE role = 'student'")
        if cur.fetchone()[0] == 0:
            default_students = [
                ('21ad001', generate_password_hash('15052005'), 'student', '21ad001', 'Aarav Sharma', 'aarav.sharma@jacsi.edu.in'),
                ('21ad002', generate_password_hash('22082005'), 'student', '21ad002', 'Bhavya Nair', 'bhavya.nair@jacsi.edu.in'),
                ('21ad003', generate_password_hash('10122004'), 'student', '21ad003', 'Chandran R', 'chandran.r@jacsi.edu.in'),
                ('21ad004', generate_password_hash('05032005'), 'student', '21ad004', 'Divya Prakash', 'divya.p@jacsi.edu.in'),
                ('21ad005', generate_password_hash('18112004'), 'student', '21ad005', 'Eshwar V', 'eshwar.v@jacsi.edu.in'),
                ('951323243001', generate_password_hash('15052005'), 'student', '951323243001', 'Aarav Sharma', 'aarav.sharma@jacsi.edu.in'),
                ('951323243002', generate_password_hash('22082005'), 'student', '951323243002', 'Bhavya Nair', 'bhavya.nair@jacsi.edu.in'),
                ('951323243003', generate_password_hash('10122004'), 'student', '951323243003', 'Chandran R', 'chandran.r@jacsi.edu.in'),
                ('951323243004', generate_password_hash('05032005'), 'student', '951323243004', 'Divya Prakash', 'divya.p@jacsi.edu.in'),
                ('951323243005', generate_password_hash('18112004'), 'student', '951323243005', 'Eshwar V', 'eshwar.v@jacsi.edu.in')
            ]
            cur.executemany("INSERT INTO users (username, password, role, student_id, name, email) VALUES (?, ?, ?, ?, ?, ?)", default_students)

        conn.commit()

    def init_db(self, retries=15, delay=2):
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
                    logger.info("[IAM DB] MySQL connection established.")
                    return True
                else:
                    conn = self.get_connection()
                    logger.info("[IAM DB] Connection established.")
                    return True
            except Exception as e:
                logger.warning(f"[IAM DB] Attempt {i+1}/{retries} failed: {e}")
                time.sleep(delay)
        return False

    def _date_variants(self, val: str) -> set:
        """Generate normalized date representations if val looks like a date."""
        import re
        s = str(val).strip()
        variants = {s}
        digits = re.sub(r'[^0-9]', '', s)
        if len(digits) == 8:
            variants.add(digits)
            try:
                d1, m1, y1 = int(digits[:2]), int(digits[2:4]), int(digits[4:])
                if 1 <= d1 <= 31 and 1 <= m1 <= 12 and 1900 <= y1 <= 2099:
                    variants.update([
                        f"{d1:02d}-{m1:02d}-{y1:04d}",
                        f"{d1:02d}/{m1:02d}/{y1:04d}",
                        f"{y1:04d}-{m1:02d}-{d1:02d}",
                        f"{d1:02d}{m1:02d}{y1:04d}",
                        f"{y1:04d}{m1:02d}{d1:02d}"
                    ])
            except (ValueError, TypeError):
                pass
            try:
                y2, m2, d2 = int(digits[:4]), int(digits[4:6]), int(digits[6:])
                if 1900 <= y2 <= 2099 and 1 <= m2 <= 12 and 1 <= d2 <= 31:
                    variants.update([
                        f"{d2:02d}-{m2:02d}-{y2:04d}",
                        f"{d2:02d}/{m2:02d}/{y2:04d}",
                        f"{y2:04d}-{m2:02d}-{d2:02d}",
                        f"{d2:02d}{m2:02d}{y2:04d}",
                        f"{y2:04d}{m2:02d}{d2:02d}"
                    ])
            except (ValueError, TypeError):
                pass
        for sep in ['-', '/', '.']:
            parts = s.split(sep)
            if len(parts) == 3:
                try:
                    if len(parts[0]) == 4: # YYYY-MM-DD
                        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
                    else: # DD-MM-YYYY
                        d, m, y = int(parts[0]), int(parts[1]), int(parts[2])
                    if 1900 <= y <= 2099 and 1 <= m <= 12 and 1 <= d <= 31:
                        variants.update([
                            f"{d:02d}-{m:02d}-{y:04d}",
                            f"{d:02d}/{m:02d}/{y:04d}",
                            f"{y:04d}-{m:02d}-{d:02d}",
                            f"{d:02d}{m:02d}{y:04d}",
                            f"{y:04d}{m:02d}{d:02d}"
                        ])
                except (ValueError, TypeError):
                    pass
        return variants

    def _verify_password(self, stored_password: str, entered_password: str) -> bool:
        if not stored_password or not entered_password:
            return False
        # Direct check against Werkzeug/pbkdf2/scrypt hash
        if stored_password.startswith(('pbkdf2:', 'scrypt:', 'argon2:')):
            if check_password_hash(stored_password, entered_password):
                return True
        elif stored_password == entered_password:
            return True

        # Check date variants for DOB matching
        variants = self._date_variants(entered_password)
        for v in variants:
            if stored_password.startswith(('pbkdf2:', 'scrypt:', 'argon2:')):
                if check_password_hash(stored_password, v):
                    return True
            elif stored_password == v:
                return True

        return False

    def authenticate_user(self, username: str, password: Optional[str] = None, expected_role: str = 'staff') -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        try:
            if self.engine == 'sqlite':
                cur = conn.cursor()
                # 1. Match with role
                sql = "SELECT id, username, password, role, student_id, name, email, is_active FROM users WHERE (username = ? OR email = ? OR student_id = ?) AND role = ? AND is_active = 1"
                cur.execute(sql, (username, username, username, expected_role))
                user = cur.fetchone()
                if user:
                    u_dict = dict(user)
                    if not password or self._verify_password(u_dict['password'], password):
                        return u_dict

                # 2. Match without strict role
                sql_any = "SELECT id, username, password, role, student_id, name, email, is_active FROM users WHERE (username = ? OR email = ? OR student_id = ?) AND is_active = 1"
                cur.execute(sql_any, (username, username, username))
                user_any = cur.fetchone()
                if user_any:
                    u_dict = dict(user_any)
                    if not password or self._verify_password(u_dict['password'], password):
                        return u_dict
                return None
            else:
                with conn.cursor() as cursor:
                    sql = "SELECT id, username, password, role, student_id, name, email, is_active FROM users WHERE (username = %s OR email = %s OR student_id = %s) AND role = %s AND is_active = 1"
                    cursor.execute(sql, (username, username, username, expected_role))
                    user = cursor.fetchone()
                    if user and (not password or self._verify_password(user['password'], password)):
                        return user

                    sql_any = "SELECT id, username, password, role, student_id, name, email, is_active FROM users WHERE (username = %s OR email = %s OR student_id = %s) AND is_active = 1"
                    cursor.execute(sql_any, (username, username, username))
                    user_any = cursor.fetchone()
                    if user_any and (not password or self._verify_password(user_any['password'], password)):
                        return user_any
                    return None
        finally:
            if self.engine == 'mysql':
                conn.close()

    def register_user(self, username: str, password: str, role: str, name: str, email: str, student_id: Optional[str] = None) -> bool:
        hashed_password = generate_password_hash(password)
        conn = self.get_connection()
        try:
            if self.engine == 'sqlite':
                cur = conn.cursor()
                sql = """
                    INSERT OR REPLACE INTO users (username, password, role, student_id, name, email, is_active)
                    VALUES (?, ?, ?, ?, ?, ?, 1)
                """
                cur.execute(sql, (username, hashed_password, role, student_id or username, name, email))
                conn.commit()
                return True
            else:
                with conn.cursor() as cursor:
                    sql = """
                        INSERT INTO users (username, password, role, student_id, name, email, is_active)
                        VALUES (%s, %s, %s, %s, %s, %s, 1)
                        ON DUPLICATE KEY UPDATE name = VALUES(name), email = VALUES(email), password = VALUES(password), student_id = VALUES(student_id)
                    """
                    cursor.execute(sql, (username, hashed_password, role, student_id or username, name, email))
                return True
        except Exception as e:
            logger.error(f"Register user failed: {e}")
            return False
        finally:
            if self.engine == 'mysql':
                conn.close()

    def get_student_users(self) -> List[Dict[str, Any]]:
        """Retrieve all student IAM accounts with security sanitized fields."""
        conn = self.get_connection()
        try:
            sql = """
                SELECT id, username, student_id, name, email, role, is_active, created_at, updated_at
                FROM users
                WHERE role = 'student'
                ORDER BY username ASC
            """
            if self.engine == 'sqlite':
                cur = conn.cursor()
                cur.execute(sql)
                rows = cur.fetchall()
                return [dict(r) for r in rows]
            else:
                with conn.cursor() as cursor:
                    cursor.execute(sql)
                    return cursor.fetchall() or []
        finally:
            if self.engine == 'mysql':
                conn.close()

    def get_user_by_student_id(self, student_id: str) -> Optional[Dict[str, Any]]:
        """Fetch user record by student_id or username."""
        conn = self.get_connection()
        try:
            sql = "SELECT id, username, student_id, name, email, role, is_active, created_at, updated_at FROM users WHERE student_id = ? OR username = ?"
            if self.engine == 'sqlite':
                cur = conn.cursor()
                cur.execute(sql, (student_id, student_id))
                row = cur.fetchone()
                return dict(row) if row else None
            else:
                with conn.cursor() as cursor:
                    cursor.execute(sql.replace('?', '%s'), (student_id, student_id))
                    return cursor.fetchone()
        finally:
            if self.engine == 'mysql':
                conn.close()

    def update_user_password(self, identifier: str, new_password: str) -> bool:
        """Update password hash for a user by username or student_id."""
        if not new_password:
            return False
        hashed = generate_password_hash(new_password)
        conn = self.get_connection()
        try:
            if self.engine == 'sqlite':
                cur = conn.cursor()
                cur.execute(
                    "UPDATE users SET password = ?, updated_at = CURRENT_TIMESTAMP WHERE username = ? OR student_id = ?",
                    (hashed, identifier, identifier)
                )
                conn.commit()
                return cur.rowcount > 0
            else:
                with conn.cursor() as cursor:
                    cursor.execute(
                        "UPDATE users SET password = %s, updated_at = CURRENT_TIMESTAMP WHERE username = %s OR student_id = %s",
                        (hashed, identifier, identifier)
                    )
                    return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Error updating user password for {identifier}: {e}")
            return False
        finally:
            if self.engine == 'mysql':
                conn.close()

    def toggle_user_active_status(self, identifier: str, is_active: Optional[int] = None) -> Tuple[bool, int]:
        """Toggle or set active status (1: Active, 0: Suspended) for a user."""
        conn = self.get_connection()
        try:
            if self.engine == 'sqlite':
                cur = conn.cursor()
                if is_active is None:
                    cur.execute("SELECT is_active FROM users WHERE username = ? OR student_id = ?", (identifier, identifier))
                    row = cur.fetchone()
                    if not row:
                        return False, 0
                    current_status = row[0] if isinstance(row, (tuple, list)) else row['is_active']
                    new_status = 0 if current_status == 1 else 1
                else:
                    new_status = 1 if is_active else 0

                cur.execute(
                    "UPDATE users SET is_active = ?, updated_at = CURRENT_TIMESTAMP WHERE username = ? OR student_id = ?",
                    (new_status, identifier, identifier)
                )
                conn.commit()
                return True, new_status
            else:
                with conn.cursor() as cursor:
                    if is_active is None:
                        cursor.execute("SELECT is_active FROM users WHERE username = %s OR student_id = %s", (identifier, identifier))
                        row = cursor.fetchone()
                        if not row:
                            return False, 0
                        current_status = row['is_active']
                        new_status = 0 if current_status == 1 else 1
                    else:
                        new_status = 1 if is_active else 0

                    cursor.execute(
                        "UPDATE users SET is_active = %s, updated_at = CURRENT_TIMESTAMP WHERE username = %s OR student_id = %s",
                        (new_status, identifier, identifier)
                    )
                    return True, new_status
        except Exception as e:
            logger.error(f"Error toggling active status for {identifier}: {e}")
            return False, 0
        finally:
            if self.engine == 'mysql':
                conn.close()

    def delete_user_by_student_id(self, student_id: str) -> bool:
        """Delete student account from IAM DB."""
        conn = self.get_connection()
        try:
            if self.engine == 'sqlite':
                cur = conn.cursor()
                cur.execute("DELETE FROM users WHERE (student_id = ? OR username = ?) AND role = 'student'", (student_id, student_id))
                conn.commit()
                return True
            else:
                with conn.cursor() as cursor:
                    cursor.execute("DELETE FROM users WHERE (student_id = %s OR username = %s) AND role = 'student'", (student_id, student_id))
                    return True
        except Exception as e:
            logger.error(f"Error deleting user {student_id}: {e}")
            return False
        finally:
            if self.engine == 'mysql':
                conn.close()

    def bulk_sync_students(self, students_list: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Bulk provision or update student credentials in IAM DB with Roll No as Username and DOB as Password."""
        created, updated = 0, 0
        for s in students_list:
            s_id = str(s.get('Student ID') or s.get('student_id') or s.get('roll_no', '')).strip()
            name = str(s.get('Name') or s.get('name', '')).strip() or f"Student {s_id}"
            email = str(s.get('Email') or s.get('email', '')).strip() or f"{s_id}@jacsi.edu.in"
            dob = str(s.get('DOB') or s.get('dob', '')).strip()
            password = str(s.get('password', '')).strip() or dob or s_id

            if not s_id:
                continue

            existing = self.get_user_by_student_id(s_id)
            if existing:
                # Update details and password if DOB provided
                if dob:
                    self.update_user_password(s_id, password)
                updated += 1
            else:
                self.register_user(
                    username=s_id,
                    password=password,
                    role='student',
                    name=name,
                    email=email,
                    student_id=s_id
                )
                created += 1

        return {'total': len(students_list), 'created': created, 'updated': updated}

    def validate_service_account(self, api_key: str, secret_key: str) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        try:
            if self.engine == 'sqlite':
                cur = conn.cursor()
                sql = "SELECT id, service_name, description FROM service_accounts WHERE api_key = ? AND secret_key = ?"
                cur.execute(sql, (api_key, secret_key))
                row = cur.fetchone()
                return dict(row) if row else None
            else:
                with conn.cursor() as cursor:
                    sql = "SELECT id, service_name, description FROM service_accounts WHERE api_key = %s AND secret_key = %s"
                    cursor.execute(sql, (api_key, secret_key))
                    return cursor.fetchone()
        finally:
            if self.engine == 'mysql':
                conn.close()

iam_db = IAMDatabase()

