"""
End-to-End Cross-Service Integration Tests for EduSense Architecture.
Validates the complete academic data pipeline:
Ingestion -> Risk Scoring -> Database Segregation -> IAM Auth -> Marksheet & Advising.
"""

import os
import tempfile
import pytest
from services.excel_service import ExcelService
from services.risk_service import RiskService
from services.common.academic_engine import AcademicEngine

class TestFullIntegrationFlow:
    def test_complete_academic_lifecycle(self, staff_client, student_client, iam_client):
        # 1. Staff downloads / generates Semester 5 template
        with tempfile.TemporaryDirectory() as tmpdir:
            template_path = os.path.join(tmpdir, "Sem5_Upload.xlsx")
            test_students = [
                {'Student ID': '951326243001', 'Name': 'Student 1', 'Email': 's1@test.com', 'DOB': '2005-01-01', 'Department': 'Artificial Intelligence & Data Science', 'Year': 'III Year', 'Batch': '2026-2030', 'Attendance': 85.0, 'Marks': 80.0, 'Assignment': 75.0},
                {'Student ID': '951326243002', 'Name': 'Student 2', 'Email': 's2@test.com', 'DOB': '2005-02-02', 'Department': 'Artificial Intelligence & Data Science', 'Year': 'III Year', 'Batch': '2026-2030', 'Attendance': 90.0, 'Marks': 85.0, 'Assignment': 80.0},
                {'Student ID': '951326243003', 'Name': 'Student 3', 'Email': 's3@test.com', 'DOB': '2005-03-03', 'Department': 'Artificial Intelligence & Data Science', 'Year': 'III Year', 'Batch': '2026-2030', 'Attendance': 70.0, 'Marks': 65.0, 'Assignment': 60.0},
                {'Student ID': '951326243004', 'Name': 'Student 4', 'Email': 's4@test.com', 'DOB': '2005-04-04', 'Department': 'Artificial Intelligence & Data Science', 'Year': 'III Year', 'Batch': '2026-2030', 'Attendance': 95.0, 'Marks': 92.0, 'Assignment': 90.0},
                {'Student ID': '951326243005', 'Name': 'Student 5', 'Email': 's5@test.com', 'DOB': '2005-05-05', 'Department': 'Artificial Intelligence & Data Science', 'Year': 'III Year', 'Batch': '2026-2030', 'Attendance': 60.0, 'Marks': 45.0, 'Assignment': 50.0},
            ]
            ExcelService.generate_semester_excel_template(template_path, sem_no=5, batch="2026-2030", students=test_students)
            assert os.path.exists(template_path)

            # 2. Parse Excel and compute UGC subject marks & SGPA
            records, sem_map, err = ExcelService.parse_semester_excel(template_path, sem_no=5)
            assert err is None
            assert len(records) == 5

            # 3. Risk Engine evaluates cohort
            risk_srv = RiskService(attendance_threshold=75, marks_threshold=60, assignment_threshold=70)
            eval_students, cohort_stats = risk_srv.evaluate_dataset(records)
            assert len(eval_students) == 5
            assert cohort_stats['total'] == 5
            assert cohort_stats['avg_attendance'] > 0

            # 4. Ingest into Student Backend DB
            batch_payload = {
                'students': eval_students,
                'sem_map': sem_map
            }
            batch_res = student_client.post('/api/v1/student/save-batch', json=batch_payload)
            assert batch_res.status_code == 200
            assert batch_res.get_json()['success'] is True

            # 5. Provision and Authenticate first student in IAM
            target_student = eval_students[0]
            s_id = str(target_student['Student ID'])
            reg_res = iam_client.post('/api/v1/auth/register-student', json={
                'student_id': s_id,
                'name': target_student['Name'],
                'email': target_student['Email'],
                'password': 'StudentSecretPass1!'
            })
            assert reg_res.status_code == 200

            # 6. Student Logs in via IAM and obtains JWT
            login_res = iam_client.post('/api/v1/auth/login', json={
                'username': s_id,
                'password': 'StudentSecretPass1!',
                'role': 'student'
            })
            assert login_res.status_code == 200
            auth_data = login_res.get_json()
            assert auth_data['success'] is True
            token = auth_data['token']

            # Verify token
            verify_res = iam_client.post('/api/v1/auth/verify', headers={'Authorization': f'Bearer {token}'})
            assert verify_res.status_code == 200
            assert verify_res.get_json()['valid'] is True

            # 7. Student retrieves their Semester 5 marksheet
            profile_res = student_client.get(f'/api/v1/student/profile/{s_id}?sem=5')
            assert profile_res.status_code == 200
            prof = profile_res.get_json()
            assert prof['success'] is True
            assert prof['student']['Student ID'] == s_id
            assert len(prof['sem_marks']) > 0
            assert prof['cgpa'] > 0.0

            # 8. Staff assigns mentorship to student
            mentor_res = staff_client.post('/api/v1/staff/mentorship/assign', json={
                'staff_id': 1,
                'student_id': s_id,
                'academic_year': '2026-2030',
                'notes': 'High achiever - recommended for research grant.'
            })
            assert mentor_res.status_code == 200
            assert mentor_res.get_json()['success'] is True

            # 9. Advising action plan created in Student DB
            advising_res = student_client.post('/api/v1/student/advising/add', json={
                'student_id': s_id,
                'staff_id': 1,
                'notes': 'Semester 5 milestone review completed',
                'action_plan': 'Publish conference paper on Deep Learning Systems',
                'target_date': '2026-12-01'
            })
            assert advising_res.status_code == 200
            assert advising_res.get_json()['success'] is True
