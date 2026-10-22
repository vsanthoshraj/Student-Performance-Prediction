"""
Academic Calculation Engine for EduSense System.
Implements official UGC and Anna University 10-point Letter Grading Scale,
Credit-Weighted SGPA, Cumulative CGPA, and Academic Performance Classification.
"""

from typing import Dict, List, Tuple, Any, Optional

try:
    import os, sys
    common_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'common'))
    if common_path not in sys.path:
        sys.path.insert(0, common_path)
    from academic_engine import AcademicEngine as _CommonEngine
    AcademicEngine = _CommonEngine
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
                return 'U', 0
            if score >= 90: return 'O', 10
            elif score >= 80: return 'A+', 9
            elif score >= 70: return 'A', 8
            elif score >= 60: return 'B+', 7
            elif score >= 50: return 'B', 6
            elif score >= 45: return 'C', 5
            return 'U', 0

        @classmethod
        def compute_sgpa(cls, marks_list: List[Dict[str, Any]]) -> Dict[str, Any]:
            if not marks_list:
                return {'sgpa': 0.0, 'total_credits': 0, 'earned_points': 0, 'has_arrear': False, 'status': 'PASS'}
            total_credits, earned_points, has_arrear = 0, 0, False
            for m in marks_list:
                credits = int(m.get('credits', 3) or 3)
                grade_pts = m.get('grade_points')
                if grade_pts is None:
                    tot = m.get('total_marks')
                    if tot is None:
                        tot = float(m.get('internal_marks', 0) or 0) + float(m.get('external_marks', 0) or 0)
                    _, pts = cls.get_grade_and_points(tot)
                else:
                    pts = int(grade_pts)
                if pts == 0: has_arrear = True
                total_credits += credits
                earned_points += (credits * pts)
            sgpa = round(earned_points / total_credits, 2) if total_credits > 0 else 0.0
            return {
                'sgpa': sgpa, 'total_credits': total_credits, 'earned_points': earned_points,
                'has_arrear': has_arrear, 'status': 'RA' if has_arrear else 'PASS'
            }

        @staticmethod
        def compute_cumulative_cgpa(sem_summaries: List[Dict[str, Any]]) -> Dict[str, Any]:
            if not sem_summaries:
                return {'cgpa': 0.0, 'standing': 'Good Standing', 'has_active_arrears': False, 'total_credits': 0}
            total_credits, weighted_points, has_arrears = 0, 0.0, False
            for sem in sem_summaries:
                c = int(sem.get('credits_registered', 0) or sem.get('total_credits', 0) or 22)
                sgpa = float(sem.get('sgpa', 0.0) or 0.0)
                if sem.get('status') in ['RA', 'FAIL'] or sem.get('has_arrear'):
                    has_arrears = True
                total_credits += c
                weighted_points += (c * sgpa)
            cgpa = round(weighted_points / total_credits, 2) if total_credits > 0 else 0.0
            if has_arrears: standing = 'Arrear / Remedial Required'
            elif cgpa >= 8.5: standing = 'First Class with Distinction'
            elif cgpa >= 7.0: standing = 'First Class'
            elif cgpa >= 5.5: standing = 'Second Class'
            else: standing = 'Pass Class'
            return {'cgpa': cgpa, 'standing': standing, 'has_active_arrears': has_arrears, 'total_credits': total_credits}
