import functools
import hashlib

from flask import session

import database


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def current_user():
    username = session.get("username")
    if not username:
        return None
    conn = database.get_connection()
    row = conn.execute(
        "SELECT id, username, role FROM users WHERE username = ?", (username,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def login_required(role=None):
    def decorator(view):
        @functools.wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user:
                from flask import redirect, url_for
                return redirect(url_for("admin.login"))
            if role and user["role"] != role:
                from flask import abort
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator
