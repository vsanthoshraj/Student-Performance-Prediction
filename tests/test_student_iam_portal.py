"""
Unit & Integration Tests for Student IAM Identity & Access Management Portal,
Roll Number & DOB Password Authentication, and Microservices Inter-Connectivity.
"""

import pytest
from unittest.mock import patch, MagicMock


class TestIAMStudentEndpoints:
    def test_get_iam_students_list(self, iam_client):
        res = iam_client.get('/api/v1/iam/students')
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert 'students' in data
        assert isinstance(data['students'], list)
        assert data['count'] >= 5
        s1 = next((s for s in data['students'] if s.get('student_id') == '951323243001'), None)
        assert s1 is not None
        assert s1['role'] == 'student'
        assert s1['is_active'] == 1

    def test_reset_student_password(self, iam_client):
        # Reset password to new DOB
        res = iam_client.post('/api/v1/iam/student/reset-password', json={
            'student_id': '951323243001',
            'new_password': '01-01-2005'
        })
        assert res.status_code == 200
        assert res.get_json()['success'] is True

        # Verify login succeeds with new password
        login_res = iam_client.post('/api/v1/auth/login', json={
            'username': '951323243001',
            'password': '01-01-2005',
            'role': 'student'
        })
        assert login_res.status_code == 200
        assert login_res.get_json()['success'] is True

    def test_toggle_student_status(self, iam_client):
        # Suspend student
        res1 = iam_client.post('/api/v1/iam/student/toggle-status', json={
            'student_id': '951323243002',
            'is_active': 0
        })
        assert res1.status_code == 200
        assert res1.get_json()['is_active'] == 0

        # Login should now fail because account is suspended
        login_res = iam_client.post('/api/v1/auth/login', json={
            'username': '951323243002',
            'password': '951323243002',
            'role': 'student'
        })
        assert login_res.status_code == 401

        # Reactivate student
        res2 = iam_client.post('/api/v1/iam/student/toggle-status', json={
            'student_id': '951323243002',
            'is_active': 1
        })
        assert res2.status_code == 200
        assert res2.get_json()['is_active'] == 1

    def test_bulk_sync_students(self, iam_client):
        new_batch = [
            {'Student ID': '951323243771', 'Name': 'Sync Student 1', 'Email': 's1@jacsi.edu.in', 'DOB': '12-04-2005'},
            {'Student ID': '951323243772', 'Name': 'Sync Student 2', 'Email': 's2@jacsi.edu.in', 'DOB': '18-09-2005'}
        ]
        res = iam_client.post('/api/v1/iam/student/sync', json={'students': new_batch})
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert data['created'] >= 1

        # Test login with newly synced student using same Roll No as username and password
        login_res = iam_client.post('/api/v1/auth/login', json={
            'username': '951323243771',
            'password': '951323243771',
            'role': 'student'
        })
        assert login_res.status_code == 200
        assert login_res.get_json()['success'] is True

    def test_test_login_endpoint(self, iam_client):
        # Valid test
        res_ok = iam_client.post('/api/v1/iam/test-login', json={
            'username': '951323243001',
            'password': '951323243001'
        })
        assert res_ok.status_code == 200
        assert res_ok.get_json()['authenticated'] is True

        # Invalid password
        res_bad = iam_client.post('/api/v1/iam/test-login', json={
            'username': '951323243001',
            'password': '99-99-9999'
        })
        assert res_bad.status_code == 200
        assert res_bad.get_json()['authenticated'] is False


class TestStaffBackendIAMProxy:
    @patch('requests.get')
    def test_staff_iam_students_endpoint(self, mock_get, staff_client):
        # Mock IAM students response
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            'success': True,
            'students': [
                {'student_id': '951323243001', 'username': '951323243001', 'name': 'Aarav Sharma', 'email': 'aarav@jacsi.edu.in', 'is_active': 1, 'created_at': '2026-10-08'}
            ]
        }
        mock_get.return_value = mock_resp

        res = staff_client.get('/api/v1/staff/iam/students')
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert 'students' in data
        assert len(data['students']) >= 1

    @patch('requests.get')
    def test_staff_system_diagnostics(self, mock_get, staff_client):
        # Mock health checks from microservices
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {'status': 'healthy', 'engine': 'sqlite'}
        mock_get.return_value = mock_resp

        res = staff_client.get('/api/v1/staff/system/diagnostics')
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert 'services' in data
        assert 'iam_service' in data['services']
        assert 'student_backend' in data['services']
        assert 'staff_backend' in data['services']


class TestStaffFrontendIAMPortal:
    def test_iam_students_unauthenticated_redirect(self):
        from test_staff_frontend import get_staff_fe_app
        app = get_staff_fe_app()
        client = app.test_client()
        res = client.get('/iam-students')
        assert res.status_code == 302
        assert '/login' in res.headers['Location']

    @patch('requests.request')
    def test_iam_students_authenticated_render(self, mock_request):
        from test_staff_frontend import get_staff_fe_app
        app = get_staff_fe_app()
        client = app.test_client()

        with client.session_transaction() as sess:
            sess['user'] = 'admin'
            sess['role'] = 'admin'
            sess['name'] = 'System Administrator'
            sess['jwt_token'] = 'mock_admin_token'
            sess['csrf_token'] = 'csrf_12345'

        # Mock backend responses
        def side_effect(method, url, **kwargs):
            m = MagicMock()
            m.status_code = 200
            if 'iam/students' in url:
                m.json.return_value = {
                    'success': True,
                    'students': [
                        {'student_id': '951323243001', 'username': '951323243001', 'name': 'Aarav Sharma', 'email': 'aarav@jacsi.edu.in', 'department': 'AI & DS', 'year': 'III Year', 'dob': '15-05-2005', 'is_active': 1, 'status_label': 'Active', 'iam_provisioned': True}
                    ],
                    'total': 1,
                    'provisioned_count': 1,
                    'unprovisioned_count': 0
                }
            elif 'diagnostics' in url:
                m.json.return_value = {
                    'overall_status': 'healthy',
                    'services': {
                        'iam_service': {'status': 'healthy', 'latency_ms': 2.1, 'engine': 'sqlite'},
                        'student_backend': {'status': 'healthy', 'latency_ms': 1.8, 'engine': 'sqlite'}
                    }
                }
            elif 'management' in url:
                m.json.return_value = {
                    'departments': [{'name': 'Artificial Intelligence & Data Science'}],
                    'years': [{'year_name': 'III Year'}]
                }
            return m

        mock_request.side_effect = side_effect

        res = client.get('/iam-students')
        assert res.status_code == 200
        html = res.get_data(as_text=True)
        assert 'Student Identity &amp; Access Management' in html
        assert '951323243001' in html
        assert 'Aarav Sharma' in html
        assert 'Active' in html
        assert 'Reset Default' in html
        assert 'Test Credentials' in html
