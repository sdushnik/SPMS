"""Business rules and data queries shared by the student and instructor views."""
from datetime import date, datetime, timedelta

from urllib.parse import urlparse

import psycopg2
from flask import current_app

from forecast import predict as fc

# ---------------------------------------------------------------- attendance

def attendance_stats(held, present):
    """Attendance numbers and status for one student in one course.

    Policy (SDU): the whole semester (config.SEMESTER_CLASSES, 15) is 100%. A student is sent
    to retake the course when absences are MORE than ABSENCE_LIMIT_PCT (30%) of that total,
    not of the classes held so far. Integer maths is used so exactly 30% is still allowed.
    With 15 classes: 4 absences = 26.7% (allowed), 5 absences = 33.3% (retake).

    `held` = classes already held with a record, `present` = how many the student attended.
    If more classes than the semester total were ever recorded, the larger number is used so
    a percentage can never go above 100%.
    """
    cfg = current_app.config
    limit, warn = cfg["ABSENCE_LIMIT_PCT"], cfg["ABSENCE_WARNING_PCT"]
    total = max(cfg["SEMESTER_CLASSES"], held)       # 100% of the semester
    allowed = total * limit // 100                   # absences that are still fine (15 -> 4)
    if not held:
        return {"held": 0, "present": 0, "absent": 0, "total": total, "remaining": total,
                "allowed": allowed, "can_miss": allowed, "attendance_pct": None,
                "absence_pct": None, "status": "none", "label": "No records",
                "limit_used": 0}
    absent = held - present
    if absent * 100 > limit * total:
        status, label = "exceeded", "Retake"
    elif absent * 100 >= warn * total:
        status, label = "warning", "Close to limit"
    else:
        status, label = "ok", "Good standing"
    absence_pct = absent * 100 / total
    return {
        "held": held, "present": present, "absent": absent,
        "total": total,                              # classes in the semester (100%)
        "remaining": total - held,                   # classes not held yet
        "allowed": allowed,                          # absences allowed before retake
        "can_miss": max(0, allowed - absent),        # absences the student can still afford
        "absence_pct": absence_pct,                  # share of the WHOLE semester
        "attendance_pct": 100 - absence_pct,
        "status": status, "label": label,
        # how full the "absence allowance" is, for the progress bar (0-100)
        "limit_used": min(100, absence_pct / limit * 100),
    }


def grade_band(grade):
    """Performance band for a grade (None = not posted yet)."""
    cfg = current_app.config
    if grade is None:
        return "none", "Not posted"
    if grade >= cfg["GRADE_EXCELLENT"]:
        return "excellent", "Excellent"
    if grade >= cfg["GRADE_ON_TRACK"]:
        return "ontrack", "On track"
    if grade >= cfg["GRADE_SUPPORT"]:
        return "support", "Needs support"
    if grade >= cfg["GRADE_CRITICAL"]:
        return "medium", "Medium"
    return "critical", "Critical"


def overall_attendance(rows):
    """Attendance over several courses: absences out of the semester classes of all of them.

    `rows` are attendance_stats() results. Courses without records are skipped.
    """
    rows = [r for r in rows if r["held"]]
    held = sum(r["held"] for r in rows)
    absent = sum(r["absent"] for r in rows)
    total = sum(r["total"] for r in rows)
    if not held:
        return attendance_stats(0, 0)
    pct = absent * 100 / total
    return {"held": held, "present": held - absent, "absent": absent, "total": total,
            "remaining": total - held, "absence_pct": pct, "attendance_pct": 100 - pct,
            "status": "ok", "label": ""}


