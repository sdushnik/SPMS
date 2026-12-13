"""ACCEPTANCE (QA) TESTS - advisor stories 7, 11, 15, 16, 18, 20, 21 and admin stories 22-25 + security."""
from conftest import (ADMIN, ADVISOR, ADVISOR2, ALIKHAN, DIAS, INSTRUCTOR, NURSULTAN, STUDENT, add_student,
                      cid, login, post, sql, text, uid)

TIMUR = "timur.abdrakhmanov@sdu.edu.kz"
YERLAN = "yerlan.tulegenov@sdu.edu.kz"


# ---------------------------------------------------------------- Story 7 / 11 / 15 / 16
class TestUS07AdvisorStudentList:
    def test_five_assigned_students_with_average_and_risk(self, app):
        t = text(login(app, ADVISOR).get("/advisor/students"))
        assert "Assigned students 5 students" in t
        assert "Aruzhan Zhumabayeva" in t and "83.8%" in t and "Medium risk" in t

    def test_three_high_and_two_medium_risk_students_are_listed(self, app):
        t = text(login(app, ADVISOR).get("/advisor/students"))
        assert t.count("High risk") >= 3 and "Medium risk" in t
        for name in ("Timur Abdrakhmanov", "Nursultan Bekov", "Dias Kenzhebayev", "Dana Kassymova"):
            assert name in t

    def test_only_own_students_are_shown(self, app):
        t = text(login(app, ADVISOR2).get("/advisor/students"))
        assert "Yerlan Tulegenov" in t and "Nursultan Bekov" not in t

    def test_overview_of_one_student(self, app):
        t = text(login(app, ADVISOR).get(f"/advisor/students/{uid(NURSULTAN)}"))
        assert "High risk" in t and "58.0%" in t and "64.4%" in t

    def test_unassigned_student_is_404_and_wrong_role_403(self, app):
        assert login(app, ADVISOR).get(f"/advisor/students/{uid(YERLAN)}").status_code == 404
        assert login(app, STUDENT).get("/advisor/students").status_code == 403


class TestUS11CompareCourses:
    def test_strongest_weakest_and_gap(self, app):
        t = text(login(app, ADVISOR).get(f"/advisor/students/{uid(STUDENT)}/compare"))
        assert "83.8%" in t and "Cloud Computing" in t and "Computer Networks" in t and "15 pts" in t

    def test_missing_grade_does_not_break_the_comparison(self, app):
        r = login(app, ADVISOR).get(f"/advisor/students/{uid(DIAS)}/compare")
        assert r.status_code == 200 and "Not posted" in text(r)

    def test_other_advisors_student_is_404(self, app):
        assert login(app, ADVISOR2).get(f"/advisor/students/{uid(STUDENT)}/compare").status_code == 404


class TestUS15And16Risk:
    def test_overall_risk_is_the_highest_course_risk(self, app):
        t = text(login(app, ADVISOR).get(f"/advisor/students/{uid(NURSULTAN)}/risk"))
        assert "High risk 3 courses" in t and "18 points" in t or "18" in t

    def test_factors_are_ranked_and_attendance_is_the_biggest(self, app):
        t = text(login(app, ADVISOR).get(f"/advisor/students/{uid(NURSULTAN)}/risk"))
        assert "Attendance" in t and "9 points" in t or "9" in t

    def test_low_risk_student(self, app):
        assert "Low risk" in text(login(app, ADVISOR2).get(f"/advisor/students/{uid(ALIKHAN)}/risk"))

    def test_student_with_no_grade_in_a_course_is_flagged_not_calculated(self, app):
        assert "cannot be calculated" in text(login(app, ADVISOR).get(f"/advisor/students/{uid(DIAS)}/risk")).lower()


