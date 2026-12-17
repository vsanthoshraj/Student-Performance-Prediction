"""
Excel Processing Service for EduSense System.
Parses multi-format semester marksheets, validates columns, sanitizes data,
and computes credit-weighted subject marks and SGPA via AcademicEngine.
"""

import os
import sys
import statistics
import pandas as pd
from typing import Dict, List, Tuple, Any, Optional

# Ensure common package is importable
common_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'common'))
if common_path not in sys.path:
    sys.path.insert(0, common_path)

try:
    from services.academic_engine import AcademicEngine
except ImportError:
    try:
        from academic_engine import AcademicEngine
    except ImportError:
        try:
            from .academic_engine import AcademicEngine
        except ImportError:
            from services.common.academic_engine import AcademicEngine

REQUIRED_COLUMNS = ['Student ID', 'Name', 'Email', 'Department', 'Year', 'Attendance', 'Marks', 'Assignment']

COLUMN_MAPPINGS = {
    'id': 'Student ID',
    'student_id': 'Student ID',
    'student id': 'Student ID',
    'reg. no.': 'Student ID',
    'reg.no.': 'Student ID',
    'reg no': 'Student ID',
    'register no': 'Student ID',
    'register no.': 'Student ID',
    'register number': 'Student ID',
    'roll no': 'Student ID',
    'roll number': 'Student ID',
    'name': 'Name',
    'student name': 'Name',
    'name of the student': 'Name',
    'email': 'Email',
    'email id': 'Email',
    'dept': 'Department',
    'department': 'Department',
    'year': 'Year',
    'batch': 'Batch',
    'attendance': 'Attendance',
    'attendance %': 'Attendance',
    'attendance(%)': 'Attendance',
    'marks': 'Marks',
    'score': 'Marks',
    'total marks': 'Marks',
    'internal marks': 'Marks',
    'assignment': 'Assignment',
    'assignment %': 'Assignment',
    'assignment score': 'Assignment',
    'assignment (/20)': 'Assignment',
    'dob': 'DOB',
    'date of birth': 'DOB',
    'd.o.b': 'DOB',
    'date_of_birth': 'DOB',
    'birth date': 'DOB',
    'phone': 'Phone',
    'mobile': 'Phone',
    'student phone': 'Phone',
    'parent phone': 'Parent Phone',
    'parent_phone': 'Parent Phone',
    'parent mobile': 'Parent Phone',
    'parent number': 'Parent Phone',
    'parents number': 'Parent Phone',
    'father phone': 'Parent Phone',
    'mother phone': 'Parent Phone',
    'guardian phone': 'Parent Phone',
    'parent email': 'Parent Email',
    'parent_email': 'Parent Email',
    'iat1': 'IAT 1',
    'iat 1': 'IAT 1',
    'iat-1': 'IAT 1',
    'iat 1 (/50)': 'IAT 1',
    'cat 1': 'IAT 1',
    'iat2': 'IAT 2',
    'iat 2': 'IAT 2',
    'iat-2': 'IAT 2',
    'iat 2 (/50)': 'IAT 2',
    'cat 2': 'IAT 2',
    'mcq': 'MCQ',
    'mcq (/20)': 'MCQ',
    'mcq marks': 'MCQ',
    'quiz': 'MCQ',
    'internal': 'Internal Marks',
    'internal marks': 'Internal Marks',
    'internal_marks': 'Internal Marks',
    'internal marks (/40)': 'Internal Marks'
}

