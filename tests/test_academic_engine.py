"""
Unit Tests for AcademicEngine (UGC 10-point scale, SGPA, CGPA, Standing Classification).
"""

import pytest
from services.common.academic_engine import AcademicEngine

class TestAcademicEngine:
    def test_grade_and_points_boundaries(self):
        # Outstanding (O) -> 10
        assert AcademicEngine.get_grade_and_points(100.0) == ('O', 10)
        assert AcademicEngine.get_grade_and_points(90.0) == ('O', 10)

        # Excellent (A+) -> 9
        assert AcademicEngine.get_grade_and_points(89.9) == ('A+', 9)
        assert AcademicEngine.get_grade_and_points(80.0) == ('A+', 9)

        # Very Good (A) -> 8
        assert AcademicEngine.get_grade_and_points(79.9) == ('A', 8)
        assert AcademicEngine.get_grade_and_points(70.0) == ('A', 8)

        # Good (B+) -> 7
        assert AcademicEngine.get_grade_and_points(69.9) == ('B+', 7)
        assert AcademicEngine.get_grade_and_points(60.0) == ('B+', 7)

        # Above Average (B) -> 6
        assert AcademicEngine.get_grade_and_points(59.9) == ('B', 6)
        assert AcademicEngine.get_grade_and_points(50.0) == ('B', 6)

        # Pass (C) -> 5
        assert AcademicEngine.get_grade_and_points(49.9) == ('C', 5)
        assert AcademicEngine.get_grade_and_points(45.0) == ('C', 5)

        # Reappear (U) -> 0
        assert AcademicEngine.get_grade_and_points(44.9) == ('U', 0)
        assert AcademicEngine.get_grade_and_points(0.0) == ('U', 0)
        assert AcademicEngine.get_grade_and_points(-10) == ('U', 0)

    def test_grade_and_points_invalid_inputs(self):
        assert AcademicEngine.get_grade_and_points(None) == ('U', 0)
        assert AcademicEngine.get_grade_and_points("invalid") == ('U', 0)

    def test_sgpa_calculation_all_pass(self):
        subjects = [
            {'subject_code': 'S1', 'total_marks': 95.0, 'credits': 4}, # O: 10 * 4 = 40
            {'subject_code': 'S2', 'total_marks': 85.0, 'credits': 3}, # A+: 9 * 3 = 27
            {'subject_code': 'S3', 'total_marks': 75.0, 'credits': 3}, # A: 8 * 3 = 24
        ]
        # Total credits = 10, Total GP = 91, SGPA = 9.1
        res = AcademicEngine.calculate_sgpa(subjects)
        assert res['sgpa'] == 9.1
        assert res['total_credits'] == 10
        assert res['earned_credits'] == 10
        assert res['arrear_count'] == 0
        assert res['status'] == 'Pass'

    def test_sgpa_calculation_with_arrear(self):
        subjects = [
            {'subject_code': 'S1', 'total_marks': 85.0, 'credits': 4}, # A+: 9 * 4 = 36
            {'subject_code': 'S2', 'total_marks': 35.0, 'credits': 4}, # U: 0 * 4 = 0 (arrear)
        ]
        # Total credits = 8, Earned = 4, Total GP = 36, SGPA = 4.5
        res = AcademicEngine.calculate_sgpa(subjects)
        assert res['sgpa'] == 4.5
        assert res['total_credits'] == 8
        assert res['earned_credits'] == 4
        assert res['arrear_count'] == 1
        assert res['status'] == 'Reappear'

    def test_sgpa_empty_list(self):
        res = AcademicEngine.calculate_sgpa([])
        assert res['sgpa'] == 0.0
        assert res['total_credits'] == 0
        assert res['arrear_count'] == 0

    def test_cgpa_calculation_and_standing(self):
        semesters = [
            {'sem_no': 1, 'sgpa': 8.5, 'total_credits': 20, 'earned_credits': 20, 'arrear_count': 0},
            {'sem_no': 2, 'sgpa': 9.0, 'total_credits': 20, 'earned_credits': 20, 'arrear_count': 0},
        ]
        # CGPA = (8.5*20 + 9.0*20)/40 = 8.75
        res = AcademicEngine.calculate_cgpa(semesters)
        assert res['cgpa'] == 8.75
        assert res['total_credits'] == 40
        assert res['earned_credits'] == 40
        assert res['total_arrears'] == 0
        assert res['standing'] == 'First Class with Distinction'
        assert not res['has_arrears']

    def test_cgpa_with_arrears_classification(self):
        semesters = [
            {'sem_no': 1, 'sgpa': 8.5, 'total_credits': 20, 'earned_credits': 16, 'arrear_count': 1},
            {'sem_no': 2, 'sgpa': 7.0, 'total_credits': 20, 'earned_credits': 20, 'arrear_count': 0},
        ]
        # CGPA = (8.5*20 + 7.0*20)/40 = 7.75
        res = AcademicEngine.calculate_cgpa(semesters)
        assert res['cgpa'] == 7.75
        assert res['total_arrears'] == 1
        assert res['standing'] == 'First Class' # Not distinction because has arrear
        assert res['has_arrears'] is True

    def test_cgpa_empty(self):
        res = AcademicEngine.calculate_cgpa([])
        assert res['cgpa'] == 0.0
        assert res['standing'] == 'Not Enrolled'

    def test_compute_internal_marks_scale(self):
        # Max scores: IAT1=50(12), IAT2=50(12), MCQ=20(8), Assignment=20(8) => 40.0
        assert AcademicEngine.compute_internal_marks(50, 50, 20, 20) == 40.0
        # Half scores: 25(6) + 25(6) + 10(4) + 10(4) => 20.0
        assert AcademicEngine.compute_internal_marks(25, 25, 10, 10) == 20.0
        # Clamping out-of-range inputs
        assert AcademicEngine.compute_internal_marks(999, 999, 999, 999) == 40.0
        assert AcademicEngine.compute_internal_marks(-5, -1, -2, -3) == 0.0

    def test_calculate_sgpa_auto_computes_internal_from_components(self):
        subjects = [
            {'subject_code': 'AD3501', 'iat1': 50, 'iat2': 50, 'mcq': 20, 'assignment': 20, 'external_marks': 50, 'credits': 3}
        ]
        res = AcademicEngine.calculate_sgpa(subjects)
        assert res['subjects'][0]['internal_marks'] == 40.0
        assert res['subjects'][0]['total_marks'] == 90.0
        assert res['subjects'][0]['grade'] == 'O'
