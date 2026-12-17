import os
import sys
import requests
import secrets
import hmac
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.middleware.proxy_fix import ProxyFix

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

try:
    import importlib.util
    _cfg_spec = importlib.util.spec_from_file_location("staff_fe_local_config", os.path.join(BASE_DIR, "config.py"))
    _cfg_mod = importlib.util.module_from_spec(_cfg_spec)
    _cfg_spec.loader.exec_module(_cfg_mod)
    Config = _cfg_mod.Config
except Exception:
    from config import Config

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, 'templates'),
    static_folder=os.path.join(BASE_DIR, 'static')
)
app.config.from_object(Config)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)


@app.after_request
def add_security_headers(response):
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    response.headers.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
    app_env = getattr(Config, 'APP_ENV', os.environ.get('APP_ENV', 'development'))
    if app_env == 'production' and request.is_secure:
        response.headers.setdefault('Strict-Transport-Security', 'max-age=31536000; includeSubDomains')
    return response

app_env = getattr(Config, 'APP_ENV', os.environ.get('APP_ENV', 'development'))
if app_env == 'production' and (
    len(Config.SECRET_KEY or '') < 32 or Config.SECRET_KEY.startswith('dev-only-') or
    'replace-with' in Config.SECRET_KEY
):
    raise RuntimeError('SECRET_KEY must be set to a strong value in production.')


def backend_request(method, path, **kwargs):
    headers = dict(kwargs.pop('headers', {}) or {})
    token = session.get('jwt_token')
    if token:
        headers['Authorization'] = f'Bearer {token}'
    kwargs.setdefault('timeout', 8)
    return requests.request(method, f'{Config.STAFF_BACKEND_URL}{path}', headers=headers, **kwargs)


def json_proxy(method, path, **kwargs):
    try:
        response = backend_request(method, path, **kwargs)
        try:
            payload = response.json()
        except ValueError:
            payload = {'success': False, 'message': 'Unexpected response from staff service.'}
        return jsonify(payload), response.status_code
    except requests.RequestException as exc:
        app.logger.warning('Staff service request failed: %s', exc)
        return jsonify({'success': False, 'message': 'Staff service is temporarily unavailable.'}), 503

@app.before_request
def check_auth():
    session.setdefault('csrf_token', secrets.token_urlsafe(32))
    allowed_routes = ['login', 'static', 'health']
    if request.method in {'POST', 'PUT', 'PATCH', 'DELETE'} and request.endpoint not in {'login', 'static', 'health'}:
        submitted = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token', '')
        if not submitted or not hmac.compare_digest(submitted, session['csrf_token']):
            return jsonify({'success': False, 'message': 'Invalid CSRF token.'}), 400
    if request.endpoint not in allowed_routes and 'user' not in session:
        if request.endpoint is not None:
            return redirect(url_for('login'))
    if 'user' in session and session.get('role') not in {'staff', 'admin'}:
        session.clear()
        flash('This account does not have staff portal access.', 'error')
        return redirect(url_for('login'))

@app.route('/')
def index():
    return redirect(url_for('dashboard'))


@app.route('/login/student')
def student_login_alias():
    return redirect('/student/login')

@app.route('/health')
def health():
    return jsonify({'status': 'healthy', 'service': 'Staff Frontend'})

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username') or request.form.get('email')
        password = request.form.get('password')

        try:
            res = requests.post(f"{Config.IAM_SERVICE_URL}/api/v1/auth/login", json={
                'username': username,
                'password': password,
                'role': 'staff'
            }, timeout=5)

            response_data = res.json()
            if res.status_code == 200 and response_data.get('success'):
                data = response_data
                user = data.get('user', {})
                if user.get('role') not in {'staff', 'admin'}:
                    flash('This account is not authorized for the staff portal.', 'error')
                    return render_template('login.html'), 403
                session.clear()
                session['user'] = user.get('username')
                session['role'] = user.get('role', 'staff')
                session['name'] = user.get('name', username)
                session['jwt_token'] = data.get('token')
                session.permanent = True
                
                flash(f"Welcome back, {session['name']}!", 'success')
                return redirect(url_for('dashboard'))
            else:
                msg = response_data.get('message', 'Authentication failed')
                flash(msg, 'error')
        except requests.RequestException:
            flash('Identity service is unavailable. Please try again shortly.', 'error')
        except ValueError:
            flash('Identity service returned an invalid response.', 'error')

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been signed out.', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    try:
        res = backend_request('GET', '/api/v1/staff/dashboard', timeout=10)
        if res.status_code == 200:
            data = res.json()
            students = data.get('students', [])
            stats = data.get('stats', {})
            has_data = data.get('has_data', False)
        else:
            students, stats, has_data = [], {}, False
    except Exception as e:
        app.logger.warning('Error fetching dashboard: %s', e)
        students, stats, has_data = [], {}, False

    data_info = {'source': 'Student DB', 'updated_at': 'Real-time'}
    return render_template('dashboard.html', students=students, stats=stats, data_info=data_info, has_data=has_data, active_page='dashboard')

