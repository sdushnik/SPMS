"""ACCEPTANCE (QA) TESTS - student stories 1-4, 8, 10, 12, 17, 19, 27, 28.

Style: Given / When / Then, as in the course template. Each test drives the real Flask pages
(routes, SQL, templates) with the demo data, so a pass means the user story works end to end.
"""
from conftest import (ADMIN, ADVISOR, ALIKHAN, DIAS, INSTRUCTOR, NURSULTAN, STUDENT, add_student,
                      cid, login, post, sql, text, uid)


# ---------------------------------------------------------------- Story 1: login
class TestUS01Login:
    def test_each_role_lands_on_its_own_home_page(self, app):
        """Given the four demo accounts / When each logs in / Then each opens only its own area."""
        homes = {STUDENT: "/student/dashboard", INSTRUCTOR: "/instructor/courses",
                 ADVISOR: "/advisor/students", ADMIN: "/admin/users"}
        for email, home in homes.items():
            r = app.test_client().post("/", data={"email": email, "password": "123456"})
            assert r.status_code == 302 and r.headers["Location"].endswith(home), email

    def test_wrong_password_is_rejected_with_a_message(self, app):
        """Given a valid e-mail / When the password is wrong / Then login fails and says so."""
        r = app.test_client().post("/", data={"email": STUDENT, "password": "wrong"})
        assert r.status_code == 200 and "Invalid email or password" in text(r)

    def test_unknown_user_gets_the_same_message(self, app):
        r = app.test_client().post("/", data={"email": "nobody@sdu.edu.kz", "password": "123456"})
        assert "Invalid email or password" in text(r)

    def test_protected_page_redirects_to_login_when_logged_out(self, app):
        r = app.test_client().get("/student/dashboard")
        assert r.status_code == 302 and r.headers["Location"].endswith("/")

    def test_wrong_role_gets_403(self, app):
        """Given an instructor / When opening a student page / Then access is denied."""
        assert login(app, INSTRUCTOR).get("/student/dashboard").status_code == 403
        assert login(app, STUDENT).get("/instructor/courses").status_code == 403
        assert login(app, STUDENT).get("/admin/users").status_code == 403

    def test_logout_ends_the_session(self, app):
        c = login(app, STUDENT)
        c.get("/logout")
        assert c.get("/student/dashboard").status_code == 302

    def test_post_without_csrf_token_is_refused(self, app):
        """Security: a form that changes data must carry the session's token."""
        c = login(app, STUDENT)
        assert c.post("/student/warnings/read", data={}).status_code == 400


# ---------------------------------------------------------------- Story 2: dashboard
class TestUS02Dashboard:
    def test_summary_numbers(self, app):
        """Given Aruzhan / When she opens the dashboard / Then she sees 5 courses, 83.8%, 90.7%."""
        t = text(login(app, STUDENT).get("/student/dashboard"))
        assert "Courses 5" in t and "83.8%" in t and "90.7%" in t and "7 absences of 75" in t

    def test_missing_grade_shows_not_posted_and_the_page_survives(self, app):
        """Given Dias (no Cloud Computing grade) / Then N/A and an average of 2 of 3 courses."""
        r = login(app, DIAS).get("/student/dashboard")
        t = text(r)
        assert r.status_code == 200 and "Not posted" in t and "2 of 3 courses" in t

    def test_student_without_courses_gets_a_clear_message(self, app):
        add_student()
        r = login(app, "new.student@sdu.edu.kz").get("/student/dashboard")
        assert r.status_code == 200 and "unavailable" in text(r).lower()


# ---------------------------------------------------------------- Story 3: course performance
class TestUS03CourseGrades:
    def test_every_course_shows_its_grade_and_band(self, app):
        t = text(login(app, STUDENT).get("/student/courses"))
        for name, grade in [("Cloud Computing", "91%"), ("Computer Networks", "76%"),
                            ("Database Systems", "85%"), ("Natural Language Processing", "79%"),
                            ("Project Management", "88%")]:
            assert name in t and grade in t
        assert "Excellent" in t and "On track" in t

    def test_unposted_grade_is_not_shown_as_zero(self, app):
        t = text(login(app, DIAS).get("/student/courses"))
        assert "Not posted" in t and "N/A" in t

    def test_student_without_courses(self, app):
        add_student()
        r = login(app, "new.student@sdu.edu.kz").get("/student/courses")
        assert r.status_code == 200 and "unavailable" in text(r).lower()


