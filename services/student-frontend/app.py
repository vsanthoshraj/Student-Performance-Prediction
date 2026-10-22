import os
import sys
import secrets
import hmac
import requests
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

try:
    import importlib.util
    _cfg_spec = importlib.util.spec_from_file_location("student_fe_local_config", os.path.join(BASE_DIR, "config.py"))
    _cfg_mod = importlib.util.module_from_spec(_cfg_spec)
    _cfg_spec.loader.exec_module(_cfg_mod)
    Config = _cfg_mod.Config
except Exception:
    from config import Config

app = Flask(
    __name__,
    static_url_path='/student/static',
    template_folder=os.path.join(BASE_DIR, 'templates'),
    static_folder=os.path.join(BASE_DIR, 'static')
)
app.config.from_object(Config)

@app.route('/static/<path:filename>')
def legacy_static(filename):
    from flask import send_from_directory
    return send_from_directory(app.static_folder, filename)


@app.after_request
def add_security_headers(response):
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    return response

@app.before_request
def check_auth():
    session.setdefault('csrf_token', secrets.token_urlsafe(32))
    allowed_endpoints = ['login', 'student_login', 'static', 'health']
    if request.method in {'POST', 'PUT', 'PATCH', 'DELETE'} and request.endpoint not in {'login', 'student_login', 'static', 'health'}:
        submitted = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token', '')
        if not submitted or not hmac.compare_digest(submitted, session['csrf_token']):
            return jsonify({'success': False, 'message': 'Invalid CSRF token.'}), 400
    if request.endpoint not in allowed_endpoints and 'user' not in session:
        if request.endpoint is not None:
            return redirect(url_for('login'))

@app.route('/health')
def health():
    return jsonify({'status': 'healthy', 'service': 'Student Frontend'})

@app.route('/')
@app.route('/student')
def index():
    return redirect(url_for('student_profile'))

@app.route('/login', methods=['GET', 'POST'])
@app.route('/student/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = str(request.form.get('username') or request.form.get('roll_no') or request.form.get('student_id') or request.form.get('email') or '').strip()
        password = str(request.form.get('password') or request.form.get('dob') or '').strip()

        try:
            res = requests.post(f"{Config.IAM_SERVICE_URL}/api/v1/auth/login", json={
                'username': username,
                'password': password,
                'role': 'student'
            }, timeout=5)

            if res.status_code == 200 and res.json().get('success'):
                data = res.json()
                user = data.get('user', {})
                session.clear()
                session['user'] = user.get('username')
                session['role'] = 'student'
                session['name'] = user.get('name', username)
                session['student_id'] = user.get('student_id', username)
                session['jwt_token'] = data.get('token')
                session.permanent = True

                flash(f"Welcome back, {session['name']}!", 'success')
                return redirect(url_for('student_profile'))
            else:
                msg = res.json().get('message') if res.status_code == 200 else 'Login failed'
                flash(msg, 'error')
        except Exception as e:
            flash('Identity service is unavailable. Please try again shortly.', 'error')

    return render_template('login.html')

@app.route('/logout')
@app.route('/student/logout')
def logout():
    session.clear()
    flash('You have been signed out of Student Portal.', 'info')
    return redirect(url_for('login'))

@app.route('/student/profile')
@app.route('/student/profile/<student_id>')
def student_profile(student_id=None):
    target_id = student_id or session.get('student_id')
    if not target_id:
        flash('Please sign in with your Roll Number to view your profile.', 'warning')
        return redirect(url_for('login'))

    selected_sem = request.args.get('sem', 5, type=int)

    try:
        res = requests.get(f"{Config.STUDENT_BACKEND_URL}/api/v1/student/profile/{target_id}?sem={selected_sem}", timeout=6)
        if res.status_code == 200 and res.json().get('success'):
            data = res.json()
            student = data.get('student', {})
            sem_summaries = data.get('sem_summaries', [])
            sem_marks = data.get('sem_marks', [])
            cgpa = data.get('cgpa', 0.0)
            standing = data.get('standing', 'Good Standing')
            overall_attendance = data.get('overall_attendance', 0.0)
            advising_history = data.get('advising_history', [])
        else:
            student, sem_summaries, sem_marks, cgpa, standing, overall_attendance, advising_history = {}, [], [], 0.0, 'Not Available', 0.0, []
    except Exception as e:
        app.logger.warning('Error connecting to student_backend: %s', e)
        student, sem_summaries, sem_marks, cgpa, standing, overall_attendance, advising_history = {}, [], [], 0.0, 'Not Available', 0.0, []

    return render_template(
        'profile.html',
        student=student,
        sem_summaries=sem_summaries,
        sem_marks=sem_marks,
        selected_sem=selected_sem,
        cgpa=cgpa,
        standing=standing,
        overall_attendance=overall_attendance,
        advising_history=advising_history
    )

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 3002))
    app.run(host='0.0.0.0', port=port, debug=False)