def average(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None

# ------------------------------------------------------------------- student

def student_courses(db, student_id):
    """One row per enrolled course with grade and attendance stats."""
    rows = db.execute("""
        SELECT c.id AS course_id, c.course_code, c.course_name,
               u.name AS instructor, e.grade,
               COUNT(ar.id) AS held,
               COALESCE(SUM(CASE WHEN ar.status = 'present' THEN 1 ELSE 0 END), 0) AS present
        FROM enrollments e
        JOIN courses c ON c.id = e.course_id
        LEFT JOIN users u ON u.id = c.instructor_id
        LEFT JOIN class_sessions cs ON cs.course_id = c.id
        LEFT JOIN attendance_records ar
               ON ar.session_id = cs.id AND ar.student_id = e.student_id
        WHERE e.student_id = %s
        GROUP BY e.id, c.id, c.course_code, c.course_name, u.name, e.grade
        ORDER BY c.course_name
    """, (student_id,)).fetchall()
    result = []
    for r in rows:
        item = dict(r)
        item["att"] = attendance_stats(r["held"], r["present"])
        item["band"] = grade_band(r["grade"])
        result.append(item)
    return result


def student_course(db, student_id, course_id):
    for c in student_courses(db, student_id):
        if c["course_id"] == course_id:
            return c
    return None


def student_sessions(db, student_id, course_id):
    return db.execute("""
        SELECT cs.session_date, cs.week, ar.status, t.title AS topic_title
        FROM class_sessions cs
        LEFT JOIN attendance_records ar
             ON ar.session_id = cs.id AND ar.student_id = %s
        LEFT JOIN course_topics t ON t.course_id = cs.course_id AND t.week = cs.week
         WHERE cs.course_id = %s
        ORDER BY cs.session_date DESC
    """, (student_id, course_id)).fetchall()

# ---------------------------------------------------------------- instructor

def instructor_course(db, course_id, instructor_id):
    """The course only if it is assigned to this instructor, else None."""
    return db.execute(
        "SELECT * FROM courses WHERE id = %s AND instructor_id = %s",
        (course_id, instructor_id)).fetchone()


def course_students(db, course_id):
    """Every enrolled student with grade, attendance stats and bands."""
    rows = db.execute("""
        SELECT u.id AS student_id, u.name, u.email, e.id AS enrollment_id, e.grade,
               COUNT(ar.id) AS held,
               COALESCE(SUM(CASE WHEN ar.status = 'present' THEN 1 ELSE 0 END), 0) AS present
        FROM enrollments e
        JOIN users u ON u.id = e.student_id
        LEFT JOIN class_sessions cs ON cs.course_id = e.course_id
        LEFT JOIN attendance_records ar
               ON ar.session_id = cs.id AND ar.student_id = e.student_id
        WHERE e.course_id = %s
        GROUP BY e.id, u.id, u.name, u.email, e.grade
        ORDER BY u.name
    """, (course_id,)).fetchall()
    history = course_histories(db, course_id)
    result = []
    for r in rows:
        item = dict(r)
        item["att"] = attendance_stats(r["held"], r["present"])
        item["band"] = grade_band(r["grade"])
        item["trend"] = trend_stats([h["score"] for h in history.get(r["student_id"], [])])
        item["needs_support"] = item["band"][0] in ("support", "medium", "critical", "retake")
        item["attendance_flag"] = item["att"]["status"] in ("warning", "exceeded")
        result.append(item)
    return result


def course_summary(students):
    """Headline numbers for a list of course_students() rows."""
    grades = [s["grade"] for s in students if s["grade"] is not None]
    return {
        "count": len(students),
        "avg_grade": average(grades),
        "highest": max(grades) if grades else None,
        "lowest": min(grades) if grades else None,
        "needs_support": sum(1 for s in students if s["needs_support"]),
        "avg_attendance": overall_attendance([s["att"] for s in students]),
        "declining": sum(1 for s in students if s["trend"]["status"] == "down"),
        "warning": sum(1 for s in students if s["att"]["status"] == "warning"),
        "exceeded": sum(1 for s in students if s["att"]["status"] == "exceeded"),
    }


def course_sessions(db, course_id):
    return db.execute(
        "SELECT id, session_date FROM class_sessions WHERE course_id = %s ORDER BY session_date",
        (course_id,)).fetchall()


def attendance_matrix(db, course_id):
    """{(student_id, session_id): 'present' | 'absent'} for a course."""
    rows = db.execute("""
        SELECT ar.student_id, ar.session_id, ar.status
        FROM attendance_records ar
        JOIN class_sessions cs ON cs.id = ar.session_id
        WHERE cs.course_id = %s
    """, (course_id,)).fetchall()
    return {(r["student_id"], r["session_id"]): r["status"] for r in rows}

# --------------------------------------------------------------------- trends

def trend_stats(scores):
    """Direction of a list of results (oldest first): improving, declining, stable.

    Rule: average of the latest 2 results minus average of the earliest 2.
    A change of at least TREND_THRESHOLD points counts as a real move.
    """
    cfg = current_app.config
    if len(scores) < cfg["TREND_MIN_RESULTS"]:
        return {"status": "none", "label": "Not enough data", "change": None,
                "early": None, "recent": None, "count": len(scores)}
    early, recent = average(scores[:2]), average(scores[-2:])
    change = recent - early
    if change >= cfg["TREND_THRESHOLD"]:
        status, label = "up", "Improving"
    elif change <= -cfg["TREND_THRESHOLD"]:
        status, label = "down", "Declining"
    else:
        status, label = "flat", "Stable"
    return {"status": status, "label": label, "change": change,
            "early": early, "recent": recent, "count": len(scores)}


def student_trends(db, student_id):
    """Every enrolled course with its results over time and trend (Story 8).

    Declining courses come first so the student sees where to focus.
    """
    history = {}
    for r in db.execute("""
        SELECT e.course_id, gh.assessment, gh.assessed_on, gh.score, gh.max_score,
               gh.weight_pct, gh.period
        FROM grade_history gh JOIN enrollments e ON e.id = gh.enrollment_id
        WHERE e.student_id = %s ORDER BY gh.assessed_on
    """, (student_id,)).fetchall():
        item = dict(r)
        item["score"] = float(r["score"]) * 100 / float(r["max_score"])
        item["weight"] = float(r["weight_pct"])
        history.setdefault(r["course_id"], []).append(item)
    result = []
    for c in student_courses(db, student_id):
        item = dict(c)
        item["results"] = history.get(c["course_id"], [])
        item["trend"] = trend_stats([r["score"] for r in item["results"]])
        result.append(item)
    order = {"down": 0, "flat": 1, "up": 2, "none": 3}
    result.sort(key=lambda c: (order[c["trend"]["status"]], c["trend"]["change"] or 0,
                               c["course_name"]))
    return result


def course_histories(db, course_id):
    """{student_id: [results oldest first]} for one course (Story 9)."""
    history = {}
    for r in db.execute("""
        SELECT e.student_id, gh.assessment, gh.assessed_on, gh.score, gh.max_score
        FROM grade_history gh JOIN enrollments e ON e.id = gh.enrollment_id
        WHERE e.course_id = %s ORDER BY gh.assessed_on
    """, (course_id,)).fetchall():
        item = dict(r)
        item["score"] = float(r["score"]) * 100 / float(r["max_score"])
        history.setdefault(r["student_id"], []).append(item)
    return history


def recalculate_course_grades(db, course_id):
    """Set each student's course grade from weighted assessment percentages.

    The denominator is the sum of recorded weights, so a 60% pre-final plus a 40%
    final produces 100-weighted grading. If only part of the grading plan is posted,
    the available weighted results are scaled to an interim course grade.
    """
    db.execute("""
        UPDATE enrollments e
        SET grade = weighted.grade
        FROM (
            SELECT gh.enrollment_id,
                   SUM((gh.score * 100.0 / gh.max_score) * gh.weight_pct)
                   / NULLIF(SUM(gh.weight_pct), 0) AS grade
            FROM grade_history gh
            JOIN enrollments owned ON owned.id = gh.enrollment_id
            WHERE owned.course_id = %s
            GROUP BY gh.enrollment_id
        ) weighted
        WHERE e.id = weighted.enrollment_id
    """, (course_id,))


def delete_assessment(db, course_id, assessment, assessed_on):
    """Remove one assessment (every student's mark for it) from a course; returns marks removed.

    Course grades are recalculated. A student who has no assessment left in the course goes back
    to "Not posted", and the weight of the assessment becomes free again in its period.
    """
    rows = db.execute(
        "DELETE FROM grade_history USING enrollments e "
        "WHERE grade_history.enrollment_id = e.id AND e.course_id = %s "
        "AND grade_history.assessment = %s AND grade_history.assessed_on = %s "
        "RETURNING grade_history.enrollment_id", (course_id, assessment, assessed_on)).fetchall()
    if rows:
        db.execute("""
            UPDATE enrollments SET grade = NULL
            WHERE course_id = %s AND NOT EXISTS (
                SELECT 1 FROM grade_history gh WHERE gh.enrollment_id = enrollments.id)
              AND id = ANY(%s)
        """, (course_id, [r["enrollment_id"] for r in rows]))
        recalculate_course_grades(db, course_id)
    return len(rows)


def course_assessment_averages(db, course_id):
    """Class average per assessment, to compare one student against the class."""
    return db.execute("""
        SELECT gh.assessed_on,
               AVG(gh.score * 100.0 / gh.max_score) AS average
        FROM grade_history gh JOIN enrollments e ON e.id = gh.enrollment_id
        WHERE e.course_id = %s GROUP BY gh.assessed_on ORDER BY gh.assessed_on
    """, (course_id,)).fetchall()

# ------------------------------------------------------------------- advisor

def student_overview(courses):
    """Headline numbers across all courses of one student (rows of student_courses)."""
    return {
        "course_count": len(courses),
        "avg_grade": average([c["grade"] for c in courses]),
        "attendance": overall_attendance([c["att"] for c in courses]),
        "needs_support": sum(1 for c in courses
                             if c["band"][0] in ("support", "medium", "critical", "retake")),
        "attendance_flags": sum(1 for c in courses
                                if c["att"]["status"] in ("warning", "exceeded")),
    }


def advisor_students(db, advisor_id):
    """Students assigned to this advisor, each with an overview (Story 7)."""
    students = db.execute(
        "SELECT id, name, email FROM users WHERE advisor_id = %s AND role = 'Student' "
        "ORDER BY name", (advisor_id,)).fetchall()
    result = []
    for s in students:
        item = dict(s)
        insights = student_insights(db, s["id"])      # grade, attendance, trend and risk
        item["courses"] = sorted(insights, key=lambda c: c["course_name"])
        item["overview"] = student_overview(item["courses"])
        item["risk"] = student_risk_summary(insights)  # overall risk (story 15)
        result.append(item)
    return result


def advisor_student(db, advisor_id, student_id):
    """One assigned student, or None when not assigned to this advisor."""
    for s in advisor_students(db, advisor_id):
        if s["id"] == student_id:
            return s
    return None

# ------------------------------------------------- attention and risk (Iteration 4)

RISK_LABELS = {"high": "High risk", "medium": "Medium risk", "low": "Low risk",
               "none": "Cannot be calculated"}
RISK_ORDER = {"high": 3, "medium": 2, "low": 1, "none": 0}


def _factor_state(points, unavailable=False):
    """Colour/state of one risk factor: high, medium, ok, or none (no data)."""
    cfg = current_app.config
    if unavailable:
        return "none"
    if points >= cfg["RISK_HIGH_AT"]:
        return "high"
    return "medium" if points > 0 else "ok"


def risk_factors(course):
    """The three indicators behind a course's risk, each with points and its source data.

    Used by course_risk() (levels, stories 10-15) and by the advisor's Risk factors page
    (story 16). Each factor: key, name, points, max_points, state (high/medium/ok/none),
    value (the measured data), detail (what the rule says) and reason (None when the
    factor adds no points).
    """
    cfg = current_app.config
    pts = cfg["RISK_POINTS"]
    grade, att, trend = course["grade"], course["att"], course["trend"]
    limit = cfg["ABSENCE_LIMIT_PCT"]

    # --- grade
    if grade is None:
        g = dict(points=0, unavailable=True, value="Not posted",
                 detail="No grade has been posted yet, so the grade cannot be judged.", reason=None)
    elif grade < cfg["GRADE_CRITICAL"]:
        g = dict(points=pts["grade_critical"], value=f"{grade:.0f}%",
                 detail=f"Critical: below {cfg['GRADE_CRITICAL']}%.",
                 reason=f"Grade {grade:.0f}% is critical (below {cfg['GRADE_CRITICAL']}%)")
    elif grade < cfg["GRADE_SUPPORT"]:
        g = dict(points=pts["grade_medium"], value=f"{grade:.0f}%",
                 detail=f"Medium: {cfg['GRADE_CRITICAL']}% to {cfg['GRADE_SUPPORT'] - 1}%.",
                 reason=f"Grade {grade:.0f}% is medium ({cfg['GRADE_CRITICAL']}% to {cfg['GRADE_SUPPORT'] - 1}%)")
    elif grade < cfg["GRADE_ON_TRACK"]:
        g = dict(points=pts["grade_support"], value=f"{grade:.0f}%",
                 detail=f"Needs support: below the {cfg['GRADE_ON_TRACK']}% on-track level.",
                 reason=f"Grade {grade:.0f}% is below the {cfg['GRADE_ON_TRACK']}% on-track level")
    else:
        g = dict(points=0, value=f"{grade:.0f}%",
                 detail=f"On track ({cfg['GRADE_ON_TRACK']}% or above).", reason=None)

    # --- attendance (share of the whole semester, see attendance_stats)
    if not att["held"]:
        a = dict(points=0, unavailable=True, value="No records",
                 detail="No attendance has been recorded yet.", reason=None)
    else:
        value = f"{att['absent']} of {att['total']} classes absent ({att['absence_pct']:.0f}%)"
        if att["status"] == "exceeded":
            a = dict(points=pts["absence_exceeded"], value=value,
                     detail=f"Over the {limit}% limit ({att['allowed']} absences allowed): retake.",
                     reason=f"Absences at {att['absence_pct']:.0f}% require a retake "
                            f"(more than the {limit}% limit)")
        elif att["status"] == "warning":
            a = dict(points=pts["absence_warning"], value=value,
                     detail=f"Close to the {limit}% limit; {att['can_miss']} more absence"
                            f"{'s' if att['can_miss'] != 1 else ''} allowed.",
                     reason=f"Absences at {att['absence_pct']:.0f}% are close to the {limit}% limit")
        elif att["absent"] > 0:
            a = dict(points=pts["absence_some"], value=value,
                     detail=f"Some absences, below {cfg['ABSENCE_WARNING_PCT']}%; "
                            f"{att['can_miss']} more absences allowed.",
                     reason=(f"Absences at {att['absence_pct']:.0f}% (below the {cfg['ABSENCE_WARNING_PCT']}% warning level)"
                             if pts["absence_some"] else None))
        else:
            a = dict(points=0, value=value,
                     detail=f"No absences; {att['can_miss']} absences allowed.", reason=None)

    # --- trend
    if trend["status"] == "none":
        t = dict(points=0, unavailable=True, value=f"{trend['count']} result{'s' if trend['count'] != 1 else ''}",
                 detail=f"Not enough results (at least {cfg['TREND_MIN_RESULTS']} are needed).", reason=None)
    else:
        value = f"{trend['early']:.0f}% to {trend['recent']:.0f}% ({trend['change']:+.0f} pts)"
        drop = cfg["TREND_RISK_DROP"]
        if trend["status"] == "down" and trend["change"] <= -drop:
            t = dict(points=pts["trend_declining"], value=value,
                     detail=f"Results are declining by {drop} points or more.",
                     reason=f"Results are declining ({trend['change']:+.0f} pts)")
        elif trend["status"] == "down":
            t = dict(points=0, value=value,
                     detail=f"Results are declining, but by less than {drop} points (no risk points).",
                     reason=None)
        else:
            t = dict(points=0, value=value, detail=f"Results are {trend['label'].lower()}.", reason=None)

    factors = []
    for key, name, raw, top in (("grade", "Grade", g, pts["grade_critical"]),
                                ("attendance", "Attendance", a, pts["absence_exceeded"]),
                                ("trend", "Performance trend", t, pts["trend_declining"])):
        unavailable = raw.pop("unavailable", False)
        factors.append({"key": key, "name": name, "max_points": top,
                        "state": _factor_state(raw["points"], unavailable), **raw})
    return factors


def course_risk(course):
    """Risk of one course from grade, attendance and trend (stories 10 and 12).

    `course` is a row of student_trends (it has grade, att and trend). Every indicator that
    applies adds the points set in config.RISK_POINTS and a plain-language reason. A course
    with no grade and no warning sign cannot be rated, so its risk is "cannot be calculated".
    """
    cfg = current_app.config
    factors = risk_factors(course)
    points = sum(f["points"] for f in factors)
    reasons = [f["reason"] for f in factors if f["reason"]]

    # With no grade and no warning sign there is nothing to judge the course by, so it is
    # not called "low risk" (it would wrongly read as "going well").
    known = points > 0 or course["grade"] is not None
    if not known:
        level = "none"
    elif points >= cfg["RISK_HIGH_AT"]:
        level = "high"
    elif points >= cfg["RISK_MEDIUM_AT"]:
        level = "medium"
    else:
        level = "low"
    return {"level": level, "label": RISK_LABELS[level], "points": points,
            "reasons": reasons, "factors": factors}


def course_at_risk(students):
    """Students of one course who are at risk (story 13).

    `students` is the list returned by course_students(). A student is at risk in the course
    when the course risk (same rules as stories 10 and 12) is Medium or High. Highest risk
    first. Students with no grade and no warning sign cannot be rated; they are counted
    separately instead of being called safe.
    """
    rows, unrated = [], 0
    for s in students:
        risk = course_risk(s)
        if risk["level"] == "none":
            unrated += 1
        elif risk["level"] in ("medium", "high"):
            rows.append({**s, "risk": risk})
    rows.sort(key=lambda s: (-RISK_ORDER[s["risk"]["level"]], -s["risk"]["points"], s["name"]))
    return {
        "rows": rows,
        "total": len(students),
        "high": sum(1 for s in rows if s["risk"]["level"] == "high"),
        "medium": sum(1 for s in rows if s["risk"]["level"] == "medium"),
        "unrated": unrated,
    }


def course_over_threshold(students):
    """Students whose absences exceed the configured limit in one course (story 14).

    The threshold is config.ABSENCE_LIMIT_PCT. Same integer rule as attendance_stats(): a
    student exactly at the limit is NOT listed, one absence more is. Most absent first.
    """
    limit = current_app.config["ABSENCE_LIMIT_PCT"]
    rows = []
    for s in students:
        att = s["att"]
        if att["status"] != "exceeded":
            continue
        allowed = att["allowed"]                      # absences allowed before retake
        rows.append({**s, "allowed": allowed, "extra": att["absent"] - allowed})
    rows.sort(key=lambda s: (-s["att"]["absence_pct"], s["name"]))
    return {
        "rows": rows,
        "total": len(students),
        "limit": limit,
        "close": sum(1 for s in students if s["att"]["status"] == "warning"),
        "no_records": sum(1 for s in students if not s["att"]["held"]),
    }


def student_insights(db, student_id):
    """Every enrolled course with grade, attendance, trend and risk, highest risk first."""
    courses = student_trends(db, student_id)
    for c in courses:
        c["risk"] = course_risk(c)
    courses.sort(key=lambda c: (-RISK_ORDER[c["risk"]["level"]], -c["risk"]["points"],
                                c["course_name"]))
    return courses


def student_risk_summary(courses):
    """Overall academic risk of a student = the highest risk among their courses."""
    counts = {level: 0 for level in RISK_LABELS}
    for c in courses:
        counts[c["risk"]["level"]] += 1
    level = max((c["risk"]["level"] for c in courses), key=RISK_ORDER.get, default="none")
    return {"level": level, "label": RISK_LABELS[level], "counts": counts,
            "course_count": len(courses)}


def class_averages(db, course_ids):
    """{course_id: class average grade} for the given courses."""
    if not course_ids:
        return {}
    rows = db.execute(
        "SELECT course_id, AVG(grade) AS average FROM enrollments "
        "WHERE course_id = ANY(%s) AND grade IS NOT NULL GROUP BY course_id",
        (list(course_ids),)).fetchall()
    return {r["course_id"]: float(r["average"]) for r in rows}


def advisor_comparison(db, advisor_id, student_id):
    """One assigned student's courses compared side by side (story 11), or None.

    None means the student does not exist or is not assigned to this advisor.
    """
    student = db.execute(
        "SELECT id, name, email FROM users "
        "WHERE id = %s AND advisor_id = %s AND role = 'Student'",
        (student_id, advisor_id)).fetchone()
    if student is None:
        return None
    courses = student_insights(db, student_id)
    averages = class_averages(db, [c["course_id"] for c in courses])
    for c in courses:
        c["class_avg"] = averages.get(c["course_id"])
        c["vs_class"] = None if c["grade"] is None or c["class_avg"] is None \
            else c["grade"] - c["class_avg"]
    graded = sorted((c for c in courses if c["grade"] is not None),
                    key=lambda c: (-c["grade"], c["course_name"]))
    ungraded = [c for c in courses if c["grade"] is None]
    return {
        "student": dict(student),
        "ranked": graded + ungraded,                 # best grade first, ungraded last
        "graded_count": len(graded),
        "comparable": len(graded) >= 2,
        "avg_grade": average([c["grade"] for c in graded]),
        "strongest": graded[0] if graded else None,
        "weakest": graded[-1] if len(graded) > 1 else None,
        "gap": graded[0]["grade"] - graded[-1]["grade"] if len(graded) > 1 else None,
        "stronger": [c for c in graded if c["risk"]["level"] == "low"],
        "attention": [c for c in courses if c["risk"]["level"] in ("medium", "high")],
        "unknown": [c for c in courses if c["risk"]["level"] == "none"],
    }

# ------------------------------------------- risk factors (Sprint 6, stories 15-16)

def advisor_student_risk(db, advisor_id, student_id):
    """Overall risk and the factors behind it for one assigned student, or None.

    None means the student does not exist or is not assigned to this advisor. `contributing`
    lists every factor that adds points, biggest first; `unavailable` lists indicators that
    cannot be judged because the data is missing (no grade, no attendance, too few results).
    """
    student = db.execute(
        "SELECT id, name, email FROM users "
        "WHERE id = %s AND advisor_id = %s AND role = 'Student'",
        (student_id, advisor_id)).fetchone()
    if student is None:
        return None
    courses = student_insights(db, student_id)
    summary = student_risk_summary(courses)
    contributing, unavailable = [], []
    for c in courses:
        for f in c["risk"]["factors"]:
            row = {**f, "course_id": c["course_id"], "course_name": c["course_name"],
                   "course_code": c["course_code"]}
            if f["points"] > 0:
                contributing.append(row)
            elif f["state"] == "none":
                unavailable.append(row)
    contributing.sort(key=lambda f: (-f["points"], f["course_name"], f["name"]))
    totals = {}
    for f in contributing:
        totals[f["name"]] = totals.get(f["name"], 0) + f["points"]
    return {
        "student": dict(student),
        "courses": courses,
        "summary": summary,
        "contributing": contributing,
        "unavailable": unavailable,
        "factor_totals": sorted(totals.items(), key=lambda kv: -kv[1]),
        "total_points": sum(totals.values()),
        "rated": sum(1 for c in courses if c["risk"]["level"] != "none"),
    }

# ----------------------------------------- warnings and alerts (stories 17, 18)

def student_warning_conditions(courses):
    """Warnings a student should currently have: {(course_id, code): details} (story 17).

    `courses` is student_insights(). The rules come from config.STUDENT_WARNINGS; a course
    with no grade and no attendance records produces nothing (no misleading warning).
    """
    cfg = current_app.config
    on = cfg["STUDENT_WARNINGS"]
    limit = cfg["ABSENCE_LIMIT_PCT"]
    found = {}
    for c in courses:
        name, att, grade = c["course_name"], c["att"], c["grade"]
        if "grade_critical" in on and grade is not None and grade < cfg["GRADE_CRITICAL"]:
            found[(c["course_id"], "grade_critical")] = {
                "severity": "critical", "title": f"Critical grade in {name}",
                "message": f"Your grade is {grade:.0f}%, below the {cfg['GRADE_CRITICAL']}% level. "
                           "Ask your instructor for support and plan how to recover."}
        if att["held"]:
            if att["status"] == "exceeded" and "absence_exceeded" in on:
                found[(c["course_id"], "absence_exceeded")] = {
                    "severity": "critical", "title": f"Absence limit exceeded in {name}",
                    "message": f"You have missed {att['absent']} of {att['total']} semester classes "
                               f"({att['absence_pct']:.0f}%), above the {limit}% limit. "
                               "You must retake this course. Contact your instructor or advisor now."}
            elif att["status"] == "warning" and "absence_warning" in on:
                left = att["can_miss"]
                found[(c["course_id"], "absence_warning")] = {
                    "severity": "warning", "title": f"Close to the absence limit in {name}",
                    "message": f"You have missed {att['absent']} of {att['total']} semester classes "
                               f"({att['absence_pct']:.0f}%). "
                               + (f"You can miss {left} more class{'es' if left != 1 else ''}; "
                                  "the next one after that means a retake."
                                  if left else "One more absence means a retake.")}
    return found


def advisor_alert_conditions(students):
    """High-risk alerts an advisor should currently have: {(student_id, None, code): details}.

    `students` is advisor_students(). A student triggers an alert when their overall risk
    level is in config.ADVISOR_ALERT_LEVELS (story 18).
    """
    levels = current_app.config["ADVISOR_ALERT_LEVELS"]
    found = {}
    for st in students:
        if st["risk"]["level"] not in levels:
            continue
        hot = [c for c in st["courses"] if c["risk"]["level"] in levels]
        parts = [f"{c['course_code']} ({'; '.join(c['risk']['reasons'])})" for c in hot]
        found[(st["id"], None, "high_risk")] = {
            "severity": "critical", "student_name": st["name"],
            "title": f"{st['name']} is at high risk",
            "message": f"High risk in {len(hot)} of {len(st['courses'])} course"
                       f"{'s' if len(st['courses']) != 1 else ''}: " + ", ".join(parts) + "."}
    return found


def _apply_alerts(db, recipient_id, kind, desired):
    """Make the stored alerts of one kind match `desired` ({(student, course, code): data}).

    New conditions create an unread alert, conditions that still hold keep their read state
    (text is refreshed), conditions that no longer hold are marked resolved (kept as history).
    """
    rows = db.execute(
        "SELECT id, student_id, course_id, code FROM alerts "
        "WHERE recipient_id = %s AND kind = %s AND resolved_at IS NULL",
        (recipient_id, kind)).fetchall()
    active = {(r["student_id"], r["course_id"], r["code"]): r["id"] for r in rows}
    for (student_id, course_id, code), d in desired.items():
        if (student_id, course_id, code) in active:
            db.execute("UPDATE alerts SET severity = %s, title = %s, message = %s WHERE id = %s",
                       (d["severity"], d["title"], d["message"],
                        active[(student_id, course_id, code)]))
        else:
            db.execute(
                "INSERT INTO alerts(recipient_id, kind, severity, student_id, course_id, code,"
                " title, message) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (recipient_id, kind, d["severity"], student_id, course_id, code,
                 d["title"], d["message"]))
    for key, alert_id in active.items():
        if key not in desired:
            db.execute("UPDATE alerts SET resolved_at = now() WHERE id = %s", (alert_id,))