@app.route('/student/<student_id>')
def student_detail(student_id):
    try:
        res = backend_request('GET', '/api/v1/staff/dashboard', timeout=10)
        students = res.json().get('students', []) if res.status_code == 200 else []
        student = next((s for s in students if str(s.get('Student ID')) == str(student_id)), None)
        if student:
            return jsonify(student)
    except Exception:
        pass
    return jsonify({'error': 'Student not found.'}), 404

@app.route('/upload')
def upload():
    return render_template('upload.html', active_page='upload')

@app.route('/upload-excel', methods=['POST'])
def upload_excel():
    if 'excel_file' not in request.files:
        flash('No file uploaded.', 'error')
        return redirect(url_for('upload'))

    file = request.files['excel_file']
    sem_no = request.form.get('sem_no', '5')
    if not file or not file.filename:
        flash('Please select an Excel file (.xlsx, .xls) to upload.', 'error')
        return redirect(url_for('upload'))

    try:
        files = {'excel_file': (file.filename, file.stream, file.mimetype)}
        data = {'sem_no': sem_no}
        token = session.get('jwt_token')
        headers = {}
        if token:
            headers['Authorization'] = f'Bearer {token}'
        headers['X-Staff-Email'] = session.get('user', 'staff@college.edu')
        res = requests.post(
            f"{Config.STAFF_BACKEND_URL}/api/v1/staff/upload-excel",
            files=files,
            data=data,
            headers=headers,
            timeout=15
        )
        if res.status_code == 200 and res.json().get('success'):
            flash(res.json().get('message', 'Excel uploaded and students evaluated successfully!'), 'success')
            return redirect(url_for('dashboard'))
        else:
            msg = res.json().get('message', 'Excel upload processing failed.') if res.status_code == 400 else 'Upload service failed.'
            flash(msg, 'error')
    except Exception as e:
        flash(f"Error uploading file: {e}", 'error')
    return redirect(url_for('upload'))

@app.route('/download-template/<int:sem_no>', methods=['GET'])
def download_template(sem_no):
    batch = request.args.get('batch', '2026-2030')
    try:
        token = session.get('jwt_token')
        headers = {'Authorization': f'Bearer {token}'} if token else {}
        res = requests.get(
            f"{Config.STAFF_BACKEND_URL}/api/v1/staff/download-template/{sem_no}?batch={batch}",
            headers=headers,
            stream=True,
            timeout=10
        )
        if res.status_code == 200:
            filename = f"EduSense_Semester_{sem_no}_Template_{batch.replace('-', '_')}.xlsx"
            return (
                res.content,
                200,
                {
                    'Content-Type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                    'Content-Disposition': f'attachment; filename="{filename}"'
                }
            )
        flash('Could not generate template from backend.', 'error')
    except Exception as e:
        flash(f'Error downloading template: {e}', 'error')
    return redirect(url_for('upload'))

