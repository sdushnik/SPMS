import hmac
import os
import uuid
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import (Blueprint, abort, current_app, flash, redirect, render_template,
                   request, send_from_directory, session, url_for)
from werkzeug.utils import secure_filename
from auth import role_required
from db import commit_db, get_db
import services as svc

bp = Blueprint("instructor", __name__, url_prefix="/instructor")


@bp.before_request
def check_csrf():
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400)


def _own_course(course_id):
    """Course taught by the logged-in instructor, otherwise 404."""
    course = svc.instructor_course(get_db(), course_id, session["user_id"])
    if course is None:
        abort(404)
    return course


@bp.route("/courses")
@role_required("Instructor")
def courses():
    db = get_db()
    rows = db.execute("SELECT * FROM courses WHERE instructor_id = %s ORDER BY course_name",
                      (session["user_id"],)).fetchall()
    cards = []
    for c in rows:
        students = svc.course_students(db, c["id"])
        cards.append({"course": c, "summary": svc.course_summary(students),
                      "at_risk": len(svc.course_at_risk(students)["rows"])})
    return render_template("instructor/courses.html", cards=cards)


@bp.route("/courses/<int:course_id>")
@role_required("Instructor")
def course_students(course_id):
    course = _own_course(course_id)
    students = svc.course_students(get_db(), course_id)
    summary = svc.course_summary(students)

    view = request.args.get("view", "all")
    if view == "support":
        students = [s for s in students if s["needs_support"]]
    elif view == "attendance":
        students = [s for s in students if s["attendance_flag"]]
    elif view == "declining":
        students = [s for s in students if s["trend"]["status"] == "down"]

    sort = request.args.get("sort", "name")
    if sort == "grade":      # lowest first, unposted grades last
        students.sort(key=lambda s: (s["grade"] is None, s["grade"] or 0))
    elif sort == "attendance":   # most absences first
        students.sort(key=lambda s: -(s["att"]["absence_pct"] or 0))

    return render_template("instructor/course_students.html", course=course,
                           students=students, summary=summary, view=view, sort=sort)


@bp.route("/courses/<int:course_id>/at-risk")
@role_required("Instructor")
def course_at_risk(course_id):
    """Students at risk in this course (Story 13)."""
    course = _own_course(course_id)
    result = svc.course_at_risk(svc.course_students(get_db(), course_id))
    view = request.args.get("view", "all")
    rows = result["rows"]
    if view == "high":
        rows = [s for s in rows if s["risk"]["level"] == "high"]
    else:
        view = "all"
    return render_template("instructor/at_risk.html", course=course, result=result,
                           students=rows, view=view)


@bp.route("/courses/<int:course_id>/attendance-threshold")
@role_required("Instructor")
def course_attendance_threshold(course_id):
    """Students whose absences exceed the configured threshold (Story 14)."""
    course = _own_course(course_id)
    result = svc.course_over_threshold(svc.course_students(get_db(), course_id))
    return render_template("instructor/attendance_threshold.html", course=course,
                           result=result)


