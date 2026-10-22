import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'edusense_student_frontend_secret_key')
    IAM_SERVICE_URL = os.environ.get('IAM_SERVICE_URL', 'http://iam-service:5000')
    STUDENT_BACKEND_URL = os.environ.get('STUDENT_BACKEND_URL', 'http://student-backend:5002')
