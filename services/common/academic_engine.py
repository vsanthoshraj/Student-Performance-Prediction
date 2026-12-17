"""
Academic Calculation Engine for EduSense System.
Implements official UGC and Anna University 10-point Letter Grading Scale,
Credit-Weighted SGPA, Cumulative CGPA, and Academic Performance Classification.
"""

from typing import Dict, List, Tuple, Any, Optional

class AcademicEngine:
    """
    Standard academic evaluation engine.
    Grade Scale:
        90 - 100 : 'O'  (Outstanding, 10 GP)
        80 - 89  : 'A+' (Excellent, 9 GP)
        70 - 79  : 'A'  (Very Good, 8 GP)
        60 - 69  : 'B+' (Good, 7 GP)
        50 - 59  : 'B'  (Above Average, 6 GP)
        45 - 49  : 'C'  (Pass, 5 GP)
        < 45     : 'U'  (Reappear / Arrear, 0 GP)
    """

    GRADE_POINTS = {
        'O': 10,
        'A+': 9,
        'A': 8,
        'B+': 7,
        'B': 6,
        'C': 5,
        'U': 0,
        'RA': 0,
        'SA': 0,
        'W': 0
    }

    @staticmethod
    def get_grade_and_points(total_marks: float) -> Tuple[str, int]:
        """
        Calculate letter grade and grade points from total marks (0-100).
        """
        try:
            score = float(total_marks)
        except (ValueError, TypeError):
            score = 0.0

        if score >= 90.0:
            return 'O', 10
        elif score >= 80.0:
            return 'A+', 9
        elif score >= 70.0:
            return 'A', 8
        elif score >= 60.0:
            return 'B+', 7
        elif score >= 50.0:
            return 'B', 6
        elif score >= 45.0:
            return 'C', 5
        else:
            return 'U', 0

    @staticmethod
    def compute_internal_marks(
        iat1: float = 0.0,
        iat2: float = 0.0,
        mcq: float = 0.0,
        assignment: float = 0.0,
    ) -> float:
        """
        Compute internal marks (/40) from:
          - IAT 1 (/50) -> 12 marks
          - IAT 2 (/50) -> 12 marks
          - MCQ (/20) -> 8 marks
          - Assignment (/20) -> 8 marks
        """
        def _clamp(val, max_val):
            try:
                num = float(val or 0.0)
            except (ValueError, TypeError):
                num = 0.0
            return min(float(max_val), max(0.0, num))

        c_iat1 = _clamp(iat1, 50.0)
        c_iat2 = _clamp(iat2, 50.0)
        c_mcq = _clamp(mcq, 20.0)
        c_ass = _clamp(assignment, 20.0)

        internal = (c_iat1 / 50.0) * 12.0 + (c_iat2 / 50.0) * 12.0 + (c_mcq / 20.0) * 8.0 + (c_ass / 20.0) * 8.0
        return round(min(40.0, max(0.0, internal)), 1)

    @classmethod
    def calculate_sgpa(cls, subjects: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculates credit-weighted SGPA for a list of semester subjects.
        Each subject dict should contain:
            - 'total_marks' or ('internal_marks' and 'external_marks')
            - 'credits' (default 3)
            - Optional 'grade', 'grade_points'

        Returns:
            Dict containing:
                - sgpa: float (0.00 to 10.00)
                - total_credits: int
                - earned_credits: int
                - total_marks: float
                - avg_marks: float
                - arrear_count: int
                - status: 'Pass' | 'Reappear'
                - subjects: enriched subject list
        """
        if not subjects:
            return {
                'sgpa': 0.0,
                'total_credits': 0,
                'earned_credits': 0,
                'total_marks': 0.0,
                'avg_marks': 0.0,
                'arrear_count': 0,
                'status': 'Pass',
                'subjects': []
            }

        total_credits = 0
        earned_credits = 0
        weighted_grade_points = 0.0
        total_marks = 0.0
        arrear_count = 0
        enriched_subjects = []

        for sub in subjects:
            sub_copy = dict(sub)
            credits = int(sub_copy.get('credits', 3) or 3)

            iat1 = float(sub_copy.get('iat1', 0.0) or 0.0)
            iat2 = float(sub_copy.get('iat2', 0.0) or 0.0)
            mcq = float(sub_copy.get('mcq', 0.0) or 0.0)
            assignment = float(sub_copy.get('assignment', 0.0) or 0.0)
            raw_internal = sub_copy.get('internal_marks')
            if (raw_internal is None or float(raw_internal or 0.0) == 0.0) and any(v > 0 for v in (iat1, iat2, mcq, assignment)):
                internal = cls.compute_internal_marks(iat1, iat2, mcq, assignment)
                sub_copy['internal_marks'] = internal
            else:
                internal = float(raw_internal or 0.0)

            sub_copy['iat1'] = round(iat1, 1)
            sub_copy['iat2'] = round(iat2, 1)
            sub_copy['mcq'] = round(mcq, 1)
            sub_copy['assignment'] = round(assignment, 1)
            sub_copy['internal_marks'] = round(internal, 1)

            # Calculate total marks if not directly present
            if 'total_marks' in sub_copy and sub_copy['total_marks'] is not None:
                tot = float(sub_copy['total_marks'])
            else:
                external = float(sub_copy.get('external_marks', 0.0) or 0.0)
                tot = round(internal + external, 1)

            grade, gp = cls.get_grade_and_points(tot)
            # Allow manual override of grade if specified
            if sub_copy.get('grade') in cls.GRADE_POINTS:
                grade = sub_copy['grade']
                gp = cls.GRADE_POINTS[grade]

            sub_copy['total_marks'] = tot
            sub_copy['grade'] = grade
            sub_copy['grade_points'] = gp
            sub_copy['credits'] = credits

            total_credits += credits
            total_marks += tot

            if gp > 0:
                earned_credits += credits
                weighted_grade_points += (credits * gp)
            else:
                arrear_count += 1

            enriched_subjects.append(sub_copy)

        sgpa = round(weighted_grade_points / total_credits, 2) if total_credits > 0 else 0.0
        avg_marks = round(total_marks / len(subjects), 1) if subjects else 0.0
        status = 'Pass' if arrear_count == 0 and avg_marks >= 50.0 else 'Reappear'

        return {
            'sgpa': sgpa,
            'total_credits': total_credits,
            'earned_credits': earned_credits,
            'total_marks': round(total_marks, 1),
            'avg_marks': avg_marks,
            'arrear_count': arrear_count,
            'status': status,
            'subjects': enriched_subjects
        }

    @classmethod
    def calculate_cgpa(cls, semester_summaries: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculates cumulative CGPA across all completed semesters.
        Formula:
            CGPA = sum(SGPA_i * Credits_i) / sum(Credits_i)
        """
        if not semester_summaries:
            return {
                'cgpa': 0.0,
                'total_semesters': 0,
                'total_credits': 0,
                'earned_credits': 0,
                'standing': 'Not Enrolled',
                'has_arrears': False
            }

        total_credits = 0
        earned_credits = 0
        weighted_sgpa_sum = 0.0
        total_arrears = 0

        for sem in semester_summaries:
            sgpa = float(sem.get('sgpa', 0.0) or 0.0)
            credits = int(sem.get('total_credits', 20) or 20)
            e_credits = int(sem.get('earned_credits', credits) or credits)
            arrears = int(sem.get('arrear_count', 0) or 0)

            total_credits += credits
            earned_credits += e_credits
            total_arrears += arrears
            weighted_sgpa_sum += (sgpa * credits)

        cgpa = round(weighted_sgpa_sum / total_credits, 2) if total_credits > 0 else 0.0

        # Classification
        if cgpa >= 8.5 and total_arrears == 0:
            standing = 'First Class with Distinction'
        elif cgpa >= 6.5:
            standing = 'First Class'
        elif cgpa >= 5.0:
            standing = 'Second Class'
        else:
            standing = 'Academic Probation'

        return {
            'cgpa': cgpa,
            'total_semesters': len(semester_summaries),
            'total_credits': total_credits,
            'earned_credits': earned_credits,
            'total_arrears': total_arrears,
            'standing': standing,
            'has_arrears': total_arrears > 0
        }