@bp.route("/courses/<int:course_id>/attendance", methods=["GET", "POST"])
@role_required("Instructor")
def course_attendance(course_id):
    course = _own_course(course_id)
    db = get_db()
    all_students = svc.course_students(db, course_id)
    if request.method == "POST":
        selected_date = request.form.get("session_date", "")
        try:
            parsed_date = date.fromisoformat(selected_date)
            if parsed_date.isoformat() != selected_date:
                raise ValueError
        except ValueError:
            return _render_course_attendance(course, db, all_students, date.today().isoformat(),
                                             error="Choose a valid class date.", status=400)

        attendance_values = {
            student["student_id"]: request.form.get(f"attendance_{student['student_id']}", "")
            for student in all_students
        }
        if not all_students or any(value not in ("present", "absent")
                                  for value in attendance_values.values()):
            return _render_course_attendance(
                course, db, all_students, selected_date, attendance_values,
                error="Choose present or absent for every enrolled student.", status=400)

        # A semester has SEMESTER_CLASSES classes; a new date beyond that is refused.
        limit = current_app.config["SEMESTER_CLASSES"]
        is_new = db.execute(
            "SELECT 1 FROM class_sessions WHERE course_id = %s AND session_date = %s",
            (course_id, selected_date)).fetchone() is None
        if is_new and len(svc.course_sessions(db, course_id)) >= limit:
            return _render_course_attendance(
                course, db, all_students, selected_date, attendance_values,
                error=f"This course already has all {limit} classes of the semester. "
                      "Pick an existing class date to edit it.", status=400)

        weeks = current_app.config["SEMESTER_WEEKS"]
        week = request.form.get("week", type=int)
        if week is None or not 1 <= week <= weeks:
            week = svc.week_for_date(selected_date)
        # Nobody can be marked absent for a week that has no topic and material: the absent
        # student's message must always tell them what they missed and what to study.
        if "absent" in attendance_values.values() and not svc.week_ready(db, course_id, week):
            return _render_course_attendance(
                course, db, all_students, selected_date, attendance_values,
                error=f"Week {week} has no topic and material yet, so students cannot be marked "
                      f"absent. Add them in the Topics tab first (or choose another week), then "
                      f"save the attendance again.", status=400)
        session_row = db.execute(
            "INSERT INTO class_sessions(course_id, session_date, week) VALUES(%s, %s, %s) "
            "ON CONFLICT (course_id, session_date) DO UPDATE "
            "SET week = EXCLUDED.week RETURNING id",
            (course_id, selected_date, week)).fetchone()
        for student_id, status in attendance_values.items():
            db.execute(
                "INSERT INTO attendance_records(session_id, student_id, status) "
                "VALUES(%s, %s, %s) ON CONFLICT (session_id, student_id) "
                "DO UPDATE SET status = EXCLUDED.status",
                (session_row["id"], student_id, status))
        notified = svc.notify_absences(
            db, session["user_id"], course, session_row["id"], selected_date, week,
            [i for i, v in attendance_values.items() if v == "absent"],
            [i for i, v in attendance_values.items() if v == "present"])
        commit_db()
        flash("Attendance saved for the class." + (
            f" {notified} absent student{'s were' if notified != 1 else ' was'} told which "
            f"topic they missed." if notified else ""), "success")
        return redirect(url_for("instructor.course_attendance", course_id=course_id,
                                date=selected_date))

    selected_date = request.args.get("date", date.today().isoformat())
    try:
        parsed_date = date.fromisoformat(selected_date)
        if parsed_date.isoformat() != selected_date:
            raise ValueError
    except ValueError:
        selected_date = date.today().isoformat()
    return _render_course_attendance(course, db, all_students, selected_date)


def _render_course_attendance(course, db, all_students, selected_date,
                              attendance_values=None, error=None, status=200):
    summary = svc.course_summary(all_students)
    sessions = svc.course_sessions(db, course["id"])
    matrix = svc.attendance_matrix(db, course["id"])
    session_row = db.execute(
        "SELECT id FROM class_sessions WHERE course_id = %s AND session_date = %s",
        (course["id"], selected_date)).fetchone()
    if attendance_values is None:
        attendance_values = {}
        if session_row:
            records = db.execute(
                "SELECT student_id, status FROM attendance_records WHERE session_id = %s",
                (session_row["id"],)).fetchall()
            attendance_values = {r["student_id"]: r["status"] for r in records}

    students = list(all_students)
    only_flagged = request.args.get("view") == "flagged" if request.method == "GET" else False
    if only_flagged:
        students = [s for s in students if s["attendance_flag"]]
    students.sort(key=lambda s: -(s["att"]["absence_pct"] or 0))

    totals = {
        sess["id"]: sum(
            1 for student in all_students
            if matrix.get((student["student_id"], sess["id"])) == "present")
        for sess in sessions
    }
    selected_week = (db.execute("SELECT week FROM class_sessions WHERE id = %s",
                                (session_row["id"],)).fetchone()["week"] if session_row else None)
    if request.method == "POST" and request.form.get("week", type=int):
        selected_week = request.form.get("week", type=int)
    if not selected_week:
        selected_week = svc.week_for_date(selected_date)
    return render_template("instructor/course_attendance.html", course=course,
                           plan=svc.topic_plan(db, course["id"]), selected_week=selected_week,
                           students=students, roster=all_students, summary=summary,
                           sessions=sessions, matrix=matrix, totals=totals,
                           enrolled=summary["count"], only_flagged=only_flagged,
                           selected_date=selected_date, attendance_values=attendance_values,
                           error=error), status