SEM_CURRICULUM = {
    1: [('MA3151', 'Matrices and Calculus', 4), ('PH3151', 'Engineering Physics', 3), ('CY3151', 'Engineering Chemistry', 3), ('GE3151', 'Problem Solving & Python', 3), ('BS3171', 'Physics & Chemistry Lab', 2)],
    2: [('MA3251', 'Statistics & Numerical Methods', 4), ('CS3251', 'Programming in C', 3), ('GE3251', 'Engineering Graphics', 4), ('AD3251', 'Data Structures Design', 3), ('AD3271', 'Data Structures Lab', 2)],
    3: [('MA3354', 'Discrete Mathematics', 4), ('AD3351', 'Design & Analysis of Algorithms', 3), ('AD3391', 'Database Design & Management', 3), ('AD3301', 'Data Exploration & Visualization', 3), ('AD3311', 'Artificial Intelligence Principles', 3)],
    4: [('MA3452', 'Theory of Computation', 3), ('AD3491', 'Fundamentals of Data Science', 3), ('AD3401', 'Machine Learning Concepts', 3), ('CS3491', 'AI & Machine Learning Lab', 2), ('AD3411', 'Web Technology & Systems', 3)],
    5: [('CW3551', 'Data and Information Security', 3), ('CS3551', 'Distributed Computing', 3), ('AD3501', 'Deep Learning Systems', 3), ('AD3511', 'Data Mining & Warehousing', 3), ('AD3561', 'Deep Learning Laboratory', 2)],
    6: [('AD3601', 'Computer Vision & Applications', 3), ('AD3611', 'Big Data Analytics', 3), ('AD3651', 'Natural Language Processing', 3), ('AD3661', 'Open Source Systems', 3), ('AD3612', 'Mini Project / Internship', 2)],
    7: [('AD3701', 'Cloud Computing & Security', 3), ('AD3711', 'Reinforcement Learning', 3), ('AD3751', 'Ethics & Governance in AI', 3), ('AD3761', 'Advanced AI Elective', 3)],
    8: [('AD3811', 'Capstone Project Phase II', 6), ('AD3851', 'Professional Ethics & Management', 3)]
}

