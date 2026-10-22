import os

class Config:
    APP_ENV = os.environ.get('APP_ENV', 'development')
    SECRET_KEY = os.environ.get('SECRET_KEY', 'edusense_staff_frontend_secret_key')
    IAM_SERVICE_URL = os.environ.get('IAM_SERVICE_URL', 'http://iam-service:5000')
    STAFF_BACKEND_URL = os.environ.get('STAFF_BACKEND_URL', 'http://staff-backend:5001')
