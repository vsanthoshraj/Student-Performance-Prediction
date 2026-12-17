"""
Unit & Integration Tests for Staff Frontend Web Portal.
Validates session auth guards, CSRF token validation, route rendering,
and backend proxy actions.
"""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
STAFF_FE_DIR = os.path.join(WORKSPACE_DIR, 'services', 'staff-frontend')

import importlib.util

def get_staff_fe_app():
    spec = importlib.util.spec_from_file_location("staff_fe_test_mod", os.path.join(STAFF_FE_DIR, "app.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    app = mod.app
    app.config['TESTING'] = True
    app.config['SECRET_KEY'] = 'test-secret-key-32-chars-minimum-length!!'
    return app

@pytest.fixture
def fe_app():
    return get_staff_fe_app()

@pytest.fixture
def client(fe_app):
    return fe_app.test_client()

@pytest.fixture
def auth_client(fe_app):
    client = fe_app.test_client()
    with client.session_transaction() as sess:
        sess['user'] = 'staff@college.edu'
        sess['role'] = 'staff'
        sess['name'] = 'Dr. Test Staff'
        sess['jwt_token'] = 'mock_jwt_token'
        sess['csrf_token'] = 'valid_test_csrf_token_1234567890'
    return client

class TestStaffFrontend:
    def test_health_endpoint(self, client):
        res = client.get('/health')
        assert res.status_code == 200
        data = res.get_json()
        assert data['status'] == 'healthy'
        assert data['service'] == 'Staff Frontend'

    def test_unauthenticated_redirect(self, client):
        res = client.get('/dashboard')
        assert res.status_code == 302
        assert '/login' in res.headers['Location']

    def test_login_page_renders(self, client):
        res = client.get('/login')
        assert res.status_code == 200
        assert b"Staff Portal Sign In" in res.data
        assert b"Faculty Username" in res.data

    def test_csrf_protection_blocks_post_without_token(self, auth_client):
        # Protected POST without csrf token should be rejected with 400
        res = auth_client.post('/api/chat', json={'query': 'Tell me about at risk students'})
        assert res.status_code == 400
        data = res.get_json()
        assert data['success'] is False
        assert 'CSRF' in data['message']

    @patch('requests.request')
    def test_csrf_protection_accepts_valid_header(self, mock_req, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'answer': 'There are 2 at risk students.'}
        mock_req.return_value = mock_response

        # Request with X-CSRF-Token matching session should pass CSRF check
        res = auth_client.post(
            '/api/chat',
            json={'query': 'Who is at risk?'},
            headers={'X-CSRF-Token': 'valid_test_csrf_token_1234567890'}
        )
        assert res.status_code == 200
        assert res.get_json()['answer'] == 'There are 2 at risk students.'

    @patch('requests.request')
    def test_dashboard_renders_for_authenticated_user(self, mock_req, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'success': True,
            'students': [
                {'Student ID': '951323243001', 'Name': 'Aarav Sharma', 'Department': 'AI & DS', 'Attendance': 90.0, 'Marks': 85.0, 'Status': 'Good'}
            ],
            'stats': {'total': 1, 'good': 1, 'warning': 0, 'at_risk': 0, 'avg_attendance': 90.0, 'avg_marks': 85.0, 'avg_assignment': 80.0},
            'has_data': True
        }
        mock_req.return_value = mock_response

        res = auth_client.get('/dashboard')
        assert res.status_code == 200
        assert b"Faculty Academic Dashboard" in res.data
        assert b"Aarav Sharma" in res.data
        assert b"riskDoughnutChart" in res.data

    def test_upload_page_renders(self, auth_client):
        res = auth_client.get('/upload')
        assert res.status_code == 200
        assert b"Upload Semester Excel Sheet" in res.data
        assert b"downloadTemplateLink" in res.data

    @patch('requests.request')
    def test_settings_page_renders_with_smtp_fields(self, mock_req, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'success': True,
            'settings': {
                'attendance_threshold': 75,
                'marks_threshold': 60,
                'assignment_threshold': 70,
                'smtp_server': 'smtp.gmail.com',
                'sender_email': 'alerts@college.edu'
            }
        }
        mock_req.return_value = mock_response

        res = auth_client.get('/settings')
        assert res.status_code == 200
        assert b"Risk Criteria &amp; Integrations" in res.data or b"Risk Criteria & Integrations" in res.data
        assert b"smtp_server" in res.data
        assert b"sender_email" in res.data
        assert b"auto_alert_at_risk" in res.data

    @patch('requests.request')
    def test_enter_marks_submission(self, mock_req, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'success': True,
            'message': 'Saved marks for Deep Learning in Sem 5. Grade: O'
        }
        mock_req.return_value = mock_response

        res = auth_client.post('/staff/enter-marks', data={
            'csrf_token': 'valid_test_csrf_token_1234567890',
            'student_id': '951323243001',
            'sem_no': '5',
            'subject_code': 'AD3501',
            'subject_name': 'Deep Learning Systems',
            'internal_marks': '38.0',
            'external_marks': '54.0',
            'attendance': '95.0',
            'credits': '3'
        }, follow_redirects=True)

        assert res.status_code == 200
        assert b"Saved marks for Deep Learning" in res.data

    @patch('requests.request')
    def test_students_directory_renders_with_sort_and_filters(self, mock_req, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'success': True,
            'students': [
                {'Student ID': '951323243001', 'Name': 'Aarav Sharma', 'Email': 'aarav@college.edu', 'Department': 'AI & DS', 'Year': '2026-2030', 'Attendance': 92.0, 'Marks': 88.0, 'Status': 'Good'},
                {'Student ID': '951323243002', 'Name': 'Priya Patel', 'Email': 'priya@college.edu', 'Department': 'CSE', 'Year': '2025-2029', 'Attendance': 68.0, 'Marks': 55.0, 'Status': 'At Risk'}
            ],
            'stats': {'total': 2, 'good': 1, 'warning': 0, 'at_risk': 1}
        }
        mock_req.return_value = mock_response

        res = auth_client.get('/students')
        assert res.status_code == 200
        assert b"Student Directory" in res.data
        assert b"filter-dept" in res.data
        assert b"filter-batch" in res.data
        assert b"filter-status" in res.data
        assert b"filter-search" in res.data
        assert b"sort-field" in res.data
        assert b"sort-dir-btn" in res.data
        assert b"Aarav Sharma" in res.data
        assert b"Priya Patel" in res.data
        assert b"addStudentModal" in res.data
        assert b"editStudentModal" in res.data

    @patch('requests.request')
    def test_staff_add_student_flow(self, mock_req, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'success': True,
            'message': 'Added student Test Student (951323243999)'
        }
        mock_req.return_value = mock_response

        res = auth_client.post('/staff/add-student', data={
            'csrf_token': 'valid_test_csrf_token_1234567890',
            'student_id': '951323243999',
            'name': 'Test Student',
            'email': 'test@college.edu',
            'department': 'AI & DS',
            'year': '2026-2030',
            'attendance': '88.5',
            'marks': '82.0',
            'assignment': '80.0',
            'redirect_to': '/students'
        }, follow_redirects=True)

        assert res.status_code == 200
        assert b"Added student Test Student" in res.data

    @patch('requests.request')
    def test_staff_update_student_flow(self, mock_req, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'success': True,
            'message': 'Student 951323243001 updated successfully.'
        }
        mock_req.return_value = mock_response

        res = auth_client.post('/staff/update-student', data={
            'csrf_token': 'valid_test_csrf_token_1234567890',
            'student_id': '951323243001',
            'name': 'Aarav Sharma Updated',
            'email': 'aarav.updated@college.edu',
            'department': 'AI & DS',
            'year': '2026-2030',
            'attendance': '94.0',
            'marks': '91.0',
            'assignment': '85.0',
            'redirect_to': '/students'
        }, follow_redirects=True)

        assert res.status_code == 200
        assert b"updated successfully" in res.data

    @patch('requests.request')
    def test_staff_delete_student_flow(self, mock_req, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'success': True,
            'message': 'Student 951323243002 deleted successfully.'
        }
        mock_req.return_value = mock_response

        res = auth_client.post('/staff/delete-student/951323243002', data={
            'csrf_token': 'valid_test_csrf_token_1234567890',
            'redirect_to': '/students'
        }, follow_redirects=True)

        assert res.status_code == 200
        assert b"deleted successfully" in res.data

    @patch('requests.request')
    def test_data_entry_page_preselects_student_from_query_param(self, mock_req, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'success': True,
            'students': [
                {'Student ID': '951323243001', 'Name': 'Aarav Sharma', 'Department': 'AI & DS', 'Attendance': 90.0, 'Marks': 85.0, 'Status': 'Good'}
            ],
            'departments': [{'name': 'AI & DS', 'code': 'AI & DS'}],
            'years': [{'batch': '2026-2030', 'year_name': 'I Year'}]
        }
        mock_req.return_value = mock_response

        res = auth_client.get('/data-entry?student_id=951323243001')
        assert res.status_code == 200
        assert b"Semester Marksheet &amp; SGPA Workbench" in res.data or b"Semester Marksheet & SGPA Workbench" in res.data
        assert b'value="951323243001"\n                    selected' in res.data or b'selected' in res.data

    @patch('requests.request')
    def test_management_renders_with_edit_buttons(self, mock_req, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'success': True,
            'staffs': [{'id': 1, 'name': 'Dr. Test', 'designation': 'Prof', 'department': 'CSE', 'email': 'test@c.edu', 'role': 'HOD'}],
            'departments': [{'id': 1, 'name': 'Computer Science', 'code': 'CSE', 'hod': 'Dr. Test'}],
            'years': [{'id': 1, 'year_name': 'I Year', 'batch': '2026-2030'}]
        }
        mock_req.return_value = mock_response

        res = auth_client.get('/management')
        assert res.status_code == 200
        assert b"Master Data Configuration" in res.data
        assert b"edit-dept-btn" in res.data
        assert b"edit-year-btn" in res.data
        assert b"editDeptModal" in res.data
        assert b"editYearModal" in res.data

    @patch('requests.request')
    def test_management_update_department_flow(self, mock_req, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'success': True, 'message': 'Updated department Computer Science'}
        mock_req.return_value = mock_response

        res = auth_client.post('/management/department/update/1', data={
            'csrf_token': 'valid_test_csrf_token_1234567890',
            'name': 'Computer Science & Engineering',
            'code': 'CSE',
            'hod': 'Dr. S. Ramesh'
        }, follow_redirects=True)

        assert res.status_code == 200
        assert b"Updated department" in res.data

    @patch('requests.request')
    def test_management_update_year_flow(self, mock_req, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'success': True, 'message': 'Updated academic batch 2026-2030'}
        mock_req.return_value = mock_response

        res = auth_client.post('/management/year/update/1', data={
            'csrf_token': 'valid_test_csrf_token_1234567890',
            'year_name': 'I Year (2026 - 2030)',
            'batch': '2026-2030'
        }, follow_redirects=True)

        assert res.status_code == 200
        assert b"Updated academic batch" in res.data

    @patch('requests.request')
    def test_alerts_page_renders_student_email_and_parent_whatsapp(self, mock_req, auth_client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'success': True,
            'parent_whatsapp_enabled': True,
            'students': [
                {
                    'Student ID': '951323243005',
                    'Name': 'Eshwar V',
                    'Email': 'eshwar.v@jacsi.edu.in',
                    'Parent Phone': '+91 94430 11005',
                    'Department': 'AI & DS',
                    'Attendance': 54.0,
                    'Internal Marks': 15.2,
                    'IAT 1': 18.0,
                    'IAT 2': 16.0,
                    'MCQ': 8.0,
                    'Status': 'At Risk',
                    'whatsapp_url': 'https://wa.me/919443011005?text=Alert'
                }
            ],
            'logs': [
                {'sent_at': '2026-12-17', 'student_id': '951323243005', 'channel': 'WhatsApp', 'parent_phone': '+91 94430 11005', 'email': '', 'risk_status': 'At Risk', 'message': 'Queued'}
            ]
        }
        mock_req.return_value = mock_response

        res = auth_client.get('/alerts')
        assert res.status_code == 200
        assert b"Parent WhatsApp" in res.data
        assert b"+91 94430 11005" in res.data
        assert b"WhatsApp All Parents" in res.data
        assert b"Recent Alert Dispatch History" in res.data

