"""
Multi-Factor Academic Risk Prediction Engine for EduSense System.
Implements weighted risk assessment, deficit factor breakdown, confidence metrics,
and targeted intervention recommendations.
"""

import os
from typing import Dict, List, Tuple, Any

class RiskService:
    """
    Multi-factor risk prediction engine.
    Weights:
        - Attendance Deficit: 35%
        - Internal Assessment Deficit: 45%
        - Assignment Deficit: 20%
    """
    def __init__(self, attendance_threshold: int = None, marks_threshold: int = None, assignment_threshold: int = None):
        self.attendance_threshold = int(attendance_threshold if attendance_threshold is not None else os.getenv('ATTENDANCE_THRESHOLD', 75))
        self.marks_threshold = int(marks_threshold if marks_threshold is not None else os.getenv('MARKS_THRESHOLD', 60))
        self.assignment_threshold = int(assignment_threshold if assignment_threshold is not None else os.getenv('ASSIGNMENT_THRESHOLD', 70))

    def evaluate_student(self, student: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluates a student's risk profile based on multiple performance indicators.
        Returns:
            - status: 'Good' | 'Warning' | 'At Risk' | 'Critical'
            - status_color: 'green' | 'orange' | 'red' | 'darkred'
            - risk_score: float (0.0 to 100.0)
            - reasons: List[str]
            - recommendation: str
            - metrics: Dict
        """
        try:
            attendance = float(student.get('Attendance', student.get('attendance', 0.0)) or 0.0)
        except (ValueError, TypeError):
            attendance = 0.0

        try:
            marks = float(student.get('Marks', student.get('marks', 0.0)) or 0.0)
        except (ValueError, TypeError):
            marks = 0.0

        try:
            assignment = float(student.get('Assignment', student.get('assignment', 0.0)) or 0.0)
        except (ValueError, TypeError):
            assignment = 0.0

        def _safe_float(key1, key2):
            try:
                return float(student.get(key1, student.get(key2, 0.0)) or 0.0)
            except (ValueError, TypeError):
                return 0.0

        iat1 = min(50.0, max(0.0, _safe_float('IAT 1', 'iat1')))
        iat2 = min(50.0, max(0.0, _safe_float('IAT 2', 'iat2')))
        mcq = min(20.0, max(0.0, _safe_float('MCQ', 'mcq')))
        internal_marks = min(40.0, max(0.0, _safe_float('Internal Marks', 'internal_marks')))

        # Cap between 0 and 100
        attendance = min(100.0, max(0.0, attendance))
        marks = min(100.0, max(0.0, marks))
        assignment = min(100.0, max(0.0, assignment))

        reasons = []
        recommendations = []

        # Deficit calculation (distance from 100 normalized)
        # Higher deficit = Higher risk
        att_deficit = max(0.0, 100.0 - attendance)
        marks_deficit = max(0.0, 100.0 - marks)
        ass_deficit = max(0.0, 100.0 - assignment)

        # Multi-factor composite risk score (0 to 100)
        composite_risk = (att_deficit * 0.35) + (marks_deficit * 0.45) + (ass_deficit * 0.20)
        risk_score = round(composite_risk, 1)

        # Detailed Factor Evaluation
        critical_count = 0
        minor_count = 0

        # Attendance Check
        if attendance < 60.0:
            reasons.append(f"Severe attendance shortage ({attendance:.1f}% vs required {self.attendance_threshold}%). Exam debarment risk.")
            critical_count += 1
            recommendations.append("Immediate faculty counseling, parent notification, and mandatory compensatory classes.")
        elif attendance < self.attendance_threshold:
            reasons.append(f"Attendance below threshold ({attendance:.1f}% vs required {self.attendance_threshold}%).")
            minor_count += 1
            recommendations.append("Weekly attendance tracking and mentor check-in.")

        # Marks Check
        if marks < 40.0:
            reasons.append(f"Critical academic deficiency (Internal score: {marks:.1f}/100, passing minimum 50).")
            critical_count += 1
            recommendations.append("Enrollment in remedial evening tutorials and subject peer tutoring.")
        elif marks < self.marks_threshold:
            reasons.append(f"Internal assessment below standard ({marks:.1f}/100 vs target {self.marks_threshold}).")
            minor_count += 1
            recommendations.append("Assign targeted chapter practice problems and quiz revisions.")

        # Assignment Check
        if assignment < 40.0:
            reasons.append(f"Substantial assignment submission deficit ({assignment:.1f}% completion).")
            critical_count += 1
            recommendations.append("Strict deadline extension with mandatory mentor submission sign-off.")
        elif assignment < self.assignment_threshold:
            reasons.append(f"Assignment completion below benchmark ({assignment:.1f}% vs target {self.assignment_threshold}%).")
            minor_count += 1
            recommendations.append("Encourage timely submission of weekly lab and module assignments.")

        # Detailed Internal Assessment Breakdown (when recorded)
        if internal_marks > 0 and internal_marks < 20.0:
            reasons.append(f"Low internal assessment score ({internal_marks:.1f}/40, minimum target 20/40).")
            minor_count += 1
            recommendations.append("Conduct targeted IAT revision and extra MCQ practice sessions.")
        if iat1 > 0 and iat1 < 25.0:
            reasons.append(f"IAT 1 score below passing benchmark ({iat1:.1f}/50).")
        if iat2 > 0 and iat2 < 25.0:
            reasons.append(f"IAT 2 score below passing benchmark ({iat2:.1f}/50).")
        if mcq > 0 and mcq < 10.0:
            reasons.append(f"MCQ assessment score below 50% ({mcq:.1f}/20).")

        # Classification
        if critical_count >= 2 or risk_score >= 60.0:
            status = 'At Risk'
            status_color = 'red'
        elif critical_count == 1 or minor_count >= 1 or risk_score >= 35.0:
            status = 'Warning'
            status_color = 'orange'
        else:
            status = 'Good'
            status_color = 'green'
            reasons.append("Consistently meeting or surpassing university performance expectations.")
            recommendations.append("Maintain positive trajectory and consider honors project mentoring.")

        return {
            'status': status,
            'status_color': status_color,
            'risk_score': risk_score,
            'reasons': reasons,
            'recommendation': " ".join(recommendations),
            'metrics': {
                'attendance': attendance,
                'marks': marks,
                'assignment': assignment,
                'iat1': iat1,
                'iat2': iat2,
                'mcq': mcq,
                'internal_marks': internal_marks,
            }
        }

    def evaluate_dataset(self, students_list: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Evaluates an entire cohort of students and generates aggregate analytics.
        """
        evaluated_students = []
        stats = {
            'total': len(students_list),
            'good': 0,
            'warning': 0,
            'at_risk': 0,
            'avg_attendance': 0.0,
            'avg_marks': 0.0,
            'avg_assignment': 0.0,
            'avg_internal': 0.0,
            'avg_iat1': 0.0,
            'avg_iat2': 0.0,
            'avg_mcq': 0.0,
            'avg_risk_score': 0.0,
            'attendance_counts': [0, 0, 0, 0, 0], # <50, 50-59, 60-74, 75-89, >=90
            'marks_counts': [0, 0, 0, 0, 0]       # <40, 40-49, 50-69, 70-84, >=85
        }

        if not students_list:
            return evaluated_students, stats

        tot_att = 0.0
        tot_marks = 0.0
        tot_ass = 0.0
        tot_int = 0.0
        tot_iat1 = 0.0
        tot_iat2 = 0.0
        tot_mcq = 0.0
        tot_risk = 0.0

        for student in students_list:
            res = self.evaluate_student(student)
            student_copy = dict(student)
            student_copy['Status'] = res['status']
            student_copy['StatusColor'] = res['status_color']
            student_copy['RiskScore'] = res['risk_score']
            student_copy['Reasons'] = res['reasons']
            student_copy['Recommendation'] = res['recommendation']
            evaluated_students.append(student_copy)

            # Accumulate stats
            if res['status'] == 'Good':
                stats['good'] += 1
            elif res['status'] == 'Warning':
                stats['warning'] += 1
            else:
                stats['at_risk'] += 1

            att = res['metrics']['attendance']
            marks = res['metrics']['marks']
            ass = res['metrics']['assignment']

            tot_att += att
            tot_marks += marks
            tot_ass += ass
            tot_int += res['metrics']['internal_marks']
            tot_iat1 += res['metrics']['iat1']
            tot_iat2 += res['metrics']['iat2']
            tot_mcq += res['metrics']['mcq']
            tot_risk += res['risk_score']

            # Attendance distribution
            if att < 50.0:
                stats['attendance_counts'][0] += 1
            elif att < 60.0:
                stats['attendance_counts'][1] += 1
            elif att < 75.0:
                stats['attendance_counts'][2] += 1
            elif att < 90.0:
                stats['attendance_counts'][3] += 1
            else:
                stats['attendance_counts'][4] += 1

            # Marks distribution
            if marks < 40.0:
                stats['marks_counts'][0] += 1
            elif marks < 50.0:
                stats['marks_counts'][1] += 1
            elif marks < 70.0:
                stats['marks_counts'][2] += 1
            elif marks < 85.0:
                stats['marks_counts'][3] += 1
            else:
                stats['marks_counts'][4] += 1

        n = stats['total']
        stats['avg_attendance'] = round(tot_att / n, 1)
        stats['avg_marks'] = round(tot_marks / n, 1)
        stats['avg_assignment'] = round(tot_ass / n, 1)
        stats['avg_internal'] = round(tot_int / n, 1)
        stats['avg_iat1'] = round(tot_iat1 / n, 1)
        stats['avg_iat2'] = round(tot_iat2 / n, 1)
        stats['avg_mcq'] = round(tot_mcq / n, 1)
        stats['avg_risk_score'] = round(tot_risk / n, 1)

        return evaluated_students, stats
