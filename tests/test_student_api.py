"""
Tests for Student Backend REST API Endpoints.
"""

import pytest

class TestStudentAPI:
    def test_student_health(self, student_client):
        res = student_client.get('/health')
        assert res.status_code == 200
        data = res.get_json()
        assert data['status'] == 'healthy'
        assert data['service'] == 'Student Backend Service'
        assert data['database'] == 'connected'

    def test_student_list(self, student_client):
        res = student_client.get('/api/v1/student/list')
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert data['count'] >= 5
        assert len(data['students']) >= 5

    def test_student_profile(self, student_client):
        res = student_client.get('/api/v1/student/profile/951323243001?sem=5')
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert data['student']['Student ID'] == '951323243001'
        assert 'cgpa' in data
        assert 'sem_summaries' in data

    def test_add_single_student(self, student_client):
        res = student_client.post('/api/v1/student/add-single', json={
            'student_id': '951323243777',
            'name': 'Pooja V',
            'email': 'pooja.v@jacsi.edu.in',
            'department': 'Artificial Intelligence & Data Science',
            'year': 'I Year',
            'batch': '2026-2030'
        })
        assert res.status_code == 200
        assert res.get_json()['success'] is True

        # Verify profile is now accessible
        prof_res = student_client.get('/api/v1/student/profile/951323243777')
        assert prof_res.status_code == 200
        assert prof_res.get_json()['student']['Name'] == 'Pooja V'

    def test_enter_marks_and_sgpa_calculation(self, student_client):
        s_id = '951323243777'
        student_client.post('/api/v1/student/add-single', json={
            'student_id': s_id,
            'name': 'Pooja V',
            'email': 'pooja.v@jacsi.edu.in'
        })
        res = student_client.post('/api/v1/student/enter-marks', json={
            'student_id': s_id,
            'sem_no': 1,
            'subject_code': 'MA3151',
            'subject_name': 'Matrices and Calculus',
            'internal_marks': 38.0,
            'external_marks': 54.0,
            'attendance': 95.0,
            'credits': 4
        })
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert data['grade'] == 'O' # 92.0 -> 'O'
        assert data['grade_points'] == 10

        # Check profile to see sem_marks
        prof_res = student_client.get(f'/api/v1/student/profile/{s_id}?sem=1')
        assert prof_res.status_code == 200
        prof_data = prof_res.get_json()
        assert len(prof_data['sem_marks']) >= 1
        assert prof_data['sem_marks'][0]['subject_code'] == 'MA3151'

    def test_enter_multi_subject_marks_batch(self, student_client):
        s_id = '951323243888'
        student_client.post('/api/v1/student/add-single', json={
            'student_id': s_id,
            'name': 'Kavya S',
            'email': 'kavya.s@jacsi.edu.in',
            'department': 'Artificial Intelligence & Data Science'
        })

        subjects_payload = [
            {'subject_code': 'AD3501', 'subject_name': 'Deep Learning', 'credits': 3, 'internal_marks': 35.0, 'external_marks': 50.0, 'attendance': 90.0},
            {'subject_code': 'CW3551', 'subject_name': 'Big Data Technologies', 'credits': 3, 'internal_marks': 32.0, 'external_marks': 48.0, 'attendance': 88.0},
            {'subject_code': 'CS3591', 'subject_name': 'Computer Networks', 'credits': 4, 'internal_marks': 36.0, 'external_marks': 54.0, 'attendance': 92.0}
        ]

        res = student_client.post('/api/v1/student/enter-marks', json={
            'student_id': s_id,
            'sem_no': 5,
            'subjects': subjects_payload
        })
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        assert data['count'] == 3
        assert data['sgpa'] > 8.0

        prof_res = student_client.get(f'/api/v1/student/profile/{s_id}?sem=5')
        assert prof_res.status_code == 200
        prof_data = prof_res.get_json()
        assert len(prof_data['sem_marks']) == 3

    def test_student_advising_records(self, student_client):
        s_id = '951323243002'
        # 1. Add advising record
        add_res = student_client.post('/api/v1/student/advising/add', json={
            'student_id': s_id,
            'staff_id': 2,
            'notes': 'Discussion on cloud computing certification path',
            'action_plan': 'Enroll in AWS Academy certification',
            'target_date': '2026-11-30'
        })
        assert add_res.status_code == 200
        assert add_res.get_json()['success'] is True

        # 2. Get advising records
        get_res = student_client.get(f'/api/v1/student/advising/{s_id}')
        assert get_res.status_code == 200
        records = get_res.get_json()['records']
        assert len(records) >= 1
        assert 'certification' in records[0]['action_plan']

    def test_update_student(self, student_client):
        s_id = '951323243001'
        res = student_client.post('/api/v1/student/update', json={
            'student_id': s_id,
            'name': 'Abinaya S Updated',
            'email': 'abinaya.updated@jacsi.edu.in',
            'department': 'Artificial Intelligence & Data Science',
            'year': '2026-2030',
            'batch': '2026-2030',
            'phone': '+91 99999 88888',
            'attendance': 92.5,
            'marks': 88.0,
            'assignment': 95.0,
            'status': 'Good'
        })
        assert res.status_code == 200
        assert res.get_json()['success'] is True

        # Verify the update persisted
        prof_res = student_client.get(f'/api/v1/student/profile/{s_id}')
        assert prof_res.status_code == 200
        st = prof_res.get_json()['student']
        assert st['Name'] == 'Abinaya S Updated'
        assert st['Email'] == 'abinaya.updated@jacsi.edu.in'
        assert float(st['Attendance']) == 92.5

    def test_delete_student(self, student_client):
        s_id = '951323243999'
        # Add a student first
        student_client.post('/api/v1/student/add-single', json={
            'student_id': s_id,
            'name': 'Temp Student',
            'email': 'temp@jacsi.edu.in'
        })

        # Delete student
        del_res = student_client.post(f'/api/v1/student/delete/{s_id}')
        assert del_res.status_code == 200
        assert del_res.get_json()['success'] is True

        # Verify profile is now 404
        prof_res = student_client.get(f'/api/v1/student/profile/{s_id}')
        assert prof_res.status_code == 404

    def test_enter_marks_with_iat1_iat2_mcq_assignment_and_parent_phone(self, student_client):
        s_id = '951323243778'
        add_res = student_client.post('/api/v1/student/add-single', json={
            'student_id': s_id,
            'name': 'Meena R',
            'email': 'meena.r@jacsi.edu.in',
            'parent_phone': '+91 98765 11223',
            'department': 'Artificial Intelligence & Data Science',
            'year': 'III Year'
        })
        assert add_res.status_code == 200

        marks_res = student_client.post('/api/v1/student/enter-marks', json={
            'student_id': s_id,
            'sem_no': 5,
            'subjects': [
                {
                    'subject_code': 'AD3501',
                    'subject_name': 'Deep Learning',
                    'credits': 3,
                    'iat1': 50.0,
                    'iat2': 50.0,
                    'mcq': 20.0,
                    'assignment': 20.0,
                    'external_marks': 52.0,
                    'attendance': 91.0
                }
            ]
        })
        assert marks_res.status_code == 200
        assert marks_res.get_json()['success'] is True

        prof_res = student_client.get(f'/api/v1/student/profile/{s_id}?sem=5')
        assert prof_res.status_code == 200
        pdata = prof_res.get_json()
        assert pdata['student']['Parent Phone'] == '+91 98765 11223'
        assert pdata['student']['Internal Marks'] == 40.0
        assert pdata['sem_marks'][0]['iat1'] == 50.0
        assert pdata['sem_marks'][0]['iat2'] == 50.0
        assert pdata['sem_marks'][0]['mcq'] == 20.0
        assert pdata['sem_marks'][0]['assignment'] == 20.0
        assert pdata['sem_marks'][0]['internal_marks'] == 40.0
        assert pdata['sem_marks'][0]['total_marks'] == 92.0
