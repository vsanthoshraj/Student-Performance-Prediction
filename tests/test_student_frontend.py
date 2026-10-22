"""
Unit & Integration Tests for Student Frontend Web Portal.
Validates session auth guards, security headers, login flows,
and student academic profile rendering with SGPA & advising data.
"""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
STUDENT_FE_DIR = os.path.join(WORKSPACE_DIR, 'services', 'student-frontend')

import importlib.util

def get_student_fe_app():
    spec = importlib.util.spec_from_file_location("student_fe_test_mod", os.path.join(STUDENT_FE_DIR, "app.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    app = mod.app
    app.config['TESTING'] = True
    app.config['SECRET_KEY'] = 'test-secret-key-32-chars-minimum-length!!'
    return app

@pytest.fixture
def fe_app():
    return get_student_fe_app()

@pytest.fixture
def client(fe_app):
    return fe_app.test_client()

@pytest.fixture
def auth_client(fe_app):
    client = fe_app.test_client()
    with client.session_transaction() as sess:
        sess['user'] = '951323243001'
        sess['role'] = 'student'
        sess['name'] = 'Aarav Sharma'
        sess['student_id'] = '951323243001'
        sess['jwt_token'] = 'mock_student_jwt_token'
    return client

class TestStudentFrontend:
    def test_health_endpoint(self, client):
        res = client.get('/health')
        assert res.status_code == 200
        data = res.get_json()
        assert data['status'] == 'healthy'
        assert data['service'] == 'Student Frontend'

    def test_security_headers(self, client):
        res = client.get('/health')
        assert res.headers.get('X-Content-Type-Options') == 'nosniff'
        assert res.headers.get('X-Frame-Options') == 'DENY'

    def test_unauthenticated_redirect(self, client):
        res = client.get('/student/profile')
        assert res.status_code == 302
        assert '/login' in res.headers['Location']

    def test_login_page_renders_with_high_contrast(self, client):
        res = client.get('/login')
        assert res.status_code == 200
        assert b"Student Portal Login" in res.data
        assert b"Student Register Number" in res.data
        assert b"Password" in res.data
        assert b"Sign In as Student" in res.data

    @patch('requests.post')
    def test_login_post_success(self, mock_post, client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'success': True,
            'token': 'jwt_mock_token_123',
            'user': {
                'username': '951323243001',
                'name': 'Aarav Sharma',
                'student_id': '951323243001'
            }
        }
        mock_post.return_value = mock_response

        res = client.post('/login', data={
            'username': '951323243001',
            'password': 'password123'
        }, follow_redirects=False)

        assert res.status_code == 302
        assert '/student/profile' in res.headers['Location']

    def test_logout_clears_session(self, auth_client):
        res = auth_client.get('/logout')
        assert res.status_code == 302
        assert '/login' in res.headers['Location']

        # After logout, accessing profile should redirect
        res2 = auth_client.get('/student/profile')
        assert res2.status_code == 302
        assert '/login' in res2.headers['Location']

    @patch('requests.get')
    def test_student_profile_renders_with_standing_and_charts(self, mock_get, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'success': True,
            'student': {
                'Student ID': '951323243001',
                'Name': 'Aarav Sharma',
                'Department': 'AI & DS',
                'Batch': '2023-2027',
                'Semester': 5
            },
            'cgpa': 8.85,
            'standing': 'First Class with Distinction',
            'overall_attendance': 92.5,
            'sem_summaries': [
                {'sem_no': 1, 'sgpa': 8.4, 'credits_earned': 21, 'credits_registered': 21, 'status': 'PASS'},
                {'sem_no': 2, 'sgpa': 8.7, 'credits_earned': 22, 'credits_registered': 22, 'status': 'PASS'},
                {'sem_no': 3, 'sgpa': 8.9, 'credits_earned': 24, 'credits_registered': 24, 'status': 'PASS'},
                {'sem_no': 4, 'sgpa': 8.6, 'credits_earned': 23, 'credits_registered': 23, 'status': 'PASS'},
                {'sem_no': 5, 'sgpa': 9.1, 'credits_earned': 22, 'credits_registered': 22, 'status': 'PASS'}
            ],
            'sem_marks': [
                {
                    'subject_code': 'AD3501',
                    'subject_name': 'Deep Learning',
                    'internal_marks': 38,
                    'external_marks': 54,
                    'total_marks': 92,
                    'grade': 'O',
                    'grade_points': 10,
                    'credits': 3,
                    'attendance': 96.0,
                    'result': 'PASS'
                }
            ],
            'advising_history': [
                {
                    'advising_date': '2025-09-15',
                    'staff_name': 'Dr. Ramanujan',
                    'advised_by_staff_id': '101',
                    'category': 'Honors Track',
                    'advising_notes': 'Advised to pursue NPTEL certification in Reinforcement Learning.',
                    'action_plan': 'Complete module by November',
                    'target_date': '2025-11-20',
                    'status': 'Open'
                }
            ]
        }
        mock_get.return_value = mock_response

        res = auth_client.get('/student/profile')
        assert res.status_code == 200
        # Check student header information
        assert b"Aarav Sharma" in res.data
        assert b"951323243001" in res.data
        assert b"First Class with Distinction" in res.data
        # Check SGPA trend chart presence
        assert b"sgpaTrendChart" in res.data
        # Check subject marks and grades
        assert b"Deep Learning" in res.data
        assert b"AD3501" in res.data
        # Check advising section
        assert b"Faculty Advising &amp; Action Plans" in res.data or b"Faculty Advising & Action Plans" in res.data
        assert b"Dr. Ramanujan" in res.data
        assert b"Reinforcement Learning" in res.data
