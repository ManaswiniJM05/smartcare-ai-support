from flask import Blueprint, abort, jsonify, redirect, render_template, request, session, url_for

import database
import services.chatbot as chatbot
from routes.auth import current_user, hash_password, login_required

admin_bp = Blueprint("admin", __name__)


# ---------- Auth ----------

@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = database.get_connection()
        row = conn.execute(
            "SELECT id, username, role, password_hash FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        conn.close()
        if row and row["password_hash"] == hash_password(password):
            session["username"] = row["username"]
            session["role"] = row["role"]
            if row["role"] == "admin":
                return redirect(url_for("admin.dashboard"))
            return redirect(url_for("support.dashboard"))
        return render_template("login.html", error="Invalid username or password"), 401
    return render_template("login.html")


@admin_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("customer.home"))


# ---------- Dashboard ----------

@admin_bp.route("/admin")
@login_required(role="admin")
def dashboard():
    conn = database.get_connection()
    stats = {
        "total_questions": conn.execute(
            "SELECT COUNT(*) c FROM messages WHERE role = 'customer'"
        ).fetchone()["c"],
        "answered": conn.execute(
            "SELECT COUNT(*) c FROM messages WHERE role = 'bot' AND answered = 1"
        ).fetchone()["c"],
        "unanswered": conn.execute(
            "SELECT COUNT(*) c FROM messages WHERE role = 'bot' AND answered = 0"
        ).fetchone()["c"],
        "faqs": conn.execute("SELECT COUNT(*) c FROM faqs").fetchone()["c"],
        "open_escalations": conn.execute(
            "SELECT COUNT(*) c FROM escalations WHERE status = 'open'"
        ).fetchone()["c"],
        "feedback_count": conn.execute("SELECT COUNT(*) c FROM feedback").fetchone()["c"],
    }
    recent = conn.execute(
        """SELECT m.content, m.answered, m.created_at, c.session_id
           FROM messages m JOIN conversations c ON m.conversation_id = c.id
           WHERE m.role = 'customer' ORDER BY m.id DESC LIMIT 10"""
    ).fetchall()
    conn.close()
    return render_template("admin_dashboard.html", stats=stats,
                           recent=[dict(r) for r in recent])


# ---------- FAQs ----------

@admin_bp.route("/admin/faqs")
@login_required(role="admin")
def faqs():
    conn = database.get_connection()
    rows = conn.execute("SELECT * FROM faqs ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("faq.html", faqs=[dict(r) for r in rows])


@admin_bp.route("/admin/faqs/add", methods=["POST"])
@login_required(role="admin")
def faq_add():
    f = request.form
    if not f.get("question", "").strip() or not f.get("answer", "").strip():
        abort(400, "Question and answer are required")
    conn = database.get_connection()
    conn.execute(
        "INSERT INTO faqs (question, answer, category, keywords) VALUES (?, ?, ?, ?)",
        (f["question"].strip(), f["answer"].strip(),
         f.get("category", "").strip(), f.get("keywords", "").strip()),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("admin.faqs"))


@admin_bp.route("/admin/faqs/<int:faq_id>/edit", methods=["POST"])
@login_required(role="admin")
def faq_edit(faq_id):
    f = request.form
    conn = database.get_connection()
    conn.execute(
        """UPDATE faqs SET question=?, answer=?, category=?, keywords=?
           WHERE id=?""",
        (f["question"].strip(), f["answer"].strip(),
         f.get("category", "").strip(), f.get("keywords", "").strip(), faq_id),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("admin.faqs"))


@admin_bp.route("/admin/faqs/<int:faq_id>/delete", methods=["POST"])
@login_required(role="admin")
def faq_delete(faq_id):
    conn = database.get_connection()
    conn.execute("UPDATE faqs SET is_active = 0 WHERE id = ?", (faq_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("admin.faqs"))


# ---------- Knowledge base ----------

@admin_bp.route("/admin/knowledge")
@login_required(role="admin")
def knowledge():
    conn = database.get_connection()
    rows = conn.execute("SELECT * FROM knowledge_base ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("knowledge_base.html", entries=[dict(r) for r in rows])


@admin_bp.route("/admin/knowledge/add", methods=["POST"])
@login_required(role="admin")
def kb_add():
    f = request.form
    if not f.get("title", "").strip() or not f.get("content", "").strip():
        abort(400, "Title and content are required")
    conn = database.get_connection()
    conn.execute(
        "INSERT INTO knowledge_base (title, content, category) VALUES (?, ?, ?)",
        (f["title"].strip(), f["content"].strip(), f.get("category", "").strip()),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("admin.knowledge"))


@admin_bp.route("/admin/knowledge/<int:entry_id>/edit", methods=["POST"])
@login_required(role="admin")
def kb_edit(entry_id):
    f = request.form
    conn = database.get_connection()
    conn.execute(
        """UPDATE knowledge_base SET title=?, content=?, category=?,
           updated_at=CURRENT_TIMESTAMP WHERE id=?""",
        (f["title"].strip(), f["content"].strip(),
         f.get("category", "").strip(), entry_id),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("admin.knowledge"))


@admin_bp.route("/admin/knowledge/<int:entry_id>/delete", methods=["POST"])
@login_required(role="admin")
def kb_delete(entry_id):
    conn = database.get_connection()
    conn.execute("DELETE FROM knowledge_base WHERE id = ?", (entry_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("admin.knowledge"))


# ---------- Unanswered questions ----------

@admin_bp.route("/admin/unanswered")
@login_required(role="admin")
def unanswered():
    conn = database.get_connection()
    rows = conn.execute(
        """SELECT m.id, m.content, m.created_at, c.session_id
           FROM messages m JOIN conversations c ON m.conversation_id = c.id
           WHERE m.role = 'bot' AND m.answered = 0
           ORDER BY m.id DESC"""
    ).fetchall()
    conn.close()
    # Pair each unanswered bot message with the preceding customer question
    items = []
    conn = database.get_connection()
    for r in rows:
        prev = conn.execute(
            """SELECT content FROM messages
               WHERE conversation_id = (SELECT conversation_id FROM messages WHERE id = ?)
               AND role = 'customer' AND id < ? ORDER BY id DESC LIMIT 1""",
            (r["id"], r["id"]),
        ).fetchone()
        items.append({"bot_answer": r["content"], "created_at": r["created_at"],
                      "session_id": r["session_id"],
                      "question": prev["content"] if prev else ""})
    conn.close()
    return render_template("unanswered.html", items=items)


# ---------- Feedback ----------

@admin_bp.route("/admin/feedback")
@login_required(role="admin")
def feedback():
    conn = database.get_connection()
    rows = conn.execute(
        """SELECT f.rating, f.comment, f.created_at, m.content AS question
           FROM feedback f JOIN messages m ON f.message_id = m.id
           ORDER BY f.id DESC"""
    ).fetchall()
    conn.close()
    return render_template("feedback.html", feedback=[dict(r) for r in rows])
