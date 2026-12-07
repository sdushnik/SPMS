"""Admin role: manage users, courses, enrollments and advisor assignments.

Deleting is permanent. Rules: an instructor who still teaches courses cannot be deleted
(reassign the courses first); the single seeded admin account cannot be deleted; unenrolling
a student, deleting a student or deleting a course removes their grades and attendance,
and the confirmation page shows exactly what will be lost.
"""
import hmac
import re
import secrets

import psycopg2
from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import generate_password_hash

import services as svc
from auth import role_required
from db import commit_db, get_db, rollback_db

bp = Blueprint("admin", __name__, url_prefix="/admin")
admin_only = role_required("Admin")

MIN_PASSWORD = 6
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ROLE_FILTERS = {"students": "Student", "instructors": "Instructor",
                "advisors": "Academic Advisor"}


# ----------------------------------------------------------------- plumbing

def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


@bp.before_request
def check_csrf():
    """Every admin form must carry the token issued to this session."""
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400)


@bp.context_processor
def tab_counts():
    return {"counts": svc.admin_counts(get_db())} if session.get("role") == "Admin" else {}


def _save(success_message):
    """Commit the pending change and tell the admin."""
    commit_db()
    flash(success_message, "success")


def _fail(message):
    rollback_db()
    flash(message, "error")


@bp.route("/")
@admin_only
def home():
    return redirect(url_for("admin.users"))


# -------------------------------------------------------------------- users

@bp.route("/users")
@admin_only
def users():
    key = request.args.get("role", "all")
    rows = svc.admin_users(get_db(), ROLE_FILTERS.get(key))
    return render_template("admin/users.html", users=rows, role_key=key)


def _read_user_form(db, editing=None):
    f = request.form
    values = {"name": f.get("name", "").strip(), "email": f.get("email", "").strip().lower(),
              "role": editing["role"] if editing else f.get("role", ""),
              "advisor_id": f.get("advisor_id", "")}
    password = f.get("password", "")
    errors = []
    if not values["name"]:
        errors.append("Name is required.")
    if not EMAIL_RE.match(values["email"]):
        errors.append("Enter a valid e-mail address.")
    elif svc.email_taken(db, values["email"], editing["id"] if editing else None):
        errors.append("This e-mail is already used by another account.")
    if editing is None and values["role"] not in svc.ROLES:
        errors.append("Choose a role.")
    if (editing is None or password) and len(password) < MIN_PASSWORD:
        errors.append(f"Password must be at least {MIN_PASSWORD} characters.")
    advisor_id = None
    if values["role"] == "Student" and values["advisor_id"]:
        advisor = svc.get_user(db, int(values["advisor_id"])) if values["advisor_id"].isdigit() else None
        if advisor is None or advisor["role"] != "Academic Advisor":
            errors.append("Choose a valid advisor.")
        else:
            advisor_id = advisor["id"]
    return values, password, advisor_id, errors


@bp.route("/users/new", methods=["GET", "POST"])
@admin_only
def user_new():
    db = get_db()
    values, errors = {"role": request.args.get("role", "")}, []
    if request.method == "POST":
        values, password, advisor_id, errors = _read_user_form(db)
        if not errors:
            db.execute(
                "INSERT INTO users(name,email,password_hash,role,advisor_id) "
                "VALUES(%s,%s,%s,%s,%s)",
                (values["name"], values["email"], generate_password_hash(password),
                 values["role"], advisor_id))
            _save(f"{values['role']} {values['name']} was added.")
            return redirect(url_for("admin.users"))
    return render_template("admin/user_form.html", user=None, values=values, errors=errors,
                           advisors=svc.users_by_role(db, "Academic Advisor"))


@bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@admin_only
def user_edit(user_id):
    db = get_db()
    user = svc.get_user(db, user_id) or abort(404)
    values, errors = dict(user), []
    values["advisor_id"] = str(user["advisor_id"] or "")
    if request.method == "POST":
        values, password, advisor_id, errors = _read_user_form(db, editing=user)
        if not errors:
            db.execute("UPDATE users SET name = %s, email = %s WHERE id = %s",
                       (values["name"], values["email"], user_id))
            if password:
                db.execute("UPDATE users SET password_hash = %s WHERE id = %s",
                           (generate_password_hash(password), user_id))
            if user["role"] == "Student":
                db.execute("UPDATE users SET advisor_id = %s WHERE id = %s", (advisor_id, user_id))
            if user_id == session["user_id"]:
                session["name"] = values["name"]
            _save(f"{values['name']} was updated" + (" and the password was reset." if password else "."))
            return redirect(url_for("admin.users"))
    return render_template("admin/user_form.html", user=user, values=values, errors=errors,
                           advisors=svc.users_by_role(db, "Academic Advisor"))


