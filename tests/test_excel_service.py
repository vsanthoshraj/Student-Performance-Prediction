"""
Tests for ExcelService (Ingestion, Normalization, SGPA Computation, Template Generation).
"""

import os
import tempfile
import pandas as pd
import pytest
from services.excel_service import ExcelService

class TestExcelService:
    def test_generate_and_parse_template(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, "template_sem1.xlsx")
            test_students = [
                {'Student ID': '951326243001', 'Name': 'Student 1', 'Email': 's1@test.com', 'DOB': '2005-01-01', 'Department': 'AI & DS', 'Year': 'I Year', 'Batch': '2026-2030', 'Attendance': 85.0, 'Marks': 80.0, 'Assignment': 75.0},
                {'Student ID': '951326243002', 'Name': 'Student 2', 'Email': 's2@test.com', 'DOB': '2005-02-02', 'Department': 'AI & DS', 'Year': 'I Year', 'Batch': '2026-2030', 'Attendance': 90.0, 'Marks': 85.0, 'Assignment': 80.0},
                {'Student ID': '951326243003', 'Name': 'Student 3', 'Email': 's3@test.com', 'DOB': '2005-03-03', 'Department': 'AI & DS', 'Year': 'I Year', 'Batch': '2026-2030', 'Attendance': 70.0, 'Marks': 65.0, 'Assignment': 60.0},
                {'Student ID': '951326243004', 'Name': 'Student 4', 'Email': 's4@test.com', 'DOB': '2005-04-04', 'Department': 'AI & DS', 'Year': 'I Year', 'Batch': '2026-2030', 'Attendance': 95.0, 'Marks': 92.0, 'Assignment': 90.0},
                {'Student ID': '951326243005', 'Name': 'Student 5', 'Email': 's5@test.com', 'DOB': '2005-05-05', 'Department': 'AI & DS', 'Year': 'I Year', 'Batch': '2026-2030', 'Attendance': 60.0, 'Marks': 45.0, 'Assignment': 50.0},
            ]
            ExcelService.generate_semester_excel_template(file_path, sem_no=1, batch="2026-2030", students=test_students)

            assert os.path.exists(file_path)

            records, err = ExcelService.parse_excel(file_path)
            assert err is None
            assert isinstance(records, list)
            assert len(records) == 5
            assert records[0]['Student ID'] == '951326243001'
            assert 'Name' in records[0]
            assert 'Attendance' in records[0]
            assert 'Marks' in records[0]

    def test_generate_blank_template(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, "blank_sem1.xlsx")
            ExcelService.generate_semester_excel_template(file_path, sem_no=1, batch="2026-2030")
            assert os.path.exists(file_path)
            df = pd.read_excel(file_path)
            assert len(df) == 0
            assert 'Student ID' in df.columns
            assert 'Name' in df.columns
            assert 'DOB' in df.columns

    def test_parse_semester_excel_computes_sgpa(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, "template_sem5.xlsx")
            test_students = [
                {'Student ID': '951326243001', 'Name': 'Student 1', 'Email': 's1@test.com', 'DOB': '2005-01-01', 'Department': 'AI & DS', 'Year': 'III Year', 'Batch': '2026-2030', 'Attendance': 85.0, 'Marks': 80.0, 'Assignment': 75.0},
                {'Student ID': '951326243002', 'Name': 'Student 2', 'Email': 's2@test.com', 'DOB': '2005-02-02', 'Department': 'AI & DS', 'Year': 'III Year', 'Batch': '2026-2030', 'Attendance': 90.0, 'Marks': 85.0, 'Assignment': 80.0},
                {'Student ID': '951326243003', 'Name': 'Student 3', 'Email': 's3@test.com', 'DOB': '2005-03-03', 'Department': 'AI & DS', 'Year': 'III Year', 'Batch': '2026-2030', 'Attendance': 70.0, 'Marks': 65.0, 'Assignment': 60.0},
                {'Student ID': '951326243004', 'Name': 'Student 4', 'Email': 's4@test.com', 'DOB': '2005-04-04', 'Department': 'AI & DS', 'Year': 'III Year', 'Batch': '2026-2030', 'Attendance': 95.0, 'Marks': 92.0, 'Assignment': 90.0},
                {'Student ID': '951326243005', 'Name': 'Student 5', 'Email': 's5@test.com', 'DOB': '2005-05-05', 'Department': 'AI & DS', 'Year': 'III Year', 'Batch': '2026-2030', 'Attendance': 60.0, 'Marks': 45.0, 'Assignment': 50.0},
            ]
            ExcelService.generate_semester_excel_template(file_path, sem_no=5, batch="2026-2030", students=test_students)

            records, sem_map, err = ExcelService.parse_semester_excel(file_path, sem_no=5)
            assert err is None
            assert len(records) == 5
            assert sem_map is not None

            first_id = str(records[0]['Student ID'])
            assert first_id in sem_map
            sem_data = sem_map[first_id]
            assert sem_data['sem_no'] == 5
            assert len(sem_data['subjects']) > 0
            assert 'sgpa' in sem_data
            assert 0.0 <= sem_data['sgpa'] <= 10.0
            assert sem_data['status'] in ['Pass', 'Reappear']

    def test_missing_columns_validation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, "invalid.xlsx")
            df = pd.DataFrame([{'Student ID': '101', 'Name': 'Only Two Cols'}])
            df.to_excel(file_path, index=False)

            records, err = ExcelService.parse_excel(file_path)
            assert records is None
            assert "Missing required columns" in err

    def test_nonexistent_file(self):
        records, err = ExcelService.parse_excel("/path/to/nowhere/fake.xlsx")
        assert records is None
        assert "File not found" in err

    def test_parse_excel_with_parent_phone_and_internal_components(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, "detailed_sem5.xlsx")
            students = [
                {
                    'Student ID': '951326243010',
                    'Name': 'Karthik S',
                    'Email': 'karthik@jacsi.edu.in',
                    'Parent Phone': '+91 98765 44321',
                    'Department': 'AI & DS',
                    'Year': 'III Year',
                    'Batch': '2026-2030',
                    'Attendance': 88.0,
                    'Marks': 84.0,
                    'Assignment': 80.0,
                    'IAT 1 (/50)': 45.0,
                    'IAT 2 (/50)': 45.0,
                    'MCQ (/20)': 18.0
                }
            ]
            ExcelService.generate_semester_excel_template(file_path, sem_no=5, batch="2026-2030", students=students)
            records, sem_map, err = ExcelService.parse_semester_excel(file_path, sem_no=5)
            assert err is None
            assert len(records) == 1
            assert records[0]['Parent Phone'] == '+91 98765 44321'
            assert records[0]['IAT 1'] == 45.0
            assert records[0]['IAT 2'] == 45.0
            assert records[0]['MCQ'] == 18.0
            assert records[0]['Internal Marks'] > 30.0
            assert sem_map['951326243010']['subjects'][0]['iat1'] == 45.0