@app.route('/data-entry')
def data_entry():
    student_id = request.args.get('student_id', '')
    try:
        res = backend_request('GET', '/api/v1/staff/dashboard', timeout=10)
        students_list = res.json().get('students', []) if res.status_code == 200 else []
    except Exception:
        students_list = []

    try:
        m_res = backend_request('GET', '/api/v1/staff/management', timeout=8)
        m_data = m_res.json() if m_res.status_code == 200 else {}
        departments = m_data.get('departments', [])
        years = m_data.get('years', [])
    except Exception:
        departments, years = [], []

    return render_template(
        'data_entry.html',
        students=students_list,
        departments=departments,
        years=years,
        selected_student_id=student_id,
        active_page='data-entry'
    )

@app.route('/staff/enter-marks', methods=['POST'])
def staff_enter_marks():
    try:
        import json
        form_data = request.form.to_dict() if request.form else {}
        subjects_json = form_data.get('subjects_json')
        if subjects_json:
            try:
                form_data['subjects'] = json.loads(subjects_json)
            except Exception:
                pass

        payload_to_send = request.get_json(silent=True) if request.is_json else form_data

        res = backend_request('POST', '/api/v1/staff/enter-marks', json=payload_to_send, timeout=10)
        payload = res.json() if res.status_code in [200, 400] else {}
        if res.status_code == 200 and payload.get('success'):
            flash(payload.get('message', 'Marks saved successfully.'), 'success')
        else:
            flash(payload.get('message', 'Failed to save marks.'), 'error')
    except Exception as e:
        flash(f'Error saving marks: {e}', 'error')
    return redirect(url_for('data_entry'))

@app.route('/staff/add-student', methods=['POST'])
def staff_add_student():
    target_url = request.form.get('redirect_to') or request.referrer or url_for('students')
    try:
        res = backend_request('POST', '/api/v1/staff/add-student', json=request.form.to_dict(), timeout=8)
        if res.status_code == 200 and res.json().get('success'):
            flash(res.json().get('message'), 'success')
        else:
            flash(res.json().get('message', 'Failed to add student.'), 'error')
    except Exception as e:
        flash(f'Error adding student: {e}', 'error')
    return redirect(target_url)


@app.route('/staff/update-student', methods=['POST'])
def staff_update_student():
    target_url = request.form.get('redirect_to') or request.referrer or url_for('students')
    try:
        res = backend_request('POST', '/api/v1/staff/update-student', json=request.form.to_dict(), timeout=8)
        payload = res.json()
        flash(payload.get('message', 'Student update failed.'), 'success' if res.status_code == 200 else 'error')
    except Exception as e:
        flash(f'Error updating student: {e}', 'error')
    return redirect(target_url)

@app.route('/staff/delete-student/<student_id>', methods=['POST'])
def staff_delete_student(student_id):
    target_url = request.form.get('redirect_to') or request.referrer or url_for('students')
    try:
        res = backend_request('POST', f'/api/v1/staff/delete-student/{student_id}', timeout=8)
        payload = res.json()
        flash(payload.get('message', 'Student deletion failed.'), 'success' if res.status_code == 200 else 'error')
    except Exception as e:
        flash(f'Error deleting student: {e}', 'error')
    return redirect(target_url)

@app.route('/students')
def students():
    try:
        res = backend_request('GET', '/api/v1/staff/dashboard', timeout=10)
        if res.status_code == 200:
            data = res.json()
            students_list = data.get('students', [])
            stats = data.get('stats', {})
        else:
            students_list, stats = [], {}
    except Exception:
        students_list, stats = [], {}

    try:
        m_res = backend_request('GET', '/api/v1/staff/management', timeout=8)
        m_data = m_res.json() if m_res.status_code == 200 else {}
        master_departments = m_data.get('departments', [])
        master_years = m_data.get('years', [])
    except Exception:
        master_departments, master_years = [], []

    departments = sorted(list(set([s.get('Department', 'General') for s in students_list])))
    return render_template(
        'students.html',
        students=students_list,
        stats=stats,
        departments=departments,
        master_departments=master_departments,
        master_years=master_years,
        active_page='students'
    )

