"""
Tests for StaffDatabase (CRUD, Settings, Mentorship, Audit Logs).
"""

import pytest

class TestStaffDatabase:
    def test_settings_crud(self, staff_db):
        settings = staff_db.get_settings()
        assert isinstance(settings, dict)
        assert 'attendance_threshold' in settings

        staff_db.save_setting('test_threshold', 88, 'Test description')
        updated = staff_db.get_settings()
        assert updated.get('test_threshold') == '88'

    def test_staff_crud(self, staff_db):
        initial = staff_db.get_staffs()
        initial_count = len(initial)

        # Add staff
        staff_id = staff_db.add_staff(
            name='Dr. Test Professor',
            designation='Associate Professor',
            department='Artificial Intelligence & Data Science',
            email='test.prof@college.edu',
            phone='+91 99999 11111',
            role='Senior Mentor'
        )
        assert staff_id is not None

        staffs = staff_db.get_staffs()
        assert len(staffs) == initial_count + 1
        prof = next(s for s in staffs if s['email'] == 'test.prof@college.edu')
        assert prof['name'] == 'Dr. Test Professor'

        # Delete staff
        staff_db.delete_staff(prof['id'])
        after_delete = staff_db.get_staffs()
        assert len(after_delete) == initial_count

    def test_department_crud(self, staff_db):
        dept_id = staff_db.add_department('Robotics Engineering', 'ROBO', 'Dr. Robot', 'robo@college.edu')
        assert dept_id is not None

        depts = staff_db.get_departments()
        assert any(d['code'] == 'ROBO' for d in depts)

        # Update department
        added = next(d for d in depts if d['code'] == 'ROBO')
        staff_db.update_department(added['id'], 'Advanced Robotics', 'ROBO-ADV', 'Dr. R. Robot', 'robo.adv@college.edu')
        updated_depts = staff_db.get_departments()
        updated = next(d for d in updated_depts if d['id'] == added['id'])
        assert updated['name'] == 'Advanced Robotics'
        assert updated['code'] == 'ROBO-ADV'

        # Clean up
        staff_db.delete_department(added['id'])
        assert not any(d['code'] == 'ROBO-ADV' for d in staff_db.get_departments())

    def test_academic_years_crud(self, staff_db):
        year_id = staff_db.add_academic_year('IV Year (2022 - 2026)', '2022-2026')
        assert year_id is not None

        years = staff_db.get_academic_years()
        assert any(y['batch'] == '2022-2026' for y in years)

        added = next(y for y in years if y['batch'] == '2022-2026')
        staff_db.update_academic_year(added['id'], 'IV Year (2022 - 2026) Honors', '2022-2026-H')
        updated_years = staff_db.get_academic_years()
        updated = next(y for y in updated_years if y['id'] == added['id'])
        assert updated['year_name'] == 'IV Year (2022 - 2026) Honors'
        assert updated['batch'] == '2022-2026-H'

        staff_db.delete_academic_year(added['id'])
        assert not any(y['batch'] == '2022-2026-H' for y in staff_db.get_academic_years())

    def test_mentorship_assignment(self, staff_db):
        staffs = staff_db.get_staffs()
        staff_id = staffs[0]['id'] if staffs else 1

        staff_db.assign_mentor(staff_id=staff_id, student_id='951323243005', academic_year='2026-2030', notes='Requires counseling')
        mentorships = staff_db.get_mentorships()
        assert len(mentorships) >= 1
        m = next(item for item in mentorships if item['student_id'] == '951323243005')
        assert m['staff_id'] == staff_id
        assert m['notes'] == 'Requires counseling'

    def test_alert_and_audit_logs(self, staff_db):
        # Alert log
        staff_db.log_alert('951323243005', 'eshwar@college.edu', 'Mid-term warning message', risk_status='At Risk')
        alerts = staff_db.get_alert_logs()
        assert len(alerts) >= 1
        assert alerts[0]['student_id'] == '951323243005'
        assert alerts[0]['risk_status'] == 'At Risk'

        # Audit log
        staff_db.log_audit('admin@college.edu', 'TEST_ACTION', 'SYSTEM', '101', 'Test audit details')
        audits = staff_db.get_audit_logs()
        assert len(audits) >= 1
        assert audits[0]['action'] == 'TEST_ACTION'