def sync_alerts(db, user_id, role):
    """Re-evaluate the alert rules for one user (called when they open a page).

    Students get performance warnings, advisors get high-risk student alerts; other roles
    have none. Nothing is created when no rule matches.
    """
    if role == "Student":
        desired = {(user_id, course_id, code): d for (course_id, code), d
                   in student_warning_conditions(student_insights(db, user_id)).items()}
        _apply_alerts(db, user_id, "performance_warning", desired)
    elif role == "Academic Advisor":
        _apply_alerts(db, user_id, "high_risk_student",
                      advisor_alert_conditions(advisor_students(db, user_id)))


def unread_alert_count(db, user_id):
    return db.execute(
        "SELECT COUNT(*) AS n FROM alerts "
        "WHERE recipient_id = %s AND read_at IS NULL AND resolved_at IS NULL",
        (user_id,)).fetchone()["n"]


def alerts_for(db, user_id, kind):
    """{'active': [...], 'history': [...]} for one user. Active: critical and unread first."""
    base = """
        SELECT a.*, c.course_code, c.course_name, u.name AS student_name
        FROM alerts a
        LEFT JOIN courses c ON c.id = a.course_id
        JOIN users u ON u.id = a.student_id
        WHERE a.recipient_id = %s AND a.kind = %s AND a.resolved_at {cond}
    """
    active = db.execute(
        base.format(cond="IS NULL") + " ORDER BY (a.severity = 'critical') DESC,"
        " (a.read_at IS NULL) DESC, a.created_at DESC, a.id DESC", (user_id, kind)).fetchall()
    history = db.execute(
        base.format(cond="IS NOT NULL") + " ORDER BY a.resolved_at DESC, a.id DESC LIMIT %s",
        (user_id, kind, current_app.config["ALERT_HISTORY_LIMIT"])).fetchall()
    return {"active": active, "history": history,
            "unread": sum(1 for a in active if a["read_at"] is None)}