@bp.route("/courses/<int:course_id>/marks", methods=["GET", "POST"])
@role_required("Instructor")
def course_marks(course_id):
    course = _own_course(course_id)
    db = get_db()
    students = svc.course_students(db, course_id)
    assessment = request.form.get("assessment", "")
    assessed_on = request.form.get("assessed_on", date.today().isoformat())
    max_score_raw = request.form.get("max_score", "100")
    weight_pct_raw = request.form.get("weight_pct", "10")
    period = request.form.get("period", svc.grading_periods()[0]["key"])
    edit_assessed_on = request.form.get("edit_assessed_on", "")
    edit_assessment = request.form.get("edit_assessment", "")
    score_values = {
        student["student_id"]: request.form.get(f"score_{student['student_id']}", "")
        for student in students
    }

    if request.method == "GET":
        edit_assessed_on = request.args.get("edit_assessed_on", "")
        edit_assessment = request.args.get("edit_assessment", "")
        if edit_assessed_on and edit_assessment:
            rows = db.execute("""
                SELECT u.id AS student_id, gh.assessment, gh.assessed_on, gh.score,
                       gh.max_score, gh.weight_pct, gh.period
                FROM grade_history gh
                JOIN enrollments e ON e.id = gh.enrollment_id
                JOIN users u ON u.id = e.student_id
                WHERE e.course_id = %s AND gh.assessed_on = %s AND gh.assessment = %s
            """, (course_id, edit_assessed_on, edit_assessment)).fetchall()
            if rows:
                assessment = edit_assessment
                assessed_on = edit_assessed_on
                max_score_raw = str(rows[0]["max_score"]).rstrip("0").rstrip(".")
                weight_pct_raw = str(rows[0]["weight_pct"]).rstrip("0").rstrip(".")
                period = rows[0]["period"]
                score_values = {r["student_id"]: str(r["score"]).rstrip("0").rstrip(".")
                                for r in rows}

    if request.method == "POST":
        errors = []
        assessment = assessment.strip()
        if not assessment or len(assessment) > 100:
            errors.append("Enter an assessment name of 1 to 100 characters.")
        try:
            parsed_date = date.fromisoformat(assessed_on)
            if parsed_date.isoformat() != assessed_on:
                raise ValueError
        except ValueError:
            errors.append("Choose a valid assessment date.")

        try:
            max_score = Decimal(max_score_raw)
            if not max_score.is_finite() or not 0.01 <= max_score <= 1000:
                raise InvalidOperation
        except InvalidOperation:
            errors.append("Enter a maximum score from 0.01 to 1000.")
            max_score = None

        try:
            weight_pct = Decimal(weight_pct_raw)
            if not weight_pct.is_finite() or not 0.01 <= weight_pct <= 100:
                raise InvalidOperation
        except InvalidOperation:
            errors.append("Enter an assessment weight from 0.01% to 100%.")
            weight_pct = None

        if period not in {p["key"] for p in svc.grading_periods()}:
            errors.append("Choose Prefinal or Final for this assessment.")
        elif weight_pct is not None:
            # The weights of a period may not pass its cap (Prefinal 60%, Final 40%), so the
            # whole course can never go over 100%. The assessment being edited (or replaced,
            # when the same name and date are saved again) does not count against itself.
            ignore = [(assessment, assessed_on)]
            if edit_assessed_on and edit_assessment:
                ignore.append((edit_assessment, edit_assessed_on))
            problem = svc.check_assessment_weight(db, course_id, period, weight_pct, ignore)
            if problem:
                errors.append(problem)

        scores = {}
        for student in students:
            student_id = student["student_id"]
            raw_score = score_values[student_id].strip()
            if not raw_score:
                continue
            try:
                score = Decimal(raw_score)
                if not score.is_finite() or not 0 <= score <= (max_score or 0):
                    raise InvalidOperation
            except InvalidOperation:
                errors.append(
                    f"Enter a mark from 0 to {max_score_raw} for {student['name']}."
                    if max_score is not None else
                    f"Enter a valid mark for {student['name']}.")
            else:
                scores[student_id] = score
        if not scores:
            errors.append("Enter at least one student's mark.")

        if errors:
            return _render_course_marks(course, db, students, assessment, assessed_on,
                                        max_score_raw, score_values, edit_assessed_on,
                                        edit_assessment, weight_pct_raw, errors, status=400,
                                        period=period)

        if edit_assessed_on and edit_assessment:
            for student in students:
                db.execute(
                    "DELETE FROM grade_history USING enrollments e "
                    "WHERE grade_history.enrollment_id = e.id AND e.course_id = %s "
                    "AND e.student_id = %s AND grade_history.assessed_on = %s "
                    "AND grade_history.assessment = %s",
                    (course_id, student["student_id"], edit_assessed_on, edit_assessment))

        for student in students:
            student_id = student["student_id"]
            if student_id not in scores:
                continue
            db.execute(
                "INSERT INTO grade_history(enrollment_id, assessment, assessed_on, score, max_score, "
                "weight_pct, period) VALUES(%s, %s, %s, %s, %s, %s, %s) "
                "ON CONFLICT (enrollment_id, assessment, assessed_on) "
                "DO UPDATE SET assessment = EXCLUDED.assessment, score = EXCLUDED.score, "
                "max_score = EXCLUDED.max_score, weight_pct = EXCLUDED.weight_pct, "
                "period = EXCLUDED.period",
                (student["enrollment_id"], assessment, assessed_on,
                 float(scores[student_id]), float(max_score), float(weight_pct), period))
        svc.recalculate_course_grades(db, course_id)
        commit_db()
        flash("Assessment marks saved.", "success")
        return redirect(url_for("instructor.course_marks", course_id=course_id))

    return _render_course_marks(course, db, students, assessment, assessed_on,
                                max_score_raw, score_values, edit_assessed_on,
                                edit_assessment, weight_pct_raw, period=period)


