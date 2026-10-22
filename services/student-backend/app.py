"""
Student Backend Microservice for EduSense Academic Intelligence System.
Production-Grade Application Factory, Structured Logging, UGC-Standard SGPA/CGPA Calculation,
Semester 1-8 Subject Breakdown, and Student Advising APIs.
"""

import os
import sys
import datetime
import logging
from flask import Flask, request, jsonify
from flask_cors import CORS

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Ensure common package is in sys.path
common_path = os.path.abspath(os.path.join(BASE_DIR, '..', 'common'))
if common_path not in sys.path:
    sys.path.insert(0, common_path)

from config import Config
try:
    from database import student_db
except (ImportError, AttributeError):
    import importlib.util
    _db_spec = importlib.util.spec_from_file_location("student_local_db", os.path.join(BASE_DIR, "database.py"))
    _db_mod = importlib.util.module_from_spec(_db_spec)
    _db_spec.loader.exec_module(_db_mod)
    student_db = _db_mod.student_db

try:
    from academic_engine import AcademicEngine
except ImportError:
    from services.common.academic_engine import AcademicEngine

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] [Student-Backend] %(message)s'
)
logger = logging.getLogger('edusense.student_backend')

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    CORS(app)

    # Initialize Student DB connection
    student_db.init_db()

    @app.route('/health', methods=['GET'])
    def health():
        db_healthy = False
        try:
            st = student_db.get_students()
            db_healthy = isinstance(st, list)
        except Exception:
            db_healthy = False

        return jsonify({
            'status': 'healthy' if db_healthy else 'degraded',
            'service': 'Student Backend Service',
            'database': 'connected' if db_healthy else 'disconnected',
            'engine': student_db.engine,
            'timestamp': datetime.datetime.now(datetime.timezone.utc).isoformat()
        }), 200 if db_healthy else 503

    @app.route('/api/v1/student/list', methods=['GET'])
    def get_students():
        dept_filter = request.args.get('department')
        status_filter = request.args.get('status')

        students = student_db.get_students()
        if dept_filter:
            students = [s for s in students if s.get('Department') == dept_filter]
        if status_filter:
            students = [s for s in students if s.get('Status') == status_filter]

        return jsonify({
            'success': True,
            'count': len(students),
            'students': students
        })

    @app.route('/api/v1/student/profile/<student_id>', methods=['GET'])
    def get_student_profile(student_id):
        student = student_db.get_student_by_id(student_id)
        if not student:
            return jsonify({'success': False, 'message': 'Student record not found in student_db.'}), 404

        selected_sem = request.args.get('sem', 5, type=int)
        sem_summaries = student_db.get_student_sem_summaries(student_id)

        if sem_summaries:
            cgpa_res = AcademicEngine.calculate_cgpa(sem_summaries)
            cgpa = cgpa_res['cgpa']
            standing = cgpa_res['standing']
            overall_attendance = round(sum([s['attendance'] for s in sem_summaries]) / len(sem_summaries), 1)
        else:
            cgpa = round(float(student.get('Marks', 0.0) or 0.0) / 10.0, 2)
            standing = 'Good Standing'
            overall_attendance = float(student.get('Attendance', 0.0) or 0.0)

        # Update cached CGPA in student profile
        student_db.update_student_cgpa(student_id, cgpa)
        student['CGPA'] = cgpa

        sem_marks = student_db.get_student_sem_marks(student_id, selected_sem)
        advising_history = student_db.get_advising_records(student_id)

        return jsonify({
            'success': True,
            'student': student,
            'sem_summaries': sem_summaries,
            'sem_marks': sem_marks,
            'selected_sem': selected_sem,
            'cgpa': cgpa,
            'standing': standing,
            'overall_attendance': overall_attendance,
            'advising_history': advising_history
        })

    @app.route('/api/v1/student/save-batch', methods=['POST'])
    def save_batch():
        data = request.get_json() or {}
        students = data.get('students', [])
        sem_map = data.get('sem_map', {})

        if not students and not sem_map:
            return jsonify({'success': False, 'message': 'No data payload provided.'}), 400

        if students:
            student_db.save_students(students)

        if sem_map:
            for s_id, s_data in sem_map.items():
                sem_no = int(s_data['sem_no'])
                subjects = s_data.get('subjects', [])
                student_db.save_student_sem_marks(s_id, sem_no, subjects)

                # Use AcademicEngine to ensure exact SGPA calculation
                calc = AcademicEngine.calculate_sgpa(subjects)
                student_db.save_student_sem_summary(
                    student_id=s_id,
                    sem_no=sem_no,
                    total_credits=calc['total_credits'],
                    earned_credits=calc['earned_credits'],
                    total_marks=calc['total_marks'],
                    avg_marks=calc['avg_marks'],
                    sgpa=calc['sgpa'],
                    attendance=float(s_data.get('attendance', 0.0) or 0.0),
                    arrear_count=calc['arrear_count'],
                    status=calc['status']
                )

        return jsonify({
            'success': True,
            'message': f'Successfully synchronized {len(students)} students and semester data in student_db.'
        })

    @app.route('/api/v1/student/enter-marks', methods=['POST'])
    def enter_marks():
        data = request.get_json(silent=True) or (request.form.to_dict() if request.form else {}) or {}
        student_id = str(data.get('student_id', '')).strip()
        sem_no = int(data.get('sem_no', 1))

        if not student_id:
            return jsonify({'success': False, 'message': 'student_id is required.'}), 400

        # Check if batch of subjects is provided
        subjects = data.get('subjects')
        if subjects and isinstance(subjects, list):
            marks_items = []
            for sub in subjects:
                sub_code = str(sub.get('subject_code', '')).strip()
                sub_name = str(sub.get('subject_name', '')).strip()
                if not sub_code or not sub_name:
                    continue
                i_marks = float(sub.get('internal_marks', 0.0) or 0.0)
                e_marks = float(sub.get('external_marks', 0.0) or 0.0)
                att = float(sub.get('attendance', 0.0) or 0.0)
                creds = int(sub.get('credits', 3) or 3)
                tot = round(i_marks + e_marks, 1)
                g, gp = AcademicEngine.get_grade_and_points(tot)
                marks_items.append({
                    'subject_code': sub_code,
                    'subject_name': sub_name,
                    'internal_marks': i_marks,
                    'external_marks': e_marks,
                    'total_marks': tot,
                    'grade': g,
                    'grade_points': gp,
                    'attendance': att,
                    'credits': creds
                })

            if not marks_items:
                return jsonify({'success': False, 'message': 'No valid subjects provided in subjects array.'}), 400

            student_db.save_student_sem_marks(student_id, sem_no, marks_items)
            all_sem_marks = student_db.get_student_sem_marks(student_id, sem_no)
            calc = AcademicEngine.calculate_sgpa(all_sem_marks)
            avg_att = round(sum([float(m.get('attendance', 0.0) or 0.0) for m in all_sem_marks]) / len(all_sem_marks), 1) if all_sem_marks else 0.0

            student_db.save_student_sem_summary(
                student_id=student_id,
                sem_no=sem_no,
                total_credits=calc['total_credits'],
                earned_credits=calc['earned_credits'],
                total_marks=calc['total_marks'],
                avg_marks=calc['avg_marks'],
                sgpa=calc['sgpa'],
                attendance=avg_att,
                arrear_count=calc['arrear_count'],
                status=calc['status']
            )

            # Update overall CGPA & attendance in students table
            all_summaries = student_db.get_student_sem_summaries(student_id)
            if all_summaries:
                cgpa_res = AcademicEngine.calculate_cgpa(all_summaries)
                ov_att = round(sum([float(s.get('attendance', 0.0) or 0.0) for s in all_summaries]) / len(all_summaries), 1) if all_summaries else 0.0
                student_db.update_student_cgpa(student_id, cgpa_res['cgpa'], ov_att, cgpa_res['standing'])

            return jsonify({
                'success': True,
                'message': f'Successfully saved marks for {len(marks_items)} subjects in Semester {sem_no}. SGPA: {calc["sgpa"]}',
                'sgpa': calc['sgpa'],
                'count': len(marks_items),
                'status': calc['status']
            })

        # Single subject handling
        subject_code = str(data.get('subject_code', '')).strip()
        subject_name = str(data.get('subject_name', '')).strip()
        internal_marks = float(data.get('internal_marks', 0.0) or 0.0)
        external_marks = float(data.get('external_marks', 0.0) or 0.0)
        attendance = float(data.get('attendance', 0.0) or 0.0)
        credits = int(data.get('credits', 3) or 3)

        if not subject_code or not subject_name:
            return jsonify({'success': False, 'message': 'subject_code and subject_name are required.'}), 400

        total_marks = round(internal_marks + external_marks, 1)
        grade, gp = AcademicEngine.get_grade_and_points(total_marks)

        marks_item = [{
            'subject_code': subject_code,
            'subject_name': subject_name,
            'internal_marks': internal_marks,
            'external_marks': external_marks,
            'total_marks': total_marks,
            'grade': grade,
            'grade_points': gp,
            'attendance': attendance,
            'credits': credits
        }]

        student_db.save_student_sem_marks(student_id, sem_no, marks_item)

        # Recalculate whole semester SGPA
        all_sem_marks = student_db.get_student_sem_marks(student_id, sem_no)
        if all_sem_marks:
            calc = AcademicEngine.calculate_sgpa(all_sem_marks)
            avg_att = round(sum([float(m.get('attendance', 0.0) or 0.0) for m in all_sem_marks]) / len(all_sem_marks), 1) if all_sem_marks else 0.0

            student_db.save_student_sem_summary(
                student_id=student_id,
                sem_no=sem_no,
                total_credits=calc['total_credits'],
                earned_credits=calc['earned_credits'],
                total_marks=calc['total_marks'],
                avg_marks=calc['avg_marks'],
                sgpa=calc['sgpa'],
                attendance=avg_att,
                arrear_count=calc['arrear_count'],
                status=calc['status']
            )

            # Update overall CGPA & attendance in students table
            all_summaries = student_db.get_student_sem_summaries(student_id)
            if all_summaries:
                cgpa_res = AcademicEngine.calculate_cgpa(all_summaries)
                ov_att = round(sum([float(s.get('attendance', 0.0) or 0.0) for s in all_summaries]) / len(all_summaries), 1) if all_summaries else 0.0
                student_db.update_student_cgpa(student_id, cgpa_res['cgpa'], ov_att, cgpa_res['standing'])

        return jsonify({
            'success': True,
            'message': f'Saved marks for {subject_name} ({subject_code}) in Sem {sem_no}. Grade: {grade}',
            'grade': grade,
            'grade_points': gp
        })

    @app.route('/api/v1/student/add-single', methods=['POST'])
    def add_single():
        data = request.get_json() or {}
        student_id = str(data.get('student_id', '')).strip()
        name = data.get('name', '').strip()
        email = data.get('email', '').strip()
        department = data.get('department', '').strip()
        year = data.get('year', '').strip()
        batch = data.get('batch', year).strip()

        if not student_id or not name:
            return jsonify({'success': False, 'message': 'student_id and name are required.'}), 400

        phone = data.get('phone', '').strip()
        dob = str(data.get('dob') or data.get('date_of_birth') or '').strip()
        attendance = float(data.get('attendance', 0.0)) if data.get('attendance') not in (None, '') else 0.0
        marks = float(data.get('marks', 0.0)) if data.get('marks') not in (None, '') else 0.0
        assignment = float(data.get('assignment', 0.0)) if data.get('assignment') not in (None, '') else 0.0
        status = data.get('status', 'Good')

        student_db.add_single_student(student_id, name, email, department, year, batch, phone, attendance, marks, assignment, status, dob=dob)
        return jsonify({'success': True, 'message': f'Added student {name} ({student_id}) into student_db.'})

    @app.route('/api/v1/student/update', methods=['POST'])
    @app.route('/api/v1/student/update/<student_id>', methods=['POST', 'PUT'])
    def update_student(student_id=None):
        data = request.get_json() or request.form
        s_id = str(student_id or data.get('student_id', '')).strip()
        if not s_id:
            return jsonify({'success': False, 'message': 'student_id is required.'}), 400

        name = data.get('name', '').strip()
        email = data.get('email', '').strip()
        department = data.get('department', '').strip()
        year = data.get('year', '').strip()
        batch = data.get('batch', year).strip()
        dob = data.get('dob') or data.get('date_of_birth')
        phone = data.get('phone', '').strip()
        attendance = float(data.get('attendance', 0.0)) if data.get('attendance') not in (None, '') else 0.0
        marks = float(data.get('marks', 0.0)) if data.get('marks') not in (None, '') else 0.0
        assignment = float(data.get('assignment', 0.0)) if data.get('assignment') not in (None, '') else 0.0
        status = data.get('status', 'Good')

        student_db.update_student(s_id, name, email, department, year, phone, attendance, marks, assignment, status, batch, dob=dob)
        return jsonify({'success': True, 'message': f'Updated student {name} ({s_id}) successfully.'})

    @app.route('/api/v1/student/delete/<student_id>', methods=['POST', 'DELETE'])
    def delete_student(student_id):
        s_id = str(student_id).strip()
        if not s_id:
            return jsonify({'success': False, 'message': 'student_id is required.'}), 400

        student_db.delete_student(s_id)
        return jsonify({'success': True, 'message': f'Deleted student {s_id} from student_db.'})

    @app.route('/api/v1/student/advising/add', methods=['POST'])
    def add_advising():
        data = request.get_json() or {}
        student_id = data.get('student_id')
        staff_id = data.get('staff_id')
        notes = data.get('notes', '')
        action_plan = data.get('action_plan', '')
        target_date = data.get('target_date')

        if not student_id or not notes:
            return jsonify({'success': False, 'message': 'student_id and notes are required.'}), 400

        rec_id = student_db.add_advising_record(student_id, staff_id, notes, action_plan, target_date)
        return jsonify({'success': True, 'message': 'Advising record created.', 'record_id': rec_id})

    @app.route('/api/v1/student/advising/<student_id>', methods=['GET'])
    def get_advising(student_id):
        records = student_db.get_advising_records(student_id)
        return jsonify({'success': True, 'records': records})

    # --- Global Error Handlers ---
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({'success': False, 'message': 'Resource not found', 'error_code': 'NOT_FOUND'}), 404

    @app.errorhandler(500)
    def internal_error(e):
        logger.error(f"Internal server error: {e}")
        return jsonify({'success': False, 'message': 'An internal error occurred', 'error_code': 'INTERNAL_ERROR'}), 500

    return app

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5002))
    app.run(host='0.0.0.0', port=port, debug=False)