def mark_alerts_read(db, user_id, alert_id=None):
    """Mark one alert (or all active ones) of this user as read."""
    db.execute(
        "UPDATE alerts SET read_at = now() WHERE recipient_id = %s AND read_at IS NULL "
        "AND resolved_at IS NULL AND (%s::int IS NULL OR id = %s)",
        (user_id, alert_id, alert_id))

# ------------------------------------------- messages to students (story 19)

def message_template(course, student, reason):
    """Suggested subject/body/category for the message form (the instructor can edit it).

    reason: 'attendance', 'grade' or 'support'. Unknown reasons give an empty form.
    """
    cfg = current_app.config
    name = student["name"].split()[0]
    att, grade = student["att"], student["grade"]
    if reason == "attendance" and att["held"]:
        return {"category": "warning",
                "subject": f"Attendance concern in {course['course_name']}",
                "body": f"Dear {name}, you have missed {att['absent']} of {att['total']} semester "
                        f"classes in {course['course_name']} ({att['absence_pct']:.0f}%). "
                        f"More than {cfg['ABSENCE_LIMIT_PCT']}% means a retake. Please contact me "
                        "as soon as possible."}
    if reason == "grade" and grade is not None:
        return {"category": "warning",
                "subject": f"Your grade in {course['course_name']}",
                "body": f"Dear {name}, your current grade in {course['course_name']} is "
                        f"{grade:.0f}%. I would like to help you improve it. Please come to my "
                        "office hours or reply to this message."}
    if reason == "support":
        return {"category": "support",
                "subject": f"Support in {course['course_name']}",
                "body": f"Dear {name}, I noticed you may need some extra help in "
                        f"{course['course_name']}. Please let me know how I can support you."}
    return {"category": "warning", "subject": "", "body": ""}