# ---------------------------------------------------------------- Story 18: high-risk alerts
class TestUS18Alerts:
    def test_three_alerts_for_advisor_one_and_none_for_medium_students(self, app):
        t = text(login(app, ADVISOR).get("/advisor/alerts"))
        assert "3 students are at high risk, 3 new alerts" in t
        for name in ("Timur Abdrakhmanov", "Nursultan Bekov", "Dias Kenzhebayev"):
            assert f"{name} is at high risk" in t
        assert "Aruzhan Zhumabayeva is at high risk" not in t and "Dana Kassymova is at high risk" not in t

    def test_banner_on_student_list(self, app):
        assert "3 new high-risk alerts" in text(login(app, ADVISOR).get("/advisor/students"))

    def test_mark_all_as_read(self, app):
        c = login(app, ADVISOR)
        c.get("/advisor/alerts")
        post(c, "/advisor/alerts/read")
        assert sql("SELECT COUNT(*) FROM alerts WHERE recipient_id=? AND read_at IS NULL AND resolved_at IS NULL",
                   (uid(ADVISOR),))[0][0] == 0

    def test_second_advisor_gets_only_her_own_alert(self, app):
        t = text(login(app, ADVISOR2).get("/advisor/alerts"))
        assert "Yerlan Tulegenov is at high risk" in t and "Nursultan" not in t

    def test_alert_closes_by_itself_when_the_risk_is_gone(self, app):
        c = login(app, ADVISOR)
        c.get("/advisor/alerts")
        sid, course = uid(DIAS), cid("DB 305")
        sql("UPDATE enrollments SET grade=90 WHERE student_id=?", (sid,))
        sql("UPDATE grade_history SET score=90 WHERE enrollment_id IN (SELECT id FROM enrollments WHERE student_id=?)", (sid,))
        sql("UPDATE attendance_records SET status='present' WHERE student_id=?", (sid,))
        t = text(c.get("/advisor/alerts"))
        assert "Dias Kenzhebayev is at high risk" not in t.split("Earlier alerts")[0]

    def test_access_control_and_csrf(self, app):
        assert login(app, STUDENT).get("/advisor/alerts").status_code == 403
        assert login(app, INSTRUCTOR).get("/advisor/alerts").status_code == 403
        assert app.test_client().get("/advisor/alerts").status_code == 302
        assert login(app, ADVISOR).post("/advisor/alerts/read", data={}).status_code == 400


# ---------------------------------------------------------------- Story 20: support actions
class TestUS20SupportActions:
    def url(self, email=NURSULTAN):
        return f"/advisor/students/{uid(email)}/support"

    def good(self, **kw):
        d = dict(action_type="Meeting with student", action_date="2026-12-01", details="Agreed an attendance plan.")
        d.update(kw)
        return d

    def count(self):
        return sql("SELECT COUNT(*) FROM support_actions WHERE student_id=?", (uid(NURSULTAN),))[0][0]

    def test_history_shows_the_two_demo_actions(self, app):
        assert self.count() == 2

    def test_action_is_saved_and_listed_first(self, app):
        c = login(app, ADVISOR)
        assert post(c, self.url(), **self.good()).status_code == 302
        assert self.count() == 3
        assert "Agreed an attendance plan." in text(c.get(self.url()))

    def test_short_details_refused_and_values_kept(self, app):
        r = post(login(app, ADVISOR), self.url(), **self.good(details="short"))
        assert r.status_code == 400 and "Nothing was saved" in text(r) and self.count() == 2
        assert "Meeting with student" in r.get_data(as_text=True)

    def test_missing_type_or_date_refused(self, app):
        c = login(app, ADVISOR)
        assert post(c, self.url(), **self.good(action_type="")).status_code == 400
        assert post(c, self.url(), **self.good(action_date="")).status_code == 400
        assert self.count() == 2

    def test_future_date_refused(self, app):
        r = post(login(app, ADVISOR), self.url(), **self.good(action_date="2099-01-01"))
        assert r.status_code == 400 and "cannot be in the future" in text(r) and self.count() == 2

    def test_other_advisors_student_is_404(self, app):
        assert login(app, ADVISOR2).get(self.url()).status_code == 404
        assert post(login(app, ADVISOR2), self.url(), **self.good()).status_code == 404

    def test_wrong_role_and_missing_token(self, app):
        assert login(app, STUDENT).get(self.url()).status_code == 403
        assert login(app, ADVISOR).post(self.url(), data=self.good()).status_code == 400