@bp.route("/courses/<int:course_id>/marks/delete", methods=["POST"])
@role_required("Instructor")
def delete_marks(course_id):
    """Remove a whole assessment (all students' marks for it) and recalculate the grades."""
    _own_course(course_id)
    db = get_db()
    name = request.form.get("assessment", "")
    day = request.form.get("assessed_on", "")
    if svc.delete_assessment(db, course_id, name, day):
        commit_db()
        flash(f"Assessment \u201c{name}\u201d deleted. Its weight is free again.", "success")
    else:
        flash("That assessment was not found.", "error")
    return redirect(url_for("instructor.course_marks", course_id=course_id))


def _render_course_marks(course, db, students, assessment, assessed_on,
                         max_score, score_values, edit_assessed_on="", edit_assessment="",
                         weight_pct="10", errors=None, status=200, period="prefinal"):
    history = db.execute("""
        SELECT u.name, u.id AS student_id, gh.assessment, gh.assessed_on, gh.score,
               gh.max_score, gh.weight_pct, gh.period
        FROM grade_history gh
        JOIN enrollments e ON e.id = gh.enrollment_id
        JOIN users u ON u.id = e.student_id
        WHERE e.course_id = %s
        ORDER BY gh.assessed_on DESC, u.name
    """, (course["id"],)).fetchall()
    grouped_history = {}
    for result in history:
        key = (result["assessment"], result["assessed_on"],
               float(result["max_score"]), float(result["weight_pct"]), result["period"])
        if key not in grouped_history:
            grouped_history[key] = {
                "assessment": result["assessment"],
                "assessed_on": result["assessed_on"],
                "max_score": result["max_score"],
                "weight_pct": result["weight_pct"],
                "period": result["period"],
                "marks": [],
            }
        grouped_history[key]["marks"].append({
            "name": result["name"],
            "student_id": result["student_id"],
            "score": result["score"],
        })
    return render_template("instructor/course_marks.html", course=course,
                           students=students, history=list(grouped_history.values()),
                           assessment=assessment,
                           assessed_on=assessed_on, score_values=score_values,
                           max_score=max_score, weight_pct=weight_pct, period=period,
                           periods=svc.grading_periods(),
                           plan=svc.course_grading_plan(
                               db, course["id"],
                               [(edit_assessment, edit_assessed_on)]
                               if edit_assessed_on and edit_assessment else []),
                           assessment_types=current_app.config["ASSESSMENT_TYPES"],
                           edit_assessed_on=edit_assessed_on,
                           edit_assessment=edit_assessment,
                           errors=errors or []), status


