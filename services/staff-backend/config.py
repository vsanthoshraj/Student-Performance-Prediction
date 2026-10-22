import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'edusense_staff_backend_secret')
    IAM_SERVICE_URL = os.environ.get('IAM_SERVICE_URL', 'http://iam-service:5000')
    STUDENT_BACKEND_URL = os.environ.get('STUDENT_BACKEND_URL', 'http://student-backend:5002')

    # MySQL Configuration for Staff DB
    MYSQL_HOST = os.environ.get('MYSQL_HOST', 'staff_db')
    MYSQL_PORT = int(os.environ.get('MYSQL_PORT', 3306))
    MYSQL_USER = os.environ.get('MYSQL_USER', 'root')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', 'root123')
    MYSQL_DATABASE = os.environ.get('MYSQL_DATABASE', 'staff_db')

    ATTENDANCE_THRESHOLD = int(os.environ.get('ATTENDANCE_THRESHOLD', 75))
    MARKS_THRESHOLD = int(os.environ.get('MARKS_THRESHOLD', 50))
    ASSIGNMENT_THRESHOLD = int(os.environ.get('ASSIGNMENT_THRESHOLD', 50))

    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')
    
    SMTP_SERVER = os.environ.get('SMTP_SERVER', 'smtp.gmail.com')
    SMTP_PORT = int(os.environ.get('SMTP_PORT', 587))
    SMTP_USERNAME = os.environ.get('SMTP_USERNAME', '')
    SMTP_PASSWORD = os.environ.get('SMTP_PASSWORD', '')
    SENDER_EMAIL = os.environ.get('SENDER_EMAIL', 'alerts@college.edu')

    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
    DATA_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