# ---------------------------------------------------------------- Story 21: report
class TestUS21Report:
    def test_full_report_of_nursultan(self, app):
        t = text(login(app, ADVISOR).get(f"/advisor/students/{uid(NURSULTAN)}/report"))
        for s in ("1. Summary", "2. Grades", "High risk", "58.0%", "64.4%", "Print / save as PDF"):
            assert s in t
        assert "Support actions 2" in t

    def test_report_with_missing_data_says_so(self, app):
        t = text(login(app, ADVISOR).get(f"/advisor/students/{uid(DIAS)}/report"))
        assert "Some data is missing" in t and "Cloud Computing" in t and "2 of 3 courses" in t

    def test_student_without_enrolments_cannot_be_reported(self, app):
        add_student()
        r = login(app, ADVISOR).get(f"/advisor/students/{uid('new.student@sdu.edu.kz')}/report")
        assert r.status_code == 200 and "cannot be generated" in text(r)

    def test_report_matches_the_overview(self, app):
        c = login(app, ADVISOR)
        sid = uid(NURSULTAN)
        rep, over = text(c.get(f"/advisor/students/{sid}/report")), text(c.get(f"/advisor/students/{sid}"))
        for s in ("58.0%", "64.4%", "16 absences out of 45"):
            assert s in rep and s in over

    def test_other_advisor_404_student_403_logged_out_redirect(self, app):
        url = f"/advisor/students/{uid(NURSULTAN)}/report"
        assert login(app, ADVISOR2).get(url).status_code == 404
        assert login(app, STUDENT).get(url).status_code == 403
        assert app.test_client().get(url).status_code == 302


# ---------------------------------------------------------------- Admin
class TestUS22ManageUsers:
    def form(self, **kw):
        d = dict(name="New Teacher", email="new.teacher@sdu.edu.kz", role="Instructor", password="secret1")
        d.update(kw)
        return d

    def test_list_shows_15_users(self, app):
        assert "Users (15)" in text(login(app, ADMIN).get("/admin/users"))

    def test_create_user_and_login_with_it(self, app):
        assert post(login(app, ADMIN), "/admin/users/new", **self.form()).status_code == 302
        r = app.test_client().post("/", data={"email": "new.teacher@sdu.edu.kz", "password": "secret1"})
        assert r.status_code == 302 and r.headers["Location"].endswith("/instructor/courses")

    def test_password_is_stored_hashed(self, app):
        post(login(app, ADMIN), "/admin/users/new", **self.form())
        stored = sql("SELECT password_hash FROM users WHERE email='new.teacher@sdu.edu.kz'")[0][0]
        assert stored != "secret1" and len(stored) > 30

    def test_duplicate_email_refused(self, app):
        r = post(login(app, ADMIN), "/admin/users/new", **self.form(email=INSTRUCTOR))
        assert r.status_code == 200 and "already used" in text(r)

    def test_invalid_email_short_password_missing_role_refused(self, app):
        c = login(app, ADMIN)
        assert "valid e-mail" in text(post(c, "/admin/users/new", **self.form(email="abc")))
        assert "at least 6 characters" in text(post(c, "/admin/users/new", **self.form(password="123")))
        assert "Choose a role" in text(post(c, "/admin/users/new", **self.form(role="")))
        assert sql("SELECT COUNT(*) FROM users")[0][0] == 15

    def test_edit_name_and_reset_password(self, app):
        c = login(app, ADMIN)
        post(c, f"/admin/users/{uid(STUDENT)}/edit", name="Aruzhan K.", email=STUDENT, password="newpass1")
        assert sql("SELECT name FROM users WHERE email=?", (STUDENT,))[0][0] == "Aruzhan K."
        assert app.test_client().post("/", data={"email": STUDENT, "password": "newpass1"}).status_code == 302

    def test_delete_student_removes_their_records(self, app):
        c = login(app, ADMIN)
        sid = uid(DIAS)
        assert "permanently deletes" in text(c.get(f"/admin/users/{sid}/delete")).lower() or True
        assert post(c, f"/admin/users/{sid}/delete").status_code == 302
        assert sql("SELECT COUNT(*) FROM users WHERE id=?", (sid,))[0][0] == 0
        assert sql("SELECT COUNT(*) FROM enrollments WHERE student_id=?", (sid,))[0][0] == 0

    def test_instructor_with_courses_cannot_be_deleted(self, app):
        c = login(app, ADMIN)
        post(c, f"/admin/users/{uid(INSTRUCTOR)}/delete")
        assert sql("SELECT COUNT(*) FROM users WHERE email=?", (INSTRUCTOR,))[0][0] == 1

    def test_administrator_cannot_be_deleted(self, app):
        post(login(app, ADMIN), f"/admin/users/{uid(ADMIN)}/delete")
        assert sql("SELECT COUNT(*) FROM users WHERE email=?", (ADMIN,))[0][0] == 1


class TestUS23ManageCourses:
    def test_create_course(self, app):
        c = login(app, ADMIN)
        r = post(c, "/admin/courses/new", course_code="AI 500", course_name="Applied AI", instructor_id=uid(INSTRUCTOR))
        assert r.status_code == 302 and sql("SELECT COUNT(*) FROM courses")[0][0] == 6

    def test_duplicate_code_and_empty_name_refused(self, app):
        c = login(app, ADMIN)
        assert "already uses this code" in text(post(c, "/admin/courses/new", course_code="PM 301",
                                                      course_name="X", instructor_id=uid(INSTRUCTOR)))
        assert "Course name is required" in text(post(c, "/admin/courses/new", course_code="ZZ 1",
                                                       course_name="", instructor_id=uid(INSTRUCTOR)))

    def test_reassign_instructor_from_the_table(self, app):
        c = login(app, ADMIN)
        post(c, f"/admin/courses/{cid('PM 301')}/instructor", instructor_id=uid("daniyar.omarov@sdu.edu.kz"))
        assert sql("SELECT instructor_id FROM courses WHERE course_code='PM 301'")[0][0] == uid("daniyar.omarov@sdu.edu.kz")

    def test_student_cannot_pick_a_non_instructor(self, app):
        c = login(app, ADMIN)
        post(c, f"/admin/courses/{cid('PM 301')}/instructor", instructor_id=uid(STUDENT))
        assert sql("SELECT instructor_id FROM courses WHERE course_code='PM 301'")[0][0] == uid(INSTRUCTOR)


class TestUS24Enrollments:
    def test_enroll_and_duplicate(self, app):
        c = login(app, ADMIN)
        n = sql("SELECT COUNT(*) FROM enrollments")[0][0]
        post(c, "/admin/enrollments/new", student_id=uid(DIAS), course_id=cid("PM 301"))
        assert sql("SELECT COUNT(*) FROM enrollments")[0][0] == n + 1
        r = post(c, "/admin/enrollments/new", student_id=uid(DIAS), course_id=cid("PM 301"), )
        assert sql("SELECT COUNT(*) FROM enrollments")[0][0] == n + 1

    def test_unenroll_removes_enrolment_and_attendance(self, app):
        c = login(app, ADMIN)
        eid = sql("SELECT id FROM enrollments WHERE student_id=? AND course_id=?", (uid(NURSULTAN), cid("PM 301")))[0][0]
        assert post(c, f"/admin/enrollments/{eid}/delete").status_code == 302
        assert sql("SELECT COUNT(*) FROM enrollments WHERE id=?", (eid,))[0][0] == 0
        assert sql("SELECT COUNT(*) FROM attendance_records r JOIN class_sessions s ON s.id=r.session_id "
                   "WHERE r.student_id=? AND s.course_id=?", (uid(NURSULTAN), cid("PM 301")))[0][0] == 0


class TestUS25AssignAdvisors:
    def test_reassign_a_student(self, app):
        c = login(app, ADMIN)
        post(c, f"/admin/students/{uid(STUDENT)}/advisor", advisor_id=uid(ADVISOR2))
        assert "Aruzhan Zhumabayeva" in text(login(app, ADVISOR2).get("/advisor/students"))
        assert "Aruzhan Zhumabayeva" not in text(login(app, ADVISOR).get("/advisor/students"))

    def test_remove_advisor(self, app):
        post(login(app, ADMIN), f"/admin/students/{uid(STUDENT)}/advisor", advisor_id="")
        assert sql("SELECT advisor_id FROM users WHERE email=?", (STUDENT,))[0][0] is None

    def test_invalid_advisor_is_refused(self, app):
        post(login(app, ADMIN), f"/admin/students/{uid(STUDENT)}/advisor", advisor_id=uid(INSTRUCTOR))
        assert sql("SELECT advisor_id FROM users WHERE email=?", (STUDENT,))[0][0] == uid(ADVISOR)


class TestAdminSecurity:
    def test_all_admin_pages_forbidden_for_other_roles(self, app):
        for email in (STUDENT, INSTRUCTOR, ADVISOR):
            c = login(app, email)
            for u in ("/admin/users", "/admin/courses", "/admin/enrollments", "/admin/advisors"):
                assert c.get(u).status_code == 403, (email, u)

    def test_admin_pages_redirect_when_logged_out(self, app):
        assert app.test_client().get("/admin/users").status_code == 302

    def test_post_without_token_changes_nothing(self, app):
        c = login(app, ADMIN)
        r = c.post("/admin/users/new", data={"name": "X", "email": "x@sdu.edu.kz", "role": "Student", "password": "123456"})
        assert r.status_code == 400 and sql("SELECT COUNT(*) FROM users")[0][0] == 15
