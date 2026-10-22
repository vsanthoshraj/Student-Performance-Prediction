"""
IAM Microservice for EduSense Academic Intelligence System.
Centralized Identity, Authentication, JWT Token Issuance, and Role Management.
"""

import os
import sys
import datetime
import logging
import jwt
from functools import wraps
from flask import Flask, request, jsonify
from flask_cors import CORS

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from config import Config
try:
    from database import iam_db
except (ImportError, AttributeError):
    import importlib.util
    _db_spec = importlib.util.spec_from_file_location("iam_local_db", os.path.join(BASE_DIR, "database.py"))
    _db_mod = importlib.util.module_from_spec(_db_spec)
    _db_spec.loader.exec_module(_db_mod)
    iam_db = _db_mod.iam_db

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] [IAM-Service] %(message)s'
)
logger = logging.getLogger('edusense.iam')

def generate_jwt_token(payload_data, secret_key, exp_hours=24):
    now = datetime.datetime.now(datetime.timezone.utc)
    expiration = now + datetime.timedelta(hours=exp_hours)
    payload = {
        **payload_data,
        'exp': expiration,
        'iat': now,
        'iss': 'edusense_iam_service'
    }
    token = jwt.encode(payload, secret_key, algorithm='HS256')
    return token, expiration.strftime('%Y-%m-%d %H:%M:%S UTC')