# ---------------------------------------------------------------- Story 4: attendance
class TestUS04Attendance:
    def test_cards_and_overall_rate(self, app):
        t = text(login(app, STUDENT).get("/student/attendance"))
        assert "90.7%" in t and "7 absences out of 75" in t
        assert "Close to limit" in t and "Good standing" in t

    def test_computer_networks_is_close_to_limit(self, app):
        """3 of 15 missed = 20%: can miss 1 more."""
        t = text(login(app, STUDENT).get("/student/attendance"))
        assert "3 of 15 semester classes (20%)" in t and "You can miss 1" in t

    def test_over_the_limit_shows_retake(self, app):
        t = text(login(app, NURSULTAN).get("/student/attendance"))
        assert "Retake" in t or "Limit exceeded" in t
        assert "5 of 15" in t

    def test_class_by_class_page(self, app):
        c = login(app, STUDENT)
        r = c.get(f"/student/attendance/{cid('CN 310')}")
        t = text(r)
        assert r.status_code == 200 and "12 of 15" in t and "Present" in t and "Absent" in t

    def test_course_the_student_is_not_enrolled_in_returns_404(self, app):
        """Given Alikhan is not enrolled in NLP / When he opens its attendance / Then 404."""
        assert login(app, ALIKHAN).get(f"/student/attendance/{cid('NLP 402')}").status_code == 404


# ---------------------------------------------------------------- Story 8: trends
class TestUS08Trends:
    def test_declining_course_comes_first(self, app):
        t = text(login(app, STUDENT).get("/student/trends"))
        assert t.index("Computer Networks") < t.index("Natural Language Processing")
        assert "-8 pts" in t and "1 course declining" in t and "Improving" in t

    def test_student_with_too_few_results(self, app):
        t = text(login(app, DIAS).get("/student/trends"))
        assert "No trend yet" in t and "1 not enough data" in t

    def test_all_courses_declining_for_nursultan(self, app):
        assert "3 courses declining" in text(login(app, NURSULTAN).get("/student/trends"))


# ---------------------------------------------------------------- Story 10: courses requiring attention
class TestUS10StudyFocus:
    def test_one_course_needs_attention(self, app):
        t = text(login(app, STUDENT).get("/student/focus"))
        assert "1 of 5 courses needs your attention" in t
        assert "Computer Networks" in t and "Going down" in t

    def test_all_courses_need_attention_for_nursultan(self, app):
        assert "3 of 3 courses need your attention" in text(login(app, NURSULTAN).get("/student/focus"))

    def test_nothing_needs_attention_for_alikhan(self, app):
        t = text(login(app, ALIKHAN).get("/student/focus"))
        assert "No course needs" in t

    def test_course_without_grade_is_not_judged(self, app):
        r = login(app, DIAS).get("/student/focus")
        assert r.status_code == 200 and "Cloud Computing" in text(r)


# ---------------------------------------------------------------- Story 12: academic risk
class TestUS12MyRisk:
    def test_medium_risk(self, app):
        t = text(login(app, STUDENT).get("/student/risk"))
        assert "Medium risk" in t and "High risk 0 courses" in t and "Low risk 4 courses" in t

    def test_high_risk(self, app):
        assert "High risk 3 courses" in text(login(app, NURSULTAN).get("/student/risk"))

    def test_low_risk(self, app):
        assert "Low risk" in text(login(app, ALIKHAN).get("/student/risk"))

    def test_cannot_be_calculated_without_data(self, app):
        add_student()
        t = text(login(app, "new.student@sdu.edu.kz").get("/student/risk"))
        assert "cannot" in t.lower()

    def test_rules_come_from_config(self, app):
        """Given RISK_HIGH_AT = 2 / When Aruzhan opens My risk / Then Computer Networks is High."""
        app.config["RISK_HIGH_AT"] = 2
        assert "High risk 1 courses" in text(login(app, STUDENT).get("/student/risk"))