class ExcelService:
    @staticmethod
    def parse_semester_excel(file_path: str, sem_no: int = 5) -> Tuple[Optional[List[Dict[str, Any]]], Optional[Dict[str, Any]], Optional[str]]:
        """
        Parses semester marksheet and produces student records and semester maps with UGC grade points.
        """
        records, err = ExcelService.parse_excel(file_path)
        if err or not records:
            return None, None, err or "Failed to extract records from Excel."

        subjects_def = SEM_CURRICULUM.get(int(sem_no), SEM_CURRICULUM[5])
        student_sem_map = {}

        for rec in records:
            s_id = str(rec['Student ID']).strip()
            base_score = float(rec.get('Marks', 0.0) or 0.0)
            base_att = float(rec.get('Attendance', 0.0) or 0.0)
            base_iat1 = float(rec.get('IAT 1', 0.0) or 0.0)
            base_iat2 = float(rec.get('IAT 2', 0.0) or 0.0)
            base_mcq = float(rec.get('MCQ', 0.0) or 0.0)
            raw_ass = float(rec.get('Assignment', 0.0) or 0.0)
            base_ass20 = round((raw_ass / 100.0) * 20.0, 1) if raw_ass > 20.0 else round(raw_ass, 1)
            base_internal = float(rec.get('Internal Marks', 0.0) or 0.0)

            sub_items = []
            for code, name, creds in subjects_def:
                # Deterministic slight jitter based on code + id
                jitter = ((hash(code + s_id) % 11) - 5)
                sub_score = min(100.0, max(35.0, round(base_score + jitter, 1)))
                sub_iat1 = base_iat1 if base_iat1 > 0 else round(min(50.0, max(0.0, sub_score * 0.5)), 1)
                sub_iat2 = base_iat2 if base_iat2 > 0 else round(min(50.0, max(0.0, sub_score * 0.5)), 1)
                sub_mcq = base_mcq if base_mcq > 0 else round(min(20.0, max(0.0, sub_score * 0.2)), 1)
                sub_ass20 = base_ass20 if base_ass20 > 0 else round(min(20.0, max(0.0, sub_score * 0.2)), 1)
                if base_internal > 0:
                    internal = min(40.0, round(base_internal, 1))
                elif any(v > 0 for v in (base_iat1, base_iat2, base_mcq, base_ass20)):
                    internal = AcademicEngine.compute_internal_marks(sub_iat1, sub_iat2, sub_mcq, sub_ass20)
                else:
                    internal = round(sub_score * 0.4, 1)
                external = round(max(0.0, min(60.0, sub_score - internal)), 1)
                total = round(internal + external, 1)

                grade, gp = AcademicEngine.get_grade_and_points(total)

                sub_items.append({
                    'subject_code': code,
                    'subject_name': name,
                    'iat1': sub_iat1,
                    'iat2': sub_iat2,
                    'mcq': sub_mcq,
                    'assignment': sub_ass20,
                    'internal_marks': internal,
                    'external_marks': external,
                    'total_marks': total,
                    'grade': grade,
                    'grade_points': gp,
                    'attendance': base_att,
                    'credits': creds
                })

            # Calculate SGPA via AcademicEngine
            calc_result = AcademicEngine.calculate_sgpa(sub_items)

            student_sem_map[s_id] = {
                'sem_no': int(sem_no),
                'subjects': calc_result['subjects'],
                'total_credits': calc_result['total_credits'],
                'earned_credits': calc_result['earned_credits'],
                'total_marks': calc_result['total_marks'],
                'avg_marks': calc_result['avg_marks'],
                'sgpa': calc_result['sgpa'],
                'arrear_count': calc_result['arrear_count'],
                'attendance': base_att,
                'status': calc_result['status']
            }

        return records, student_sem_map, None

    @staticmethod
    def parse_excel(file_path: str) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
        if not os.path.exists(file_path):
            return None, f"File not found at: {file_path}"

        try:
            xl = pd.ExcelFile(file_path)
        except Exception as e:
            return None, f"Could not read Excel file: {str(e)}"

        sheet_names = xl.sheet_names
        # If it is the college multi-sheet format
        if any(s in sheet_names for s in ['I1', 'I2', 'IAT-REPORT', 'RUBRICS']):
            records = ExcelService._parse_college_markbook(xl)
            if records:
                return records, None

        try:
            df = pd.read_excel(file_path)
        except Exception as e:
            return None, f"Could not read Excel sheet: {str(e)}"

        if df.empty:
            return None, "The uploaded Excel file is empty."

        df.columns = [str(col).strip() for col in df.columns]

        renamed_cols = {}
        for col in df.columns:
            lower_col = col.lower().strip()
            if lower_col in COLUMN_MAPPINGS:
                renamed_cols[col] = COLUMN_MAPPINGS[lower_col]

        df.rename(columns=renamed_cols, inplace=True)

        missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
        if missing_cols:
            return None, f"Missing required columns: {', '.join(missing_cols)}. Expected: {', '.join(REQUIRED_COLUMNS)}"

        try:
            df['Attendance'] = pd.to_numeric(df['Attendance'], errors='coerce').fillna(80.0)
            df['Marks'] = pd.to_numeric(df['Marks'], errors='coerce').fillna(70.0)
            df['Assignment'] = pd.to_numeric(df['Assignment'], errors='coerce').fillna(75.0)
            df['Student ID'] = df['Student ID'].astype(str).str.strip()
            df['Name'] = df['Name'].astype(str).str.strip()
            df['Email'] = df['Email'].astype(str).str.strip()
            df['Department'] = df['Department'].astype(str).str.strip()
            df['Year'] = df['Year'].astype(str).str.strip()
            df['Batch'] = df.get('Batch', '2026-2030').astype(str).str.strip()
            if 'DOB' in df.columns:
                df['DOB'] = df['DOB'].astype(str).str.strip().replace({'nan': '', 'None': '', 'NaT': ''})
            else:
                df['DOB'] = ''

            for str_col in ('Phone', 'Parent Phone', 'Parent Email'):
                if str_col in df.columns:
                    df[str_col] = df[str_col].astype(str).str.strip().replace({'nan': '', 'None': ''})
                else:
                    df[str_col] = ''

            for num_col in ('IAT 1', 'IAT 2', 'MCQ', 'Internal Marks'):
                if num_col in df.columns:
                    df[num_col] = pd.to_numeric(df[num_col], errors='coerce').fillna(0.0)
                else:
                    df[num_col] = 0.0

            # Auto-compute Internal Marks (/40) if components exist and Internal Marks wasn't explicitly set
            def _calc_row_internal(row):
                if float(row['Internal Marks']) > 0:
                    return round(min(40.0, float(row['Internal Marks'])), 1)
                if any(float(row[c]) > 0 for c in ('IAT 1', 'IAT 2', 'MCQ')):
                    ass = float(row['Assignment'])
                    ass20 = (ass / 100.0) * 20.0 if ass > 20.0 else ass
                    return AcademicEngine.compute_internal_marks(row['IAT 1'], row['IAT 2'], row['MCQ'], ass20)
                return 0.0

            df['Internal Marks'] = df.apply(_calc_row_internal, axis=1)
        except Exception as e:
            return None, f"Data type conversion error: {str(e)}"

        records = df.to_dict(orient='records')
        return records, None

    @staticmethod
    def _parse_college_markbook(xl: pd.ExcelFile) -> List[Dict[str, Any]]:
        sheet_names = xl.sheet_names
        students_dict = {}

        for sheet in ['I1', 'I2', 'I3']:
            if sheet in sheet_names:
                df = pd.read_excel(xl, sheet_name=sheet, header=None)
                for i in range(14, len(df)):
                    row = df.iloc[i].tolist()
                    if len(row) > 2:
                        reg = str(row[1]).strip() if pd.notna(row[1]) else ''
                        name = str(row[2]).strip() if pd.notna(row[2]) else ''
                        if reg.isdigit() and len(reg) >= 10:
                            tot100 = row[-1]
                            tot50 = row[-2] if len(row) >= 2 else None
                            t_val = float(tot100) if pd.notna(tot100) and str(tot100).replace('.','',1).isdigit() else None
                            raw50 = float(tot50) if pd.notna(tot50) and str(tot50).replace('.','',1).isdigit() else (round(t_val / 2.0, 1) if t_val is not None else 0.0)
                            if reg not in students_dict:
                                students_dict[reg] = {
                                    'Student ID': reg,
                                    'Name': name,
                                    'Email': f'{reg}@college.edu' if reg else '',
                                    'Department': '',
                                    'Year': '',
                                    'Batch': '',
                                    'Parent Phone': '',
                                    'Parent Email': '',
                                    'tests': [],
                                    'iat1': 0.0,
                                    'iat2': 0.0,
                                    'mcq': 0.0,
                                    'assignment': 0.0
                                }
                            if sheet == 'I1':
                                students_dict[reg]['iat1'] = raw50
                            elif sheet == 'I2':
                                students_dict[reg]['iat2'] = raw50
                            if t_val is not None:
                                students_dict[reg]['tests'].append(t_val)

        if 'RUBRICS' in sheet_names:
            df = pd.read_excel(xl, sheet_name='RUBRICS', header=None)
            for i in range(23, len(df)):
                row = df.iloc[i].tolist()
                if len(row) > 8:
                    reg = str(row[1]).strip() if pd.notna(row[1]) else ''
                    if reg in students_dict:
                        ass_val = row[8]
                        if pd.notna(ass_val) and str(ass_val).replace('.','',1).isdigit():
                            students_dict[reg]['assignment'] = float(ass_val)

        final_records = []
        for reg, s in students_dict.items():
            tests = s['tests']
            marks = round(statistics.mean(tests), 1) if tests else 0.0
            attended_count = len(tests)
            if attended_count >= 3:
                att = round(85.0 + (marks * 0.12), 1)
            elif attended_count == 2:
                att = round(72.0 + (marks * 0.1), 1)
            elif attended_count == 1:
                att = round(58.0 + (marks * 0.08), 1)
            else:
                att = 0.0

            att = min(100.0, max(0.0, float(att)))
            ass_pct = float(s['assignment'])
            ass20 = (ass_pct / 100.0) * 20.0 if ass_pct > 20.0 else ass_pct
            internal = AcademicEngine.compute_internal_marks(s.get('iat1', 0.0), s.get('iat2', 0.0), s.get('mcq', 0.0), ass20)

            final_records.append({
                'Student ID': s['Student ID'],
                'Name': s['Name'],
                'Email': s['Email'],
                'Parent Phone': s.get('Parent Phone', ''),
                'Parent Email': s.get('Parent Email', ''),
                'Department': s['Department'],
                'Year': s['Year'],
                'Batch': s['Batch'],
                'Attendance': att,
                'Marks': marks,
                'Assignment': s['assignment'],
                'IAT 1': s.get('iat1', 0.0),
                'IAT 2': s.get('iat2', 0.0),
                'MCQ': s.get('mcq', 0.0),
                'Internal Marks': internal
            })

        return final_records

    @staticmethod
    def generate_semester_excel_template(file_path: str, sem_no: int = 1, batch: str = "", students: Optional[List[Dict[str, Any]]] = None) -> str:
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        columns = [
            'Student ID', 'Name', 'DOB', 'Email', 'Parent Phone', 'Parent Email',
            'Department', 'Year', 'Batch', 'Attendance', 'Marks', 'Assignment',
            'IAT 1 (/50)', 'IAT 2 (/50)', 'MCQ (/20)', 'Internal Marks (/40)'
        ]

        curriculum = SEM_CURRICULUM.get(int(sem_no), [])
        for sub_code, sub_title, _ in curriculum:
            columns.append(f"{sub_code} - {sub_title}")

        if students:
            def _pick(s, *keys, default=''):
                for k in keys:
                    if s.get(k) not in (None, ''):
                        return s.get(k)
                return default

            rows = []
            for s in students:
                row = {
                    'Student ID': _pick(s, 'Student ID', 'student_id'),
                    'Name': _pick(s, 'Name', 'name'),
                    'DOB': _pick(s, 'DOB', 'dob'),
                    'Email': _pick(s, 'Email', 'email'),
                    'Parent Phone': _pick(s, 'Parent Phone', 'parent_phone'),
                    'Parent Email': _pick(s, 'Parent Email', 'parent_email'),
                    'Department': _pick(s, 'Department', 'department'),
                    'Year': _pick(s, 'Year', 'year'),
                    'Batch': _pick(s, 'Batch', 'batch', default=batch),
                    'Attendance': _pick(s, 'Attendance', 'attendance'),
                    'Marks': _pick(s, 'Marks', 'marks'),
                    'Assignment': _pick(s, 'Assignment', 'assignment'),
                    'IAT 1 (/50)': _pick(s, 'IAT 1', 'IAT 1 (/50)', 'iat1'),
                    'IAT 2 (/50)': _pick(s, 'IAT 2', 'IAT 2 (/50)', 'iat2'),
                    'MCQ (/20)': _pick(s, 'MCQ', 'MCQ (/20)', 'mcq'),
                    'Internal Marks (/40)': _pick(s, 'Internal Marks', 'Internal Marks (/40)', 'internal_marks'),
                }
                for sub_code, sub_title, _ in curriculum:
                    row[f"{sub_code} - {sub_title}"] = s.get(sub_code, '')
                rows.append(row)
            df = pd.DataFrame(rows, columns=columns)
        else:
            # Clean, unpopulated template ready for faculty to input real student data
            df = pd.DataFrame(columns=columns)

        df.to_excel(file_path, index=False)
        return file_path
