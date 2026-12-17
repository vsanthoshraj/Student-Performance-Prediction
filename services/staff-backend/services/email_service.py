import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

class EmailService:
    def __init__(self, server=None, port=None, username=None, password=None, sender_email=None, alert_subject_template=None, alert_body_template=None):
        self.server = server or 'smtp.gmail.com'
        self.port = int(port or 587)
        self.username = username or ''
        self.password = password or ''
        self.sender_email = sender_email or 'alerts@college.edu'
        self.alert_subject_template = (alert_subject_template or '').strip()
        self.alert_body_template = (alert_body_template or '').strip()

    def send_alert(self, student):
        recipient = student.get('Email')
        if not recipient:
            return False, "No email address found for student."

        name = student.get('Name', 'Student')
        s_id = str(student.get('Student ID', ''))
        dept = student.get('Department', 'Artificial Intelligence & Data Science')
        att = student.get('Attendance', 0)
        marks = student.get('Marks', 0)
        ass = student.get('Assignment', 0)
        iat1 = student.get('IAT 1', student.get('iat1', 0))
        iat2 = student.get('IAT 2', student.get('iat2', 0))
        mcq = student.get('MCQ', student.get('mcq', 0))
        internal_marks = student.get('Internal Marks', student.get('internal_marks', 0))

        status = student.get('Status', 'At Risk')
        reasons = student.get('Reasons', [])
        recommendation = student.get('Recommendation', 'Please meet with your assigned faculty mentor immediately.')

        reasons_formatted = "\n".join([f"  • {r}" for r in reasons]) if reasons else "  • Critical academic performance, arrears, or attendance deficit identified."

        def _apply_vars(tpl: str) -> str:
            return (
                tpl.replace('{student_name}', name)
                .replace('{student_id}', s_id)
                .replace('{department}', dept)
                .replace('{status}', status)
                .replace('{attendance}', str(att))
                .replace('{marks}', str(marks))
                .replace('{assignment}', str(ass))
                .replace('{iat1}', str(iat1))
                .replace('{iat2}', str(iat2))
                .replace('{mcq}', str(mcq))
                .replace('{internal_marks}', str(internal_marks))
                .replace('{reasons}', reasons_formatted)
                .replace('{recommendation}', recommendation)
            )

        # Apply configurable subject template if present
        if self.alert_subject_template:
            subject = _apply_vars(self.alert_subject_template)
        else:
            if status == 'At Risk':
                subject = f"[CRITICAL AT-RISK ALERT] Immediate Academic Intervention Required — {name} ({s_id})"
            else:
                subject = f"[EduSense Academic Warning] Academic Advisory Notice for {name} ({s_id})"

        # Apply configurable body template if present
        if self.alert_body_template:
            body = _apply_vars(self.alert_body_template)
        else:
            body = f"""Dear {name},

This is an automated academic advisory notice from the Department of {dept} (EduSense Academic Intelligence System).

ACADEMIC STATUS EVALUATION:
------------------------------------------
Student Register ID: {s_id}
Student Name       : {name}
Attendance Score   : {att}%
Internal Marks     : {internal_marks}/40 (IAT 1: {iat1}/50, IAT 2: {iat2}/50, MCQ: {mcq}/20)
Academic Marks Avg : {marks}/100
Risk Standing      : {status.upper()}

IDENTIFIED CONCERNS & DEFICITS:
{reasons_formatted}

MANDATORY ACTION PLAN:
  • {recommendation}
  • Schedule an advising review with your Department Faculty Advisor within 48 hours.
  • Enroll in remedial problem-solving sessions and submit all outstanding assignments.

EduSense Academic Monitoring Cell
Department of {dept}
"""
        if not self.username or not self.password:
            # Simulated email log
            print(f"[Simulated Email] Sent alert to {recipient} ({name})")
            return True, f"Simulated email successfully sent to {recipient}"

        try:
            msg = MIMEMultipart()
            msg['From'] = self.sender_email
            msg['To'] = recipient
            msg['Subject'] = subject
            msg.attach(MIMEText(body, 'plain'))

            server = smtplib.SMTP(self.server, self.port)
            server.starttls()
            server.login(self.username, self.password)
            server.send_message(msg)
            server.quit()
            return True, f"Email notification sent to {recipient}"
        except Exception as e:
            return False, f"SMTP Error sending to {recipient}: {str(e)}"

    def send_bulk_alerts(self, students_list):
        succeeded = 0
        failed = 0
        target = [s for s in students_list if s.get('Status') in ['At Risk', 'Warning']]
        for s in target:
            ok, _ = self.send_alert(s)
            if ok:
                succeeded += 1
            else:
                failed += 1
        return succeeded, failed, f"Bulk alert complete: {succeeded} emails sent, {failed} failed."