@app.route('/analytics')
def analytics():
    try:
        res = backend_request('GET', '/api/v1/staff/analytics', timeout=10)
        if res.status_code == 200:
            data = res.json()
            students_list = data.get('students', [])
            stats = data.get('stats', {})
            dept_stats = data.get('dept_stats', {})
        else:
            students_list, stats, dept_stats = [], {}, {}
    except Exception:
        students_list, stats, dept_stats = [], {}, {}

    return render_template('analytics.html', students=students_list, stats=stats, dept_stats=dept_stats, active_page='analytics')

@app.route('/alerts')
def alerts():
    try:
        res = backend_request('GET', '/api/v1/staff/alerts', timeout=10)
        payload = res.json() if res.status_code == 200 else {}
        students_list = payload.get('students', [])
        alert_logs = payload.get('logs', [])
        parent_wa_enabled = payload.get('parent_whatsapp_enabled', True)
    except Exception:
        students_list, alert_logs, parent_wa_enabled = [], [], True
    return render_template(
        'alerts.html',
        students=students_list,
        logs=alert_logs,
        parent_whatsapp_enabled=parent_wa_enabled,
        active_page='alerts'
    )

@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if request.method == 'POST':
        try:
            form_data = request.form.to_dict()
            res = backend_request('POST', '/api/v1/staff/settings', json=form_data, timeout=8)
            if res.status_code == 200 and res.json().get('success'):
                flash('Settings updated successfully in Staff Backend.', 'success')
            else:
                flash('Failed to update settings.', 'error')
        except Exception as e:
            flash(f'Error saving settings: {e}', 'error')
        return redirect(url_for('settings'))

    try:
        res = backend_request('GET', '/api/v1/staff/settings', timeout=8)
        current_settings = res.json().get('settings', {}) if res.status_code == 200 else {}
    except Exception:
        current_settings = {}

    return render_template('settings.html', settings=current_settings, active_page='settings')

@app.route('/management')
def management():
    try:
        res = backend_request('GET', '/api/v1/staff/management', timeout=8)
        data = res.json() if res.status_code == 200 else {}
        staffs = data.get('staffs', [])
        departments = data.get('departments', [])
        years = data.get('years', [])
    except Exception:
        staffs, departments, years = [], [], []
    return render_template(
        'management.html', staffs=staffs, departments=departments, years=years,
        is_admin=session.get('role') == 'admin', active_page='management'
    )


def management_form_proxy(path):
    try:
        res = backend_request('POST', path, json=request.form.to_dict(), timeout=8)
        payload = res.json()
        flash(payload.get('message', 'Management update failed.'), 'success' if res.status_code == 200 else 'error')
    except Exception as exc:
        flash(f'Management service error: {exc}', 'error')
    return redirect(url_for('management'))


@app.route('/management/staff/add', methods=['POST'])
def management_add_staff():
    return management_form_proxy('/api/v1/staff/management/staff/add')


@app.route('/management/staff/delete/<int:staff_id>', methods=['POST'])
def management_delete_staff(staff_id):
    return management_form_proxy(f'/api/v1/staff/management/staff/delete/{staff_id}')


@app.route('/management/staff/update/<int:staff_id>', methods=['POST'])
def management_update_staff(staff_id):
    return management_form_proxy(f'/api/v1/staff/management/staff/update/{staff_id}')


@app.route('/management/department/add', methods=['POST'])
def management_add_department():
    return management_form_proxy('/api/v1/staff/management/dept/add')


@app.route('/management/department/delete/<int:dept_id>', methods=['POST'])
def management_delete_department(dept_id):
    return management_form_proxy(f'/api/v1/staff/management/dept/delete/{dept_id}')


@app.route('/management/department/update/<int:dept_id>', methods=['POST'])
def management_update_department(dept_id):
    return management_form_proxy(f'/api/v1/staff/management/dept/update/{dept_id}')


@app.route('/management/year/add', methods=['POST'])
def management_add_year():
    return management_form_proxy('/api/v1/staff/management/year/add')


@app.route('/management/year/delete/<int:year_id>', methods=['POST'])
def management_delete_year(year_id):
    return management_form_proxy(f'/api/v1/staff/management/year/delete/{year_id}')


@app.route('/management/year/update/<int:year_id>', methods=['POST'])
def management_update_year(year_id):
    return management_form_proxy(f'/api/v1/staff/management/year/update/{year_id}')

