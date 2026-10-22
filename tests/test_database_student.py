"""
Tests for StudentDatabase (CRUD, Semester Marks, SGPA/CGPA Summaries, Advising Records).
"""

import pytest

class TestStudentDatabase:
    def test_students_retrieval(self, student_db):
        students = student_db.get_students()
        assert isinstance(students, list)
        assert len(students) >= 5
        s1 = students[0]
        assert 'Student ID' in s1
        assert 'Name' in s1
        assert 'Marks' in s1

    def test_get_student_by_id(self, student_db):
        st = student_db.get_student_by_id('951323243001')
        assert st is not None
        assert st['Name'] == 'Aarav Sharma'
        assert st['Department'] == 'Artificial Intelligence & Data Science'

    def test_add_single_student(self, student_db):
        student_db.add_single_student(
            student_id='951323243999',
            name='Kavya Sundaram',
            email='kavya.s@jacsi.edu.in',
            department='AI & DS',
            year='I Year',
            batch='2026-2030'
        )
        st = student_db.get_student_by_id('951323243999')
        assert st is not None
        assert st['Name'] == 'Kavya Sundaram'
        assert st['Email'] == 'kavya.s@jacsi.edu.in'

    def test_save_students_batch(self, student_db):
        batch = [
            {'Student ID': '951323243888', 'Name': 'Batch Student 1', 'Email': 'b1@jacsi.edu.in', 'Department': 'AI & DS', 'Year': 'II Year', 'Attendance': 90.0, 'Marks': 85.0, 'Assignment': 80.0},
            {'Student ID': '951323243889', 'Name': 'Batch Student 2', 'Email': 'b2@jacsi.edu.in', 'Department': 'AI & DS', 'Year': 'II Year', 'Attendance': 65.0, 'Marks': 50.0, 'Assignment': 60.0}
        ]
        student_db.save_students(batch)
        s1 = student_db.get_student_by_id('951323243888')
        s2 = student_db.get_student_by_id('951323243889')
        assert s1 is not None and s1['Marks'] == 85.0
        assert s2 is not None and s2['Marks'] == 50.0

    def test_semester_marks_and_summary(self, student_db, sample_subject_marks):
        s_id = '951323243001'
        sem_no = 5
        student_db.save_student_sem_marks(s_id, sem_no, sample_subject_marks)

        retrieved_marks = student_db.get_student_sem_marks(s_id, sem_no)
        assert len(retrieved_marks) == 3
        assert any(m['subject_code'] == 'AD3501' for m in retrieved_marks)

        student_db.save_student_sem_summary(
            student_id=s_id,
            sem_no=sem_no,
            total_credits=10,
            earned_credits=10,
            total_marks=235.0,
            avg_marks=78.3,
            sgpa=8.2,
            attendance=92.0,
            arrear_count=0,
            status='Pass'
        )

        summaries = student_db.get_student_sem_summaries(s_id)
        assert len(summaries) >= 1
        sem5_summary = next(s for s in summaries if s['sem_no'] == 5)
        assert sem5_summary['sgpa'] == 8.2
        assert sem5_summary['status'] == 'Pass'

    def test_update_student_cgpa(self, student_db):
        s_id = '951323243001'
        student_db.update_student_cgpa(s_id, 9.12)
        st = student_db.get_student_by_id(s_id)
        assert st['CGPA'] == 9.12

    def test_advising_records(self, student_db):
        s_id = '951323243003'
        rec_id = student_db.add_advising_record(
            student_id=s_id,
            advised_by_staff_id=1,
            notes='Advised student to attend additional lab hours for algorithms',
            action_plan='Weekly coding problem submissions',
            target_date='2026-10-15'
        )
        assert rec_id is not None

        records = student_db.get_advising_records(s_id)
        assert len(records) >= 1
        assert records[0]['student_id'] == s_id
        assert 'algorithms' in records[0]['advising_notes']
