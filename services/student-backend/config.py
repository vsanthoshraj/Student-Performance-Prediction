import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'edusense_student_backend_secret')
    IAM_SERVICE_URL = os.environ.get('IAM_SERVICE_URL', 'http://iam-service:5000')

    # MySQL Configuration for Student DB
    MYSQL_HOST = os.environ.get('MYSQL_HOST', 'student_db')
    MYSQL_PORT = int(os.environ.get('MYSQL_PORT', 3306))
    MYSQL_USER = os.environ.get('MYSQL_USER', 'root')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', 'root123')
    MYSQL_DATABASE = os.environ.get('MYSQL_DATABASE', 'student_db')
