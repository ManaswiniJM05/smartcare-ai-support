"""Core chatbot logic: retrieve relevant info and compose an answer."""
import logging

import config
import database
import services.faq_search as faq_search
import services.ai_service as ai_service

log = logging.getLogger(__name__)

FALLBACK_MESSAGE = (
    "I'm sorry, I couldn't find an answer to that in our knowledge base. "
    "Would you like me to connect you with a human support agent?"
)

EMPTY_MESSAGE = "Please type a question so I can help you."

# Small-talk / identity patterns -> friendly canned replies.
# (triggers, reply, allow_prefix) — prefix=True matches "hi there", etc.
SMALL_TALK = [
    (["hi", "hello", "hey", "hii", "hiii", "helo", "yo", "sup", "hola"],
     "Hello! 👋 How can I help you today?", True),
    (["good morning", "good afternoon", "good evening", "gm"],
     "Hello! 👋 How can I help you today?", True),
    (["how are you", "how r u", "how are u", "hru", "how ru", "u ok", "you ok"],
     "I'm doing great, thanks for asking! 😊 How can I help you today?", True),
    (["thnk", "thx", "thanks", "thank you", "ty", "thnks", "thank u", "thnk u", "tysm"],
     "You're welcome! 😊 Is there anything else I can help you with?", True),
    (["bye", "goodbye", "see you", "good night", "gn"],
     "Goodbye! 👋 Have a great day. Feel free to come back anytime.", True),
    (["your name", "whats ur name", "what is your name", "who are you", "ur name", "who r u"],
     "I'm SmartCare — your AI customer support assistant! 🤖 I can answer questions about our services, orders, refunds, and more.", True),
    (["are you human", "are u human", "are you a robot", "are u a robot",
      "are you ai", "are u ai", "are you real", "r u human", "r u ai",
      "r u a robot", "r u robot", "u a robot", "u robot", "u human"],
     "I'm an AI assistant, not a human — but I'm here to help! 🙋 If you'd like a real person, just click 'Talk to Human'.", True),
    # exact-match only (these could prefix a real question)
    (["sry", "sorry", "my bad", "oops"],
     "No worries at all! 😊 What can I help you with?", False),
    (["ok", "okay", "k", "kk", "sure", "cool", "nice", "great", "awesome", "lol"],
     "👍 Glad to hear it! Anything else I can help you with?", False),
    (["help", "help me", "i need help", "need help"],
     "Of course! 😊 Ask me anything — like 'What are your working hours?' or 'How do I get a refund?'", False),
]


def _small_talk_reply(question):
    """Return a canned reply for greetings/chit-chat, or None."""
    q = " ".join(question.strip().lower().rstrip(".!?").split())
    for triggers, reply, allow_prefix in SMALL_TALK:
        for t in triggers:
            if q == t or (allow_prefix and q.startswith(t + " ")):
                return reply
    return None


def get_or_create_conversation(session_id):
    conn = database.get_connection()
    row = conn.execute(
        "SELECT id FROM conversations WHERE session_id = ? ORDER BY id DESC LIMIT 1",
        (session_id,),
    ).fetchone()
    if row:
        conv_id = row["id"]
    else:
        cur = conn.execute(
            "INSERT INTO conversations (session_id) VALUES (?)", (session_id,)
        )
        conv_id = cur.lastrowid
    conn.commit()
    conn.close()
    return conv_id


def get_history(conversation_id, limit=20):
    conn = database.get_connection()
    rows = conn.execute(
        "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY id DESC LIMIT ?",
        (conversation_id, limit),
    ).fetchall()
    conn.close()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def save_message(conversation_id, role, content, answered=True):
    conn = database.get_connection()
    cur = conn.execute(
        "INSERT INTO messages (conversation_id, role, content, answered) VALUES (?, ?, ?, ?)",
        (conversation_id, role, content, int(answered)),
    )
    conn.commit()
    msg_id = cur.lastrowid
    conn.close()
    return msg_id


def _related_questions(primary_question):
    """Suggest a few other FAQs the customer might ask."""
    conn = database.get_connection()
    rows = conn.execute(
        "SELECT question FROM faqs WHERE is_active = 1 ORDER BY RANDOM() LIMIT 4"
    ).fetchall()
    conn.close()
    return [r["question"] for r in rows if r["question"] != primary_question][:3]


def handle_question(session_id, question):
    """Process a customer question and return a response dict."""
    question = (question or "").strip()
    if not question:
        return {"answer": EMPTY_MESSAGE, "answered": False, "message_id": None,
                "related": []}

    if len(question) > 2000:
        question = question[:2000]

    conv_id = get_or_create_conversation(session_id)
    save_message(conv_id, "customer", question)

    # Handle greetings / small talk / identity questions first
    small_talk = _small_talk_reply(question)
    if small_talk:
        msg_id = save_message(conv_id, "bot", small_talk, answered=True)
        return {
            "answer": small_talk,
            "answered": True,
            "message_id": msg_id,
            "related": _related_questions(question),
            "conversation_id": conv_id,
        }

    faqs = faq_search.search_faqs(question, threshold=config.FAQ_MATCH_THRESHOLD)
    kb = faq_search.search_knowledge_base(question)

    answer = None
    answered = False

    if faqs:
        best = faqs[0]
        answer = best["answer"]
        answered = True
        # Optionally enrich with KB context when AI is enabled
        if ai_service and config.AI_PROVIDER == "gemini" and kb:
            context = "\n".join(f"- {k['title']}: {k['content']}" for k in kb)
            ai_answer = ai_service.answer_with_ai(question, context)
            if ai_answer:
                answer = ai_answer
    elif kb:
        # No direct FAQ hit: use KB + AI if available, else summarize first entry
        context = "\n".join(f"- {k['title']}: {k['content']}" for k in kb)
        ai_answer = ai_service.answer_with_ai(question, context)
        if ai_answer:
            answer = ai_answer
            answered = True
        else:
            answer = FALLBACK_MESSAGE
            answered = False
    else:
        # Last chance: try AI with all FAQ context
        if config.AI_PROVIDER == "gemini":
            conn = database.get_connection()
            all_faqs = conn.execute(
                "SELECT question, answer FROM faqs WHERE is_active = 1 LIMIT 20"
            ).fetchall()
            conn.close()
            context = "\n".join(f"Q: {f['question']}\nA: {f['answer']}" for f in all_faqs)
            ai_answer = ai_service.answer_with_ai(question, context)
            if ai_answer:
                answer = ai_answer
                answered = True

    if answer is None:
        answer = FALLBACK_MESSAGE

    msg_id = save_message(conv_id, "bot", answer, answered=answered)

    # Record unanswered questions for admin review
    if not answered and question != EMPTY_MESSAGE:
        conn = database.get_connection()
        conn.execute(
            "UPDATE messages SET answered = 0 WHERE id = ?", (msg_id,)
        )
        conn.commit()
        conn.close()

    related = _related_questions(question) if answered else []

    return {
        "answer": answer,
        "answered": answered,
        "message_id": msg_id,
        "related": related,
        "conversation_id": conv_id,
    }
