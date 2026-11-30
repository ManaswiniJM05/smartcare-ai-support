from flask import Blueprint, abort, jsonify, redirect, render_template, request, url_for

import database
from routes.auth import login_required

support_bp = Blueprint("support", __name__)


@support_bp.route("/support")
@login_required(role="staff")
def dashboard():
    conn = database.get_connection()
    open_rows = conn.execute(
        """SELECT e.*, c.session_id FROM escalations e
           JOIN conversations c ON e.conversation_id = c.id
           WHERE e.status = 'open' ORDER BY e.id DESC"""
    ).fetchall()
    resolved_rows = conn.execute(
        """SELECT e.*, c.session_id FROM escalations e
           JOIN conversations c ON e.conversation_id = c.id
           WHERE e.status = 'resolved' ORDER BY e.resolved_at DESC LIMIT 50"""
    ).fetchall()
    conn.close()
    return render_template(
        "support_dashboard.html",
        open_items=[dict(r) for r in open_rows],
        resolved_items=[dict(r) for r in resolved_rows],
    )


@support_bp.route("/support/escalations/<int:esc_id>/respond", methods=["POST"])
@login_required(role="staff")
def respond(esc_id):
    data = request.get_json(force=True, silent=True) or request.form
    response_text = (data.get("response") or "").strip()
    if not response_text:
        return jsonify({"error": "Response cannot be empty"}), 400

    conn = database.get_connection()
    esc = conn.execute("SELECT * FROM escalations WHERE id = ?", (esc_id,)).fetchone()
    if not esc:
        conn.close()
        return jsonify({"error": "Escalation not found"}), 404

    conn.execute(
        """UPDATE escalations SET status='resolved', staff_response=?,
           resolved_by=?, resolved_at=CURRENT_TIMESTAMP WHERE id=?""",
        (response_text, session_username(), esc_id),
    )
    # Save the staff reply into the conversation so the customer sees it
    conn.execute(
        "INSERT INTO messages (conversation_id, role, content, answered) VALUES (?, 'staff', ?, 1)",
        (esc["conversation_id"], response_text),
    )
    conn.commit()
    conn.close()
    if request.is_json:
        return jsonify({"ok": True})
    return redirect(url_for("support.dashboard"))


def session_username():
    from flask import session
    return session.get("username", "staff")
