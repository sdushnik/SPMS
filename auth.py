from functools import wraps
from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash
from db import get_db

bp = Blueprint("auth", __name__)

HOME = {"Student": "student.dashboard", "Instructor": "instructor.courses",
        "Academic Advisor": "advisor.students", "Admin": "admin.users"}


def home_for(role):
    return url_for(HOME.get(role, "auth.login"))


def role_required(role):
    """Only logged-in users with this role may open the view."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("auth.login"))
            if session.get("role") != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


@bp.route("/", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(home_for(session["role"]))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email = %s", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            if user["role"] not in HOME:
                flash("Your role does not have a dashboard yet.", "error")
                return render_template("login.html")
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            return redirect(home_for(user["role"]))
        flash("Invalid email or password. Please try again.", "error")
    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
