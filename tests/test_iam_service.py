"""
Tests for IAM Service (Authentication, Password Hashing, JWT Issuance, Verification).
"""

import pytest
import jwt
from database import IAMDatabase

class TestIAMService:
    @pytest.fixture
    def iam_db(self):
        db = IAMDatabase(db_engine='sqlite')
        db.sqlite_path = ':memory:'
        return db

    def test_password_hashing_and_auth(self, iam_db):
        registered = iam_db.register_user(
            username='prof.test',
            password='SecurePassword123!',
            role='staff',
            name='Test Prof',
            email='test@college.edu'
        )
        assert registered is True

        # Successful auth
        user = iam_db.authenticate_user('prof.test', 'SecurePassword123!', expected_role='staff')
        assert user is not None
        assert user['name'] == 'Test Prof'

        # Failed auth (wrong password)
        wrong = iam_db.authenticate_user('prof.test', 'WrongPassword!', expected_role='staff')
        assert wrong is None

    def test_health_endpoint(self, iam_client):
        res = iam_client.get('/health')
        assert res.status_code == 200
        data = res.get_json()
        assert data['status'] == 'healthy'
        assert data['service'] == 'IAM Service'

    def test_login_endpoint_success(self, iam_client):
        res = iam_client.post('/api/v1/auth/login', json={
            'username': 'admin',
            'password': 'admin123',
            'role': 'staff'
        })
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert 'token' in data
        assert data['user']['role'] == 'staff'

    def test_login_missing_username(self, iam_client):
        res = iam_client.post('/api/v1/auth/login', json={'password': '123'})
        assert res.status_code == 400
        data = res.get_json()
        assert data['success'] is False

    def test_token_verification(self, iam_client):
        # 1. Login to get token
        login_res = iam_client.post('/api/v1/auth/login', json={
            'username': 'admin',
            'password': 'admin123',
            'role': 'staff'
        })
        token = login_res.get_json()['token']

        # 2. Verify token via header
        verify_res = iam_client.post('/api/v1/auth/verify', headers={'Authorization': f'Bearer {token}'})
        assert verify_res.status_code == 200
        data = verify_res.get_json()
        assert data['valid'] is True
        assert data['user']['username'] == 'admin'

    def test_token_verification_invalid(self, iam_client):
        verify_res = iam_client.post('/api/v1/auth/verify', headers={'Authorization': 'Bearer invalid.token.xyz'})
        assert verify_res.status_code == 401
        assert verify_res.get_json()['valid'] is False

    def test_register_student_endpoint(self, iam_client):
        res = iam_client.post('/api/v1/auth/register-student', json={
            'student_id': '951323243991',
            'name': 'New Registered Student',
            'email': 'new.student@jacsi.edu.in'
        })
        assert res.status_code == 200
        assert res.get_json()['success'] is True

    def test_service_token_endpoint(self, iam_client):
        res = iam_client.post('/api/v1/auth/service-token', json={
            'api_key': 'srv_staff_key_998877',
            'secret_key': 'sec_staff_secret_998877'
        })
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert 'token' in data
        assert data['service_name'] == 'staff_backend'

    def test_student_login_with_roll_no_and_dob_formats(self, iam_client):
        """Test student can log in using Roll Number as username and DOB in various formats."""
        # 1. Plain digits DDMMYYYY
        res1 = iam_client.post('/api/v1/auth/login', json={
            'username': '951323243001',
            'password': '15052005',
            'role': 'student'
        })
        assert res1.status_code == 200
        assert res1.get_json()['success'] is True
        assert res1.get_json()['user']['student_id'] == '951323243001'

        # 2. DD-MM-YYYY format
        res2 = iam_client.post('/api/v1/auth/login', json={
            'username': '951323243001',
            'password': '15-05-2005',
            'role': 'student'
        })
        assert res2.status_code == 200
        assert res2.get_json()['success'] is True

        # 3. DD/MM/YYYY format
        res3 = iam_client.post('/api/v1/auth/login', json={
            'username': '951323243001',
            'password': '15/05/2005',
            'role': 'student'
        })
        assert res3.status_code == 200
        assert res3.get_json()['success'] is True

        # 4. YYYY-MM-DD format (HTML date input value)
        res4 = iam_client.post('/api/v1/auth/login', json={
            'username': '951323243001',
            'password': '2005-05-15',
            'role': 'student'
        })
        assert res4.status_code == 200
        assert res4.get_json()['success'] is True

    def test_student_login_with_roll_no_and_dob_keys(self, iam_client):
        """Test login endpoint using explicit roll_no and dob payload keys."""
        res = iam_client.post('/api/v1/auth/login', json={
            'roll_no': '951323243002',
            'dob': '22-08-2005',
            'role': 'student'
        })
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert data['user']['student_id'] == '951323243002'

    def test_student_login_wrong_dob_fails(self, iam_client):
        """Test student login with wrong date of birth fails."""
        res = iam_client.post('/api/v1/auth/login', json={
            'username': '951323243001',
            'password': '01-01-2000',
            'role': 'student'
        })
        assert res.status_code == 401
        assert res.get_json()['success'] is False

    def test_register_and_login_with_dob(self, iam_client):
        """Test registering a new student with DOB and authenticating with it."""
        reg_res = iam_client.post('/api/v1/auth/register-student', json={
            'student_id': '951323243998',
            'name': 'Sanjay Kumar',
            'dob': '25-11-2004',
            'email': 'sanjay.k@jacsi.edu.in'
        })
        assert reg_res.status_code == 200

        login_res = iam_client.post('/api/v1/auth/login', json={
            'username': '951323243998',
            'password': '25/11/2004',
            'role': 'student'
        })
        assert login_res.status_code == 200
        assert login_res.get_json()['user']['name'] == 'Sanjay Kumar'
