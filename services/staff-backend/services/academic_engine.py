"""
Academic Calculation Engine for EduSense System.
Implements official UGC and Anna University 10-point Letter Grading Scale,
Credit-Weighted SGPA, Cumulative CGPA, and Academic Performance Classification.
"""

from typing import Dict, List, Tuple, Any

try:
    import os
    import sys
    common_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'common'))
    if os.path.isdir(common_path):
        if common_path not in sys.path:
            sys.path.insert(0, common_path)
        from academic_engine import AcademicEngine as _CommonEngine
        AcademicEngine = _CommonEngine
    else:
        raise ImportError("common package not mounted")
except Exception:
    class AcademicEngine:
        GRADE_POINTS = {
            'O': 10, 'A+': 9, 'A': 8, 'B+': 7, 'B': 6, 'C': 5,
            'U': 0, 'RA': 0, 'SA': 0, 'W': 0
        }

        @staticmethod
        def get_grade_and_points(total_marks: float) -> Tuple[str, int]:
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
            return 'U', 0

        @staticmethod
        def compute_internal_marks(
            iat1: float = 0.0,
            iat2: float = 0.0,
            mcq: float = 0.0,
            assignment: float = 0.0,
        ) -> float:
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
            if not subjects:
                return {
                    'sgpa': 0.0, 'total_credits': 0, 'earned_credits': 0,
                    'total_marks': 0.0, 'avg_marks': 0.0, 'arrear_count': 0,
                    'status': 'Pass', 'subjects': []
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
                else:
                    internal = float(raw_internal or 0.0)

                sub_copy['iat1'] = round(iat1, 1)
                sub_copy['iat2'] = round(iat2, 1)
                sub_copy['mcq'] = round(mcq, 1)
                sub_copy['assignment'] = round(assignment, 1)
                sub_copy['internal_marks'] = round(internal, 1)

                if 'total_marks' in sub_copy and sub_copy['total_marks'] is not None:
                    tot = float(sub_copy['total_marks'])
                else:
                    external = float(sub_copy.get('external_marks', 0.0) or 0.0)
                    tot = round(internal + external, 1)

                grade, gp = cls.get_grade_and_points(tot)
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
                'sgpa': sgpa, 'total_credits': total_credits, 'earned_credits': earned_credits,
                'total_marks': round(total_marks, 1), 'avg_marks': avg_marks,
                'arrear_count': arrear_count, 'status': status, 'subjects': enriched_subjects
            }

        @classmethod
        def calculate_cgpa(cls, semester_summaries: List[Dict[str, Any]]) -> Dict[str, Any]:
            if not semester_summaries:
                return {
                    'cgpa': 0.0, 'total_semesters': 0, 'total_credits': 0,
                    'earned_credits': 0, 'standing': 'Not Enrolled', 'has_arrears': False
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
            if cgpa >= 8.5 and total_arrears == 0:
                standing = 'First Class with Distinction'
            elif cgpa >= 6.5:
                standing = 'First Class'
            elif cgpa >= 5.0:
                standing = 'Second Class'
            else:
                standing = 'Academic Probation'
            return {
                'cgpa': cgpa, 'total_semesters': len(semester_summaries),
                'total_credits': total_credits, 'earned_credits': earned_credits,
                'total_arrears': total_arrears, 'standing': standing,
                'has_arrears': total_arrears > 0
            }
