import hmac

from flask import (Blueprint, abort, current_app, redirect, render_template, request,
                   send_from_directory, session, url_for)
from auth import role_required
from db import commit_db, get_db
import services as svc

bp = Blueprint("student", __name__, url_prefix="/student")


@bp.before_request
def check_csrf():
    """Forms that change data (mark as read) must carry this session's token."""
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400)


@bp.route("/dashboard")
@role_required("Student")
def dashboard():
    courses = svc.student_courses(get_db(), session["user_id"])
    summary = {
        "course_count": len(courses),
        "avg_grade": svc.average([c["grade"] for c in courses]),
        "attendance": svc.overall_attendance([c["att"] for c in courses]),
    }
    top = sorted((c for c in courses if c["grade"] is not None),
                 key=lambda c: c["grade"], reverse=True)[:3]
    attention = [c for c in courses if c["att"]["status"] in ("warning", "exceeded")]
    warnings = svc.alerts_for(get_db(), session["user_id"], "performance_warning")
    return render_template("student/dashboard.html", summary=summary, top=top,
                           attention=attention, warnings=warnings, courses=courses)


@bp.route("/courses")
@role_required("Student")
def courses():
    return render_template("student/courses.html",
                           courses=svc.student_courses(get_db(), session["user_id"]))


@bp.route("/attendance")
@role_required("Student")
def attendance():
    courses = svc.student_courses(get_db(), session["user_id"])
    overall = svc.overall_attendance([c["att"] for c in courses])
    return render_template("student/attendance.html", courses=courses, overall=overall)


@bp.route("/attendance/<int:course_id>")
@role_required("Student")
def attendance_detail(course_id):
    db = get_db()
    course = svc.student_course(db, session["user_id"], course_id)
    if course is None:           # not enrolled in this course
        abort(404)
    sessions = svc.student_sessions(db, session["user_id"], course_id)
    return render_template("student/attendance_detail.html", course=course, sessions=sessions)


@bp.route("/trends")
@role_required("Student")
def trends():
    courses = svc.student_trends(get_db(), session["user_id"])
    declining = [c for c in courses if c["trend"]["status"] == "down"]
    return render_template("student/trends.html", courses=courses, declining=declining)


@bp.route("/focus")
@role_required("Student")
def focus():
    """Courses that need attention and courses going well (Story 10)."""
    courses = svc.student_insights(get_db(), session["user_id"])
    return render_template(
        "student/focus.html",
        attention=[c for c in courses if c["risk"]["level"] in ("medium", "high")],
        doing_well=[c for c in courses if c["risk"]["level"] == "low"],
        unknown=[c for c in courses if c["risk"]["level"] == "none"],
        course_count=len(courses))


@bp.route("/risk")
@role_required("Student")
def risk():
    """The student's own academic risk level and what causes it (Story 12)."""
    courses = svc.student_insights(get_db(), session["user_id"])
    return render_template("student/risk.html", courses=courses,
                           summary=svc.student_risk_summary(courses))


@bp.route("/forecast")
@role_required("Student")
def forecast():
    """Expected final grade of every course (forecast)."""
    if not current_app.config["FORECAST_ENABLED"]:
        abort(404)
    courses = svc.student_forecasts(get_db(), session["user_id"])
    return render_template("student/forecast.html", courses=courses)


@bp.route("/forecast/<int:course_id>")
@role_required("Student")
def forecast_course(course_id):
    """One course: forecast, what you need for each target, and a what-if."""
    if not current_app.config["FORECAST_ENABLED"]:
        abort(404)
    score = request.args.get("score", type=float)      # hypothetical score on the remaining work
    absences = request.args.get("absences", default=0, type=int)
    # one what-if score per grading period: ?score_prefinal=70&score_final=60
    period_scores = {p["key"]: request.args.get(f"score_{p['key']}", type=float)
                     for p in svc.grading_periods()}
    period_scores = {k: v for k, v in period_scores.items() if v is not None}
    data = svc.forecast_what_if(get_db(), session["user_id"], course_id, score=score,
                                extra_absences=absences, period_scores=period_scores)
    if data is None:                                    # not enrolled in this course
        abort(404)
    return render_template("student/forecast_course.html", data=data)


@bp.route("/warnings")
@role_required("Student")
def warnings():
    """Performance and attendance warnings sent to the student (Story 17)."""
    data = svc.alerts_for(get_db(), session["user_id"], "performance_warning")
    return render_template("student/warnings.html", data=data)


@bp.route("/warnings/read", methods=["POST"])
@role_required("Student")
def warnings_read():
    """Mark one warning (alert_id) or all of them as read."""
    alert_id = request.form.get("alert_id", type=int)
    svc.mark_alerts_read(get_db(), session["user_id"], alert_id)
    commit_db()
    return redirect(url_for("student.warnings"))


@bp.route("/messages")
@role_required("Student")
def messages():
    """Warning and support messages sent by instructors (Story 19)."""
    rows = svc.student_messages(get_db(), session["user_id"])
    return render_template("student/messages.html", messages=rows,
                           unread=sum(1 for m in rows if m["read_at"] is None))


@bp.route("/messages/read", methods=["POST"])
@role_required("Student")
def messages_read():
    """Mark one message (message_id) or all of them as read."""
    svc.mark_messages_read(get_db(), session["user_id"],
                           request.form.get("message_id", type=int))
    commit_db()
    return redirect(url_for("student.messages"))


@bp.route("/courses/<int:course_id>/topics")
@role_required("Student")
def topics(course_id):
    """The weekly topics of a course with materials; weeks the student missed are marked."""
    db = get_db()
    course = svc.student_course(db, session["user_id"], course_id)
    if course is None:           # not enrolled in this course
        abort(404)
    plan = svc.student_topic_plan(db, session["user_id"], course_id)
    return render_template("student/topics.html", course=course, plan=plan,
                           missed=sum(1 for w in plan if w["missed"]))


@bp.route("/materials/<int:material_id>/download")
@role_required("Student")
def material_download(material_id):
    """Download an uploaded material, only if the student is enrolled in its course."""
    db = get_db()
    material = svc.course_material(db, material_id)
    if (material is None or not material["stored_name"]
            or svc.student_course(db, session["user_id"], material["course_id"]) is None):
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_DIR"], material["stored_name"],
                               as_attachment=True, download_name=material["original_name"])
