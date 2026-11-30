"""Optional AI service layer.

Currently supports Google Gemini when AI_PROVIDER=gemini and GEMINI_API_KEY is set.
Falls back gracefully to keyword-based answers when AI is unavailable.
"""
import logging

import config

log = logging.getLogger(__name__)


def _call_gemini(context, question):
    """Call the Gemini API with retrieved context. Returns answer string or None."""
    try:
        import google.generativeai as genai
    except ImportError:
        log.warning("google-generativeai not installed; AI disabled")
        return None

    if not config.GEMINI_API_KEY:
        return None

    try:
        genai.configure(api_key=config.GEMINI_API_KEY)
        model = genai.GenerativeModel(config.GEMINI_MODEL)
        prompt = (
            "You are a helpful customer support assistant. Answer the customer's "
            "question using ONLY the information below. If the answer is not in "
            "the information, say you don't know and suggest contacting support.\n\n"
            f"Information:\n{context}\n\nCustomer question: {question}"
        )
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as exc:  # API errors, timeouts, quota issues
        log.error("Gemini API error: %s", exc)
        return None


def answer_with_ai(question, context):
    """Try to generate an AI answer. Returns None if AI is unavailable."""
    if config.AI_PROVIDER != "gemini":
        return None
    return _call_gemini(context, question)