@bp.route("/users/<int:user_id>/delete", methods=["GET", "POST"])
@admin_only
def user_delete(user_id):
    db = get_db()
    user = svc.get_user(db, user_id) or abort(404)
    back = url_for("admin.users")
    if user["role"] == "Admin":
        flash("The administrator account cannot be deleted.", "error")
        return redirect(back)
    blockers, items = svc.user_delete_impact(db, user)
    if request.method == "POST" and not blockers:
        try:
            db.execute("DELETE FROM users WHERE id = %s", (user_id,))
            _save(f"{user['name']} was permanently deleted.")
        except psycopg2.Error:
            _fail("This user could not be deleted because other records still depend on them.")
        return redirect(back)
    return render_template(
        "admin/confirm.html", title=f"Delete {user['name']}?", back_url=back,
        intro=f"{user['role']} account {user['email']} will be removed permanently.",
        items=items, blocked_text=(
            f"{user['name']} still teaches {len(blockers)} course{'s' if len(blockers) != 1 else ''}. "
            "Assign each course to another instructor first, then delete this account."),
        blockers=[(f"{c['course_code']} {c['course_name']}",
                   url_for("admin.course_edit", course_id=c["id"])) for c in blockers],
        confirm_label="Delete permanently")


# ------------------------------------------------------------------ courses

@bp.route("/courses")
@admin_only
def courses():
    db = get_db()
    return render_template("admin/courses.html", courses=svc.admin_courses(db),
                           instructors=svc.users_by_role(db, "Instructor"))


def _read_course_form(db, editing=None):
    values = {"course_code": request.form.get("course_code", "").strip(),
              "course_name": request.form.get("course_name", "").strip(),
              "instructor_id": request.form.get("instructor_id", "")}
    errors = []
    if not values["course_code"]:
        errors.append("Course code is required.")
    elif svc.course_code_taken(db, values["course_code"], editing["id"] if editing else None):
        errors.append("Another course already uses this code.")
    if not values["course_name"]:
        errors.append("Course name is required.")
    instructor_id = None
    if values["instructor_id"]:
        inst = svc.get_user(db, int(values["instructor_id"])) if values["instructor_id"].isdigit() else None
        if inst is None or inst["role"] != "Instructor":
            errors.append("Choose a valid instructor.")
        else:
            instructor_id = inst["id"]
    return values, instructor_id, errors


@bp.route("/courses/new", methods=["GET", "POST"])
@admin_only
def course_new():
    db = get_db()
    values, errors = {}, []
    if request.method == "POST":
        values, instructor_id, errors = _read_course_form(db)
        if not errors:
            db.execute("INSERT INTO courses(course_code,course_name,instructor_id) "
                       "VALUES(%s,%s,%s)",
                       (values["course_code"], values["course_name"], instructor_id))
            _save(f"Course {values['course_code']} was created.")
            return redirect(url_for("admin.courses"))
    return render_template("admin/course_form.html", course=None, values=values, errors=errors,
                           instructors=svc.users_by_role(db, "Instructor"))


@bp.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
@admin_only
def course_edit(course_id):
    db = get_db()
    course = svc.get_course(db, course_id) or abort(404)
    values, errors = dict(course), []
    values["instructor_id"] = str(course["instructor_id"] or "")
    if request.method == "POST":
        values, instructor_id, errors = _read_course_form(db, editing=course)
        if not errors:
            db.execute("UPDATE courses SET course_code = %s, course_name = %s, "
                       "instructor_id = %s WHERE id = %s",
                       (values["course_code"], values["course_name"], instructor_id, course_id))
            _save(f"Course {values['course_code']} was updated.")
            return redirect(url_for("admin.courses"))
    return render_template("admin/course_form.html", course=course, values=values, errors=errors,
                           instructors=svc.users_by_role(db, "Instructor"))


@bp.route("/courses/<int:course_id>/instructor", methods=["POST"])
@admin_only
def course_assign(course_id):
    """Quick instructor assignment from the courses table (blank = unassign)."""
    db = get_db()
    course = svc.get_course(db, course_id) or abort(404)
    raw = request.form.get("instructor_id", "")
    instructor = svc.get_user(db, int(raw)) if raw.isdigit() else None
    if raw and (instructor is None or instructor["role"] != "Instructor"):
        flash("Choose a valid instructor.", "error")
    else:
        db.execute("UPDATE courses SET instructor_id = %s WHERE id = %s",
                   (instructor["id"] if instructor else None, course_id))
        _save(f"{course['course_code']} is now taught by {instructor['name']}." if instructor
              else f"{course['course_code']} now has no instructor.")
    return redirect(url_for("admin.courses"))


