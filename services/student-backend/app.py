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

    def _prepare_subject_mark(sub):
        sub_code = str(sub.get('subject_code', '')).strip()
        sub_name = str(sub.get('subject_name', '')).strip()
        iat1 = float(sub.get('iat1', 0.0) or 0.0)
        iat2 = float(sub.get('iat2', 0.0) or 0.0)
        mcq = float(sub.get('mcq', 0.0) or 0.0)
        assignment = float(sub.get('assignment', 0.0) or 0.0)

        raw_internal = sub.get('internal_marks')
        has_components = any(v > 0 for v in (iat1, iat2, mcq, assignment))
        override = str(sub.get('internal_override', '')).lower() in ('1', 'true', 'yes')
        if has_components and (not override) and (raw_internal is None or float(raw_internal or 0.0) == 0.0 or not override):
            # Prefer explicit internal_marks if override is true, or compute if components provided and internal_marks matches or wasn't overridden
            if raw_internal in (None, '', 0, 0.0):
                i_marks = AcademicEngine.compute_internal_marks(iat1, iat2, mcq, assignment)
            else:
                i_marks = float(raw_internal or 0.0)
        else:
            i_marks = float(raw_internal or 0.0)

        e_marks = float(sub.get('external_marks', 0.0) or 0.0)
        att = float(sub.get('attendance', 0.0) or 0.0)
        creds = int(sub.get('credits', 3) or 3)
        tot = round(i_marks + e_marks, 1)
        g, gp = AcademicEngine.get_grade_and_points(tot)
        return {
            'subject_code': sub_code,
            'subject_name': sub_name,
            'iat1': round(iat1, 1),
            'iat2': round(iat2, 1),
            'mcq': round(mcq, 1),
            'assignment': round(assignment, 1),
            'internal_marks': round(i_marks, 1),
            'external_marks': round(e_marks, 1),
            'total_marks': tot,
            'grade': g,
            'grade_points': gp,
            'attendance': att,
            'credits': creds
        }

    def _sync_student_aggregates(student_id: str, sem_no: int):
        all_sem_marks = student_db.get_student_sem_marks(student_id, sem_no)
        if not all_sem_marks:
            return None
        calc = AcademicEngine.calculate_sgpa(all_sem_marks)
        n = len(all_sem_marks)
        avg_att = round(sum([float(m.get('attendance', 0.0) or 0.0) for m in all_sem_marks]) / n, 1)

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

        # Sync overall CGPA, attendance, and latest assessment averages to students table
        all_marks = student_db.get_student_sem_marks(student_id)
        if all_marks:
            m_count = len(all_marks)
            avg_iat1 = sum(float(m.get('iat1', 0.0) or 0.0) for m in all_marks) / m_count
            avg_iat2 = sum(float(m.get('iat2', 0.0) or 0.0) for m in all_marks) / m_count
            avg_mcq = sum(float(m.get('mcq', 0.0) or 0.0) for m in all_marks) / m_count
            avg_ass = sum(float(m.get('assignment', 0.0) or 0.0) for m in all_marks) / m_count
            avg_int = sum(float(m.get('internal_marks', 0.0) or 0.0) for m in all_marks) / m_count
            avg_tot = sum(float(m.get('total_marks', 0.0) or 0.0) for m in all_marks) / m_count
            # Assignment in students table is stored on 0-100 scale if >20, or convert /20 -> % when all subject assignments are <= 20
            ass_pct = round((avg_ass / 20.0) * 100.0, 1) if 0 < avg_ass <= 20.0 else round(avg_ass, 1)
            student_db.update_student_assessment_metrics(
                student_id, avg_iat1, avg_iat2, avg_mcq, ass_pct, avg_int, marks=avg_tot
            )

        all_summaries = student_db.get_student_sem_summaries(student_id)
        if all_summaries:
            cgpa_res = AcademicEngine.calculate_cgpa(all_summaries)
            ov_att = round(sum([float(s.get('attendance', 0.0) or 0.0) for s in all_summaries]) / len(all_summaries), 1)
            student_db.update_student_cgpa(student_id, cgpa_res['cgpa'], ov_att, cgpa_res['standing'])
        return calc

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
                item = _prepare_subject_mark(sub)
                if item['subject_code'] and item['subject_name']:
                    marks_items.append(item)

            if not marks_items:
                return jsonify({'success': False, 'message': 'No valid subjects provided in subjects array.'}), 400

            student_db.save_student_sem_marks(student_id, sem_no, marks_items)
            calc = _sync_student_aggregates(student_id, sem_no)

            return jsonify({
                'success': True,
                'message': f'Successfully saved marks for {len(marks_items)} subjects in Semester {sem_no}. SGPA: {calc["sgpa"]}',
                'sgpa': calc['sgpa'],
                'count': len(marks_items),
                'status': calc['status']
            })

        # Single subject handling
        item = _prepare_subject_mark(data)
        if not item['subject_code'] or not item['subject_name']:
            return jsonify({'success': False, 'message': 'subject_code and subject_name are required.'}), 400

        student_db.save_student_sem_marks(student_id, sem_no, [item])
        _sync_student_aggregates(student_id, sem_no)

        return jsonify({
            'success': True,
            'message': f'Saved marks for {item["subject_name"]} ({item["subject_code"]}) in Sem {sem_no}. Grade: {item["grade"]}',
            'grade': item['grade'],
            'grade_points': item['grade_points'],
            'internal_marks': item['internal_marks']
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
        parent_phone = str(data.get('parent_phone', '') or '').strip()
        parent_email = str(data.get('parent_email', '') or '').strip()
        dob = str(data.get('dob') or data.get('date_of_birth') or '').strip()
        attendance = float(data.get('attendance', 0.0)) if data.get('attendance') not in (None, '') else 0.0
        marks = float(data.get('marks', 0.0)) if data.get('marks') not in (None, '') else 0.0
        assignment = float(data.get('assignment', 0.0)) if data.get('assignment') not in (None, '') else 0.0
        iat1 = float(data.get('iat1', 0.0)) if data.get('iat1') not in (None, '') else 0.0
        iat2 = float(data.get('iat2', 0.0)) if data.get('iat2') not in (None, '') else 0.0
        mcq = float(data.get('mcq', 0.0)) if data.get('mcq') not in (None, '') else 0.0
        raw_int = data.get('internal_marks')
        if raw_int not in (None, ''):
            internal_marks = float(raw_int)
        elif any(v > 0 for v in (iat1, iat2, mcq)):
            ass_20 = (assignment / 100.0) * 20.0 if assignment > 20.0 else assignment
            internal_marks = AcademicEngine.compute_internal_marks(iat1, iat2, mcq, ass_20)
        else:
            internal_marks = 0.0
        status = data.get('status', 'Good')

        student_db.add_single_student(
            student_id, name, email, department, year, batch, phone,
            attendance, marks, assignment, status, dob=dob,
            parent_phone=parent_phone, parent_email=parent_email,
            iat1=iat1, iat2=iat2, mcq=mcq, internal_marks=internal_marks
        )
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
        parent_phone = data.get('parent_phone')
        parent_email = data.get('parent_email')
        attendance = float(data.get('attendance', 0.0)) if data.get('attendance') not in (None, '') else 0.0
        marks = float(data.get('marks', 0.0)) if data.get('marks') not in (None, '') else 0.0
        assignment = float(data.get('assignment', 0.0)) if data.get('assignment') not in (None, '') else 0.0
        iat1 = float(data.get('iat1')) if data.get('iat1') not in (None, '') else None
        iat2 = float(data.get('iat2')) if data.get('iat2') not in (None, '') else None
        mcq = float(data.get('mcq')) if data.get('mcq') not in (None, '') else None
        if data.get('internal_marks') not in (None, ''):
            internal_marks = float(data.get('internal_marks'))
        elif any(v is not None and v > 0 for v in (iat1, iat2, mcq)):
            ass_20 = (assignment / 100.0) * 20.0 if assignment > 20.0 else assignment
            internal_marks = AcademicEngine.compute_internal_marks(iat1 or 0.0, iat2 or 0.0, mcq or 0.0, ass_20)
        else:
            internal_marks = None
        status = data.get('status', 'Good')

        student_db.update_student(
            s_id, name, email, department, year, phone,
            attendance, marks, assignment, status, batch, dob=dob,
            parent_phone=parent_phone, parent_email=parent_email,
            iat1=iat1, iat2=iat2, mcq=mcq, internal_marks=internal_marks
        )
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