@bp.route("/courses/<int:course_id>/students/<int:student_id>")
@role_required("Instructor")
def student_trend(course_id, student_id):
    """Results history of one student in this course (Story 9)."""
    course = _own_course(course_id)
    db = get_db()
    student = next((s for s in svc.course_students(db, course_id)
                    if s["student_id"] == student_id), None)
    if student is None:                      # not enrolled in this course
        abort(404)
    results = svc.course_histories(db, course_id).get(student_id, [])
    averages = {r["assessed_on"]: r["average"]
                for r in svc.course_assessment_averages(db, course_id)}
    class_scores = [averages[r["assessed_on"]] for r in results]
    return render_template("instructor/student_trend.html", course=course, student=student,
                           results=results, class_scores=class_scores)


@bp.route("/courses/<int:course_id>/messages", methods=["GET", "POST"])
@role_required("Instructor")
def course_messages(course_id):
    """Send a warning or support message to a student of this course (Story 19)."""
    course = _own_course(course_id)
    db = get_db()
    students = svc.course_students(db, course_id)
    by_id = {s["student_id"]: s for s in students}
    cfg = current_app.config

    if request.method == "POST":
        student_id = request.form.get("student_id", type=int)
        errors, values = svc.validate_message(request.form)
        if student_id not in by_id:           # not chosen, or not enrolled in this course
            errors.insert(0, "Choose a student from this course.")
        if errors:
            return _render_messages(course, db, students, student_id, values, errors, 400)
        delivered, reason = svc.send_message(
            db, session["user_id"], student_id, course_id, values["category"],
            values["subject"], values["body"])
        commit_db()
        if delivered:
            flash(f"Message delivered to {by_id[student_id]['name']}.", "success")
            return redirect(url_for("instructor.course_messages", course_id=course_id))
        # Story 19, scenario 2: say so, keep what was typed, never show it as delivered.
        return _render_messages(
            course, db, students, student_id, values,
            [f"The message was NOT delivered to {by_id[student_id]['name']}. {reason} "
             "Your text is kept below; try again later."], 503)

    student_id = request.args.get("student_id", type=int)
    values = {"category": "warning", "subject": "", "body": ""}
    if student_id in by_id:
        values = svc.message_template(course, by_id[student_id], request.args.get("reason", ""))
    else:
        student_id = None
    return _render_messages(course, db, students, student_id, values, [])


def _render_messages(course, db, students, student_id, values, errors, status=200):
    return render_template(
        "instructor/course_messages.html", course=course, students=students,
        student_id=student_id, values=values, errors=errors,
        sent=svc.sent_messages(db, session["user_id"], course["id"]),
        categories=current_app.config["MESSAGE_CATEGORIES"],
        messaging_on=current_app.config["MESSAGING_ENABLED"]), status



# ------------------------------------------------ course topics and materials (Sprint 8)

def _week_or_404(week):
    if not 1 <= week <= current_app.config["SEMESTER_WEEKS"]:
        abort(404)


def _remove_files(names):
    folder = current_app.config["UPLOAD_DIR"]
    for name in names:
        try:
            os.remove(os.path.join(folder, name))
        except OSError:
            pass


@bp.route("/courses/<int:course_id>/topics")
@role_required("Instructor")
def course_topics(course_id):
    """The 15-week plan of a course with the materials of every week."""
    course = _own_course(course_id)
    plan = svc.topic_plan(get_db(), course_id)
    return render_template("instructor/course_topics.html", course=course, plan=plan,
                           planned=sum(1 for w in plan if w["topic"]))


@bp.route("/courses/<int:course_id>/topics/<int:week>", methods=["GET", "POST"])
@role_required("Instructor")
def course_topic(course_id, week):
    """Edit the topic of one week (title, description)."""
    course = _own_course(course_id)
    _week_or_404(week)
    db = get_db()
    topic = svc.get_topic(db, course_id, week)
    values = {"title": topic["title"] if topic else "",
              "description": (topic["description"] or "") if topic else ""}
    errors = []
    if request.method == "POST":
        errors, values = svc.validate_topic(request.form)
        if not errors:
            svc.save_topic(db, course_id, week, values)
            commit_db()
            flash(f"Week {week} topic saved.", "success")
            return redirect(url_for("instructor.course_topic", course_id=course_id, week=week))
        topic = topic or None
    return render_template("instructor/course_topic.html", course=course, week=week,
                           topic=topic, values=values, errors=errors,
                           classes=svc.topic_plan(db, course_id)[week - 1]["classes"],
                           extensions=current_app.config["ALLOWED_UPLOAD_EXTENSIONS"]
                           ), (400 if errors else 200)


