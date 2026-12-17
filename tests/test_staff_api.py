"""
Tests for Staff Backend REST API Endpoints.
"""

import pytest
from unittest.mock import patch, MagicMock

class TestStaffAPI:
    def test_staff_health(self, staff_client):
        res = staff_client.get('/health')
        assert res.status_code == 200
        data = res.get_json()
        assert data['status'] == 'healthy'
        assert data['service'] == 'Staff Backend Service'
        assert data['database'] == 'connected'

    def test_staff_dashboard(self, staff_client):
        res = staff_client.get('/api/v1/staff/dashboard')
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert 'students' in data
        assert 'stats' in data

    def test_staff_analytics(self, staff_client):
        res = staff_client.get('/api/v1/staff/analytics')
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert 'dept_stats' in data
        assert 'stats' in data

    def test_staff_alerts(self, staff_client):
        res = staff_client.get('/api/v1/staff/alerts')
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert 'students' in data
        assert 'logs' in data

    def test_staff_settings_get_and_post(self, staff_client):
        # 1. GET settings
        res = staff_client.get('/api/v1/staff/settings')
        assert res.status_code == 200
        settings = res.get_json()['settings']
        assert 'attendance_threshold' in settings
        assert 'auto_alert_at_risk' in settings

        # 2. POST update settings
        post_res = staff_client.post('/api/v1/staff/settings', json={
            'attendance_threshold': 80,
            'marks_threshold': 65,
            'assignment_threshold': 75,
            'auto_alert_at_risk': '1',
            'alert_email_subject': 'Custom Notice: {student_name} ({student_id})',
            'alert_email_template': 'Hello {student_name}, your attendance is {attendance}%.'
        })
        assert post_res.status_code == 200
        assert post_res.get_json()['success'] is True

        # 3. Verify updated value
        check_res = staff_client.get('/api/v1/staff/settings')
        s_data = check_res.get_json()['settings']
        assert s_data['attendance_threshold'] == '80'
        assert s_data['auto_alert_at_risk'] == '1'
        assert s_data['alert_email_subject'] == 'Custom Notice: {student_name} ({student_id})'
        assert s_data['alert_email_template'] == 'Hello {student_name}, your attendance is {attendance}%.'

    @patch('requests.get')
    def test_auto_alert_scan_and_dispatch(self, mock_get, staff_client):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            'students': [
                {'Student ID': '951323243001', 'Name': 'Good Student', 'Email': 'good@college.edu', 'Attendance': 90.0, 'Marks': 85.0, 'Assignment': 85.0},
                {'Student ID': '951323243002', 'Name': 'At Risk Student', 'Email': 'risk@college.edu', 'Attendance': 50.0, 'Marks': 35.0, 'Assignment': 35.0}
            ]
        }
        mock_get.return_value = mock_resp

        res = staff_client.post('/api/v1/staff/auto-alert-scan')
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert data['succeeded'] >= 1
        assert len(data['dispatched']) >= 1
        assert data['dispatched'][0]['student_id'] == '951323243002'
        assert data['dispatched'][0]['success'] is True

    def test_staff_management_and_crud(self, staff_client):
        # 1. GET master data
        res = staff_client.get('/api/v1/staff/management')
        assert res.status_code == 200
        data = res.get_json()
        assert 'staffs' in data
        assert 'departments' in data
        assert 'years' in data

        # 2. Add department
        add_dept_res = staff_client.post('/api/v1/staff/management/dept/add', json={
            'name': 'Mechanical Engineering',
            'code': 'MECH',
            'hod': 'Dr. M. Tech'
        })
        assert add_dept_res.status_code == 200
        assert add_dept_res.get_json()['success'] is True

        # Update department
        update_dept_res = staff_client.post('/api/v1/staff/management/dept/update/1', json={
            'name': 'Artificial Intelligence & Machine Learning',
            'code': 'AI&ML',
            'hod': 'Dr. G. Evangeline'
        })
        assert update_dept_res.status_code == 200
        assert update_dept_res.get_json()['success'] is True

        # Add & Update academic year
        add_year_res = staff_client.post('/api/v1/staff/management/year/add', json={
            'year_name': 'II Year (2025 - 2029)',
            'batch': '2025-2029'
        })
        assert add_year_res.status_code == 200
        assert add_year_res.get_json()['success'] is True

        update_year_res = staff_client.post('/api/v1/staff/management/year/update/1', json={
            'year_name': 'III Year (2023 - 2027) Core',
            'batch': '2023-2027'
        })
        assert update_year_res.status_code == 200
        assert update_year_res.get_json()['success'] is True

        # 3. Add staff
        add_staff_res = staff_client.post('/api/v1/staff/management/staff/add', json={
            'name': 'Prof. John Doe',
            'designation': 'Assistant Professor',
            'department': 'Mechanical Engineering',
            'email': 'john.doe@college.edu'
        })
        assert add_staff_res.status_code == 200
        assert add_staff_res.get_json()['success'] is True

        # 4. Update staff
        update_staff_res = staff_client.post('/api/v1/staff/management/staff/update/1', json={
            'name': 'Prof. John Doe Sr.',
            'designation': 'Associate Professor',
            'department': 'Mechanical Engineering',
            'email': 'john.doe.sr@college.edu',
            'phone': '+91 91234 56789',
            'role': 'Faculty Advisor'
        })
        assert update_staff_res.status_code == 200
        assert update_staff_res.get_json()['success'] is True

        # 5. Delete staff
        del_staff_res = staff_client.post('/api/v1/staff/management/staff/delete/1')
        assert del_staff_res.status_code == 200
        assert del_staff_res.get_json()['success'] is True

    def test_staff_mentorship_endpoints(self, staff_client):
        # 1. Assign mentorship
        assign_res = staff_client.post('/api/v1/staff/mentorship/assign', json={
            'staff_id': 1,
            'student_id': '951323243001',
            'academic_year': '2026-2030',
            'notes': 'Strong academic aptitude, assigned to honors research.'
        })
        assert assign_res.status_code == 200
        assert assign_res.get_json()['success'] is True

        # 2. Get mentorship list
        list_res = staff_client.get('/api/v1/staff/mentorship')
        assert list_res.status_code == 200
        data = list_res.get_json()
        assert data['success'] is True
        assert len(data['mentorships']) >= 1

    def test_chat_assistant_empty_query(self, staff_client):
        res = staff_client.post('/api/v1/staff/chat', json={'query': ''})
        assert res.status_code == 200
        assert 'valid question' in res.get_json()['answer'].lower()

    @patch('requests.get')
    def test_parent_whatsapp_alert_single_and_bulk(self, mock_get, staff_client):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            'students': [
                {
                    'Student ID': '951323243005',
                    'Name': 'Eshwar V',
                    'Email': 'eshwar.v@jacsi.edu.in',
                    'Parent Phone': '+91 94430 11005',
                    'Department': 'AI & DS',
                    'Attendance': 54.0,
                    'Marks': 42.0,
                    'Assignment': 48.0,
                    'IAT 1': 18.0,
                    'IAT 2': 16.0,
                    'MCQ': 8.0,
                    'Internal Marks': 15.2
                }
            ]
        }
        mock_get.return_value = mock_resp

        # Single parent WhatsApp alert
        wa_res = staff_client.post('/api/v1/staff/send-parent-whatsapp', json={'student_id': '951323243005'})
        assert wa_res.status_code == 200
        wa_data = wa_res.get_json()
        assert wa_data['success'] is True
        assert 'https://wa.me/919443011005?text=' in wa_data['whatsapp_url']
        assert '15.2/40' in wa_data['text']

        # Bulk parent WhatsApp alert
        bulk_res = staff_client.post('/api/v1/staff/send-bulk-parent-whatsapp')
        assert bulk_res.status_code == 200
        b_data = bulk_res.get_json()
        assert b_data['success'] is True
        assert b_data['succeeded'] == 1

        # Verify alerts endpoint includes whatsapp_url and logged entries
        alerts_res = staff_client.get('/api/v1/staff/alerts')
        assert alerts_res.status_code == 200
        a_data = alerts_res.get_json()
        assert a_data['students'][0]['whatsapp_url'].startswith('https://wa.me/')
        assert any(l.get('channel') == 'WhatsApp' for l in a_data['logs'])