def validate_message(form):
    """Check the message form. Returns (errors, cleaned values)."""
    cfg = current_app.config
    category = form.get("category", "")
    subject = form.get("subject", "").strip()
    body = form.get("body", "").strip()
    errors = []
    if category not in cfg["MESSAGE_CATEGORIES"]:
        errors.append("Choose the type of message: warning or support message.")
    if not subject:
        errors.append("Enter a subject.")
    elif len(subject) > cfg["MESSAGE_SUBJECT_MAX"]:
        errors.append(f"The subject can have at most {cfg['MESSAGE_SUBJECT_MAX']} characters.")
    if len(body) < cfg["MESSAGE_BODY_MIN"]:
        errors.append(f"Write a message of at least {cfg['MESSAGE_BODY_MIN']} characters.")
    elif len(body) > cfg["MESSAGE_BODY_MAX"]:
        errors.append(f"The message can have at most {cfg['MESSAGE_BODY_MAX']} characters.")
    return errors, {"category": category, "subject": subject, "body": body}


def send_message(db, sender_id, student_id, course_id, category, subject, body):
    """Deliver a message to a student's inbox. Returns (delivered, failure_reason).

    Every attempt is stored. 'delivered' is only written when the message really reached the
    inbox; if the messaging service is off or the save fails, the attempt is stored as
    'failed' with the reason and the student never sees it (story 19, scenario 2).
    """
    reason = None
    if not current_app.config["MESSAGING_ENABLED"]:
        reason = "The messaging service is not available right now."
    else:
        try:
            db.execute("SAVEPOINT send_message")
            db.execute(
                "INSERT INTO messages(sender_id, recipient_id, course_id, category, subject, body,"
                " status, delivered_at) VALUES (%s,%s,%s,%s,%s,%s,'delivered', now())",
                (sender_id, student_id, course_id, category, subject, body))
            db.execute("RELEASE SAVEPOINT send_message")
            return True, None
        except psycopg2.Error:
            db.execute("ROLLBACK TO SAVEPOINT send_message")
            reason = "The message could not be saved to the student's inbox."
    try:
        db.execute("SAVEPOINT log_failure")
        db.execute(
            "INSERT INTO messages(sender_id, recipient_id, course_id, category, subject, body,"
            " status, failure_reason) VALUES (%s,%s,%s,%s,%s,%s,'failed',%s)",
            (sender_id, student_id, course_id, category, subject, body, reason))
        db.execute("RELEASE SAVEPOINT log_failure")
    except psycopg2.Error:
        db.execute("ROLLBACK TO SAVEPOINT log_failure")    # the failure is still reported
    return False, reason


def sent_messages(db, instructor_id, course_id):
    """Messages this instructor sent to students of one course, newest first."""
    return db.execute("""
        SELECT m.*, u.name AS student_name
        FROM messages m JOIN users u ON u.id = m.recipient_id
        WHERE m.sender_id = %s AND m.course_id = %s
        ORDER BY m.created_at DESC, m.id DESC
    """, (instructor_id, course_id)).fetchall()


def student_messages(db, student_id):
    """Delivered messages in a student's inbox, unread first. Failed ones are never shown.

    Missed-class messages (category 'absence') also carry the topic of that class and its
    materials as they are now, so topics added by the instructor later still show up.
    """
    rows = db.execute("""
        SELECT m.*, s.name AS sender_name, c.course_code, c.course_name,
               cs.week, cs.session_date, t.id AS topic_id, t.title AS topic_title,
               t.description AS topic_description
        FROM messages m
        LEFT JOIN users s ON s.id = m.sender_id
        LEFT JOIN courses c ON c.id = m.course_id
        LEFT JOIN class_sessions cs ON cs.id = m.session_id
        LEFT JOIN course_topics t ON t.course_id = cs.course_id AND t.week = cs.week
        WHERE m.recipient_id = %s AND m.status = 'delivered'
        ORDER BY (m.read_at IS NULL) DESC, m.delivered_at DESC, m.id DESC
    """, (student_id,)).fetchall()
    materials = materials_by_topic(db, [r["topic_id"] for r in rows if r["topic_id"]])
    result = []
    for r in rows:
        item = dict(r)
        item["materials"] = materials.get(r["topic_id"], [])
        result.append(item)
    return result


def unread_message_count(db, user_id):
    return db.execute(
        "SELECT COUNT(*) AS n FROM messages "
        "WHERE recipient_id = %s AND status = 'delivered' AND read_at IS NULL",
        (user_id,)).fetchone()["n"]


def mark_messages_read(db, user_id, message_id=None):
    db.execute(
        "UPDATE messages SET read_at = now() WHERE recipient_id = %s AND status = 'delivered' "
        "AND read_at IS NULL AND (%s::int IS NULL OR id = %s)", (user_id, message_id, message_id))

# ------------------------------------------- support history (story 20)

def support_actions_for(db, student_id):
    """The support actions recorded for one student, newest first."""
    return db.execute("""
        SELECT sa.*, a.name AS advisor_name
        FROM support_actions sa LEFT JOIN users a ON a.id = sa.advisor_id
        WHERE sa.student_id = %s
        ORDER BY sa.action_date DESC, sa.id DESC
    """, (student_id,)).fetchall()


def validate_support_action(form):
    """Check the support-action form (story 20, scenario 2). Returns (errors, cleaned)."""
    cfg = current_app.config
    action_type = form.get("action_type", "")
    action_date = form.get("action_date", "").strip()
    details = form.get("details", "").strip()
    follow_up = form.get("follow_up", "").strip()
    errors = []
    if action_type not in cfg["SUPPORT_ACTION_TYPES"]:
        errors.append("Choose the type of support provided.")
    try:
        parsed = date.fromisoformat(action_date)
        if parsed.isoformat() != action_date:
            raise ValueError
        if parsed > date.today():
            errors.append("The date of the support action cannot be in the future.")
    except ValueError:
        errors.append("Enter the date when the support was provided.")
    if len(details) < cfg["SUPPORT_DETAILS_MIN"]:
        errors.append(f"Describe the support provided (at least {cfg['SUPPORT_DETAILS_MIN']} characters).")
    elif len(details) > cfg["SUPPORT_DETAILS_MAX"]:
        errors.append(f"The details can have at most {cfg['SUPPORT_DETAILS_MAX']} characters.")
    if len(follow_up) > cfg["SUPPORT_FOLLOWUP_MAX"]:
        errors.append(f"The follow-up note can have at most {cfg['SUPPORT_FOLLOWUP_MAX']} characters.")
    return errors, {"action_type": action_type, "action_date": action_date,
                    "details": details, "follow_up": follow_up}


def add_support_action(db, advisor_id, student_id, values):
    db.execute(
        "INSERT INTO support_actions(student_id, advisor_id, action_type, action_date, details,"
        " follow_up) VALUES (%s,%s,%s,%s,%s,%s)",
        (student_id, advisor_id, values["action_type"], values["action_date"],
         values["details"], values["follow_up"] or None))

# ------------------------------------------- student report (story 21)

def advisor_report(db, advisor_id, student_id):
    """Everything the advisor's performance report needs for one assigned student, or None.

    Nothing is invented for missing data: grades that are not posted stay "not available",
    averages use only the courses that have data, and `missing` lists every gap so the
    report can show it (story 21, scenario 2). `ready` is False when the student has no
    enrolled course at all: there is nothing to report on, so no report is produced.
    """
    student = db.execute(
        "SELECT id, name, email FROM users "
        "WHERE id = %s AND advisor_id = %s AND role = 'Student'",
        (student_id, advisor_id)).fetchone()
    if student is None:
        return None
    advisor = db.execute("SELECT name FROM users WHERE id = %s", (advisor_id,)).fetchone()
    courses = student_insights(db, student_id)
    courses.sort(key=lambda c: c["course_name"])
    support = support_actions_for(db, student_id)
    messages = db.execute("""
        SELECT m.category, m.subject, m.delivered_at, c.course_code, s.name AS sender_name
        FROM messages m LEFT JOIN courses c ON c.id = m.course_id
        LEFT JOIN users s ON s.id = m.sender_id
        WHERE m.recipient_id = %s AND m.status = 'delivered'
        ORDER BY m.delivered_at DESC, m.id DESC""", (student_id,)).fetchall()

    missing = []
    for c in courses:
        if c["grade"] is None:
            missing.append({"source": "Grades", "course": c["course_name"],
                            "text": "No grade has been posted yet."})
        if not c["att"]["held"]:
            missing.append({"source": "Attendance", "course": c["course_name"],
                            "text": "No attendance has been recorded yet."})
        if c["trend"]["status"] == "none":
            missing.append({"source": "Trends", "course": c["course_name"],
                            "text": f"Only {c['trend']['count']} assessment result"
                                    f"{'s' if c['trend']['count'] != 1 else ''}; at least "
                                    f"{current_app.config['TREND_MIN_RESULTS']} are needed for a trend."})
        if c["risk"]["level"] == "none":
            missing.append({"source": "Risk", "course": c["course_name"],
                            "text": "Risk cannot be calculated: no grade and no warning sign."})
    if not support:
        missing.append({"source": "Support history", "course": None,
                        "text": "No support action has been recorded for this student."})

    graded = [c for c in courses if c["grade"] is not None]
    return {
        "student": dict(student),
        "advisor_name": advisor["name"] if advisor else "",
        "generated_at": datetime.now(),
        "courses": courses,
        "overview": student_overview(courses),
        "graded_count": len(graded),
        "risk": student_risk_summary(courses),
        "factors": [dict(f, course_name=c["course_name"]) for c in courses
                    for f in c["risk"]["factors"] if f["points"] > 0],
        "support": support,
        "messages": messages,
        "missing": missing,
        "ready": bool(courses),
    }