@bp.route("/courses/<int:course_id>/delete", methods=["GET", "POST"])
@admin_only
def course_delete(course_id):
    db = get_db()
    course = svc.get_course(db, course_id) or abort(404)
    back = url_for("admin.courses")
    if request.method == "POST":
        try:
            db.execute("DELETE FROM courses WHERE id = %s", (course_id,))
            _save(f"Course {course['course_code']} was permanently deleted.")
        except psycopg2.Error:
            _fail("This course could not be deleted.")
        return redirect(back)
    return render_template(
        "admin/confirm.html", title=f"Delete {course['course_code']} {course['course_name']}?",
        back_url=back, intro="The course will be removed permanently, together with:",
        items=svc.course_delete_impact(db, course_id), blockers=[], blocked_text="",
        confirm_label="Delete permanently")


# -------------------------------------------------------------- enrollments

@bp.route("/enrollments")
@admin_only
def enrollments():
    db = get_db()
    course_id = request.args.get("course", type=int)
    return render_template("admin/enrollments.html",
                           enrollments=svc.admin_enrollments(db, course_id),
                           courses=svc.admin_courses(db),
                           students=svc.users_by_role(db, "Student"), course_id=course_id)


@bp.route("/enrollments/new", methods=["POST"])
@admin_only
def enrollment_new():
    db = get_db()
    student = svc.get_user(db, request.form.get("student_id", type=int) or 0)
    course = svc.get_course(db, request.form.get("course_id", type=int) or 0)
    target = url_for("admin.enrollments", course=course["id"] if course else None)
    if student is None or student["role"] != "Student" or course is None:
        flash("Choose a student and a course.", "error")
        return redirect(url_for("admin.enrollments"))
    exists = db.execute("SELECT 1 FROM enrollments WHERE student_id = %s AND course_id = %s",
                        (student["id"], course["id"])).fetchone()
    if exists:
        flash(f"{student['name']} is already enrolled in {course['course_code']}.", "error")
    else:
        db.execute("INSERT INTO enrollments(student_id,course_id) VALUES(%s,%s)",
                   (student["id"], course["id"]))
        _save(f"{student['name']} was enrolled in {course['course_code']}.")
    return redirect(target)


@bp.route("/enrollments/<int:enrollment_id>/delete", methods=["GET", "POST"])
@admin_only
def enrollment_delete(enrollment_id):
    db = get_db()
    e = svc.get_enrollment(db, enrollment_id) or abort(404)
    back = url_for("admin.enrollments", course=e["course_id"])
    if request.method == "POST":
        try:
            # attendance is stored per student and class session, so it is removed explicitly;
            # the assessment results go with the enrollment (ON DELETE CASCADE)
            db.execute("""DELETE FROM attendance_records WHERE student_id = %s AND session_id IN
                          (SELECT id FROM class_sessions WHERE course_id = %s)""",
                       (e["student_id"], e["course_id"]))
            db.execute("DELETE FROM enrollments WHERE id = %s", (enrollment_id,))
            _save(f"{e['student']} was unenrolled from {e['course_code']}.")
        except psycopg2.Error:
            _fail("The student could not be unenrolled.")
        return redirect(back)
    items = svc.enrollment_impact(db, e["student_id"], e["course_id"], e["grade"])
    return render_template(
        "admin/confirm.html", title=f"Unenroll {e['student']}?", back_url=back,
        intro=f"{e['student']} will be removed from {e['course_code']} {e['course_name']}."
              + (" This permanently deletes:" if items else " Nothing has been recorded yet."),
        items=items, blockers=[], blocked_text="", confirm_label="Unenroll")


# ----------------------------------------------------------------- advisors

@bp.route("/advisors")
@admin_only
def advisors():
    db = get_db()
    return render_template("admin/advisors.html", students=svc.advisor_assignments(db),
                           advisors=svc.users_by_role(db, "Academic Advisor"))


@bp.route("/students/<int:student_id>/advisor", methods=["POST"])
@admin_only
def assign_advisor(student_id):
    db = get_db()
    student = svc.get_user(db, student_id)
    if student is None or student["role"] != "Student":
        abort(404)
    raw = request.form.get("advisor_id", "")
    advisor = svc.get_user(db, int(raw)) if raw.isdigit() else None
    if raw and (advisor is None or advisor["role"] != "Academic Advisor"):
        flash("Choose a valid advisor.", "error")
    else:
        db.execute("UPDATE users SET advisor_id = %s WHERE id = %s",
                   (advisor["id"] if advisor else None, student_id))
        _save(f"{student['name']} is now assigned to {advisor['name']}." if advisor
              else f"{student['name']} no longer has an advisor.")
    return redirect(url_for("admin.advisors"))