@app.route('/api/chat', methods=['POST'])
def api_chat():
    return json_proxy('POST', '/api/v1/staff/chat', json=request.get_json(silent=True) or {}, timeout=15)

@app.route('/api/send-email', methods=['POST'])
def api_send_email():
    return json_proxy('POST', '/api/v1/staff/send-alert', json=request.get_json(silent=True) or {}, timeout=15)

@app.route('/api/send-bulk-emails', methods=['POST'])
def api_send_bulk_emails():
    return json_proxy('POST', '/api/v1/staff/send-bulk-alerts', json=request.get_json(silent=True) or {}, timeout=60)

@app.route('/api/send-parent-whatsapp', methods=['POST'])
def api_send_parent_whatsapp():
    return json_proxy('POST', '/api/v1/staff/send-parent-whatsapp', json=request.get_json(silent=True) or {}, timeout=15)

@app.route('/api/send-bulk-parent-whatsapp', methods=['POST'])
def api_send_bulk_parent_whatsapp():
    return json_proxy('POST', '/api/v1/staff/send-bulk-parent-whatsapp', json=request.get_json(silent=True) or {}, timeout=60)

@app.route('/api/staff/student-marks/<student_id>', methods=['GET'])
def api_staff_student_marks(student_id):
    sem = request.args.get('sem', 5, type=int)
    return json_proxy('GET', f'/api/v1/staff/student-marks/{student_id}?sem={sem}', timeout=8)

@app.route('/api/staff/add', methods=['POST'])
def api_add_staff():
    return json_proxy('POST', '/api/v1/staff/management/staff/add', json=request.get_json(silent=True) or {}, timeout=8)

@app.route('/api/staff/delete/<int:staff_id>', methods=['POST'])
def api_delete_staff(staff_id):
    return json_proxy('POST', f'/api/v1/staff/management/staff/delete/{staff_id}', timeout=8)

@app.route('/api/staff/update/<int:staff_id>', methods=['POST'])
def api_update_staff(staff_id):
    return json_proxy('POST', f'/api/v1/staff/management/staff/update/{staff_id}', json=request.get_json(silent=True) or {}, timeout=8)

@app.route('/api/department/add', methods=['POST'])
def api_add_department():
    return json_proxy('POST', '/api/v1/staff/management/dept/add', json=request.get_json(silent=True) or {}, timeout=8)

@app.route('/api/department/delete/<int:dept_id>', methods=['POST'])
def api_delete_department(dept_id):
    return json_proxy('POST', f'/api/v1/staff/management/dept/delete/{dept_id}', timeout=8)

@app.route('/api/department/update/<int:dept_id>', methods=['POST'])
def api_update_department(dept_id):
    return json_proxy('POST', f'/api/v1/staff/management/dept/update/{dept_id}', json=request.get_json(silent=True) or {}, timeout=8)

@app.route('/api/year/add', methods=['POST'])
def api_add_year():
    return json_proxy('POST', '/api/v1/staff/management/year/add', json=request.get_json(silent=True) or {}, timeout=8)

@app.route('/api/year/delete/<int:year_id>', methods=['POST'])
def api_delete_year(year_id):
    return json_proxy('POST', f'/api/v1/staff/management/year/delete/{year_id}', timeout=8)

@app.route('/api/year/update/<int:year_id>', methods=['POST'])
def api_update_year(year_id):
    return json_proxy('POST', f'/api/v1/staff/management/year/update/{year_id}', json=request.get_json(silent=True) or {}, timeout=8)

