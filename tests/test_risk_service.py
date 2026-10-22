"""
Unit Tests for Multi-Factor RiskService.
"""

import pytest
from services.risk_service import RiskService

class TestRiskService:
    @pytest.fixture
    def risk_service(self):
        return RiskService(attendance_threshold=75, marks_threshold=60, assignment_threshold=70)

    def test_evaluate_student_good(self, risk_service):
        student = {'Attendance': 90.0, 'Marks': 85.0, 'Assignment': 88.0}
        res = risk_service.evaluate_student(student)
        assert res['status'] == 'Good'
        assert res['status_color'] == 'green'
        assert res['risk_score'] < 30.0
        assert len(res['reasons']) >= 1

    def test_evaluate_student_warning(self, risk_service):
        # Attendance below 75 (e.g. 70%), but marks and assignment good
        student = {'Attendance': 70.0, 'Marks': 80.0, 'Assignment': 85.0}
        res = risk_service.evaluate_student(student)
        assert res['status'] == 'Warning'
        assert res['status_color'] == 'orange'
        assert any('Attendance below threshold' in r for r in res['reasons'])

    def test_evaluate_student_at_risk_critical_attendance(self, risk_service):
        # Attendance < 60%
        student = {'Attendance': 52.0, 'Marks': 75.0, 'Assignment': 80.0}
        res = risk_service.evaluate_student(student)
        assert res['status'] == 'Warning' or res['status'] == 'At Risk'
        assert any('Severe attendance shortage' in r for r in res['reasons'])

    def test_evaluate_student_at_risk_multiple_deficits(self, risk_service):
        student = {'Attendance': 55.0, 'Marks': 38.0, 'Assignment': 45.0}
        res = risk_service.evaluate_student(student)
        assert res['status'] == 'At Risk'
        assert res['status_color'] == 'red'
        assert res['risk_score'] >= 50.0
        assert len(res['reasons']) >= 2
        assert 'remedial' in res['recommendation'].lower() or 'counseling' in res['recommendation'].lower()

    def test_evaluate_dataset(self, risk_service):
        students = [
            {'Student ID': '101', 'Attendance': 95.0, 'Marks': 90.0, 'Assignment': 92.0}, # Good
            {'Student ID': '102', 'Attendance': 72.0, 'Marks': 75.0, 'Assignment': 80.0}, # Warning
            {'Student ID': '103', 'Attendance': 50.0, 'Marks': 35.0, 'Assignment': 40.0}  # At Risk
        ]
        eval_students, stats = risk_service.evaluate_dataset(students)
        assert len(eval_students) == 3
        assert stats['total'] == 3
        assert stats['good'] == 1
        assert stats['warning'] == 1
        assert stats['at_risk'] == 1
        assert stats['avg_attendance'] == round((95.0 + 72.0 + 50.0) / 3, 1)
        assert stats['avg_marks'] == round((90.0 + 75.0 + 35.0) / 3, 1)

    def test_evaluate_empty_dataset(self, risk_service):
        eval_students, stats = risk_service.evaluate_dataset([])
        assert eval_students == []
        assert stats['total'] == 0
        assert stats['avg_attendance'] == 0.0
