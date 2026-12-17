"""
Staff Backend Microservice for EduSense Academic Intelligence System.
Production-Grade Application Factory, Structured Logging, Risk Engine Integration,
and Staff-Student Mentorship & Advising APIs.
"""

import os
import sys
import time
import datetime
import logging
import requests
from flask import Flask, request, jsonify, send_file
from werkzeug.utils import secure_filename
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
    from database import staff_db
except (ImportError, AttributeError):
    import importlib.util
    _db_spec = importlib.util.spec_from_file_location("staff_local_db", os.path.join(BASE_DIR, "database.py"))
    _db_mod = importlib.util.module_from_spec(_db_spec)
    _db_spec.loader.exec_module(_db_mod)
    staff_db = _db_mod.staff_db
from services.excel_service import ExcelService
from services.risk_service import RiskService
from services.gemini_service import GeminiService
from services.email_service import EmailService
from services.alert_service import ParentWhatsAppService

# Configure Structured Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] [Staff-Backend] %(message)s'
)
logger = logging.getLogger('edusense.staff_backend')

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    CORS(app)

    os.makedirs(app.config.get('UPLOAD_FOLDER', os.path.join(BASE_DIR, 'uploads')), exist_ok=True)
    os.makedirs(app.config.get('DATA_FOLDER', os.path.join(BASE_DIR, 'data')), exist_ok=True)

    # Initialize Staff DB connection
    staff_db.init_db()

    def get_current_risk_service():
        try:
            s_db = staff_db.get_settings()
            att_t = int(s_db.get('attendance_threshold', app.config.get('ATTENDANCE_THRESHOLD', 75)))
            marks_t = int(s_db.get('marks_threshold', app.config.get('MARKS_THRESHOLD', 60)))
            ass_t = int(s_db.get('assignment_threshold', app.config.get('ASSIGNMENT_THRESHOLD', 70)))
            return RiskService(att_t, marks_t, ass_t)
        except Exception as e:
            logger.error(f"Error initializing RiskService: {e}")
            return RiskService()

    def get_current_gemini_service():
        try:
            s_db = staff_db.get_settings()
            key = s_db.get('gemini_api_key', app.config.get('GEMINI_API_KEY', ''))
            return GeminiService(key)
        except Exception:
            return GeminiService('')

    def get_current_email_service():
        try:
            s_db = staff_db.get_settings()
            srv = s_db.get('smtp_server', app.config.get('SMTP_SERVER', 'smtp.gmail.com'))
            port = int(s_db.get('smtp_port', app.config.get('SMTP_PORT', 587)))
            usr = s_db.get('smtp_username', app.config.get('SMTP_USERNAME', ''))
            pwd = s_db.get('smtp_password', app.config.get('SMTP_PASSWORD', ''))
            snd = s_db.get('sender_email', app.config.get('SENDER_EMAIL', 'alerts@college.edu'))
            subj_tpl = s_db.get('alert_email_subject', '')
            body_tpl = s_db.get('alert_email_template', '')
            return EmailService(srv, port, usr, pwd, snd, alert_subject_template=subj_tpl, alert_body_template=body_tpl)
        except Exception:
            return EmailService()

    def get_current_whatsapp_service():
        try:
            s_db = staff_db.get_settings()
            sid = s_db.get('twilio_account_sid', '')
            tok = s_db.get('twilio_auth_token', '')
            wa_num = s_db.get('twilio_whatsapp_number', '')
            hook = s_db.get('alert_webhook_url', '')
            tpl = s_db.get('whatsapp_alert_template') or s_db.get('sms_alert_template', '')
            return ParentWhatsAppService(sid, tok, wa_num, hook, whatsapp_template=tpl)
        except Exception:
            return ParentWhatsAppService()

    def fetch_students_from_student_service():
        url = app.config.get('STUDENT_BACKEND_URL', 'http://student-backend:5002')
        try:
            res = requests.get(f"{url}/api/v1/student/list", timeout=4)
            if res.status_code == 200:
                return res.json().get('students', [])
        except Exception as e:
            logger.warning(f"Could not connect to student_backend at {url}: {e}")
        return []

    def send_batch_to_student_service(students, sem_map=None):
        url = app.config.get('STUDENT_BACKEND_URL', 'http://student-backend:5002')
        try:
            payload = {'students': students, 'sem_map': sem_map or {}}
            res = requests.post(f"{url}/api/v1/student/save-batch", json=payload, timeout=8)
            return res.status_code == 200
        except Exception as e:
            logger.error(f"Error pushing data to student_backend: {e}")
            return False

    def provision_iam_student(student_id, name, email, dob=None):
        url = app.config.get('IAM_SERVICE_URL', 'http://iam-service:5000')
        try:
            payload = {
                'student_id': str(student_id),
                'name': name,
                'email': email,
                'password': str(student_id)
            }
            requests.post(f"{url}/api/v1/auth/register-student", json=payload, timeout=4)
        except Exception as e:
            logger.debug(f"IAM provisioning notice for {student_id}: {e}")

    def check_and_auto_send_risk_alerts(students, trigger_source='EVALUATION'):
        """
        Evaluates whether automated alert emails should be sent to students in 'At Risk' status.
        Reads 'auto_alert_at_risk' from staff_db settings (defaults to '1' / enabled).
        Sends individual alert emails and logs them in staff_db.
        """
        try:
            s_db = staff_db.get_settings()
            auto_alert_val = str(s_db.get('auto_alert_at_risk', '1')).strip().lower()
            if auto_alert_val in ('0', 'false', 'no'):
                return []

            at_risk = [s for s in students if s.get('Status') == 'At Risk']
            if not at_risk:
                return []

            email_srv = get_current_email_service()
            wa_srv = get_current_whatsapp_service()
            wa_enabled = str(s_db.get('enable_parent_whatsapp_alerts', s_db.get('enable_parent_sms_alerts', '1'))).strip().lower() not in ('0', 'false', 'no')
            dispatched = []

            for s in at_risk:
                s_id = str(s.get('Student ID', '')).strip()
                recipient = s.get('Email') or f"{s_id}@jacsi.edu.in"
                parent_phone = str(s.get('Parent Phone') or s.get('parent_phone') or '').strip()
                s_copy = dict(s)
                s_copy['Email'] = recipient

                ok, msg = email_srv.send_alert(s_copy)
                if ok:
                    staff_db.log_alert(
                        student_id=s_id,
                        email=recipient,
                        message=f"[{trigger_source}] {msg}",
                        alert_type='Student Risk Email',
                        risk_status='At Risk',
                        parent_phone=parent_phone,
                        channel='Email'
                    )
                    dispatched.append({'student_id': s_id, 'email': recipient, 'channel': 'Email', 'success': True, 'msg': msg})
                else:
                    logger.warning(f"Could not auto-send alert to {recipient}: {msg}")
                    dispatched.append({'student_id': s_id, 'email': recipient, 'channel': 'Email', 'success': False, 'msg': msg})

                if wa_enabled and parent_phone:
                    wa_ok, wa_msg, _, _ = wa_srv.send_whatsapp_alert(s_copy)
                    if wa_ok:
                        staff_db.log_alert(
                            student_id=s_id,
                            email=recipient,
                            message=f"[{trigger_source}] {wa_msg}",
                            alert_type='Parent WhatsApp Alert',
                            risk_status='At Risk',
                            parent_phone=parent_phone,
                            channel='WhatsApp'
                        )
                    dispatched.append({'student_id': s_id, 'parent_phone': parent_phone, 'channel': 'WhatsApp', 'success': wa_ok, 'msg': wa_msg})

            return dispatched
        except Exception as e:
            logger.error(f"Error executing check_and_auto_send_risk_alerts: {e}")
            return []

    # --- Health & Diagnostics ---
    @app.route('/health', methods=['GET'])
    def health():
        db_healthy = False
        try:
            settings = staff_db.get_settings()
            db_healthy = isinstance(settings, dict)
        except Exception:
            db_healthy = False

        return jsonify({
            'status': 'healthy' if db_healthy else 'degraded',
            'service': 'Staff Backend Service',
            'database': 'connected' if db_healthy else 'disconnected',
            'engine': staff_db.engine,
            'timestamp': datetime.datetime.now(datetime.timezone.utc).isoformat()
        }), 200 if db_healthy else 503

    # --- Dashboard Data ---
    @app.route('/api/v1/staff/dashboard', methods=['GET'])
    def dashboard_data():
        students_raw = fetch_students_from_student_service()
        risk_srv = get_current_risk_service()
        students, stats = risk_srv.evaluate_dataset(students_raw)
        return jsonify({
            'success': True,
            'has_data': len(students) > 0,
            'students': students,
            'stats': stats
        })

    # --- Excel Upload ---
    @app.route('/api/v1/staff/upload-excel', methods=['POST'])
    def upload_excel():
        if 'excel_file' not in request.files:
            return jsonify({'success': False, 'message': 'No file uploaded.'}), 400

        file = request.files['excel_file']
        sem_no = request.form.get('sem_no', '5')
        try:
            sem_no = int(sem_no)
        except (ValueError, TypeError):
            return jsonify({'success': False, 'message': 'Invalid semester number.'}), 400

        if not file or not file.filename.endswith(('.xlsx', '.xls')):
            return jsonify({'success': False, 'message': 'Invalid file format. Only Excel (.xlsx, .xls) files allowed.'}), 400

        filename = secure_filename(file.filename)
        upload_folder = app.config.get('UPLOAD_FOLDER', os.path.join(BASE_DIR, 'uploads'))
        filepath = os.path.join(upload_folder, filename)
        file.save(filepath)

        records, sem_map, err = ExcelService.parse_semester_excel(filepath, sem_no=sem_no)
        if err or not records:
            return jsonify({'success': False, 'message': f'Excel parsing error: {err}'}), 400

        risk_srv = get_current_risk_service()
        eval_students, _ = risk_srv.evaluate_dataset(records)
        send_batch_to_student_service(eval_students, sem_map)

        for s in eval_students:
            provision_iam_student(s['Student ID'], s['Name'], s['Email'], dob=s.get('DOB'))

        # Automated email alert dispatch for students in At Risk status
        auto_alerts = check_and_auto_send_risk_alerts(eval_students, trigger_source=f'Excel Upload Sem {sem_no}')
        sent_count = len([a for a in auto_alerts if a.get('success')])

        staff_actor = request.headers.get('X-Staff-Email', 'staff')
        staff_db.log_audit(
            staff_email=staff_actor,
            action='UPLOAD_EXCEL',
            entity_type='SEMESTER_MARKS',
            entity_id=f"SEM_{sem_no}",
            details=f"Uploaded {len(records)} students for Semester {sem_no} from {filename}. Dispatched {sent_count} auto risk alerts."
        )

        resp_msg = f'Successfully uploaded Sem {sem_no} marks & evaluated {len(records)} students.'
        if sent_count > 0:
            resp_msg += f' Dispatched {sent_count} automated At-Risk advisory emails.'

        return jsonify({
            'success': True,
            'message': resp_msg,
            'count': len(records),
            'auto_alerts_sent': sent_count
        })

    # --- Excel Template ---
    @app.route('/api/v1/staff/download-template/<int:sem_no>', methods=['GET'])
    def download_template(sem_no):
        batch = request.args.get('batch', '').strip()
        batch_suffix = f"_{batch.replace('-', '_')}" if batch else ""
        filename = f"EduSense_Semester_{sem_no}_Template{batch_suffix}.xlsx"
        upload_folder = app.config.get('UPLOAD_FOLDER', os.path.join(BASE_DIR, 'uploads'))
        filepath = os.path.join(upload_folder, filename)
        existing_students = fetch_students_from_student_service() or []
        if batch and existing_students:
            filtered = [s for s in existing_students if s.get('Batch') == batch or s.get('batch') == batch]
            if filtered:
                existing_students = filtered
        ExcelService.generate_semester_excel_template(filepath, sem_no=sem_no, batch=batch, students=existing_students)
        return send_file(filepath, as_attachment=True, download_name=filename)

    # --- Enter Semester Marks Proxy & Calculation ---
    @app.route('/api/v1/staff/enter-marks', methods=['POST'])
    def enter_marks():
        data = request.get_json(silent=True) or (request.form.to_dict() if request.form else {}) or {}
        student_id = str(data.get('student_id', '')).strip()
        sem_no = int(data.get('sem_no', 1))
        subject_code = str(data.get('subject_code', '')).strip()
        subject_name = str(data.get('subject_name', '')).strip()

        subjects = data.get('subjects')
        if not student_id:
            return jsonify({'success': False, 'message': 'Student ID is required.'}), 400

        if not subjects and (not subject_code or not subject_name):
            return jsonify({'success': False, 'message': 'Subject Code and Subject Title or subjects list are required.'}), 400

        try:
            url = app.config.get('STUDENT_BACKEND_URL', 'http://student-backend:5002')
            res = requests.post(f"{url}/api/v1/student/enter-marks", json=data, timeout=8)
            payload = res.json() if res.status_code == 200 else {}
            if res.status_code == 200 and payload.get('success'):
                audit_entity_id = f"{student_id}_SEM{sem_no}" if subjects else f"{student_id}_SEM{sem_no}_{subject_code}"
                audit_desc = f"Saved marks for {len(subjects)} subjects in Sem {sem_no}: SGPA {payload.get('sgpa')}" if subjects else f"Saved marks for {subject_name} ({subject_code}) in Sem {sem_no}: Grade {payload.get('grade')}"

                staff_db.log_audit(
                    staff_email=request.headers.get('X-Staff-Email', 'staff@college.edu'),
                    action='ENTER_MARKS',
                    entity_type='SEMESTER_MARKS',
                    entity_id=audit_entity_id,
                    details=audit_desc
                )

                # Automatic At-Risk Evaluation & Email Alert
                try:
                    all_students = fetch_students_from_student_service()
                    target_std = next((s for s in all_students if str(s.get('Student ID')) == str(student_id)), None)
                    if target_std:
                        risk_srv = get_current_risk_service()
                        eval_res = risk_srv.evaluate_student(target_std)
                        target_std['Status'] = eval_res['status']
                        target_std['Reasons'] = eval_res['reasons']
                        target_std['Recommendation'] = eval_res['recommendation']

                        if eval_res['status'] == 'At Risk':
                            trigger_lbl = f'Semester {sem_no} Multi-Subject Entry' if subjects else f'Marks Entry Sem {sem_no} ({subject_code})'
                            auto_alerts = check_and_auto_send_risk_alerts([target_std], trigger_source=trigger_lbl)
                            if auto_alerts and auto_alerts[0].get('success'):
                                payload['message'] = payload.get('message', '') + f" [ALERT: Student is At Risk. Automated email sent to {auto_alerts[0]['email']}]"
                                payload['auto_alert_sent'] = True
                except Exception as eval_err:
                    logger.warning(f"Auto-alert evaluation error after enter-marks: {eval_err}")

                return jsonify(payload), 200
            return jsonify({'success': False, 'message': payload.get('message', 'Failed to save marks in student service.')}), res.status_code
        except Exception as e:
            logger.error(f"Error forwarding enter-marks to student service: {e}")
            return jsonify({'success': False, 'message': f'Student service error: {str(e)}'}), 500

    # --- Add Single Student ---
    @app.route('/api/v1/staff/add-student', methods=['POST'])
    def add_student():
        data = request.get_json(silent=True) or (request.form.to_dict() if request.form else {}) or {}
        s_id = str(data.get('student_id', '')).strip()
        name = data.get('name', '').strip()
        email = data.get('email', '').strip()
        dept = data.get('department', '').strip()
        year = data.get('year', '').strip()
        batch = data.get('batch', '').strip() or year

        dob = str(data.get('dob') or data.get('date_of_birth') or '').strip()
        phone = str(data.get('phone', '')).strip()
        parent_phone = str(data.get('parent_phone', '')).strip()
        parent_email = str(data.get('parent_email', '')).strip()
        def _flt(val):
            try:
                return float(val) if val not in (None, '') else 0.0
            except (ValueError, TypeError):
                return 0.0
        attendance = _flt(data.get('attendance', 0.0))
        marks = _flt(data.get('marks', 0.0))
        assignment = _flt(data.get('assignment', 0.0))
        iat1 = _flt(data.get('iat1', 0.0))
        iat2 = _flt(data.get('iat2', 0.0))
        mcq = _flt(data.get('mcq', 0.0))
        internal_marks = _flt(data.get('internal_marks', 0.0))

        if not s_id or not name:
            return jsonify({'success': False, 'message': 'Student ID and Name are required.'}), 400

        try:
            url = app.config.get('STUDENT_BACKEND_URL', 'http://student-backend:5002')
            requests.post(f"{url}/api/v1/student/add-single", json={
                'student_id': s_id, 'name': name, 'email': email, 'dob': dob, 'department': dept, 'year': year, 'batch': batch,
                'phone': phone, 'parent_phone': parent_phone, 'parent_email': parent_email,
                'attendance': attendance, 'marks': marks, 'assignment': assignment,
                'iat1': iat1, 'iat2': iat2, 'mcq': mcq, 'internal_marks': internal_marks
            }, timeout=4)
            provision_iam_student(s_id, name, email, dob=dob)
            staff_actor = request.headers.get('X-Staff-Email', 'staff')
            staff_db.log_audit(staff_actor, 'ADD_STUDENT', 'STUDENT', s_id, f"Added student {name}")
            return jsonify({'success': True, 'message': f'Added student {name} ({s_id})'})
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

    @app.route('/api/v1/staff/student-marks/<student_id>', methods=['GET'])
    def staff_get_student_marks(student_id):
        sem_no = request.args.get('sem', 5, type=int)
        url = app.config.get('STUDENT_BACKEND_URL', 'http://student-backend:5002')
        try:
            res = requests.get(f"{url}/api/v1/student/profile/{student_id}?sem={sem_no}", timeout=5)
            if res.status_code == 200:
                payload = res.json()
                return jsonify({
                    'success': True,
                    'sem_marks': payload.get('sem_marks', []),
                    'student': payload.get('student', {})
                })
            return jsonify({'success': False, 'sem_marks': []}), res.status_code
        except Exception as e:
            return jsonify({'success': False, 'sem_marks': [], 'message': str(e)}), 503

    @app.route('/api/v1/staff/update-student', methods=['POST'])
    def update_student():
        data = request.get_json(silent=True) or (request.form.to_dict() if request.form else {}) or {}
        s_id = str(data.get('student_id', '')).strip()
        if not s_id:
            return jsonify({'success': False, 'message': 'Student ID is required.'}), 400
        try:
            url = app.config.get('STUDENT_BACKEND_URL', 'http://student-backend:5002')
            res = requests.post(f"{url}/api/v1/student/update", json=dict(data), timeout=5)
            r_json = res.json() if res.status_code == 200 else {}
            if res.status_code == 200 and r_json.get('success'):
                staff_actor = request.headers.get('X-Staff-Email', 'staff')
                staff_db.log_audit(staff_actor, 'UPDATE_STUDENT', 'STUDENT', s_id, f"Updated student profile {s_id}")
                return jsonify({'success': True, 'message': f'Student {s_id} updated successfully.'})
            return jsonify({'success': False, 'message': r_json.get('message', 'Failed to update student in student backend.')}), res.status_code
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

    @app.route('/api/v1/staff/delete-student/<student_id>', methods=['POST', 'DELETE'])
    def delete_student(student_id):
        s_id = str(student_id).strip()
        if not s_id:
            return jsonify({'success': False, 'message': 'Student ID is required.'}), 400
        try:
            url = app.config.get('STUDENT_BACKEND_URL', 'http://student-backend:5002')
            res = requests.post(f"{url}/api/v1/student/delete/{s_id}", timeout=5)
            r_json = res.json() if res.status_code == 200 else {}
            if res.status_code == 200 and r_json.get('success'):
                # Also clean up IAM student account
                iam_url = app.config.get('IAM_SERVICE_URL', 'http://iam-service:5000')
                try:
                    requests.post(f"{iam_url}/api/v1/iam/student/delete", json={'student_id': s_id}, timeout=3)
                except Exception:
                    pass

                staff_actor = request.headers.get('X-Staff-Email', 'staff')
                staff_db.log_audit(staff_actor, 'DELETE_STUDENT', 'STUDENT', s_id, f"Deleted student {s_id}")
                return jsonify({'success': True, 'message': f'Student {s_id} deleted successfully.'})
            return jsonify({'success': False, 'message': r_json.get('message', 'Failed to delete student in student backend.')}), res.status_code
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

    # --- Student IAM Identity Governance APIs (for Staff Portal) ---
    @app.route('/api/v1/staff/iam/students', methods=['GET'])
    def staff_iam_students():
        iam_url = app.config.get('IAM_SERVICE_URL', 'http://iam-service:5000')
        raw_students = fetch_students_from_student_service() or []
        std_map = {str(s.get('Student ID') or s.get('student_id')): s for s in raw_students}

        iam_accounts = []
        try:
            res = requests.get(f"{iam_url}/api/v1/iam/students", timeout=5)
            if res.status_code == 200:
                iam_accounts = res.json().get('students', [])
        except Exception as e:
            logger.warning(f"Error querying IAM service: {e}")

        merged = []
        seen_ids = set()
        for acc in iam_accounts:
            s_id = str(acc.get('student_id') or acc.get('username'))
            seen_ids.add(s_id)
            profile = std_map.get(s_id, {})
            merged.append({
                'student_id': s_id,
                'username': acc.get('username'),
                'name': acc.get('name') or profile.get('Name', 'Student'),
                'email': acc.get('email') or profile.get('Email', f'{s_id}@jacsi.edu.in'),
                'department': profile.get('Department', 'Not Assigned'),
                'year': profile.get('Year', 'Not Assigned'),
                'cgpa': profile.get('CGPA', 0.0),
                'dob': profile.get('DOB', ''),
                'is_active': acc.get('is_active', 1),
                'status_label': 'Active' if acc.get('is_active', 1) == 1 else 'Suspended',
                'created_at': acc.get('created_at', ''),
                'iam_provisioned': True
            })

        unprovisioned_count = 0
        for s in raw_students:
            s_id = str(s.get('Student ID') or s.get('student_id', ''))
            if s_id and s_id not in seen_ids:
                unprovisioned_count += 1
                merged.append({
                    'student_id': s_id,
                    'username': s_id,
                    'name': s.get('Name', 'Student'),
                    'email': s.get('Email', f'{s_id}@jacsi.edu.in'),
                    'department': s.get('Department', 'Not Assigned'),
                    'year': s.get('Year', 'Not Assigned'),
                    'cgpa': s.get('CGPA', 0.0),
                    'dob': s.get('DOB', ''),
                    'is_active': 0,
                    'status_label': 'Not Provisioned',
                    'created_at': '-',
                    'iam_provisioned': False
                })

        return jsonify({
            'success': True,
            'total': len(merged),
            'provisioned_count': len(iam_accounts),
            'unprovisioned_count': unprovisioned_count,
            'students': merged
        })

    @app.route('/api/v1/staff/iam/student/reset-password', methods=['POST'])
    def staff_iam_reset_password():
        data = request.get_json(silent=True) or (request.form.to_dict() if request.form else {}) or {}
        student_id = str(data.get('student_id', '')).strip()
        new_password = str(data.get('new_password', '')).strip() or student_id

        if not student_id:
            return jsonify({'success': False, 'message': 'Student ID or Roll Number is required.'}), 400

        iam_url = app.config.get('IAM_SERVICE_URL', 'http://iam-service:5000')
        try:
            res = requests.post(f"{iam_url}/api/v1/iam/student/reset-password", json={
                'student_id': student_id,
                'new_password': new_password
            }, timeout=5)
            r_json = res.json() if res.status_code == 200 else {}
            if res.status_code == 200 and r_json.get('success'):
                staff_actor = request.headers.get('X-Staff-Email', 'staff')
                staff_db.log_audit(staff_actor, 'IAM_RESET_PASSWORD', 'STUDENT_IAM', student_id, f"Reset password for {student_id}")
                return jsonify({'success': True, 'message': f'Reset password for student {student_id} successfully.'})
            return jsonify({'success': False, 'message': r_json.get('message', 'Failed to reset password in IAM.')}), res.status_code
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

    @app.route('/api/v1/staff/iam/student/toggle-status', methods=['POST'])
    def staff_iam_toggle_status():
        data = request.get_json(silent=True) or (request.form.to_dict() if request.form else {}) or {}
        student_id = str(data.get('student_id', '')).strip()
        iam_url = app.config.get('IAM_SERVICE_URL', 'http://iam-service:5000')
        try:
            res = requests.post(f"{iam_url}/api/v1/iam/student/toggle-status", json=data, timeout=5)
            r_json = res.json() if res.status_code == 200 else {}
            if res.status_code == 200 and r_json.get('success'):
                staff_actor = request.headers.get('X-Staff-Email', 'staff')
                staff_db.log_audit(staff_actor, 'IAM_TOGGLE_STATUS', 'STUDENT_IAM', student_id, r_json.get('message'))
                return jsonify(r_json)
            return jsonify({'success': False, 'message': r_json.get('message', 'Failed to change status in IAM.')}), res.status_code
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

    @app.route('/api/v1/staff/iam/sync-all', methods=['POST'])
    def staff_iam_sync_all():
        raw_students = fetch_students_from_student_service() or []
        if not raw_students:
            return jsonify({'success': False, 'message': 'No student records in student_db to synchronize.'}), 400

        iam_url = app.config.get('IAM_SERVICE_URL', 'http://iam-service:5000')
        try:
            res = requests.post(f"{iam_url}/api/v1/iam/student/sync", json={'students': raw_students}, timeout=10)
            r_json = res.json() if res.status_code == 200 else {}
            if res.status_code == 200 and r_json.get('success'):
                staff_actor = request.headers.get('X-Staff-Email', 'staff')
                staff_db.log_audit(staff_actor, 'IAM_SYNC_ALL', 'STUDENT_IAM', 'ALL', f"Synced {len(raw_students)} student accounts to IAM")
                return jsonify(r_json)
            return jsonify({'success': False, 'message': r_json.get('message', 'Sync failed.')}), res.status_code
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

    @app.route('/api/v1/staff/iam/test-auth', methods=['POST'])
    def staff_iam_test_auth():
        data = request.get_json(silent=True) or (request.form.to_dict() if request.form else {}) or {}
        iam_url = app.config.get('IAM_SERVICE_URL', 'http://iam-service:5000')
        try:
            res = requests.post(f"{iam_url}/api/v1/iam/test-login", json=data, timeout=5)
            return jsonify(res.json()), res.status_code
        except Exception as e:
            return jsonify({'success': False, 'authenticated': False, 'message': f'Could not connect to IAM: {str(e)}'}), 503

    # --- System Microservices Connectivity Diagnostics ---
    @app.route('/api/v1/staff/system/diagnostics', methods=['GET'])
    def system_diagnostics():
        iam_url = app.config.get('IAM_SERVICE_URL', 'http://iam-service:5000')
        std_url = app.config.get('STUDENT_BACKEND_URL', 'http://student-backend:5002')

        services_status = {}
        # 1. IAM Service check
        t0 = time.time()
        try:
            res = requests.get(f"{iam_url}/health", timeout=3)
            iam_ms = round((time.time() - t0) * 1000, 1)
            iam_data = res.json() if res.status_code == 200 else {}
            services_status['iam_service'] = {
                'name': 'IAM Service',
                'url': iam_url,
                'status': 'healthy' if res.status_code == 200 else 'degraded',
                'latency_ms': iam_ms,
                'engine': iam_data.get('engine', 'unknown'),
                'details': iam_data
            }
        except Exception as e:
            services_status['iam_service'] = {
                'name': 'IAM Service',
                'url': iam_url,
                'status': 'offline',
                'latency_ms': None,
                'error': str(e)
            }

        # 2. Student Backend check
        t0 = time.time()
        try:
            res = requests.get(f"{std_url}/health", timeout=3)
            std_ms = round((time.time() - t0) * 1000, 1)
            std_data = res.json() if res.status_code == 200 else {}
            services_status['student_backend'] = {
                'name': 'Student Backend Service',
                'url': std_url,
                'status': 'healthy' if res.status_code == 200 else 'degraded',
                'latency_ms': std_ms,
                'engine': std_data.get('engine', 'unknown'),
                'details': std_data
            }
        except Exception as e:
            services_status['student_backend'] = {
                'name': 'Student Backend Service',
                'url': std_url,
                'status': 'offline',
                'latency_ms': None,
                'error': str(e)
            }

        # 3. Staff Backend local check
        services_status['staff_backend'] = {
            'name': 'Staff Backend Service',
            'status': 'healthy',
            'engine': staff_db.engine,
            'database': 'connected'
        }

        all_ok = all(s.get('status') == 'healthy' for s in services_status.values())
        return jsonify({
            'success': True,
            'overall_status': 'healthy' if all_ok else 'degraded',
            'timestamp': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'services': services_status
        })

    # --- Analytics ---
    @app.route('/api/v1/staff/analytics', methods=['GET'])
    def analytics():
        raw_students = fetch_students_from_student_service()
        risk_srv = get_current_risk_service()
        students_list, stats = risk_srv.evaluate_dataset(raw_students)

        dept_stats = {}
        for s in students_list:
            d = s.get('Department', 'General')
            if d not in dept_stats:
                dept_stats[d] = {'count': 0, 'good': 0, 'warning': 0, 'at_risk': 0, 'avg_marks': 0.0, 'tot_marks': 0.0}
            dept_stats[d]['count'] += 1
            dept_stats[d]['tot_marks'] += float(s.get('Marks', 0.0))
            st = s.get('Status')
            if st == 'Good':
                dept_stats[d]['good'] += 1
            elif st == 'Warning':
                dept_stats[d]['warning'] += 1
            else:
                dept_stats[d]['at_risk'] += 1

        for d, v in dept_stats.items():
            if v['count'] > 0:
                v['avg_marks'] = round(v['tot_marks'] / v['count'], 1)

        return jsonify({
            'success': True,
            'students': students_list,
            'stats': stats,
            'dept_stats': dept_stats
        })

    # --- Alerts (Student Email + Parent WhatsApp) ---
    @app.route('/api/v1/staff/alerts', methods=['GET'])
    def get_alerts():
        raw_students = fetch_students_from_student_service()
        risk_srv = get_current_risk_service()
        students_list, _ = risk_srv.evaluate_dataset(raw_students)
        wa_srv = get_current_whatsapp_service()
        s_db = staff_db.get_settings()
        wa_enabled = str(s_db.get('enable_parent_whatsapp_alerts', s_db.get('enable_parent_sms_alerts', '1'))).strip().lower() not in ('0', 'false', 'no')

        target_students = []
        for s in students_list:
            if s.get('Status') in ['At Risk', 'Warning']:
                s_item = dict(s)
                s_item['whatsapp_url'] = wa_srv.build_whatsapp_url(s_item)
                s_item['whatsapp_message'] = wa_srv.format_message(s_item)
                target_students.append(s_item)

        logs = staff_db.get_alert_logs()
        return jsonify({
            'success': True,
            'students': target_students,
            'logs': logs,
            'parent_whatsapp_enabled': wa_enabled
        })

    @app.route('/api/v1/staff/send-alert', methods=['POST'])
    def send_alert():
        data = request.get_json() or {}
        s_id = data.get('student_id')

        raw_students = fetch_students_from_student_service()
        target_student = next((s for s in raw_students if str(s.get('Student ID')) == str(s_id)), None)
        if not target_student:
            return jsonify({'success': False, 'message': 'Student not found.'}), 404

        risk_srv = get_current_risk_service()
        eval_res = risk_srv.evaluate_student(target_student)
        target_student['Status'] = eval_res['status']
        target_student['Reasons'] = eval_res['reasons']
        target_student['Recommendation'] = eval_res['recommendation']

        email_srv = get_current_email_service()
        success, msg = email_srv.send_alert(target_student)
        if success:
            staff_db.log_alert(
                s_id, target_student.get('Email'), msg,
                alert_type='Student Risk Email', risk_status=eval_res['status'],
                parent_phone=target_student.get('Parent Phone', ''), channel='Email'
            )

        return jsonify({'success': success, 'message': msg})

    @app.route('/api/v1/staff/send-bulk-alerts', methods=['POST'])
    def send_bulk_alerts():
        raw_students = fetch_students_from_student_service()
        risk_srv = get_current_risk_service()
        students_list, _ = risk_srv.evaluate_dataset(raw_students)

        email_srv = get_current_email_service()
        succ, fail, summary = email_srv.send_bulk_alerts(students_list)
        for s in students_list:
            if s.get('Status') in ['At Risk', 'Warning'] and s.get('Email'):
                staff_db.log_alert(
                    str(s.get('Student ID', '')), s.get('Email'),
                    f"[Bulk Student Email] Advisory dispatched to {s.get('Email')}",
                    alert_type='Bulk Student Email', risk_status=s.get('Status', 'At Risk'),
                    parent_phone=s.get('Parent Phone', ''), channel='Email'
                )
        return jsonify({'success': True, 'message': summary, 'succeeded': succ, 'failed': fail})

    @app.route('/api/v1/staff/send-parent-whatsapp', methods=['POST'])
    def send_parent_whatsapp():
        data = request.get_json() or {}
        s_id = data.get('student_id')

        raw_students = fetch_students_from_student_service()
        target_student = next((s for s in raw_students if str(s.get('Student ID')) == str(s_id)), None)
        if not target_student:
            return jsonify({'success': False, 'message': 'Student not found.'}), 404

        risk_srv = get_current_risk_service()
        eval_res = risk_srv.evaluate_student(target_student)
        target_student['Status'] = eval_res['status']
        target_student['Reasons'] = eval_res['reasons']
        target_student['Recommendation'] = eval_res['recommendation']

        wa_srv = get_current_whatsapp_service()
        ok, msg, text, wa_url = wa_srv.send_whatsapp_alert(target_student)
        if ok:
            staff_db.log_alert(
                str(s_id), target_student.get('Email', ''), msg,
                alert_type='Parent WhatsApp Alert', risk_status=eval_res['status'],
                parent_phone=target_student.get('Parent Phone', ''), channel='WhatsApp'
            )
            staff_actor = request.headers.get('X-Staff-Email', 'staff')
            staff_db.log_audit(staff_actor, 'PARENT_WHATSAPP_ALERT', 'ALERT', str(s_id), msg)

        return jsonify({
            'success': ok,
            'message': msg,
            'whatsapp_url': wa_url,
            'text': text
        }), 200 if ok else 400

    @app.route('/api/v1/staff/send-bulk-parent-whatsapp', methods=['POST'])
    def send_bulk_parent_whatsapp():
        raw_students = fetch_students_from_student_service()
        risk_srv = get_current_risk_service()
        students_list, _ = risk_srv.evaluate_dataset(raw_students)

        wa_srv = get_current_whatsapp_service()
        succ, fail, skipped, summary, results = wa_srv.send_bulk_whatsapp_alerts(students_list)
        for r in results:
            if r.get('success'):
                staff_db.log_alert(
                    r['student_id'], '', r['message'],
                    alert_type='Bulk Parent WhatsApp', risk_status='At Risk',
                    parent_phone=r['parent_phone'], channel='WhatsApp'
                )
        return jsonify({
            'success': True,
            'message': summary,
            'succeeded': succ,
            'failed': fail,
            'skipped': skipped,
            'results': results
        })

    @app.route('/api/v1/staff/auto-alert-scan', methods=['POST'])
    def auto_alert_scan():
        raw_students = fetch_students_from_student_service()
        risk_srv = get_current_risk_service()
        students_list, stats = risk_srv.evaluate_dataset(raw_students)
        dispatched = check_and_auto_send_risk_alerts(students_list, trigger_source='At-Risk Scan')
        succ = len([a for a in dispatched if a.get('success')])
        fail = len([a for a in dispatched if not a.get('success')])
        return jsonify({
            'success': True,
            'message': f"Scan complete. Dispatched {succ} automated risk alerts to At-Risk students.",
            'succeeded': succ,
            'failed': fail,
            'dispatched': dispatched
        })

    # --- AI Chat Assistant ---
    @app.route('/api/v1/staff/chat', methods=['POST'])
    def chat_assistant():
        data = request.get_json() or {}
        query = data.get('query', '').strip()
        if not query:
            return jsonify({'answer': 'Please enter a valid question.'})

        raw_students = fetch_students_from_student_service()
        risk_srv = get_current_risk_service()
        students_list, stats = risk_srv.evaluate_dataset(raw_students)

        gemini_srv = get_current_gemini_service()
        answer = gemini_srv.ask_assistant(query, students_list, stats)
        return jsonify({'answer': answer})

    # --- Mentorship ---
    @app.route('/api/v1/staff/mentorship', methods=['GET'])
    def get_mentorship():
        mentorships = staff_db.get_mentorships()
        return jsonify({'success': True, 'mentorships': mentorships})

    @app.route('/api/v1/staff/mentorship/assign', methods=['POST'])
    def assign_mentorship():
        data = request.get_json() or {}
        staff_id = data.get('staff_id')
        student_id = data.get('student_id')
        academic_year = data.get('academic_year', '2026-2030')
        notes = data.get('notes', '')

        if not staff_id or not student_id:
            return jsonify({'success': False, 'message': 'Staff ID and Student ID are required.'}), 400

        staff_db.assign_mentor(int(staff_id), str(student_id), academic_year, notes)
        staff_db.log_audit('staff@college.edu', 'ASSIGN_MENTOR', 'MENTORSHIP', f"{staff_id}->{student_id}", notes)
        return jsonify({'success': True, 'message': f'Assigned mentor {staff_id} to student {student_id}'})

    # --- Management Master Data ---
    @app.route('/api/v1/staff/management', methods=['GET'])
    def get_management_data():
        staffs = staff_db.get_staffs()
        departments = staff_db.get_departments()
        years = staff_db.get_academic_years()
        mentorships = staff_db.get_mentorships()
        return jsonify({
            'success': True,
            'staffs': staffs,
            'departments': departments,
            'years': years,
            'mentorships': mentorships
        })

    @app.route('/api/v1/staff/management/staff/add', methods=['POST'])
    def add_staff_entity():
        data = request.get_json() or {}
        name = data.get('name', '').strip()
        designation = data.get('designation', '').strip()
        dept = data.get('department', '').strip()
        email = data.get('email', '').strip()
        phone = data.get('phone', '').strip()
        role = data.get('role', 'Faculty Advisor').strip()

        if not name or not designation or not dept or not email:
            return jsonify({'success': False, 'message': 'Name, designation, department, and email are required.'}), 400

        staff_db.add_staff(name, designation, dept, email, phone, role)
        return jsonify({'success': True, 'message': f'Added faculty member {name}'})

    @app.route('/api/v1/staff/management/staff/update/<int:staff_id>', methods=['POST', 'PUT'])
    def update_staff_entity(staff_id):
        data = request.get_json(silent=True) or (request.form.to_dict() if request.form else {}) or {}
        name = data.get('name', '').strip()
        designation = data.get('designation', '').strip()
        dept = data.get('department', '').strip()
        email = data.get('email', '').strip()
        phone = data.get('phone', '').strip()
        role = data.get('role', 'Faculty Advisor').strip()

        if not name or not designation or not dept or not email:
            return jsonify({'success': False, 'message': 'Name, designation, department, and email are required.'}), 400

        staff_db.update_staff(staff_id, name, designation, dept, email, phone, role)
        staff_actor = request.headers.get('X-Staff-Email', 'staff')
        staff_db.log_audit(staff_actor, 'UPDATE_STAFF', 'STAFF', str(staff_id), f"Updated faculty member {name}")
        return jsonify({'success': True, 'message': f'Updated faculty member {name}'})

    @app.route('/api/v1/staff/management/staff/delete/<int:staff_id>', methods=['POST', 'DELETE'])
    def delete_staff_entity(staff_id):
        staff_db.delete_staff(staff_id)
        staff_actor = request.headers.get('X-Staff-Email', 'staff')
        staff_db.log_audit(staff_actor, 'DELETE_STAFF', 'STAFF', str(staff_id), f"Deleted faculty member ID {staff_id}")
        return jsonify({'success': True, 'message': 'Staff record deleted.'})

    @app.route('/api/v1/staff/management/dept/add', methods=['POST'])
    def add_dept_entity():
        data = request.get_json() or {}
        name = data.get('name', '').strip()
        code = data.get('code', '').strip()
        hod = data.get('hod', '').strip()
        if not name or not code or not hod:
            return jsonify({'success': False, 'message': 'Department name, code, and HOD are required.'}), 400
        staff_db.add_department(name, code, hod)
        return jsonify({'success': True, 'message': f'Added department {name}'})

    @app.route('/api/v1/staff/management/dept/delete/<int:dept_id>', methods=['POST'])
    def delete_dept_entity(dept_id):
        staff_db.delete_department(dept_id)
        return jsonify({'success': True, 'message': 'Department deleted.'})

    @app.route('/api/v1/staff/management/dept/update/<int:dept_id>', methods=['POST', 'PUT'])
    def update_dept_entity(dept_id):
        data = request.get_json() or (request.form.to_dict() if request.form else {}) or {}
        name = data.get('name', '').strip()
        code = data.get('code', '').strip()
        hod = data.get('hod', '').strip()
        email = data.get('email', 'dept@college.edu').strip() or 'dept@college.edu'
        if not name or not code or not hod:
            return jsonify({'success': False, 'message': 'Department name, code, and HOD are required.'}), 400
        staff_db.update_department(dept_id, name, code, hod, email)
        staff_db.log_audit('staff@college.edu', 'UPDATE_DEPARTMENT', 'DEPARTMENT', str(dept_id), f"Updated department {name} ({code})")
        return jsonify({'success': True, 'message': f'Updated department {name}'})

    @app.route('/api/v1/staff/management/year/add', methods=['POST'])
    def add_year_entity():
        data = request.get_json() or {}
        year_name = data.get('year_name', '').strip()
        batch = data.get('batch', '').strip()
        if not year_name or not batch:
            return jsonify({'success': False, 'message': 'Year name and batch are required.'}), 400
        staff_db.add_academic_year(year_name, batch)
        return jsonify({'success': True, 'message': f'Added academic year {year_name}'})

    @app.route('/api/v1/staff/management/year/delete/<int:year_id>', methods=['POST'])
    def delete_year_entity(year_id):
        staff_db.delete_academic_year(year_id)
        return jsonify({'success': True, 'message': 'Academic year deleted.'})

    @app.route('/api/v1/staff/management/year/update/<int:year_id>', methods=['POST', 'PUT'])
    def update_year_entity(year_id):
        data = request.get_json() or (request.form.to_dict() if request.form else {}) or {}
        year_name = data.get('year_name', '').strip()
        batch = data.get('batch', '').strip()
        is_active = data.get('is_active', 1)
        if not year_name or not batch:
            return jsonify({'success': False, 'message': 'Year name and batch are required.'}), 400
        staff_db.update_academic_year(year_id, year_name, batch, is_active)
        staff_db.log_audit('staff@college.edu', 'UPDATE_YEAR', 'ACADEMIC_YEAR', str(year_id), f"Updated academic year {year_name} ({batch})")
        return jsonify({'success': True, 'message': f'Updated academic batch {batch}'})

    # --- System Settings ---
    @app.route('/api/v1/staff/settings', methods=['GET', 'POST'])
    def handle_settings():
        if request.method == 'POST':
            data = request.get_json(silent=True) or (request.form.to_dict() if request.form else {}) or {}
            staff_db.save_setting('attendance_threshold', data.get('attendance_threshold', app.config.get('ATTENDANCE_THRESHOLD', 75)))
            staff_db.save_setting('marks_threshold', data.get('marks_threshold', app.config.get('MARKS_THRESHOLD', 60)))
            staff_db.save_setting('assignment_threshold', data.get('assignment_threshold', app.config.get('ASSIGNMENT_THRESHOLD', 70)))
            staff_db.save_setting('gemini_api_key', data.get('gemini_api_key', ''))
            staff_db.save_setting('smtp_server', data.get('smtp_server', ''))
            staff_db.save_setting('smtp_port', data.get('smtp_port', '587'))
            staff_db.save_setting('smtp_username', data.get('smtp_username', ''))
            staff_db.save_setting('smtp_password', data.get('smtp_password', ''))
            staff_db.save_setting('sender_email', data.get('sender_email', ''))
            if 'alert_email_subject' in data:
                staff_db.save_setting('alert_email_subject', data.get('alert_email_subject', ''))
            if 'alert_email_template' in data:
                staff_db.save_setting('alert_email_template', data.get('alert_email_template', ''))
            auto_val = '1' if str(data.get('auto_alert_at_risk', '0')).strip() in ('1', 'true', 'True', 'on') else '0'
            staff_db.save_setting('auto_alert_at_risk', auto_val)
            wa_val = '1' if str(data.get('enable_parent_whatsapp_alerts', '0')).strip() in ('1', 'true', 'True', 'on') else '0'
            staff_db.save_setting('enable_parent_whatsapp_alerts', wa_val)
            for key in ('twilio_account_sid', 'twilio_auth_token', 'twilio_whatsapp_number', 'alert_webhook_url', 'whatsapp_alert_template'):
                if key in data:
                    staff_db.save_setting(key, data.get(key, ''))
            staff_db.log_audit('staff@college.edu', 'UPDATE_SETTINGS', 'CONFIG', 'SYSTEM', 'Updated system threshold, auto-alert, and API settings')
            return jsonify({'success': True, 'message': 'Settings saved successfully in staff_db.'})

        s_db = staff_db.get_settings()
        current_settings = {
            'attendance_threshold': s_db.get('attendance_threshold', app.config.get('ATTENDANCE_THRESHOLD', 75)),
            'marks_threshold': s_db.get('marks_threshold', app.config.get('MARKS_THRESHOLD', 60)),
            'assignment_threshold': s_db.get('assignment_threshold', app.config.get('ASSIGNMENT_THRESHOLD', 70)),
            'gemini_api_key': s_db.get('gemini_api_key', app.config.get('GEMINI_API_KEY', '')),
            'smtp_server': s_db.get('smtp_server', app.config.get('SMTP_SERVER', 'smtp.gmail.com')),
            'smtp_port': s_db.get('smtp_port', app.config.get('SMTP_PORT', 587)),
            'smtp_username': s_db.get('smtp_username', app.config.get('SMTP_USERNAME', '')),
            'smtp_password': s_db.get('smtp_password', app.config.get('SMTP_PASSWORD', '')),
            'sender_email': s_db.get('sender_email', app.config.get('SENDER_EMAIL', 'alerts@college.edu')),
            'auto_alert_at_risk': s_db.get('auto_alert_at_risk', '1'),
            'enable_parent_whatsapp_alerts': s_db.get('enable_parent_whatsapp_alerts', s_db.get('enable_parent_sms_alerts', '1')),
            'twilio_account_sid': s_db.get('twilio_account_sid', ''),
            'twilio_auth_token': s_db.get('twilio_auth_token', ''),
            'twilio_whatsapp_number': s_db.get('twilio_whatsapp_number', ''),
            'alert_webhook_url': s_db.get('alert_webhook_url', ''),
            'whatsapp_alert_template': s_db.get('whatsapp_alert_template') or s_db.get('sms_alert_template', ParentWhatsAppService.DEFAULT_TEMPLATE),
            'alert_email_subject': s_db.get('alert_email_subject', '[CRITICAL AT-RISK ALERT] Immediate Academic Intervention Required — {student_name} ({student_id})'),
            'alert_email_template': s_db.get('alert_email_template', ''),
        }
        return jsonify({'success': True, 'settings': current_settings})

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
    port = int(os.environ.get('PORT', 5001))
    app.run(host='0.0.0.0', port=port, debug=False)
