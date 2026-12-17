"""
Parent WhatsApp Alert Service for EduSense System.
Sends automated WhatsApp academic risk advisories to parents via Twilio WhatsApp API
or custom WhatsApp webhook, with 1-click wa.me link generation and simulated fallback.
"""

import re
import logging
from urllib.parse import quote
import requests

logger = logging.getLogger('edusense.whatsapp_alert')


class ParentWhatsAppService:
    DEFAULT_TEMPLATE = (
        "*EduSense Academic Alert*\n"
        "Student: {student_name} ({student_id})\n"
        "Department: {department}\n"
        "Risk Status: *{status}*\n"
        "Attendance: {attendance}% | Internal: {internal_marks}/40\n"
        "(IAT 1: {iat1}/50, IAT 2: {iat2}/50, MCQ: {mcq}/20, Assign: {assignment})\n"
        "Concerns: {reasons}\n"
        "Please contact the Department Faculty Advisor."
    )

    def __init__(
        self,
        twilio_account_sid: str = '',
        twilio_auth_token: str = '',
        twilio_whatsapp_number: str = '',
        alert_webhook_url: str = '',
        whatsapp_template: str = '',
    ):
        self.twilio_account_sid = (twilio_account_sid or '').strip()
        self.twilio_auth_token = (twilio_auth_token or '').strip()
        self.twilio_whatsapp_number = (twilio_whatsapp_number or '').strip()
        self.alert_webhook_url = (alert_webhook_url or '').strip()
        self.whatsapp_template = (whatsapp_template or '').strip() or self.DEFAULT_TEMPLATE

    @staticmethod
    def normalize_phone_digits(phone: str) -> str:
        """Extract normalized international digits for wa.me links (defaults 10-digit Indian numbers to 91)."""
        digits = re.sub(r'\D', '', str(phone or '').strip())
        if not digits:
            return ''
        if len(digits) == 10:
            digits = f'91{digits}'
        return digits

    @staticmethod
    def normalize_e164(phone: str) -> str:
        digits = ParentWhatsAppService.normalize_phone_digits(phone)
        return f'+{digits}' if digits else ''

    def format_message(self, student: dict) -> str:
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
        reasons_list = student.get('Reasons', [])
        reasons_str = '; '.join(reasons_list) if isinstance(reasons_list, list) and reasons_list else 'Attendance / Internal assessment below benchmark'
        recommendation = student.get('Recommendation', 'Meet faculty advisor immediately.')

        return (
            self.whatsapp_template
            .replace('{student_name}', str(name))
            .replace('{student_id}', s_id)
            .replace('{department}', str(dept))
            .replace('{status}', str(status))
            .replace('{attendance}', str(att))
            .replace('{marks}', str(marks))
            .replace('{assignment}', str(ass))
            .replace('{iat1}', str(iat1))
            .replace('{iat2}', str(iat2))
            .replace('{mcq}', str(mcq))
            .replace('{internal_marks}', str(internal_marks))
            .replace('{reasons}', reasons_str)
            .replace('{recommendation}', str(recommendation))
        )

    def build_whatsapp_url(self, student: dict) -> str:
        parent_phone = student.get('Parent Phone') or student.get('parent_phone') or ''
        digits = self.normalize_phone_digits(parent_phone)
        if not digits:
            return ''
        text = self.format_message(student)
        return f'https://wa.me/{digits}?text={quote(text)}'

    def send_whatsapp_alert(self, student: dict):
        parent_phone = str(student.get('Parent Phone') or student.get('parent_phone') or '').strip()
        if not parent_phone:
            return False, 'No parent WhatsApp number recorded for this student.', '', ''

        e164 = self.normalize_e164(parent_phone)
        if not e164:
            return False, f'Invalid parent WhatsApp number: {parent_phone}', '', ''

        message_text = self.format_message(student)
        wa_url = self.build_whatsapp_url(student)

        # 1. Twilio WhatsApp REST API if configured
        if self.twilio_account_sid and self.twilio_auth_token and self.twilio_whatsapp_number:
            from_wa = self.twilio_whatsapp_number if self.twilio_whatsapp_number.startswith('whatsapp:') else f'whatsapp:{self.twilio_whatsapp_number}'
            to_wa = f'whatsapp:{e164}'
            endpoint = f'https://api.twilio.com/2010-04-01/Accounts/{self.twilio_account_sid}/Messages.json'
            try:
                res = requests.post(
                    endpoint,
                    data={'From': from_wa, 'To': to_wa, 'Body': message_text},
                    auth=(self.twilio_account_sid, self.twilio_auth_token),
                    timeout=10,
                )
                if res.status_code in (200, 201):
                    return True, f'WhatsApp alert sent to parent ({parent_phone}) via Twilio.', message_text, wa_url
                return False, f'Twilio WhatsApp error ({res.status_code}): {res.text[:160]}', message_text, wa_url
            except Exception as exc:
                return False, f'Twilio WhatsApp request failed: {exc}', message_text, wa_url

        # 2. Custom Webhook Gateway if configured
        if self.alert_webhook_url:
            try:
                res = requests.post(
                    self.alert_webhook_url,
                    json={
                        'channel': 'whatsapp',
                        'recipient': e164,
                        'parent_phone': parent_phone,
                        'student_id': str(student.get('Student ID', '')),
                        'student_name': student.get('Name', ''),
                        'status': student.get('Status', 'At Risk'),
                        'message': message_text,
                    },
                    timeout=8,
                )
                if 200 <= res.status_code < 300:
                    return True, f'WhatsApp alert sent to parent ({parent_phone}) via webhook.', message_text, wa_url
                return False, f'WhatsApp webhook error ({res.status_code}).', message_text, wa_url
            except Exception as exc:
                return False, f'WhatsApp webhook request failed: {exc}', message_text, wa_url

        # 3. Simulated fallback (for dev / offline mode)
        logger.info('[Simulated Parent WhatsApp] To %s (%s): %s', parent_phone, student.get('Student ID'), message_text)
        return True, f'Simulated WhatsApp alert queued for parent ({parent_phone}).', message_text, wa_url

    def send_bulk_whatsapp_alerts(self, students_list):
        succeeded = 0
        failed = 0
        skipped = 0
        results = []
        target = [s for s in students_list if s.get('Status') in ['At Risk', 'Warning']]
        for s in target:
            p_phone = str(s.get('Parent Phone') or s.get('parent_phone') or '').strip()
            if not p_phone:
                skipped += 1
                continue
            ok, msg, text, wa_url = self.send_whatsapp_alert(s)
            if ok:
                succeeded += 1
            else:
                failed += 1
            results.append({
                'student_id': str(s.get('Student ID', '')),
                'parent_phone': p_phone,
                'success': ok,
                'message': msg,
                'text': text,
                'whatsapp_url': wa_url,
            })
        summary = f'Parent WhatsApp bulk dispatch: {succeeded} sent, {failed} failed, {skipped} skipped (no parent number).'
        return succeeded, failed, skipped, summary, results
