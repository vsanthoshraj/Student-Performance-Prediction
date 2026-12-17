"""
Pytest configuration and shared fixtures for EduSense Microservices test suite.
Configures test databases and Flask test clients in SQLite in-memory mode.
"""

import os
import sys
import importlib.util
import pytest

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

STAFF_DIR = os.path.join(WORKSPACE_DIR, 'services', 'staff-backend')
STUDENT_DIR = os.path.join(WORKSPACE_DIR, 'services', 'student-backend')
IAM_DIR = os.path.join(WORKSPACE_DIR, 'services', 'iam-service')
COMMON_DIR = os.path.join(WORKSPACE_DIR, 'services', 'common')

for p in [COMMON_DIR, STAFF_DIR, STUDENT_DIR, IAM_DIR]:
    if p not in sys.path:
        sys.path.insert(0, p)

# Force SQLite in-memory mode for all tests
os.environ['STAFF_DB_ENGINE'] = 'sqlite'
os.environ['STAFF_SQLITE_PATH'] = ':memory:'
os.environ['STUDENT_DB_ENGINE'] = 'sqlite'
os.environ['STUDENT_SQLITE_PATH'] = ':memory:'
os.environ['IAM_DB_ENGINE'] = 'sqlite'
os.environ['IAM_SQLITE_PATH'] = ':memory:'

def _load_module(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

TEST_FIXTURE_STUDENTS = [
    ('951323243001', 'Aarav Sharma', '2005-05-15', 'aarav.sharma@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43001', 92.5, 88.0, 90.0, 8.85, 'Good'),
    ('951323243002', 'Bhavya Nair', '2005-08-22', 'bhavya.nair@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43002', 86.0, 79.5, 85.0, 8.10, 'Good'),
    ('951323243003', 'Chandran R', '2004-12-10', 'chandran.r@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43003', 71.0, 58.0, 65.0, 6.40, 'Warning'),
    ('951323243004', 'Divya Prakash', '2005-03-05', 'divya.p@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43004', 96.0, 94.0, 95.0, 9.45, 'Good'),
    ('951323243005', 'Eshwar V', '2004-11-18', 'eshwar.v@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43005', 54.0, 42.0, 48.0, 5.10, 'At Risk')
]

TEST_FIXTURE_IAM_STUDENTS = [
    ('951323243001', '951323243001', 'student', '951323243001', 'Aarav Sharma', 'aarav.sharma@jacsi.edu.in'),
    ('951323243002', '951323243002', 'student', '951323243002', 'Bhavya Nair', 'bhavya.nair@jacsi.edu.in'),
    ('951323243003', '951323243003', 'student', '951323243003', 'Chandran R', 'chandran.r@jacsi.edu.in'),
    ('951323243004', '951323243004', 'student', '951323243004', 'Divya Prakash', 'divya.p@jacsi.edu.in'),
    ('951323243005', '951323243005', 'student', '951323243005', 'Eshwar V', 'eshwar.v@jacsi.edu.in')
]

@pytest.fixture
def staff_db():
    mod = _load_module("staff_database_mod", os.path.join(STAFF_DIR, "database.py"))
    db = mod.StaffDatabase(db_engine='sqlite')
    db.sqlite_path = ':memory:'
    return db

@pytest.fixture
def student_db():
    mod = _load_module("student_database_mod", os.path.join(STUDENT_DIR, "database.py"))
    db = mod.StudentDatabase(db_engine='sqlite')
    db.sqlite_path = ':memory:'
    conn = db.get_connection()
    cur = conn.cursor()
    cur.executemany("""
        INSERT OR IGNORE INTO students (student_id, name, dob, email, department, year, batch, phone, attendance, marks, assignment, cgpa, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, TEST_FIXTURE_STUDENTS)
    conn.commit()
    return db

@pytest.fixture
def iam_db():
    mod = _load_module("iam_database_mod", os.path.join(IAM_DIR, "database.py"))
    db = mod.IAMDatabase(db_engine='sqlite')
    db.sqlite_path = ':memory:'
    for u in TEST_FIXTURE_IAM_STUDENTS:
        db.register_user(u[0], u[1], u[2], u[4], u[5], student_id=u[3])
    return db

@pytest.fixture
def iam_client():
    mod = _load_module("iam_app_mod", os.path.join(IAM_DIR, "app.py"))
    app = mod.create_app()
    app.config['TESTING'] = True
    if hasattr(mod, 'iam_db'):
        for u in TEST_FIXTURE_IAM_STUDENTS:
            mod.iam_db.register_user(u[0], u[1], u[2], u[4], u[5], student_id=u[3])
    return app.test_client()

@pytest.fixture
def staff_client():
    mod = _load_module("staff_app_mod", os.path.join(STAFF_DIR, "app.py"))
    app = mod.create_app()
    app.config['TESTING'] = True
    return app.test_client()

@pytest.fixture
def student_client():
    mod = _load_module("student_app_mod", os.path.join(STUDENT_DIR, "app.py"))
    app = mod.create_app()
    app.config['TESTING'] = True
    if hasattr(mod, 'student_db'):
        conn = mod.student_db.get_connection()
        cur = conn.cursor()
        cur.executemany("""
            INSERT OR IGNORE INTO students (student_id, name, dob, email, department, year, batch, phone, attendance, marks, assignment, cgpa, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, TEST_FIXTURE_STUDENTS)
        conn.commit()
    return app.test_client()

@pytest.fixture(scope='session')
def sample_student_data():
    return {
        'student_id': '951323243099',
        'name': 'Test Student Alpha',
        'email': 'alpha.test@jacsi.edu.in',
        'department': 'Artificial Intelligence & Data Science',
        'year': 'III Year',
        'batch': '2023-2027',
        'attendance': 88.0,
        'marks': 78.5,
        'assignment': 82.0
    }

@pytest.fixture(scope='session')
def sample_subject_marks():
    return [
        {
            'subject_code': 'AD3501',
            'subject_name': 'Deep Learning Systems',
            'internal_marks': 38.0,
            'external_marks': 54.0,
            'total_marks': 92.0,
            'credits': 4
        },
        {
            'subject_code': 'AD3511',
            'subject_name': 'Data Mining & Warehousing',
            'internal_marks': 32.0,
            'external_marks': 46.0,
            'total_marks': 78.0,
            'credits': 3
        },
        {
            'subject_code': 'CW3551',
            'subject_name': 'Data and Information Security',
            'internal_marks': 25.0,
            'external_marks': 40.0,
            'total_marks': 65.0,
            'credits': 3
        }
    ]
