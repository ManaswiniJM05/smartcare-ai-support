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
