import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'edusense_iam_secret_key')
    JWT_SECRET = os.environ.get('JWT_SECRET', 'edusense_super_secret_jwt_key_2026')
    JWT_EXPIRATION_HOURS = int(os.environ.get('JWT_EXPIRATION_HOURS', 24))

    # MySQL Configuration for IAM DB
    MYSQL_HOST = os.environ.get('MYSQL_HOST', 'iam_db')
    MYSQL_PORT = int(os.environ.get('MYSQL_PORT', 3306))
    MYSQL_USER = os.environ.get('MYSQL_USER', 'root')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', 'root123')
    MYSQL_DATABASE = os.environ.get('MYSQL_DATABASE', 'iam_db')