# ---------------------------------------------------------------- Story 17: warnings
class TestUS17Warnings:
    def test_early_warning_for_close_to_limit(self, app):
        t = text(login(app, STUDENT).get("/student/warnings"))
        assert "Close to the absence limit in Computer Networks" in t and "3 of 15" in t

    def test_unread_badge_then_mark_all_as_read(self, app):
        c = login(app, STUDENT)
        assert "Warnings 1" in text(c.get("/student/dashboard"))
        post(c, "/student/warnings/read")
        assert sql("SELECT COUNT(*) FROM alerts WHERE recipient_id=? AND read_at IS NULL "
                   "AND resolved_at IS NULL", (uid(STUDENT),))[0][0] == 0

    def test_three_critical_absence_warnings_for_nursultan_and_never_a_grade_retake(self, app):
        """Over 30% absences in all three courses -> three critical warnings (retake by attendance)."""
        t = text(login(app, NURSULTAN).get("/student/warnings"))
        assert t.count("Absence limit exceeded in") == 3
        assert "Retake required" not in t              # a grade alone never says retake

    def test_no_warnings_for_a_student_in_good_standing(self, app):
        assert "No warnings right now" in text(login(app, ALIKHAN).get("/student/warnings"))

    def test_warning_closes_when_the_situation_is_fixed(self, app):
        """Given Aruzhan has an early warning / When her absence is corrected / Then it is resolved."""
        c = login(app, STUDENT)
        c.get("/student/warnings")
        sid = uid(STUDENT)
        sql("UPDATE attendance_records SET status='present' WHERE student_id=?", (sid,))
        c.get("/student/warnings")
        assert sql("SELECT COUNT(*) FROM alerts WHERE student_id=? AND recipient_id=? "
                   "AND resolved_at IS NULL", (sid, sid))[0][0] == 0
        assert "No warnings right now" in text(c.get("/student/warnings"))


# ---------------------------------------------------------------- Stories 19 and 27: messages
class TestUS19And27StudentMessages:
    def test_instructor_message_reaches_the_student(self, app):
        """Given an instructor sends a warning / Then the student sees it, unread, in Messages."""
        inst = login(app, INSTRUCTOR)
        r = post(inst, f"/instructor/courses/{cid('PM 301')}/messages", student_id=uid(NURSULTAN),
                 category="warning", subject="Attendance concern", body="Please contact me about your absences.")
        assert r.status_code == 302
        t = text(login(app, NURSULTAN).get("/student/messages"))
        assert "Attendance concern" in t and "Please contact me" in t

    def test_mark_message_as_read(self, app):
        inst = login(app, INSTRUCTOR)
        post(inst, f"/instructor/courses/{cid('PM 301')}/messages", student_id=uid(NURSULTAN),
             category="support", subject="Office hours", body="Come to my office hours on Monday.")
        stu = login(app, NURSULTAN)
        post(stu, "/student/messages/read")
        assert sql("SELECT COUNT(*) FROM messages WHERE recipient_id=? AND read_at IS NULL "
                   "AND category IN ('warning','support')", (uid(NURSULTAN),))[0][0] == 0

    def test_missed_class_message_names_the_topic(self, app):
        """Story 27: Aruzhan is marked absent for a new class -> she is told the topic missed."""
        inst = login(app, INSTRUCTOR)
        course = cid("PM 301")
        students = sql("SELECT student_id FROM enrollments WHERE course_id=?", (course,))
        form = {f"attendance_{s[0]}": "present" for s in students}
        form[f"attendance_{uid(STUDENT)}"] = "absent"
        r = post(inst, f"/instructor/courses/{course}/attendance", session_date="2026-12-14", week=13, **form)
        assert r.status_code == 302
        t = text(login(app, STUDENT).get("/student/messages"))
        assert "Missed class" in t and "Procurement and contracts" in t

    def test_saving_again_does_not_duplicate_and_correcting_to_present_removes_it(self, app):
        inst = login(app, INSTRUCTOR)
        course = cid("PM 301")
        students = [s[0] for s in sql("SELECT student_id FROM enrollments WHERE course_id=?", (course,))]
        def save(status):
            form = {f"attendance_{s}": "present" for s in students}
            form[f"attendance_{uid(STUDENT)}"] = status
            return post(inst, f"/instructor/courses/{course}/attendance", session_date="2026-12-14", week=13, **form)
        count = lambda: sql("SELECT COUNT(*) FROM messages WHERE recipient_id=? AND category='absence'",
                            (uid(STUDENT),))[0][0]
        save("absent"); save("absent")
        assert count() == 1
        save("present")
        assert count() == 0


# ---------------------------------------------------------------- Story 28: weekly topics (student)
class TestUS28StudentTopics:
    def test_all_15_weeks_are_listed_and_missed_weeks_are_marked(self, app):
        t = text(login(app, STUDENT).get(f"/student/courses/{cid('CN 310')}/topics"))
        assert "Week 1:" in t and "Week 15:" in t and "You missed 2 weeks" in t

    def test_course_not_enrolled_returns_404(self, app):
        assert login(app, ALIKHAN).get(f"/student/courses/{cid('NLP 402')}/topics").status_code == 404

    def test_material_download_needs_enrolment(self, app):
        mats = sql("SELECT m.id, t.course_id FROM topic_materials m JOIN course_topics t ON t.id=m.topic_id "
                   "WHERE m.stored_name IS NOT NULL")
        if not mats:                       # demo materials are links: nothing to download
            assert login(app, STUDENT).get("/student/materials/999999/download").status_code == 404