def require_jwt_auth(allowed_roles=None):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            auth_header = request.headers.get('Authorization')
            token = None
            if auth_header and auth_header.startswith('Bearer '):
                token = auth_header.split(' ')[1]
            elif request.is_json and request.get_json():
                token = request.get_json().get('token')

            if not token:
                return jsonify({'success': False, 'message': 'Missing authorization token.', 'error_code': 'UNAUTHORIZED'}), 401

            try:
                payload = jwt.decode(token, Config.JWT_SECRET, algorithms=['HS256'])
                if allowed_roles and payload.get('role') not in allowed_roles:
                    return jsonify({'success': False, 'message': 'Forbidden: Insufficient privileges.', 'error_code': 'FORBIDDEN'}), 403
                request.user = payload
            except jwt.ExpiredSignatureError:
                return jsonify({'success': False, 'message': 'Token has expired.', 'error_code': 'TOKEN_EXPIRED'}), 401
            except jwt.InvalidTokenError as e:
                return jsonify({'success': False, 'message': f'Invalid token: {str(e)}', 'error_code': 'INVALID_TOKEN'}), 401

            return f(*args, **kwargs)
        return decorated
    return decorator

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    CORS(app)

    # Initialize IAM DB
    iam_db.init_db()

    @app.route('/health', methods=['GET'])
    def health():
        db_healthy = False
        try:
            acc = iam_db.validate_service_account('srv_staff_key_998877', 'sec_staff_secret_998877')
            db_healthy = acc is not None or iam_db.engine == 'sqlite'
        except Exception:
            db_healthy = False

        return jsonify({
            'status': 'healthy' if db_healthy else 'degraded',
            'service': 'IAM Service',
            'database': 'connected' if db_healthy else 'disconnected',
            'engine': iam_db.engine,
            'timestamp': datetime.datetime.now(datetime.timezone.utc).isoformat()
        }), 200 if db_healthy else 503

    @app.route('/api/v1/auth/login', methods=['POST'])
    def login():
        data = request.get_json() or request.form
        username = str(data.get('username') or data.get('roll_no') or data.get('student_id') or data.get('email', '')).strip()
        password = str(data.get('password') or data.get('dob', '')).strip()
        expected_role = data.get('role', 'staff')

        if not username:
            return jsonify({'success': False, 'message': 'Username/Roll Number is required.', 'error_code': 'MISSING_CREDENTIALS'}), 400

        user = iam_db.authenticate_user(username, password, expected_role=expected_role)

        if not user:
            return jsonify({'success': False, 'message': 'Invalid credentials or account not found.', 'error_code': 'AUTH_FAILED'}), 401

        token, expires_at = generate_jwt_token({
            'user_id': user.get('id'),
            'username': user.get('username'),
            'role': user.get('role'),
            'name': user.get('name'),
            'email': user.get('email'),
            'student_id': user.get('student_id')
        }, app.config['JWT_SECRET'], exp_hours=app.config.get('JWT_EXPIRATION_HOURS', 24))

        return jsonify({
            'success': True,
            'message': f'Authentication successful for {user.get("name")}',
            'token': token,
            'expires_at': expires_at,
            'user': {
                'username': user.get('username'),
                'role': user.get('role'),
                'name': user.get('name'),
                'email': user.get('email'),
                'student_id': user.get('student_id')
            }
        })

    @app.route('/api/v1/auth/verify', methods=['POST', 'GET'])
    def verify_token():
        auth_header = request.headers.get('Authorization')
        token = None

        if auth_header and auth_header.startswith('Bearer '):
            token = auth_header.split(' ')[1]
        else:
            data = request.get_json() or {}
            token = data.get('token')

        if not token:
            return jsonify({'valid': False, 'message': 'Missing authorization token.', 'error_code': 'UNAUTHORIZED'}), 401

        try:
            payload = jwt.decode(token, app.config['JWT_SECRET'], algorithms=['HS256'])
            return jsonify({
                'valid': True,
                'user': payload,
                'message': 'Token is valid.'
            })
        except jwt.ExpiredSignatureError:
            return jsonify({'valid': False, 'message': 'Token has expired.', 'error_code': 'TOKEN_EXPIRED'}), 401
        except jwt.InvalidTokenError as e:
            return jsonify({'valid': False, 'message': f'Invalid token: {str(e)}', 'error_code': 'INVALID_TOKEN'}), 401

    @app.route('/api/v1/auth/register-student', methods=['POST'])
    def register_student():
        data = request.get_json() or {}
        student_id = str(data.get('student_id') or data.get('roll_no', '')).strip()
        name = str(data.get('name', '')).strip()
        email = str(data.get('email', '')).strip()
        dob = str(data.get('dob', '')).strip()
        password = str(data.get('password', '')).strip() or dob or student_id

        if not student_id or not name:
            return jsonify({'success': False, 'message': 'Student ID and Name are required.', 'error_code': 'VALIDATION_ERROR'}), 400

        if not email:
            email = f"{student_id}@jacsi.edu.in"

        success = iam_db.register_user(
            username=student_id,
            password=password,
            role='student',
            name=name,
            email=email,
            student_id=student_id
        )

        if success:
            return jsonify({'success': True, 'message': f'Registered student account for {name} ({student_id})'})
        else:
            return jsonify({'success': False, 'message': 'Failed to register student user in IAM DB.', 'error_code': 'DB_ERROR'}), 500

    @app.route('/api/v1/auth/service-token', methods=['POST'])
    def service_token():
        data = request.get_json() or {}
        api_key = data.get('api_key')
        secret_key = data.get('secret_key')

        sa = iam_db.validate_service_account(api_key, secret_key)
        if not sa:
            return jsonify({'success': False, 'message': 'Invalid service credentials.', 'error_code': 'UNAUTHORIZED'}), 401

        token, expires_at = generate_jwt_token({
            'service_id': sa['id'],
            'service_name': sa['service_name'],
            'role': 'service',
            'name': sa['service_name']
        }, app.config['JWT_SECRET'], exp_hours=72)

        return jsonify({
            'success': True,
            'service_name': sa['service_name'],
            'token': token,
            'expires_at': expires_at
        })

    # --- Student IAM Management APIs (for Staff Portal IAM Governance) ---
    @app.route('/api/v1/iam/students', methods=['GET'])
    def get_iam_students():
        """List all provisioned student accounts in IAM database."""
        students = iam_db.get_student_users()
        return jsonify({
            'success': True,
            'count': len(students),
            'students': students
        })

    @app.route('/api/v1/iam/student/reset-password', methods=['POST'])
    def reset_student_password():
        """Reset student password (default to DOB if new_password not explicitly provided)."""
        data = request.get_json() or request.form or {}
        student_id = str(data.get('student_id') or data.get('username', '')).strip()
        dob = str(data.get('dob', '')).strip()
        new_password = str(data.get('new_password') or data.get('password') or dob).strip()

        if not student_id:
            return jsonify({'success': False, 'message': 'Student ID or Roll Number is required.'}), 400

        if not new_password:
            return jsonify({'success': False, 'message': 'Password or DOB is required to reset.'}), 400

        user = iam_db.get_user_by_student_id(student_id)
        if not user:
            return jsonify({'success': False, 'message': f'Student user {student_id} not found in IAM.'}), 404

        ok = iam_db.update_user_password(student_id, new_password)
        if ok:
            return jsonify({
                'success': True,
                'message': f'Successfully updated credentials for student {user.get("name", student_id)} ({student_id}).',
                'student_id': student_id
            })
        return jsonify({'success': False, 'message': 'Failed to update student password.'}), 500

    @app.route('/api/v1/iam/student/toggle-status', methods=['POST'])
    def toggle_student_status():
        """Activate or Suspend student login capability."""
        data = request.get_json() or request.form or {}
        student_id = str(data.get('student_id') or data.get('username', '')).strip()
        is_active = data.get('is_active')
        if is_active is not None:
            is_active = int(is_active)

        if not student_id:
            return jsonify({'success': False, 'message': 'Student ID or Roll Number is required.'}), 400

        ok, new_status = iam_db.toggle_user_active_status(student_id, is_active=is_active)
        if ok:
            status_label = 'Active' if new_status == 1 else 'Suspended'
            return jsonify({
                'success': True,
                'message': f'Student {student_id} account status set to {status_label}.',
                'student_id': student_id,
                'is_active': new_status,
                'status_label': status_label
            })
        return jsonify({'success': False, 'message': 'Student not found or status could not be changed.'}), 404

    @app.route('/api/v1/iam/student/delete', methods=['POST', 'DELETE'])
    def delete_iam_student():
        """Delete student account from IAM."""
        data = request.get_json() or request.form or {}
        student_id = str(data.get('student_id') or data.get('username', '')).strip()
        if not student_id:
            return jsonify({'success': False, 'message': 'Student ID is required.'}), 400

        ok = iam_db.delete_user_by_student_id(student_id)
        if ok:
            return jsonify({'success': True, 'message': f'Deleted IAM student account for {student_id}.'})
        return jsonify({'success': False, 'message': f'Could not delete student account {student_id}.'}), 500

    @app.route('/api/v1/iam/student/sync', methods=['POST'])
    def sync_iam_students():
        """Batch synchronize students from Student Backend to ensure 1:1 Roll No + DOB IAM accounts."""
        data = request.get_json() or {}
        students = data.get('students', [])
        if not students:
            return jsonify({'success': False, 'message': 'No student records provided for IAM sync.'}), 400

        res = iam_db.bulk_sync_students(students)
        return jsonify({
            'success': True,
            'message': f"IAM synchronization complete: {res['total']} total checked ({res['created']} provisioned, {res['updated']} refreshed).",
            **res
        })

    @app.route('/api/v1/iam/test-login', methods=['POST'])
    def test_student_login():
        """Diagnostic tool allowing Staff Portal to test/verify student Roll No + DOB authentication."""
        data = request.get_json() or request.form or {}
        username = str(data.get('username') or data.get('roll_no') or data.get('student_id', '')).strip()
        password = str(data.get('password') or data.get('dob', '')).strip()

        if not username or not password:
            return jsonify({'success': False, 'authenticated': False, 'message': 'Both Roll Number and Password (DOB) are required to test.'}), 400

        user = iam_db.authenticate_user(username, password, expected_role='student')
        if user:
            return jsonify({
                'success': True,
                'authenticated': True,
                'message': f"Authentication Successful for {user.get('name')} (Roll No: {user.get('student_id') or user.get('username')}).",
                'user': {
                    'student_id': user.get('student_id') or user.get('username'),
                    'name': user.get('name'),
                    'email': user.get('email'),
                    'role': user.get('role'),
                    'is_active': user.get('is_active')
                }
            })
        else:
            # Check if user exists but wrong password or inactive
            existing = iam_db.get_user_by_student_id(username)
            if existing:
                if existing.get('is_active') == 0:
                    return jsonify({'success': False, 'authenticated': False, 'message': f"Account for {username} exists, but is currently SUSPENDED."})
                return jsonify({'success': False, 'authenticated': False, 'message': f"Account for {username} exists, but the DOB/Password did NOT match."})
            return jsonify({'success': False, 'authenticated': False, 'message': f"No IAM account found for Roll Number {username}."})

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({'success': False, 'message': 'Endpoint not found', 'error_code': 'NOT_FOUND'}), 404

    @app.errorhandler(500)
    def internal_error(e):
        return jsonify({'success': False, 'message': 'Internal IAM server error', 'error_code': 'INTERNAL_ERROR'}), 500

    return app

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