@bp.route("/courses/<int:course_id>/topics/<int:week>/delete", methods=["POST"])
@role_required("Instructor")
def course_topic_delete(course_id, week):
    _own_course(course_id)
    _week_or_404(week)
    db = get_db()
    if svc.week_has_classes(db, course_id, week):
        flash(f"Week {week} already has recorded classes, so its topic and materials cannot be "
              "removed: absent students rely on them. Edit the topic instead.", "error")
        return redirect(url_for("instructor.course_topic", course_id=course_id, week=week))
    names = svc.delete_topic(db, course_id, week)
    commit_db()
    _remove_files(names)
    flash(f"Week {week} topic removed.", "success")
    return redirect(url_for("instructor.course_topics", course_id=course_id))


@bp.route("/courses/<int:course_id>/topics/<int:week>/materials", methods=["POST"])
@role_required("Instructor")
def course_material_add(course_id, week):
    """Attach a link or an uploaded file to the topic of a week."""
    _own_course(course_id)
    _week_or_404(week)
    db = get_db()
    topic = svc.get_topic(db, course_id, week)
    back = redirect(url_for("instructor.course_topic", course_id=course_id, week=week))
    if topic is None:
        flash("Save the topic title first, then add materials.", "error")
        return back
    cfg = current_app.config
    title = request.form.get("title", "").strip()
    url = request.form.get("url", "").strip()
    upload = request.files.get("file")
    has_file = upload is not None and upload.filename
    if bool(url) == bool(has_file):
        flash("Add either a link or a file, not both and not neither.", "error")
        return back
    if len(title) > cfg["MATERIAL_TITLE_MAX"]:
        flash(f"The material title can have at most {cfg['MATERIAL_TITLE_MAX']} characters.", "error")
        return back
    if url:
        link = svc.clean_link(url)
        if link is None or len(link) > cfg["MATERIAL_URL_MAX"]:
            flash("Enter a full link starting with http:// or https://.", "error")
            return back
        svc.add_material(db, topic["id"], title or link, url=link)
    else:
        original = secure_filename(upload.filename)
        extension = original.rsplit(".", 1)[-1].lower() if "." in original else ""
        if extension not in cfg["ALLOWED_UPLOAD_EXTENSIONS"]:
            flash("This file type is not allowed. Allowed: "
                  + ", ".join(cfg["ALLOWED_UPLOAD_EXTENSIONS"]) + ".", "error")
            return back
        os.makedirs(cfg["UPLOAD_DIR"], exist_ok=True)
        stored = f"{uuid.uuid4().hex}.{extension}"
        upload.save(os.path.join(cfg["UPLOAD_DIR"], stored))
        svc.add_material(db, topic["id"], title or original, stored_name=stored,
                         original_name=original)
    commit_db()
    flash("Material added.", "success")
    return back


@bp.route("/materials/<int:material_id>/delete", methods=["POST"])
@role_required("Instructor")
def course_material_delete(material_id):
    db = get_db()
    material = svc.course_material(db, material_id)
    if material is None or svc.instructor_course(db, material["course_id"],
                                                 session["user_id"]) is None:
        abort(404)
    if (svc.material_count(db, material["topic_id"]) <= 1
            and svc.week_has_classes(db, material["course_id"], material["week"])):
        flash("This is the only material of the week and classes were already held, so it "
              "cannot be removed. Add the new material first, then remove this one.", "error")
        return redirect(url_for("instructor.course_topic", course_id=material["course_id"],
                                week=material["week"]))
    svc.delete_material(db, material_id)
    commit_db()
    if material["stored_name"]:
        _remove_files([material["stored_name"]])
    flash("Material removed.", "success")
    return redirect(url_for("instructor.course_topic", course_id=material["course_id"],
                            week=material["week"]))


@bp.route("/materials/<int:material_id>/download")
@role_required("Instructor")
def course_material_download(material_id):
    db = get_db()
    material = svc.course_material(db, material_id)
    if (material is None or not material["stored_name"]
            or svc.instructor_course(db, material["course_id"], session["user_id"]) is None):
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_DIR"], material["stored_name"],
                               as_attachment=True, download_name=material["original_name"])
