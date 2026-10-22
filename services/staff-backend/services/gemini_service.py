"""
Gemini AI Academic Assistant Service for EduSense System.
Supports Google GenAI SDK with graceful offline and rule-based fallback.
"""

import os
import logging

logger = logging.getLogger('edusense.gemini')

try:
    from google import genai
    HAS_GENAI = True
except ImportError:
    try:
        import google.generativeai as genai
        HAS_GENAI = True
    except ImportError:
        genai = None
        HAS_GENAI = False

class GeminiService:
    def __init__(self, api_key=None):
        self.api_key = api_key or os.getenv('GEMINI_API_KEY', '')
        self.model = None
        if self.api_key and HAS_GENAI and genai:
            try:
                if hasattr(genai, 'configure'):
                    genai.configure(api_key=self.api_key)
                    self.model = genai.GenerativeModel('gemini-pro')
                elif hasattr(genai, 'Client'):
                    self.client = genai.Client(api_key=self.api_key)
                    self.model = self.client
            except Exception as e:
                logger.warning(f"Gemini client initialization notice: {e}")
                self.model = None

    def ask_assistant(self, query, students_list=None, stats=None):
        if not self.model:
            return self._fallback_qa(query, students_list, stats)

        context_summary = ""
        if stats:
            context_summary += f"Total Students: {stats.get('total', 0)}, Good: {stats.get('good', 0)}, Warning: {stats.get('warning', 0)}, At Risk: {stats.get('at_risk', 0)}. "
            context_summary += f"Avg Attendance: {stats.get('avg_attendance', 0)}%, Avg Marks: {stats.get('avg_marks', 0)}/100.\n"

        if students_list:
            at_risk = [s for s in students_list if s.get('Status') == 'At Risk'][:10]
            if at_risk:
                context_summary += "Sample At Risk Students:\n" + "\n".join([f"- {s.get('Name')} ({s.get('Student ID')}): Att: {s.get('Attendance')}%, Marks: {s.get('Marks')}" for s in at_risk])

        prompt = f"""
        You are EduSense AI Academic Counselor, an expert assistant for faculty and students in higher education.
        Use the following class performance context to accurately answer the user query:

        CONTEXT:
        {context_summary}

        USER QUESTION:
        {query}

        Provide a concise, professional, clear response with actionable recommendations.
        """

        try:
            if hasattr(self.model, 'generate_content'):
                res = self.model.generate_content(prompt)
                return res.text
            elif hasattr(self.model, 'models') and hasattr(self.model.models, 'generate_content'):
                res = self.model.models.generate_content(model='gemini-2.5-flash', contents=prompt)
                return res.text
            return self._fallback_qa(query, students_list, stats)
        except Exception as e:
            logger.warning(f"Gemini generation fallback: {e}")
            return self._fallback_qa(query, students_list, stats)

    def _fallback_qa(self, query, students_list=None, stats=None):
        q = query.lower()
        if 'at risk' in q or 'risk' in q or 'failing' in q:
            if stats:
                return f"Currently there are {stats.get('at_risk', 0)} students identified as 'At Risk' out of {stats.get('total', 0)} total students. High-priority intervention is recommended for students with attendance below 60% and marks below 40."
            return "Intervention recommended for students with critical low attendance or marks deficit."
        elif 'attendance' in q:
            if stats:
                return f"The average class attendance is {stats.get('avg_attendance', 0)}%. Students below 75% require mandatory monitoring."
            return "The attendance requirement threshold is set at 75%."
        elif 'average' in q or 'marks' in q or 'performance' in q:
            if stats:
                return f"Class performance breakdown: Average Marks: {stats.get('avg_marks', 0)}/100. Good standing: {stats.get('good', 0)}, Warning: {stats.get('warning', 0)}, At Risk: {stats.get('at_risk', 0)}."
            return "Class average performance is dynamically evaluated based on mid-term & semester marks."
        else:
            return f"EduSense Academic Assistant: Received question '{query}'. All student performance and attendance metrics are synchronized in real-time."