# --------------------------------------------------------------------- admin

ROLES = ("Student", "Instructor", "Academic Advisor")      # roles the Admin can create


def admin_counts(db):
    """Numbers shown on the admin tabs."""
    rows = db.execute("SELECT role, COUNT(*) AS n FROM users GROUP BY role").fetchall()
    by_role = {r["role"]: r["n"] for r in rows}
    return {
        "users": sum(by_role.values()),
        "courses": db.execute("SELECT COUNT(*) AS n FROM courses").fetchone()["n"],
        "enrollments": db.execute("SELECT COUNT(*) AS n FROM enrollments").fetchone()["n"],
        "students": by_role.get("Student", 0),
    }


def users_by_role(db, role):
    return db.execute("SELECT id, name, email FROM users WHERE role = %s ORDER BY name",
                      (role,)).fetchall()


def admin_users(db, role=None):
    """All users (optionally one role) with what each is linked to."""
    return db.execute("""
        SELECT u.id, u.name, u.email, u.role, u.advisor_id, a.name AS advisor_name,
               (SELECT COUNT(*) FROM courses c WHERE c.instructor_id = u.id) AS course_count,
               (SELECT COUNT(*) FROM enrollments e WHERE e.student_id = u.id) AS enrolled_count,
               (SELECT COUNT(*) FROM users s WHERE s.advisor_id = u.id) AS advisee_count
        FROM users u LEFT JOIN users a ON a.id = u.advisor_id
        WHERE (%(role)s IS NULL OR u.role = %(role)s)
        ORDER BY CASE u.role WHEN 'Admin' THEN 0 WHEN 'Instructor' THEN 1
                             WHEN 'Academic Advisor' THEN 2 ELSE 3 END, u.name
    """, {"role": role}).fetchall()


def get_user(db, user_id):
    return db.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone()


def email_taken(db, email, except_id=None):
    row = db.execute("SELECT id FROM users WHERE lower(email) = lower(%s)", (email,)).fetchone()
    return row is not None and row["id"] != except_id


def admin_courses(db):
    return db.execute("""
        SELECT c.id, c.course_code, c.course_name, c.instructor_id, u.name AS instructor,
               (SELECT COUNT(*) FROM enrollments e WHERE e.course_id = c.id) AS enrolled
        FROM courses c LEFT JOIN users u ON u.id = c.instructor_id
        ORDER BY c.course_code
    """).fetchall()


def get_course(db, course_id):
    return db.execute("SELECT * FROM courses WHERE id = %s", (course_id,)).fetchone()


def course_code_taken(db, code, except_id=None):
    row = db.execute("SELECT id FROM courses WHERE lower(course_code) = lower(%s)",
                     (code,)).fetchone()
    return row is not None and row["id"] != except_id


def admin_enrollments(db, course_id=None):
    return db.execute("""
        SELECT e.id, e.grade, u.name AS student, u.email, c.course_code, c.course_name,
               (SELECT COUNT(*) FROM attendance_records ar
                  JOIN class_sessions cs ON cs.id = ar.session_id
                 WHERE cs.course_id = e.course_id AND ar.student_id = e.student_id) AS att_records
        FROM enrollments e
        JOIN users u ON u.id = e.student_id
        JOIN courses c ON c.id = e.course_id
        WHERE (%(course)s IS NULL OR e.course_id = %(course)s)
        ORDER BY c.course_code, u.name
    """, {"course": course_id}).fetchall()


def get_enrollment(db, enrollment_id):
    return db.execute("""
        SELECT e.id, e.student_id, e.course_id, e.grade, u.name AS student,
               c.course_code, c.course_name
        FROM enrollments e JOIN users u ON u.id = e.student_id
        JOIN courses c ON c.id = e.course_id WHERE e.id = %s
    """, (enrollment_id,)).fetchone()


def advisor_assignments(db):
    """Every student with the advisor they are linked to (unassigned first)."""
    return db.execute("""
        SELECT s.id, s.name, s.email, s.advisor_id, a.name AS advisor
        FROM users s LEFT JOIN users a ON a.id = s.advisor_id
        WHERE s.role = 'Student'
        ORDER BY (s.advisor_id IS NOT NULL), s.name
    """).fetchall()

# What a permanent delete would remove, shown on the confirmation page.

def _count(db, sql, params):
    return db.execute(sql, params).fetchone()["n"]


def enrollment_impact(db, student_id, course_id, grade):
    held = _count(db, """SELECT COUNT(*) AS n FROM attendance_records ar
        JOIN class_sessions cs ON cs.id = ar.session_id
        WHERE cs.course_id = %s AND ar.student_id = %s""", (course_id, student_id))
    results = _count(db, """SELECT COUNT(*) AS n FROM grade_history gh
        JOIN enrollments e ON e.id = gh.enrollment_id
        WHERE e.course_id = %s AND e.student_id = %s""", (course_id, student_id))
    items = []
    if grade is not None:
        items.append(f"the posted grade ({grade:.0f}%)")
    if held:
        items.append(f"{held} attendance record{'s' if held != 1 else ''}")
    if results:
        items.append(f"{results} assessment result{'s' if results != 1 else ''}")
    return items


def user_delete_impact(db, user):
    """(blockers, items): blockers stop the delete, items are what it would remove."""
    uid = user["id"]
    if user["role"] == "Instructor":
        courses = db.execute(
            "SELECT id, course_code, course_name FROM courses WHERE instructor_id = %s "
            "ORDER BY course_code", (uid,)).fetchall()
        blockers = list(courses)
        msgs = _count(db, "SELECT COUNT(*) AS n FROM messages WHERE sender_id = %s", (uid,))
        return blockers, ([f"the sender name on {msgs} message{'s' if msgs != 1 else ''} "
                           "(the messages stay in the students' inboxes)"] if msgs and not blockers else [])
    if user["role"] == "Student":
        enrolled = _count(db, "SELECT COUNT(*) AS n FROM enrollments WHERE student_id = %s", (uid,))
        att = _count(db, "SELECT COUNT(*) AS n FROM attendance_records WHERE student_id = %s", (uid,))
        results = _count(db, """SELECT COUNT(*) AS n FROM grade_history gh
            JOIN enrollments e ON e.id = gh.enrollment_id WHERE e.student_id = %s""", (uid,))
        items = [f"{enrolled} course enrollment{'s' if enrolled != 1 else ''}",
                 f"{att} attendance record{'s' if att != 1 else ''}",
                 f"{results} assessment result{'s' if results != 1 else ''}"]
        msgs = _count(db, "SELECT COUNT(*) AS n FROM messages WHERE recipient_id = %s", (uid,))
        acts = _count(db, "SELECT COUNT(*) AS n FROM support_actions WHERE student_id = %s", (uid,))
        if msgs:
            items.append(f"{msgs} message{'s' if msgs != 1 else ''} from instructors")
        if acts:
            items.append(f"{acts} recorded support action{'s' if acts != 1 else ''}")
        return [], items
    if user["role"] == "Academic Advisor":
        n = _count(db, "SELECT COUNT(*) AS n FROM users WHERE advisor_id = %s", (uid,))
        acts = _count(db, "SELECT COUNT(*) AS n FROM support_actions WHERE advisor_id = %s", (uid,))
        items = []
        if n:
            items.append(f"the advisor link of {n} student{'s' if n != 1 else ''} "
                         "(they stay in the system without an advisor)")
        if acts:
            items.append(f"the author name on {acts} support action{'s' if acts != 1 else ''} "
                         "(the actions stay in the students' history)")
        return [], items
    return [], []


def course_delete_impact(db, course_id):
    enrolled = _count(db, "SELECT COUNT(*) AS n FROM enrollments WHERE course_id = %s", (course_id,))
    sessions = _count(db, "SELECT COUNT(*) AS n FROM class_sessions WHERE course_id = %s", (course_id,))
    att = _count(db, """SELECT COUNT(*) AS n FROM attendance_records ar
        JOIN class_sessions cs ON cs.id = ar.session_id WHERE cs.course_id = %s""", (course_id,))
    results = _count(db, """SELECT COUNT(*) AS n FROM grade_history gh
        JOIN enrollments e ON e.id = gh.enrollment_id WHERE e.course_id = %s""", (course_id,))
    return [f"{enrolled} student enrollment{'s' if enrolled != 1 else ''} (with their grades)",
            f"{sessions} class session{'s' if sessions != 1 else ''}",
            f"{att} attendance record{'s' if att != 1 else ''}",
            f"{results} assessment result{'s' if results != 1 else ''}"]


# ------------------------------------------- course topics and materials (Sprint 8)

