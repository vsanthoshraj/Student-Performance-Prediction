"""
Student Database Access Layer for EduSense Microservices Architecture.
Supports MySQL 8.0 in production and SQLite for offline development and testing.
Provides complete data access for Student profiles, Semester 1-8 marks, SGPA/CGPA summaries,
and advising action plans.
"""

import os
import time
import sqlite3
import logging
from typing import Dict, List, Optional, Any
from config import Config

logger = logging.getLogger('edusense.student_db')

try:
    import pymysql
    import pymysql.cursors
    HAS_PYMYSQL = True
except ImportError:
    HAS_PYMYSQL = False

class StudentDatabase:
    def __init__(self, db_engine: Optional[str] = None):
        self.configured_engine = db_engine or os.environ.get('STUDENT_DB_ENGINE', getattr(Config, 'STUDENT_DB_ENGINE', 'mysql'))
        self.engine = self.configured_engine
        self.sqlite_path = os.environ.get('STUDENT_SQLITE_PATH', ':memory:')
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
                logger.warning(f"Could not connect to MySQL student_db ({e}). Falling back to SQLite.")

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
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                dob TEXT DEFAULT '',
                email TEXT UNIQUE NOT NULL,
                department TEXT NOT NULL,
                year TEXT NOT NULL,
                batch TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                parent_phone TEXT DEFAULT '',
                parent_email TEXT DEFAULT '',
                attendance REAL DEFAULT 0.0,
                marks REAL DEFAULT 0.0,
                assignment REAL DEFAULT 0.0,
                iat1 REAL DEFAULT 0.0,
                iat2 REAL DEFAULT 0.0,
                mcq REAL DEFAULT 0.0,
                internal_marks REAL DEFAULT 0.0,
                cgpa REAL DEFAULT 0.0,
                status TEXT DEFAULT 'Good',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS student_sem_marks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                sem_no INTEGER NOT NULL,
                subject_code TEXT NOT NULL,
                subject_name TEXT NOT NULL,
                iat1 REAL DEFAULT 0.0,
                iat2 REAL DEFAULT 0.0,
                mcq REAL DEFAULT 0.0,
                assignment REAL DEFAULT 0.0,
                internal_marks REAL DEFAULT 0.0,
                external_marks REAL DEFAULT 0.0,
                total_marks REAL DEFAULT 0.0,
                grade TEXT DEFAULT 'P',
                grade_points INTEGER DEFAULT 0,
                attendance REAL DEFAULT 0.0,
                credits INTEGER DEFAULT 3,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (student_id, sem_no, subject_code)
            );
            CREATE TABLE IF NOT EXISTS student_sem_summary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                sem_no INTEGER NOT NULL,
                total_credits INTEGER DEFAULT 20,
                earned_credits INTEGER DEFAULT 20,
                total_marks REAL DEFAULT 0.0,
                avg_marks REAL DEFAULT 0.0,
                sgpa REAL DEFAULT 0.0,
                attendance REAL DEFAULT 0.0,
                arrear_count INTEGER DEFAULT 0,
                status TEXT DEFAULT 'Pass',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (student_id, sem_no)
            );
            CREATE TABLE IF NOT EXISTS student_advising_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                advised_by_staff_id INTEGER,
                advising_notes TEXT NOT NULL,
                action_plan TEXT,
                target_date TEXT,
                status TEXT DEFAULT 'Open',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # Seed default students if empty
        cur.execute("SELECT COUNT(*) FROM students")
        if cur.fetchone()[0] == 0:
            default_students = [
                ('951323243001', 'Aarav Sharma', '15-05-2005', 'aarav.sharma@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43001', '+91 94430 11001', 'parent.aarav@gmail.com', 92.5, 88.0, 90.0, 44.0, 45.0, 18.0, 35.8, 8.85, 'Good'),
                ('951323243002', 'Bhavya Nair', '22-08-2005', 'bhavya.nair@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43002', '+91 94430 11002', 'parent.bhavya@gmail.com', 86.0, 79.5, 85.0, 40.0, 41.0, 16.0, 32.7, 8.10, 'Good'),
                ('951323243003', 'Chandran R', '10-12-2004', 'chandran.r@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43003', '+91 94430 11003', 'parent.chandran@gmail.com', 71.0, 58.0, 65.0, 28.0, 29.0, 12.0, 23.7, 6.40, 'Warning'),
                ('951323243004', 'Divya Prakash', '05-03-2005', 'divya.p@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43004', '+91 94430 11004', 'parent.divya@gmail.com', 96.0, 94.0, 95.0, 48.0, 47.0, 19.0, 38.0, 9.45, 'Good'),
                ('951323243005', 'Eshwar V', '18-11-2004', 'eshwar.v@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43005', '+91 94430 11005', 'parent.eshwar@gmail.com', 54.0, 42.0, 48.0, 18.0, 16.0, 8.0, 15.2, 5.10, 'At Risk'),
                ('21ad001', 'Aarav Sharma', '15-05-2005', '21ad001@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43001', '+91 94430 11001', 'parent.aarav@gmail.com', 92.5, 88.0, 90.0, 44.0, 45.0, 18.0, 35.8, 8.85, 'Good'),
                ('21ad002', 'Bhavya Nair', '22-08-2005', '21ad002@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43002', '+91 94430 11002', 'parent.bhavya@gmail.com', 86.0, 79.5, 85.0, 40.0, 41.0, 16.0, 32.7, 8.10, 'Good'),
                ('21ad003', 'Chandran R', '10-12-2004', '21ad003@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43003', '+91 94430 11003', 'parent.chandran@gmail.com', 71.0, 58.0, 65.0, 28.0, 29.0, 12.0, 23.7, 6.40, 'Warning'),
                ('21ad004', 'Divya Prakash', '05-03-2005', '21ad004@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43004', '+91 94430 11004', 'parent.divya@gmail.com', 96.0, 94.0, 95.0, 48.0, 47.0, 19.0, 38.0, 9.45, 'Good'),
                ('21ad005', 'Eshwar V', '18-11-2004', '21ad005@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43005', '+91 94430 11005', 'parent.eshwar@gmail.com', 54.0, 42.0, 48.0, 18.0, 16.0, 8.0, 15.2, 5.10, 'At Risk')
            ]
            cur.executemany("""
                INSERT OR IGNORE INTO students (
                    student_id, name, dob, email, department, year, batch, phone,
                    parent_phone, parent_email, attendance, marks, assignment,
                    iat1, iat2, mcq, internal_marks, cgpa, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, default_students)

        conn.commit()

    def _ensure_columns(self):
        """Ensure newly added columns exist on pre-existing SQLite or MySQL databases."""
        student_cols = [
            ('dob', "TEXT DEFAULT ''", "VARCHAR(20) DEFAULT ''"),
            ('parent_phone', "TEXT DEFAULT ''", "VARCHAR(30) DEFAULT ''"),
            ('parent_email', "TEXT DEFAULT ''", "VARCHAR(100) DEFAULT ''"),
            ('iat1', "REAL DEFAULT 0.0", "FLOAT DEFAULT 0.0"),
            ('iat2', "REAL DEFAULT 0.0", "FLOAT DEFAULT 0.0"),
            ('mcq', "REAL DEFAULT 0.0", "FLOAT DEFAULT 0.0"),
            ('internal_marks', "REAL DEFAULT 0.0", "FLOAT DEFAULT 0.0"),
        ]
        sem_marks_cols = [
            ('iat1', "REAL DEFAULT 0.0", "FLOAT DEFAULT 0.0"),
            ('iat2', "REAL DEFAULT 0.0", "FLOAT DEFAULT 0.0"),
            ('mcq', "REAL DEFAULT 0.0", "FLOAT DEFAULT 0.0"),
            ('assignment', "REAL DEFAULT 0.0", "FLOAT DEFAULT 0.0"),
        ]
        try:
            conn = self.get_connection()
            if self.engine == 'sqlite':
                cur = conn.cursor()
                for tbl, cols_spec in [('students', student_cols), ('student_sem_marks', sem_marks_cols)]:
                    cur.execute(f"PRAGMA table_info({tbl})")
                    existing = {c[1] for c in cur.fetchall()}
                    for col_name, sqlite_def, _ in cols_spec:
                        if existing and col_name not in existing:
                            cur.execute(f"ALTER TABLE {tbl} ADD COLUMN {col_name} {sqlite_def}")
                conn.commit()
            else:
                with conn.cursor() as cursor:
                    for tbl, cols_spec in [('students', student_cols), ('student_sem_marks', sem_marks_cols)]:
                        for col_name, _, mysql_def in cols_spec:
                            cursor.execute(
                                """
                                SELECT count(*) as cnt FROM information_schema.COLUMNS
                                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s
                                """,
                                (Config.MYSQL_DATABASE, tbl, col_name),
                            )
                            res = cursor.fetchone()
                            if res and (res.get('cnt') == 0 or res.get('count(*)') == 0):
                                cursor.execute(f"ALTER TABLE {tbl} ADD COLUMN `{col_name}` {mysql_def}")
                conn.close()
        except Exception as e:
            logger.debug(f"Ensure columns migration note: {e}")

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
                    logger.info("[Student DB] Initialized MySQL connection successfully.")
                    return True
                else:
                    conn = self.get_connection()
                    logger.info("[Student DB] Initialized connection successfully.")
                    return True
            except Exception as e:
                logger.warning(f"[Student DB] Attempt {i+1}/{retries} failed: {e}")
                time.sleep(delay)
        return False

    def _execute(self, query: str, params: tuple = (), fetch_one=False, fetch_all=False):
        conn = self.get_connection()
        try:
            if self.engine == 'sqlite':
                sqlite_query = query.replace('%s', '?')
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

    def get_students(self) -> List[Dict[str, Any]]:
        sql = """
            SELECT student_id as `Student ID`, name as `Name`, dob as `DOB`, email as `Email`,
                   department as `Department`, year as `Year`, batch as `Batch`,
                   phone as `Phone`, parent_phone as `Parent Phone`, parent_email as `Parent Email`,
                   attendance as `Attendance`, marks as `Marks`,
                   assignment as `Assignment`, iat1 as `IAT 1`, iat2 as `IAT 2`,
                   mcq as `MCQ`, internal_marks as `Internal Marks`,
                   cgpa as `CGPA`, status as `Status`
            FROM students
            ORDER BY student_id ASC
        """
        return self._execute(sql, fetch_all=True) or []

    def _resolve_student_id(self, student_id: str) -> str:
        sid = str(student_id or '').strip()
        if not sid:
            return sid
        check = self._execute("SELECT student_id FROM students WHERE student_id = %s", (sid,), fetch_one=True)
        if check:
            return sid
        alias_map = {
            '951323243001': '21ad001', '21ad001': '951323243001',
            '951323243002': '21ad002', '21ad002': '951323243002',
            '951323243003': '21ad003', '21ad003': '951323243003',
            '951323243004': '21ad004', '21ad004': '951323243004',
            '951323243005': '21ad005', '21ad005': '951323243005'
        }
        alt = alias_map.get(sid.lower())
        if alt:
            check_alt = self._execute("SELECT student_id FROM students WHERE student_id = %s", (alt,), fetch_one=True)
            if check_alt:
                return alt
        return sid

    def get_student_by_id(self, student_id: str) -> Optional[Dict[str, Any]]:
        resolved_id = self._resolve_student_id(student_id)
        sql = """
            SELECT student_id as `Student ID`, name as `Name`, dob as `DOB`, email as `Email`,
                   department as `Department`, year as `Year`, batch as `Batch`,
                   phone as `Phone`, parent_phone as `Parent Phone`, parent_email as `Parent Email`,
                   attendance as `Attendance`, marks as `Marks`,
                   assignment as `Assignment`, iat1 as `IAT 1`, iat2 as `IAT 2`,
                   mcq as `MCQ`, internal_marks as `Internal Marks`,
                   cgpa as `CGPA`, status as `Status`
            FROM students
            WHERE student_id = %s
        """
        return self._execute(sql, (resolved_id,), fetch_one=True)

    def save_students(self, students_list: List[Dict[str, Any]]):
        if not students_list:
            return

        def _row_tuple(s):
            return (
                str(s.get('Student ID', s.get('student_id'))),
                s.get('Name', s.get('name', 'Student')),
                str(s.get('DOB', s.get('dob', ''))),
                s.get('Email', s.get('email', '')),
                s.get('Department', s.get('department', '')),
                s.get('Year', s.get('year', '')),
                s.get('Batch', s.get('batch', '')),
                s.get('Phone', s.get('phone', '')),
                str(s.get('Parent Phone', s.get('parent_phone', '')) or ''),
                str(s.get('Parent Email', s.get('parent_email', '')) or ''),
                float(s.get('Attendance', s.get('attendance', 0.0)) or 0.0),
                float(s.get('Marks', s.get('marks', 0.0)) or 0.0),
                float(s.get('Assignment', s.get('assignment', 0.0)) or 0.0),
                float(s.get('IAT 1', s.get('iat1', 0.0)) or 0.0),
                float(s.get('IAT 2', s.get('iat2', 0.0)) or 0.0),
                float(s.get('MCQ', s.get('mcq', 0.0)) or 0.0),
                float(s.get('Internal Marks', s.get('internal_marks', 0.0)) or 0.0),
                float(s.get('CGPA', s.get('cgpa', 0.0)) or 0.0),
                s.get('Status', s.get('status', 'Good'))
            )

        conn = self.get_connection()
        try:
            params = [_row_tuple(s) for s in students_list]
            if self.engine == 'sqlite':
                sql = """
                    INSERT OR REPLACE INTO students (
                        student_id, name, dob, email, department, year, batch, phone,
                        parent_phone, parent_email, attendance, marks, assignment,
                        iat1, iat2, mcq, internal_marks, cgpa, status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
                cur = conn.cursor()
                cur.executemany(sql, params)
                conn.commit()
            else:
                sql = """
                    INSERT INTO students (
                        student_id, name, dob, email, department, year, batch, phone,
                        parent_phone, parent_email, attendance, marks, assignment,
                        iat1, iat2, mcq, internal_marks, cgpa, status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        name = VALUES(name), dob = VALUES(dob), email = VALUES(email), department = VALUES(department),
                        year = VALUES(year), batch = VALUES(batch), phone = VALUES(phone),
                        parent_phone = VALUES(parent_phone), parent_email = VALUES(parent_email),
                        attendance = VALUES(attendance), marks = VALUES(marks), assignment = VALUES(assignment),
                        iat1 = VALUES(iat1), iat2 = VALUES(iat2), mcq = VALUES(mcq),
                        internal_marks = VALUES(internal_marks),
                        cgpa = VALUES(cgpa), status = VALUES(status)
                """
                with conn.cursor() as cursor:
                    cursor.executemany(sql, params)
        finally:
            if self.engine == 'mysql':
                conn.close()

    def add_single_student(self, student_id: str, name: str, email: str, department: str, year: str, batch: str = '',
                           phone: str = '', attendance: float = 0.0, marks: float = 0.0,
                           assignment: float = 0.0, status: str = 'Good', dob: str = '', cgpa: float = 0.0,
                           parent_phone: str = '', parent_email: str = '',
                           iat1: float = 0.0, iat2: float = 0.0, mcq: float = 0.0, internal_marks: float = 0.0):
        att_val = float(attendance) if attendance is not None else 0.0
        mrk_val = float(marks) if marks is not None else 0.0
        ass_val = float(assignment) if assignment is not None else 0.0
        iat1_val = float(iat1) if iat1 is not None else 0.0
        iat2_val = float(iat2) if iat2 is not None else 0.0
        mcq_val = float(mcq) if mcq is not None else 0.0
        int_val = float(internal_marks) if internal_marks is not None else 0.0
        cgpa_val = float(cgpa) if cgpa is not None else 0.0
        dob_val = str(dob or '').strip()
        p_phone = str(parent_phone or '').strip()
        p_email = str(parent_email or '').strip()
        if self.engine == 'sqlite':
            sql = """
                INSERT OR REPLACE INTO students (
                    student_id, name, dob, email, department, year, batch, phone,
                    parent_phone, parent_email, attendance, marks, assignment,
                    iat1, iat2, mcq, internal_marks, cgpa, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
        else:
            sql = """
                INSERT INTO students (
                    student_id, name, dob, email, department, year, batch, phone,
                    parent_phone, parent_email, attendance, marks, assignment,
                    iat1, iat2, mcq, internal_marks, cgpa, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE name = VALUES(name), dob = VALUES(dob), email = VALUES(email),
                                        department = VALUES(department), year = VALUES(year), batch = VALUES(batch),
                                        phone = VALUES(phone), parent_phone = VALUES(parent_phone), parent_email = VALUES(parent_email),
                                        attendance = VALUES(attendance), marks = VALUES(marks),
                                        assignment = VALUES(assignment), iat1 = VALUES(iat1), iat2 = VALUES(iat2),
                                        mcq = VALUES(mcq), internal_marks = VALUES(internal_marks),
                                        cgpa = VALUES(cgpa), status = VALUES(status)
            """
        self._execute(sql, (
            student_id, name, dob_val, email, department, year, batch, phone,
            p_phone, p_email, att_val, mrk_val, ass_val,
            iat1_val, iat2_val, mcq_val, int_val, cgpa_val, status
        ))

    def update_student(self, student_id: str, name: str, email: str, department: str, year: str,
                       phone: str = '', attendance: float = 0.0, marks: float = 0.0,
                       assignment: float = 0.0, status: str = 'Good', batch: str = '', dob: Optional[str] = None,
                       parent_phone: Optional[str] = None, parent_email: Optional[str] = None,
                       iat1: Optional[float] = None, iat2: Optional[float] = None,
                       mcq: Optional[float] = None, internal_marks: Optional[float] = None):
        set_parts = [
            "name = %s", "email = %s", "department = %s", "year = %s", "batch = %s",
            "phone = %s", "attendance = %s", "marks = %s", "assignment = %s", "status = %s"
        ]
        params: list = [
            name, email, department, year, batch,
            phone, float(attendance), float(marks), float(assignment), status
        ]
        if dob:
            set_parts.append("dob = %s")
            params.append(dob)
        if parent_phone is not None:
            set_parts.append("parent_phone = %s")
            params.append(str(parent_phone).strip())
        if parent_email is not None:
            set_parts.append("parent_email = %s")
            params.append(str(parent_email).strip())
        if iat1 is not None:
            set_parts.append("iat1 = %s")
            params.append(float(iat1))
        if iat2 is not None:
            set_parts.append("iat2 = %s")
            params.append(float(iat2))
        if mcq is not None:
            set_parts.append("mcq = %s")
            params.append(float(mcq))
        if internal_marks is not None:
            set_parts.append("internal_marks = %s")
            params.append(float(internal_marks))
        params.append(str(student_id))
        sql = f"UPDATE students SET {', '.join(set_parts)} WHERE student_id = %s"
        self._execute(sql, tuple(params))

    def update_student_assessment_metrics(
        self,
        student_id: str,
        iat1: float,
        iat2: float,
        mcq: float,
        assignment: float,
        internal_marks: float,
        marks: Optional[float] = None,
    ):
        if marks is not None:
            sql = """
                UPDATE students
                SET iat1 = %s, iat2 = %s, mcq = %s, assignment = %s, internal_marks = %s, marks = %s
                WHERE student_id = %s
            """
            self._execute(sql, (round(float(iat1), 1), round(float(iat2), 1), round(float(mcq), 1),
                                round(float(assignment), 1), round(float(internal_marks), 1),
                                round(float(marks), 1), str(student_id)))
        else:
            sql = """
                UPDATE students
                SET iat1 = %s, iat2 = %s, mcq = %s, assignment = %s, internal_marks = %s
                WHERE student_id = %s
            """
            self._execute(sql, (round(float(iat1), 1), round(float(iat2), 1), round(float(mcq), 1),
                                round(float(assignment), 1), round(float(internal_marks), 1), str(student_id)))

    def delete_student(self, student_id: str):
        self._execute("DELETE FROM student_sem_marks WHERE student_id = %s", (str(student_id),))
        self._execute("DELETE FROM student_sem_summary WHERE student_id = %s", (str(student_id),))
        self._execute("DELETE FROM student_advising_records WHERE student_id = %s", (str(student_id),))
        self._execute("DELETE FROM students WHERE student_id = %s", (str(student_id),))

    def update_student_cgpa(self, student_id: str, cgpa: float, attendance: Optional[float] = None, standing: Optional[str] = None):
        if attendance is not None and standing is not None:
            sql = "UPDATE students SET cgpa = %s, attendance = %s, status = %s WHERE student_id = %s"
            self._execute(sql, (round(float(cgpa), 2), round(float(attendance), 1), standing, student_id))
        elif attendance is not None:
            sql = "UPDATE students SET cgpa = %s, attendance = %s WHERE student_id = %s"
            self._execute(sql, (round(float(cgpa), 2), round(float(attendance), 1), student_id))
        else:
            sql = "UPDATE students SET cgpa = %s WHERE student_id = %s"
            self._execute(sql, (round(float(cgpa), 2), student_id))

    def get_student_sem_marks(self, student_id: str, sem_no: Optional[int] = None) -> List[Dict[str, Any]]:
        resolved_id = self._resolve_student_id(student_id)
        if sem_no is not None:
            sql = """
                SELECT id, student_id, sem_no, subject_code, subject_name,
                       iat1, iat2, mcq, assignment,
                       internal_marks, external_marks, total_marks, grade, grade_points, attendance, credits
                FROM student_sem_marks
                WHERE student_id = %s AND sem_no = %s
                ORDER BY subject_code ASC
            """
            return self._execute(sql, (resolved_id, sem_no), fetch_all=True) or []
        else:
            sql = """
                SELECT id, student_id, sem_no, subject_code, subject_name,
                       iat1, iat2, mcq, assignment,
                       internal_marks, external_marks, total_marks, grade, grade_points, attendance, credits
                FROM student_sem_marks
                WHERE student_id = %s
                ORDER BY sem_no ASC, subject_code ASC
            """
            return self._execute(sql, (resolved_id,), fetch_all=True) or []

    def save_student_sem_marks(self, student_id: str, sem_no: int, marks_list: List[Dict[str, Any]]):
        if not marks_list:
            return

        def _mark_tuple(m):
            return (
                str(student_id), int(sem_no), str(m['subject_code']), str(m['subject_name']),
                float(m.get('iat1', 0.0) or 0.0), float(m.get('iat2', 0.0) or 0.0),
                float(m.get('mcq', 0.0) or 0.0), float(m.get('assignment', 0.0) or 0.0),
                float(m.get('internal_marks', 0.0) or 0.0), float(m.get('external_marks', 0.0) or 0.0),
                float(m.get('total_marks', 0.0) or 0.0), str(m.get('grade', 'P')),
                int(m.get('grade_points', 0) or 0), float(m.get('attendance', 90.0) or 90.0),
                int(m.get('credits', 3) or 3)
            )

        conn = self.get_connection()
        try:
            params = [_mark_tuple(m) for m in marks_list]
            if self.engine == 'sqlite':
                sql = """
                    INSERT OR REPLACE INTO student_sem_marks (
                        student_id, sem_no, subject_code, subject_name,
                        iat1, iat2, mcq, assignment,
                        internal_marks, external_marks, total_marks, grade, grade_points, attendance, credits
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
                cur = conn.cursor()
                cur.executemany(sql, params)
                conn.commit()
            else:
                sql = """
                    INSERT INTO student_sem_marks (
                        student_id, sem_no, subject_code, subject_name,
                        iat1, iat2, mcq, assignment,
                        internal_marks, external_marks, total_marks, grade, grade_points, attendance, credits
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        subject_name = VALUES(subject_name),
                        iat1 = VALUES(iat1), iat2 = VALUES(iat2),
                        mcq = VALUES(mcq), assignment = VALUES(assignment),
                        internal_marks = VALUES(internal_marks),
                        external_marks = VALUES(external_marks), total_marks = VALUES(total_marks),
                        grade = VALUES(grade), grade_points = VALUES(grade_points),
                        attendance = VALUES(attendance), credits = VALUES(credits)
                """
                with conn.cursor() as cursor:
                    cursor.executemany(sql, params)
        finally:
            if self.engine == 'mysql':
                conn.close()

    def get_student_sem_summaries(self, student_id: str) -> List[Dict[str, Any]]:
        resolved_id = self._resolve_student_id(student_id)
        sql = """
            SELECT sem_no, total_credits, earned_credits, total_marks, avg_marks, sgpa, attendance, arrear_count, status
            FROM student_sem_summary
            WHERE student_id = %s
            ORDER BY sem_no ASC
        """
        return self._execute(sql, (resolved_id,), fetch_all=True) or []

    def save_student_sem_summary(self, student_id: str, sem_no: int, total_credits: int,
                                 earned_credits: int, total_marks: float, avg_marks: float,
                                 sgpa: float, attendance: float, arrear_count: int, status: str):
        if self.engine == 'sqlite':
            sql = """
                INSERT OR REPLACE INTO student_sem_summary (
                    student_id, sem_no, total_credits, earned_credits,
                    total_marks, avg_marks, sgpa, attendance, arrear_count, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
        else:
            sql = """
                INSERT INTO student_sem_summary (
                    student_id, sem_no, total_credits, earned_credits,
                    total_marks, avg_marks, sgpa, attendance, arrear_count, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    total_credits = VALUES(total_credits), earned_credits = VALUES(earned_credits),
                    total_marks = VALUES(total_marks), avg_marks = VALUES(avg_marks),
                    sgpa = VALUES(sgpa), attendance = VALUES(attendance),
                    arrear_count = VALUES(arrear_count), status = VALUES(status)
            """
        self._execute(sql, (
            student_id, sem_no, total_credits, earned_credits,
            total_marks, avg_marks, sgpa, attendance, arrear_count, status
        ))

    def add_advising_record(self, student_id: str, advised_by_staff_id: Optional[int], notes: str,
                            action_plan: Optional[str] = None, target_date: Optional[str] = None):
        sql = """
            INSERT INTO student_advising_records (student_id, advised_by_staff_id, advising_notes, action_plan, target_date)
            VALUES (%s, %s, %s, %s, %s)
        """
        return self._execute(sql, (student_id, advised_by_staff_id, notes, action_plan, target_date))

    def get_advising_records(self, student_id: str) -> List[Dict[str, Any]]:
        resolved_id = self._resolve_student_id(student_id)
        sql = """
            SELECT id, student_id, advised_by_staff_id, advising_notes, action_plan, target_date, status, created_at
            FROM student_advising_records
            WHERE student_id = %s
            ORDER BY created_at DESC
        """
        return self._execute(sql, (resolved_id,), fetch_all=True) or []

student_db = StudentDatabase()