# --- Student IAM Portal Routes ---
@app.route('/iam-students')
def iam_students():
    try:
        res = backend_request('GET', '/api/v1/staff/iam/students', timeout=10)
        data = res.json() if res.status_code == 200 else {}
        students = data.get('students', [])
        total = data.get('total', len(students))
        provisioned_count = data.get('provisioned_count', 0)
        unprovisioned_count = data.get('unprovisioned_count', 0)
    except Exception as e:
        app.logger.warning('Error fetching IAM students: %s', e)
        students, total, provisioned_count, unprovisioned_count = [], 0, 0, 0

    try:
        diag_res = backend_request('GET', '/api/v1/staff/system/diagnostics', timeout=5)
        diagnostics = diag_res.json() if diag_res.status_code == 200 else {}
    except Exception:
        diagnostics = {}

    try:
        m_res = backend_request('GET', '/api/v1/staff/management', timeout=8)
        m_data = m_res.json() if m_res.status_code == 200 else {}
        departments = m_data.get('departments', [])
        years = m_data.get('years', [])
    except Exception:
        departments, years = [], []

    active_count = len([s for s in students if s.get('is_active') == 1])
    suspended_count = len([s for s in students if s.get('is_active') == 0 and s.get('iam_provisioned')])

    return render_template(
        'iam_students.html',
        students=students,
        total=total,
        provisioned_count=provisioned_count,
        unprovisioned_count=unprovisioned_count,
        active_count=active_count,
        suspended_count=suspended_count,
        diagnostics=diagnostics,
        departments=departments,
        years=years,
        active_page='iam_students'
    )

@app.route('/staff/iam/sync-all', methods=['POST'])
def staff_iam_sync_all():
    try:
        res = backend_request('POST', '/api/v1/staff/iam/sync-all', timeout=15)
        payload = res.json() if res.status_code == 200 else {}
        if res.status_code == 200 and payload.get('success'):
            flash(payload.get('message', 'All students synchronized with IAM successfully!'), 'success')
        else:
            flash(payload.get('message', 'IAM bulk synchronization failed.'), 'error')
    except Exception as e:
        flash(f'Error synchronizing students with IAM: {e}', 'error')
    return redirect(url_for('iam_students'))

@app.route('/staff/iam/reset-password', methods=['POST'])
def staff_iam_reset_password():
    try:
        res = backend_request('POST', '/api/v1/staff/iam/student/reset-password', json=request.form.to_dict(), timeout=8)
        payload = res.json() if res.status_code == 200 else {}
        if res.status_code == 200 and payload.get('success'):
            flash(payload.get('message', 'Password reset successfully.'), 'success')
        else:
            flash(payload.get('message', 'Failed to reset password.'), 'error')
    except Exception as e:
        flash(f'Error resetting password: {e}', 'error')
    return redirect(url_for('iam_students'))

@app.route('/staff/iam/toggle-status', methods=['POST'])
def staff_iam_toggle_status():
    try:
        res = backend_request('POST', '/api/v1/staff/iam/student/toggle-status', json=request.form.to_dict(), timeout=8)
        payload = res.json() if res.status_code == 200 else {}
        if res.status_code == 200 and payload.get('success'):
            flash(payload.get('message', 'Status updated.'), 'success')
        else:
            flash(payload.get('message', 'Failed to change status.'), 'error')
    except Exception as e:
        flash(f'Error updating status: {e}', 'error')
    return redirect(url_for('iam_students'))

@app.route('/staff/iam/add-credential', methods=['POST'])
def staff_iam_add_credential():
    try:
        res = backend_request('POST', '/api/v1/staff/add-student', json=request.form.to_dict(), timeout=8)
        payload = res.json() if res.status_code in [200, 400] else {}
        if res.status_code == 200 and payload.get('success'):
            flash(f"Successfully provisioned student credential and record for {request.form.get('name')}.", 'success')
        else:
            flash(payload.get('message', 'Failed to provision student.'), 'error')
    except Exception as e:
        flash(f'Error provisioning student: {e}', 'error')
    return redirect(url_for('iam_students'))

@app.route('/api/staff/iam/test-auth', methods=['POST'])
def api_test_student_auth():
    payload = request.get_json(silent=True) or request.form.to_dict() or {}
    return json_proxy('POST', '/api/v1/staff/iam/test-auth', json=payload, timeout=8)

@app.route('/api/system/diagnostics', methods=['GET'])
def api_system_diagnostics():
    return json_proxy('GET', '/api/v1/staff/system/diagnostics', timeout=8)

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 3001))
    app.run(host='0.0.0.0', port=port, debug=getattr(Config, 'APP_ENV', 'development') != 'production')
