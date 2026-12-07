import hmac
from datetime import date

from flask import (Blueprint, abort, current_app, flash, redirect, render_template, request, session,
                   url_for)
from auth import role_required
from db import commit_db, get_db
import services as svc

bp = Blueprint("advisor", __name__, url_prefix="/advisor")


@bp.before_request
def check_csrf():
    """Forms that change data (mark as read) must carry this session's token."""
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400)


@bp.route("/students")
@role_required("Academic Advisor")
def students():
    """Students assigned to the logged-in advisor, with an overall summary each."""
    db = get_db()
    rows = svc.advisor_students(db, session["user_id"])
    alerts = svc.alerts_for(db, session["user_id"], "high_risk_student")
    return render_template("advisor/students.html", students=rows, alerts=alerts)


@bp.route("/students/<int:student_id>")
@role_required("Academic Advisor")
def student_overview(student_id):
    """Overall performance of one assigned student across all courses (Story 7)."""
    student = svc.advisor_student(get_db(), session["user_id"], student_id)
    if student is None:                      # not assigned to this advisor
        abort(404)
    return render_template("advisor/student_overview.html", student=student)


@bp.route("/students/<int:student_id>/compare")
@role_required("Academic Advisor")
def student_compare(student_id):
    """One assigned student's performance compared across courses (Story 11)."""
    data = svc.advisor_comparison(get_db(), session["user_id"], student_id)
    if data is None:                         # unknown or not assigned to this advisor
        abort(404)
    return render_template("advisor/student_compare.html", data=data)


@bp.route("/students/<int:student_id>/risk")
@role_required("Academic Advisor")
def student_risk(student_id):
    """Overall risk of one assigned student and the factors behind it (Stories 15, 16)."""
    data = svc.advisor_student_risk(get_db(), session["user_id"], student_id)
    if data is None:                         # unknown or not assigned to this advisor
        abort(404)
    return render_template("advisor/student_risk.html", data=data)


@bp.route("/alerts")
@role_required("Academic Advisor")
def alerts():
    """High-risk alerts for the advisor's assigned students (Story 18)."""
    data = svc.alerts_for(get_db(), session["user_id"], "high_risk_student")
    return render_template("advisor/alerts.html", data=data)


@bp.route("/alerts/read", methods=["POST"])
@role_required("Academic Advisor")
def alerts_read():
    """Mark one alert (alert_id) or all of them as read."""
    alert_id = request.form.get("alert_id", type=int)
    svc.mark_alerts_read(get_db(), session["user_id"], alert_id)
    commit_db()
    return redirect(url_for("advisor.alerts"))


def _assigned_student(student_id):
    """The student if assigned to the logged-in advisor, otherwise 404."""
    student = get_db().execute(
        "SELECT id, name, email FROM users "
        "WHERE id = %s AND advisor_id = %s AND role = 'Student'",
        (student_id, session["user_id"])).fetchone()
    if student is None:
        abort(404)
    return student


@bp.route("/students/<int:student_id>/support", methods=["GET", "POST"])
@role_required("Academic Advisor")
def student_support(student_id):
    """Support history of one assigned student and a form to record an action (Story 20)."""
    student = _assigned_student(student_id)
    db = get_db()
    values, errors, status = {}, [], 200
    if request.method == "POST":
        errors, values = svc.validate_support_action(request.form)
        if not errors:                       # incomplete information is never saved
            svc.add_support_action(db, session["user_id"], student_id, values)
            commit_db()
            flash("Support action saved to the student's history.", "success")
            return redirect(url_for("advisor.student_support", student_id=student_id))
        status = 400
    return render_template(
        "advisor/student_support.html", student=student, values=values, errors=errors,
        actions=svc.support_actions_for(db, student_id), today=date.today().isoformat(),
        types=current_app.config["SUPPORT_ACTION_TYPES"]), status


@bp.route("/students/<int:student_id>/report")
@role_required("Academic Advisor")
def student_report(student_id):
    """Printable performance report of one assigned student (Story 21)."""
    data = svc.advisor_report(get_db(), session["user_id"], student_id)
    if data is None:                         # unknown or not assigned to this advisor
        abort(404)
    return render_template("advisor/student_report.html", data=data)