def week_for_date(date_text):
    """Suggested week (1..SEMESTER_WEEKS) of a class date, counted from SEMESTER_START."""
    cfg = current_app.config
    try:
        days = (date.fromisoformat(date_text) - date.fromisoformat(cfg["SEMESTER_START"])).days
    except ValueError:
        return 1
    return max(1, min(cfg["SEMESTER_WEEKS"], days // 7 + 1))


def materials_by_topic(db, topic_ids):
    """{topic_id: [material rows]} for the given topics."""
    if not topic_ids:
        return {}
    rows = db.execute(
        "SELECT * FROM topic_materials WHERE topic_id = ANY(%s) ORDER BY id",
        (list(set(topic_ids)),)).fetchall()
    grouped = {}
    for r in rows:
        grouped.setdefault(r["topic_id"], []).append(dict(r))
    return grouped


def topic_plan(db, course_id):
    """The whole semester plan: one entry per week (topic is None when not planned yet)."""
    weeks = current_app.config["SEMESTER_WEEKS"]
    topics = {t["week"]: dict(t) for t in db.execute(
        "SELECT * FROM course_topics WHERE course_id = %s AND week <= %s",
        (course_id, weeks)).fetchall()}
    materials = materials_by_topic(db, [t["id"] for t in topics.values()])
    classes = {}
    for r in db.execute(
            "SELECT week, session_date FROM class_sessions WHERE course_id = %s "
            "ORDER BY session_date", (course_id,)).fetchall():
        classes.setdefault(r["week"], []).append(r["session_date"])
    plan = []
    for week in range(1, weeks + 1):
        topic = topics.get(week)
        plan.append({"week": week, "topic": topic,
                     "materials": materials.get(topic["id"], []) if topic else [],
                     "classes": classes.get(week, [])})
    return plan


def week_ready(db, course_id, week):
    """True when the week has a topic with at least one material (needed before anyone can be
    marked absent, so the missed-class message always carries something to study)."""
    return db.execute(
        "SELECT 1 FROM course_topics t JOIN topic_materials m ON m.topic_id = t.id "
        "WHERE t.course_id = %s AND t.week = %s LIMIT 1", (course_id, week)).fetchone() is not None


def week_has_classes(db, course_id, week):
    """True when at least one class has already been recorded for the week."""
    return db.execute("SELECT 1 FROM class_sessions WHERE course_id = %s AND week = %s LIMIT 1",
                      (course_id, week)).fetchone() is not None


def material_count(db, topic_id):
    return db.execute("SELECT COUNT(*) AS n FROM topic_materials WHERE topic_id = %s",
                      (topic_id,)).fetchone()["n"]


def get_topic(db, course_id, week):
    topic = db.execute("SELECT * FROM course_topics WHERE course_id = %s AND week = %s",
                       (course_id, week)).fetchone()
    if topic is None:
        return None
    topic = dict(topic)
    topic["materials"] = materials_by_topic(db, [topic["id"]]).get(topic["id"], [])
    return topic


def validate_topic(form):
    """Check the topic form. Returns (errors, cleaned values)."""
    cfg = current_app.config
    title = form.get("title", "").strip()
    description = form.get("description", "").strip()
    errors = []
    if not title:
        errors.append("Enter the topic title.")
    elif len(title) > cfg["TOPIC_TITLE_MAX"]:
        errors.append(f"The title can have at most {cfg['TOPIC_TITLE_MAX']} characters.")
    if len(description) > cfg["TOPIC_DESCRIPTION_MAX"]:
        errors.append(f"The description can have at most {cfg['TOPIC_DESCRIPTION_MAX']} characters.")
    return errors, {"title": title, "description": description}


def save_topic(db, course_id, week, values):
    """Create or update the topic of a week. Returns the topic id."""
    return db.execute(
        "INSERT INTO course_topics(course_id, week, title, description) VALUES(%s,%s,%s,%s) "
        "ON CONFLICT (course_id, week) DO UPDATE SET title = EXCLUDED.title, "
        "description = EXCLUDED.description, updated_at = now() RETURNING id",
        (course_id, week, values["title"], values["description"] or None)).fetchone()["id"]


def delete_topic(db, course_id, week):
    """Remove a week's topic with its materials. Returns the stored file names to delete."""
    files = db.execute(
        "SELECT m.stored_name FROM topic_materials m JOIN course_topics t ON t.id = m.topic_id "
        "WHERE t.course_id = %s AND t.week = %s AND m.stored_name IS NOT NULL",
        (course_id, week)).fetchall()
    db.execute("DELETE FROM course_topics WHERE course_id = %s AND week = %s", (course_id, week))
    return [f["stored_name"] for f in files]


def clean_link(url):
    """A material link must be a full http(s) address. Returns the cleaned link or None."""
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme in ("http", "https") and parsed.netloc and " " not in url:
        return url
    return None


def add_material(db, topic_id, title, url=None, stored_name=None, original_name=None):
    db.execute(
        "INSERT INTO topic_materials(topic_id, title, url, stored_name, original_name) "
        "VALUES(%s,%s,%s,%s,%s)", (topic_id, title, url, stored_name, original_name))


def course_material(db, material_id):
    """A material with its course id (used for permission checks), or None."""
    return db.execute(
        "SELECT m.*, t.course_id, t.week FROM topic_materials m "
        "JOIN course_topics t ON t.id = m.topic_id WHERE m.id = %s", (material_id,)).fetchone()


def delete_material(db, material_id):
    db.execute("DELETE FROM topic_materials WHERE id = %s", (material_id,))


def notify_absences(db, instructor_id, course, session_id, session_date, week,
                    absent_ids, present_ids):
    """Tell absent students which topic they missed (Sprint 8).

    One message per student and class: saving the same class again never duplicates it. A
    student who is later corrected to "present" loses the unread message, because it would
    be wrong. Returns how many new messages were sent.
    """
    cfg = current_app.config
    if present_ids:
        db.execute("DELETE FROM messages WHERE category = 'absence' AND session_id = %s "
                   "AND recipient_id = ANY(%s) AND read_at IS NULL",
                   (session_id, list(present_ids)))
    if not cfg["NOTIFY_ABSENCE"] or not cfg["MESSAGING_ENABLED"] or not absent_ids:
        return 0
    topic = db.execute("SELECT title FROM course_topics WHERE course_id = %s AND week = %s",
                       (course["id"], week)).fetchone()
    day = date.fromisoformat(session_date).strftime("%a, %d %b")
    subject = f"Missed class: {course['course_name']}, week {week}"
    if topic:
        body = (f"You were marked absent from {course['course_name']} on {day} (week {week}). "
                f"Topic you missed: {topic['title']}. Study the materials below and ask your "
                "instructor if anything is unclear.")
    else:
        body = (f"You were marked absent from {course['course_name']} on {day} (week {week}). "
                "The topic for this week has not been published yet; it will appear here "
                "as soon as your instructor adds it.")
    sent = 0
    for student_id in absent_ids:
        row = db.execute(
            "INSERT INTO messages(sender_id, recipient_id, course_id, session_id, category, "
            "subject, body, status, delivered_at) VALUES (%s,%s,%s,%s,'absence',%s,%s,"
            "'delivered', now()) ON CONFLICT (recipient_id, session_id) WHERE category = 'absence' "
            "DO NOTHING RETURNING id",
            (instructor_id, student_id, course["id"], session_id, subject, body)).fetchone()
        sent += 1 if row else 0
    return sent


def student_topic_plan(db, student_id, course_id):
    """The plan with the weeks this student missed (absent in at least one class) flagged."""
    plan = topic_plan(db, course_id)
    missed = {r["week"] for r in db.execute(
        "SELECT DISTINCT cs.week FROM class_sessions cs "
        "JOIN attendance_records ar ON ar.session_id = cs.id "
        "WHERE cs.course_id = %s AND ar.student_id = %s AND ar.status = 'absent'",
        (course_id, student_id)).fetchall()}
    held = {r["week"] for r in db.execute(
        "SELECT DISTINCT week FROM class_sessions WHERE course_id = %s", (course_id,)).fetchall()}
    start = date.fromisoformat(current_app.config["SEMESTER_START"])
    today = date.today()
    for entry in plan:
        first = start + timedelta(weeks=entry["week"] - 1)
        entry["start"], entry["end"] = first, first + timedelta(days=6)
        entry["missed"] = entry["week"] in missed
        entry["held"] = entry["week"] in held
        entry["future"] = first > today          # the week has not started yet
        # one clear status per week: missed / attended / not recorded / upcoming
        entry["status"] = ("missed" if entry["missed"] else "attended" if entry["held"]
                           else "upcoming" if entry["future"] else "norecord")
    return plan


# ------------------------------------------------ grading plan: prefinal / final periods

def grading_periods():
    """[{key, label, cap}] from config.GRADING_PERIODS. The caps add up to the total weight."""
    return [{"key": k, "label": l, "cap": float(c)} for k, l, c in current_app.config["GRADING_PERIODS"]]


def course_period_usage(db, course_id, ignore=()):
    """{period: weight already used} for one course.

    One assessment is one (name, date) pair, whatever number of students have a mark for it, and
    counts once. `ignore` is a list of (name, date) pairs that are left out, so an assessment that
    is being edited does not count against itself.
    """
    used = {p["key"]: 0.0 for p in grading_periods()}
    skip = set(ignore)
    for r in db.execute("""
        SELECT gh.period, gh.assessment, gh.assessed_on, MAX(gh.weight_pct) AS weight
        FROM grade_history gh JOIN enrollments e ON e.id = gh.enrollment_id
        WHERE e.course_id = %s GROUP BY gh.period, gh.assessment, gh.assessed_on
    """, (course_id,)).fetchall():
        if (r["assessment"], r["assessed_on"]) not in skip:
            used[r["period"]] = used.get(r["period"], 0.0) + float(r["weight"])
    return used


def course_grading_plan(db, course_id, ignore=()):
    """The periods of a course with their cap, the weight used and the weight still free."""
    used = course_period_usage(db, course_id, ignore)
    total = float(current_app.config["GRADING_TOTAL_WEIGHT"])
    plan = []
    for p in grading_periods():
        u = round(used.get(p["key"], 0.0), 2)
        plan.append(dict(p, used=u, free=round(max(0.0, p["cap"] - u), 2),
                         over=u > p["cap"] + 1e-9))
    return {"periods": plan, "total": total, "used": round(sum(p["used"] for p in plan), 2)}


def check_assessment_weight(db, course_id, period, weight, ignore=()):
    """Error text when `weight` does not fit in `period` (or in the 100% of the course), else None."""
    plan = course_grading_plan(db, course_id, ignore)
    chosen = next((p for p in plan["periods"] if p["key"] == period), None)
    if chosen is None:
        return "Choose Prefinal or Final for this assessment."
    weight = round(float(weight), 2)
    if weight > chosen["free"] + 1e-9:
        return (f"{chosen['label']} is worth {chosen['cap']:g}% of the course grade and "
                f"{chosen['used']:g}% is already used, so at most {chosen['free']:g}% is left. "
                f"Lower this weight or change another {chosen['label'].lower()} assessment first.")
    if plan["used"] + weight > plan["total"] + 1e-9:        # cannot happen while the caps add up
        return f"The weights of a course cannot add up to more than {plan['total']:g}%."
    return None


# ------------------------------------------------ final-grade forecast and what-if

def student_course_results(db, student_id):
    """{course_id: [result, ...]} oldest first; each has assessment, score (percent), weight, period."""
    history = {}
    for r in db.execute("""
        SELECT e.course_id, gh.assessment, gh.assessed_on, gh.score, gh.max_score, gh.weight_pct,
               gh.period
        FROM grade_history gh JOIN enrollments e ON e.id = gh.enrollment_id
        WHERE e.student_id = %s ORDER BY gh.assessed_on, gh.id
    """, (student_id,)).fetchall():
        history.setdefault(r["course_id"], []).append({
            "assessment": r["assessment"], "assessed_on": r["assessed_on"],
            "score": float(r["score"]) * 100 / float(r["max_score"]),
            "weight": float(r["weight_pct"]), "period": r["period"]})
    return history


def class_grade_averages(db, course_ids):
    """{course_id: average posted grade of the whole class}."""
    if not course_ids:
        return {}
    rows = db.execute(
        "SELECT course_id, AVG(grade) AS avg FROM enrollments "
        "WHERE course_id = ANY(%s) AND grade IS NOT NULL GROUP BY course_id",
        (list(course_ids),)).fetchall()
    return {r["course_id"]: float(r["avg"]) for r in rows}


def _period_inputs(results):
    """Weight posted and course-grade points earned in every grading period of one student.

    Weight above a period's cap (old data entered before the caps existed) is scaled down, so a
    period never counts for more than its share and the course never for more than 100%.
    """
    periods, recorded, points = [], 0.0, 0.0
    for p in grading_periods():
        rs = [r for r in results if r.get("period", "prefinal") == p["key"]]
        weight = sum(r["weight"] for r in rs)
        pts = sum(r["score"] * r["weight"] for r in rs) / 100
        if weight > p["cap"]:
            pts, weight = pts * p["cap"] / weight, p["cap"]
        periods.append(dict(p, recorded=weight, points=pts, assessments=rs))
        recorded, points = recorded + weight, points + pts
    return periods, recorded, points


def _forecast_course(course, results, class_avg, absences=None):
    """Forecast for one student_courses() row. `absences` = attendance stats to use instead."""
    cfg = current_app.config
    att = absences or course["att"]
    periods, recorded, points = _period_inputs(results)
    # "Grade so far" is worked out from the results themselves (weighted average of what is posted),
    # which is what the Marks tab stores in enrollments.grade, so period and course numbers agree.
    grade = points * 100 / recorded if recorded else None
    result = fc.forecast([r["score"] for r in results], grade, recorded, att["absence_pct"] or 0.0,
                         class_avg, cfg["FORECAST_TARGETS"], cfg["GRADING_TOTAL_WEIGHT"], periods)
    if result["available"]:
        result["final"]["band"] = grade_band(result["final"]["mean"])
        for p in result["periods"]:
            if p["available"]:
                p["result"]["band"] = grade_band(p["result"]["mean"])
    result["points"] = points
    return result


def student_forecasts(db, student_id):
    """Every enrolled course with its final-grade forecast (lowest expected final first)."""
    courses = student_courses(db, student_id)
    results = student_course_results(db, student_id)
    averages = class_grade_averages(db, [c["course_id"] for c in courses])
    rows = []
    for c in courses:
        res = results.get(c["course_id"], [])
        item = dict(c)
        item["results"] = res
        item["forecast"] = _forecast_course(c, res, averages.get(c["course_id"]))
        rows.append(item)
    rows.sort(key=lambda c: (not c["forecast"]["available"],
                             c["forecast"]["final"]["mean"] if c["forecast"]["available"] else 0,
                             c["course_name"]))
    return rows


def forecast_what_if(db, student_id, course_id, score=None, extra_absences=0, period_scores=None):
    """Forecast of one course plus a what-if, or None when the student is not enrolled.

    score           hypothetical average (0-100) on ALL remaining work; None = the model's estimate
    period_scores   {period key: average on the work still to come in that period}; wins over `score`
    extra_absences  how many more classes the student might miss (0 up to the classes left)
    """
    course = next((c for c in student_forecasts(db, student_id) if c["course_id"] == course_id), None)
    if course is None:
        return None
    cfg = current_app.config
    base, att = course["forecast"], course["att"]
    total = cfg["GRADING_TOTAL_WEIGHT"]
    classes_left = max(0, att["total"] - att["held"])
    extra = max(0, min(int(extra_absences or 0), classes_left))
    att2 = attendance_stats(att["held"] + extra, att["present"]) if extra else att
    result = {"course": course, "forecast": base, "classes_left": classes_left, "extra": extra,
              "att": att, "att_what_if": att2, "scenario": None, "table": []}
    if not base["available"] or base["complete"]:
        return result
    exp = fc.expected_with_absences(base["feats"],
                                    (att2["absence_pct"] or 0) - (att["absence_pct"] or 0)) \
        if extra else base["expected_remaining"]
    grade, recorded = base["grade"], base["recorded"]
    chosen = dict(period_scores or {})
    rows, added = [], 0.0
    for p in base["periods"]:
        if p["complete"] or p["remaining"] <= 1e-9:
            continue
        asked = chosen.get(p["key"], score)
        used = exp if asked is None else max(0.0, min(100.0, float(asked)))
        pts = p["points"] + used * p["remaining"] / 100          # course-grade points in the period
        pct = pts * 100 / p["cap"]
        rows.append({"key": p["key"], "label": p["label"], "cap": p["cap"], "remaining": p["remaining"],
                     "score": used, "from_model": asked is None, "expected": exp, "result": pct,
                     "band": grade_band(pct),
                     "targets": [(name, thr, pct >= thr) for name, thr in cfg["FORECAST_TARGETS"]]})
        added += used * p["remaining"]
    rest = sum(r["remaining"] for r in rows)
    avg_used = added / rest if rest else exp                      # one number for the chart's ring
    final = (grade * min(recorded, total) + added) / total
    result["scenario"] = {
        "score": avg_used, "from_model": all(r["from_model"] for r in rows), "expected": exp,
        "expected_final": fc.final_from(grade, recorded, exp, total), "final": final,
        "band": grade_band(final), "change": final - base["final"]["mean"], "periods": rows,
        "retake_by_absence": att2["status"] == "exceeded",
        "targets": [(name, thr, final >= thr) for name, thr in cfg["FORECAST_TARGETS"]],
    }
    for sc in (40, 50, 60, 70, 80, 90, 100):
        f = fc.scenario(grade, recorded, sc, total)
        result["table"].append({"score": sc, "final": f, "band": grade_band(f)})
    return result
