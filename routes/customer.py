import uuid

from flask import Blueprint, jsonify, render_template, request, session

import services.chatbot as chatbot
import database

customer_bp = Blueprint("customer", __name__)


def session_id():
    if "session_id" not in session:
        session["session_id"] = uuid.uuid4().hex
    return session["session_id"]


@customer_bp.route("/")
def home():
    return render_template("index.html")


@customer_bp.route("/chat")
def chat():
    sid = session_id()
    conv_id = chatbot.get_or_create_conversation(sid)
    history = chatbot.get_history(conv_id)
    return render_template("chat.html", history=history)


@customer_bp.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json(force=True, silent=True) or {}
    question = data.get("question", "")
    result = chatbot.handle_question(session_id(), question)
    return jsonify(result)


@customer_bp.route("/api/feedback", methods=["POST"])
def api_feedback():
    data = request.get_json(force=True, silent=True) or {}
    message_id = data.get("message_id")
    rating = data.get("rating")
    comment = data.get("comment", "")

    if not message_id or rating not in (-1, 1):
        return jsonify({"error": "Invalid feedback"}), 400

    conn = database.get_connection()
    exists = conn.execute(
        "SELECT id FROM messages WHERE id = ?", (message_id,)
    ).fetchone()
    if not exists:
        conn.close()
        return jsonify({"error": "Message not found"}), 404

    conn.execute(
        "INSERT INTO feedback (message_id, rating, comment) VALUES (?, ?, ?)",
        (message_id, rating, comment[:1000]),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@customer_bp.route("/api/escalate", methods=["POST"])
def api_escalate():
    data = request.get_json(force=True, silent=True) or {}
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify({"error": "No question provided"}), 400

    sid = session_id()
    conv_id = chatbot.get_or_create_conversation(sid)
    conn = database.get_connection()
    cur = conn.execute(
        "INSERT INTO escalations (conversation_id, question) VALUES (?, ?)",
        (conv_id, question[:2000]),
    )
    conn.commit()
    esc_id = cur.lastrowid
    conn.close()
    return jsonify({"ok": True, "escalation_id": esc_id})


@customer_bp.route("/api/new_chat", methods=["POST"])
def api_new_chat():
    session.pop("session_id", None)
    return jsonify({"ok": True})
