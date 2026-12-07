"""ACCEPTANCE (QA) TESTS - instructor stories 5, 6, 9, 13, 14, 19, 26 and the marks / grading plan."""
from conftest import (ALIKHAN, DIAS, INSTRUCTOR, INSTRUCTOR2, NURSULTAN, STUDENT, cid, login, post, sql,
                      text, uid)

PM = "PM 301"


def students_of(course_code):
    return [r[0] for r in sql("SELECT student_id FROM enrollments WHERE course_id=?", (cid(course_code),))]


# ---------------------------------------------------------------- Story 5
class TestUS05MonitorCourse:
    def test_instructor_lands_on_my_courses(self, app):
        t = text(login(app, INSTRUCTOR).get("/instructor/courses"))
        assert "Project Management" in t and "Database Systems" in t and "Cloud Computing" in t

    def test_course_page_lists_all_students_with_summary(self, app):
        t = text(login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}"))
        assert "Students 7" in t and "Average grade 81.0%" in t and "Need support 1" in t
        assert "Nursultan Bekov" in t and "55%" in t

    def test_need_support_filter_shows_only_grades_below_70(self, app):
        t = text(login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}?view=support"))
        assert "Nursultan Bekov" in t and "Dana Kassymova" not in t

    def test_sort_by_grade_puts_lowest_first(self, app):
        t = text(login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}?sort=grade"))
        assert t.index("Nursultan Bekov") < t.index("Alikhan Sadykov")

    def test_student_without_grade_does_not_break_the_page(self, app):
        r = login(app, INSTRUCTOR).get(f"/instructor/courses/{cid('CC 405')}")
        t = text(r)
        assert r.status_code == 200 and "Dias Kenzhebayev" in t and "N/A" in t

    def test_another_instructors_course_is_404(self, app):
        assert login(app, INSTRUCTOR2).get(f"/instructor/courses/{cid(PM)}").status_code == 404


# ---------------------------------------------------------------- Story 6
class TestUS06CourseAttendance:
    def test_matrix_shows_most_absences_first(self, app):
        t = text(login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}/attendance"))
        t = t[t.index("Attendance by student"):]                 # the matrix, not the entry form
        assert t.index("Nursultan Bekov") < t.index("Alikhan Sadykov")
        assert "5 / 15" in t and "Retake" in t

    def test_save_new_class_attendance(self, app):
        c, course = login(app, INSTRUCTOR), cid(PM)
        form = {f"attendance_{s}": "present" for s in students_of(PM)}
        r = post(c, f"/instructor/courses/{course}/attendance", session_date="2026-12-14", week=13, **form)
        assert r.status_code == 302
        assert sql("SELECT COUNT(*) FROM class_sessions WHERE course_id=?", (course,))[0][0] == 13

    def test_saving_the_same_date_updates_instead_of_duplicating(self, app):
        c, course = login(app, INSTRUCTOR), cid(PM)
        form = {f"attendance_{s}": "present" for s in students_of(PM)}
        post(c, f"/instructor/courses/{course}/attendance", session_date="2026-12-14", week=13, **form)
        form[f"attendance_{uid(STUDENT)}"] = "absent"
        post(c, f"/instructor/courses/{course}/attendance", session_date="2026-12-14", week=13, **form)
        assert sql("SELECT COUNT(*) FROM class_sessions WHERE course_id=? AND session_date='2026-12-14'",
                   (course,))[0][0] == 1
        assert sql("SELECT COUNT(*) FROM attendance_records r JOIN class_sessions s ON s.id=r.session_id "
                   "WHERE s.course_id=? AND s.session_date='2026-12-14'", (course,))[0][0] == len(students_of(PM))

    def test_missing_status_is_refused_and_nothing_is_saved(self, app):
        c, course = login(app, INSTRUCTOR), cid(PM)
        students = students_of(PM)
        form = {f"attendance_{s}": "present" for s in students[1:]}          # one student left blank
        r = post(c, f"/instructor/courses/{course}/attendance", session_date="2026-12-14", week=13, **form)
        assert r.status_code == 400 and "present or absent for every" in text(r)
        assert sql("SELECT COUNT(*) FROM class_sessions WHERE course_id=?", (course,))[0][0] == 12

    def test_a_16th_class_is_refused(self, app):
        c, course = login(app, INSTRUCTOR), cid(PM)
        form = {f"attendance_{s}": "present" for s in students_of(PM)}
        for day in ("2026-12-14", "2026-12-15", "2026-12-16"):                # classes 13, 14, 15
            assert post(c, f"/instructor/courses/{course}/attendance", session_date=day, week=14, **form).status_code == 302
        r = post(c, f"/instructor/courses/{course}/attendance", session_date="2026-12-17", week=14, **form)
        assert r.status_code == 400 and "all 15 classes" in text(r)

    def test_invalid_date_is_refused(self, app):
        c, course = login(app, INSTRUCTOR), cid(PM)
        form = {f"attendance_{s}": "present" for s in students_of(PM)}
        assert post(c, f"/instructor/courses/{course}/attendance", session_date="31-02-2026", **form).status_code == 400

    def test_another_instructors_attendance_is_404(self, app):
        assert login(app, INSTRUCTOR2).get(f"/instructor/courses/{cid(PM)}/attendance").status_code == 404


# ---------------------------------------------------------------- Story 9
class TestUS09StudentTrend:
    def test_declining_filter_lists_two_students(self, app):
        t = text(login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}?view=declining"))
        assert "Nursultan Bekov" in t and "Dana Kassymova" in t and "Alikhan Sadykov" not in t

    def test_student_history_page_has_results_and_class_average(self, app):
        r = login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}/students/{uid(NURSULTAN)}")
        t = text(r)
        assert r.status_code == 200 and "Declining" in t and "Quiz 1" in t and "Assignment 2" in t

    def test_student_not_enrolled_in_the_course_is_404(self, app):
        """Given Dias is not enrolled in Project Management / When his URL is opened / Then 404."""
        enrolled = sql("SELECT 1 FROM enrollments WHERE student_id=? AND course_id=?", (uid(DIAS), cid(PM)))
        assert not enrolled
        assert login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}/students/{uid(DIAS)}").status_code == 404

    def test_other_instructor_and_student_cannot_open_it(self, app):
        url = f"/instructor/courses/{cid(PM)}/students/{uid(NURSULTAN)}"
        assert login(app, INSTRUCTOR2).get(url).status_code == 404
        assert login(app, STUDENT).get(url).status_code == 403


# ---------------------------------------------------------------- Stories 13 and 14
class TestUS13AtRiskStudents:
    def test_two_students_at_risk_highest_first(self, app):
        t = text(login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}/at-risk"))
        assert "2 of 7 students at risk" in t
        assert t.index("Nursultan Bekov") < t.index("Dana Kassymova")
        assert "High risk" in t and "Medium risk" in t
        assert "Absences at 33% require a retake" in t

    def test_high_risk_filter(self, app):
        t = text(login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}/at-risk?view=high"))
        assert "Nursultan Bekov" in t and "Dana Kassymova" not in t

    def test_student_without_grade_is_reported_as_not_rated(self, app):
        t = text(login(app, INSTRUCTOR).get(f"/instructor/courses/{cid('CC 405')}/at-risk"))
        assert "cannot be rated" in t or "cannot be calculated" in t.lower()

    def test_nobody_at_risk_shows_a_positive_message(self, app):
        sql("UPDATE attendance_records SET status='present'")
        sql("UPDATE enrollments SET grade=90")
        for u in sql("SELECT id FROM users WHERE role='Student'"):
            pass
        sql("UPDATE grade_history SET score=90")
        assert "No students are currently at risk" in text(
            login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}/at-risk"))

    def test_other_instructor_gets_404_and_student_gets_403(self, app):
        url = f"/instructor/courses/{cid(PM)}/at-risk"
        assert login(app, INSTRUCTOR2).get(url).status_code == 404
        assert login(app, STUDENT).get(url).status_code == 403


class TestUS14AttendanceThreshold:
    def test_only_students_over_30_percent_are_listed(self, app):
        t = text(login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}/attendance-threshold"))
        assert "1 of 7 students exceed the 30% absence threshold" in t
        assert "Nursultan Bekov" in t and "5 of 15 classes" in t and "33.3%" in t
        assert "Dana Kassymova" not in t.split("Students over the threshold")[1].split("Student Absent")[1]

    def set_absences(self, email, n):
        sid = uid(email)
        sql("UPDATE attendance_records SET status='present' WHERE student_id=? AND session_id IN "
            "(SELECT id FROM class_sessions WHERE course_id=?)", (sid, cid(PM)))
        sql("UPDATE attendance_records SET status='absent' WHERE student_id=? AND session_id IN "
            "(SELECT id FROM class_sessions WHERE course_id=? ORDER BY id LIMIT ?)", (sid, cid(PM), n))

    def test_4_absences_of_15_is_still_allowed(self, app):
        """Boundary: 4 of 15 = 26.7% is close to the threshold but not over it."""
        self.set_absences("dana.kassymova@sdu.edu.kz", 4)
        t = text(login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}/attendance-threshold"))
        assert "1 of 7 students exceed" in t

    def test_5_absences_of_15_is_over_the_threshold(self, app):
        self.set_absences("dana.kassymova@sdu.edu.kz", 5)
        t = text(login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}/attendance-threshold"))
        assert "2 of 7 students exceed" in t

    def test_threshold_follows_config(self, app):
        """With a 20% limit, 3 of 15 (exactly 20%) is allowed and 4 of 15 is over."""
        app.config["ABSENCE_LIMIT_PCT"] = 20
        url = f"/instructor/courses/{cid(PM)}/attendance-threshold"
        assert "1 of 7 students exceed the 20%" in text(login(app, INSTRUCTOR).get(url))
        self.set_absences("dana.kassymova@sdu.edu.kz", 4)
        assert "2 of 7 students exceed the 20%" in text(login(app, INSTRUCTOR).get(url))

    def test_wrong_role_and_other_instructor(self, app):
        url = f"/instructor/courses/{cid(PM)}/attendance-threshold"
        assert login(app, INSTRUCTOR2).get(url).status_code == 404
        assert login(app, STUDENT).get(url).status_code == 403


# ---------------------------------------------------------------- Story 19 (instructor side)
class TestUS19SendMessage:
    URL = f"/instructor/courses/%d/messages"

    def send(self, app, client=None, **kw):
        c = client or login(app, INSTRUCTOR)
        data = dict(student_id=uid(NURSULTAN), category="warning", subject="Special concern",
                    body="Please contact me as soon as possible.")
        data.update(kw)
        return c, post(c, self.URL % cid(PM), **data)

    def test_delivered_message_is_stored_and_listed(self, app):
        _, r = self.send(app)
        assert r.status_code == 302
        row = sql("SELECT status, category FROM messages WHERE recipient_id=? AND subject='Special concern'",
                  (uid(NURSULTAN),))
        assert row == [("delivered", "warning")]

    def test_message_form_is_prefilled_from_the_students_data(self, app):
        t = text(login(app, INSTRUCTOR).get(
            self.URL % cid(PM) + f"?student_id={uid(NURSULTAN)}&reason=attendance"))
        assert "Dear Nursultan" in t or "missed 5 of 15" in t

    def test_short_message_is_refused(self, app):
        _, r = self.send(app, body="Too short")
        assert r.status_code == 400 and "at least 10 characters" in text(r)

    def test_empty_subject_is_refused(self, app):
        _, r = self.send(app, subject="")
        assert r.status_code == 400 and "Enter a subject" in text(r)

    def test_student_from_another_course_is_refused(self, app):
        _, r = self.send(app, student_id=uid(DIAS))       # Dias is not in Project Management
        assert r.status_code == 400 and "Choose a student from this course" in text(r)

    def test_when_the_service_is_down_the_message_is_not_shown_as_delivered(self, app):
        """Scenario 2: service unavailable -> 'NOT delivered', text kept, student sees nothing."""
        app.config["MESSAGING_ENABLED"] = False
        _, r = self.send(app)
        t = text(r)
        assert r.status_code == 503 and "NOT delivered" in t and "Please contact me as soon as possible" in t
        assert sql("SELECT status FROM messages WHERE recipient_id=? AND subject='Special concern'",
                   (uid(NURSULTAN),)) == [("failed",)]
        assert "Special concern" not in text(login(app, NURSULTAN).get("/student/messages"))


# ---------------------------------------------------------------- Story 26: weekly topics (instructor)
class TestUS26Topics:
    def test_plan_has_15_weeks_each_with_a_material(self, app):
        t = text(login(app, INSTRUCTOR).get(f"/instructor/courses/{cid(PM)}/topics"))
        assert "15 of 15 weeks planned" in t
        assert sql("SELECT COUNT(*) FROM course_topics WHERE course_id=?", (cid(PM),))[0][0] == 15

    def test_edit_a_topic(self, app):
        c = login(app, INSTRUCTOR)
        r = post(c, f"/instructor/courses/{cid(PM)}/topics/3", title="Charter workshop", description="Bring a draft.")
        assert r.status_code == 302
        assert sql("SELECT title FROM course_topics WHERE course_id=? AND week=3", (cid(PM),)) == [("Charter workshop",)]

    def test_empty_title_is_refused(self, app):
        r = post(login(app, INSTRUCTOR), f"/instructor/courses/{cid(PM)}/topics/3", title="", description="x")
        assert r.status_code == 400 and "Enter the topic title" in text(r)

    def test_add_a_link_material(self, app):
        c = login(app, INSTRUCTOR)
        before = sql("SELECT COUNT(*) FROM topic_materials")[0][0]
        c.post(f"/instructor/courses/{cid(PM)}/topics/3/materials",
               data={"csrf_token": "test-csrf-token", "title": "Slides", "url": "https://example.com/slides"})
        assert sql("SELECT COUNT(*) FROM topic_materials")[0][0] == before + 1

    def test_unsafe_link_is_refused(self, app):
        c = login(app, INSTRUCTOR)
        before = sql("SELECT COUNT(*) FROM topic_materials")[0][0]
        c.post(f"/instructor/courses/{cid(PM)}/topics/3/materials",
               data={"csrf_token": "test-csrf-token", "title": "x", "url": "javascript:alert(1)"})
        assert sql("SELECT COUNT(*) FROM topic_materials")[0][0] == before

    def test_upload_of_a_forbidden_file_type_is_refused(self, app):
        import io
        c = login(app, INSTRUCTOR)
        before = sql("SELECT COUNT(*) FROM topic_materials")[0][0]
        c.post(f"/instructor/courses/{cid(PM)}/topics/3/materials",
               data={"csrf_token": "test-csrf-token", "title": "x", "file": (io.BytesIO(b"MZ"), "virus.exe")},
               content_type="multipart/form-data")
        assert sql("SELECT COUNT(*) FROM topic_materials")[0][0] == before

    def test_upload_of_an_allowed_file_is_stored_and_the_enrolled_student_can_download_it(self, app):
        import io
        c = login(app, INSTRUCTOR)
        c.post(f"/instructor/courses/{cid(PM)}/topics/3/materials",
               data={"csrf_token": "test-csrf-token", "title": "Notes", "file": (io.BytesIO(b"hello"), "notes.txt")},
               content_type="multipart/form-data")
        mid = sql("SELECT id FROM topic_materials WHERE original_name='notes.txt'")[0][0]
        assert login(app, STUDENT).get(f"/student/materials/{mid}/download").status_code == 200
        assert login(app, "alikhan.sadykov@sdu.edu.kz").get(f"/student/materials/{mid}/download").status_code == 200
        assert login(app, "dias.kenzhebayev@sdu.edu.kz").get(f"/student/materials/{mid}/download").status_code == 404

    def test_last_material_of_a_week_with_a_recorded_class_cannot_be_removed(self, app):
        week_with_class = sql("SELECT week FROM class_sessions WHERE course_id=? AND week IS NOT NULL LIMIT 1", (cid(PM),))[0][0]
        mats = sql("SELECT m.id FROM topic_materials m JOIN course_topics t ON t.id=m.topic_id "
                   "WHERE t.course_id=? AND t.week=?", (cid(PM), week_with_class))
        c = login(app, INSTRUCTOR)
        for (mid,) in mats:
            post(c, f"/instructor/materials/{mid}/delete")
        left = sql("SELECT COUNT(*) FROM topic_materials m JOIN course_topics t ON t.id=m.topic_id "
                   "WHERE t.course_id=? AND t.week=?", (cid(PM), week_with_class))[0][0]
        assert left >= 1                           # the rule keeps at least one material

    def test_absent_cannot_be_saved_for_a_week_without_topic(self, app):
        """A week with no topic and material cannot have absent students (they could not be told what to study)."""
        c, course = login(app, INSTRUCTOR), cid(PM)
        sql("DELETE FROM course_topics WHERE course_id=? AND week=13", (course,))
        form = {f"attendance_{s}": "present" for s in students_of(PM)}
        form[f"attendance_{uid(STUDENT)}"] = "absent"
        r = post(c, f"/instructor/courses/{course}/attendance", session_date="2026-12-14", week=13, **form)
        assert r.status_code == 400 and "has no topic and material yet" in text(r)


# ---------------------------------------------------------------- Marks entry and the 60/40 grading plan
class TestMarksAndGradingPlan:
    def url(self):
        return f"/instructor/courses/{cid(PM)}/marks"

    def marks(self, scores=90, **kw):
        data = dict(assessment="Quiz 3", assessed_on="2026-10-09", max_score="100", weight_pct="10", period="prefinal")
        data.update({f"score_{s}": str(scores) for s in students_of(PM)})
        data.update(kw)
        return data

    def used(self, period):
        return sql("SELECT COALESCE(SUM(w),0) FROM (SELECT MAX(weight_pct) w FROM grade_history gh "
                   "JOIN enrollments e ON e.id=gh.enrollment_id WHERE e.course_id=? AND gh.period=? "
                   "GROUP BY gh.assessment, gh.assessed_on)", (cid(PM), period))[0][0]

    def test_grading_plan_box_shows_prefinal_and_final(self, app):
        t = text(login(app, INSTRUCTOR).get(self.url()))
        assert "Prefinal" in t and "50% of 60% planned" in t and "10% still free" in t
        assert "Final" in t and "0% of 40% planned" in t and "40% still free" in t

    def test_assessment_that_fits_is_saved_and_fills_the_prefinal(self, app):
        r = post(login(app, INSTRUCTOR), self.url(), **self.marks())
        assert r.status_code == 302 and self.used("prefinal") == 60

    def test_weight_above_the_free_part_is_refused(self, app):
        """Prefinal has 10% free: 10.01% must be refused and nothing saved."""
        r = post(login(app, INSTRUCTOR), self.url(), **self.marks(weight_pct="10.01"))
        assert r.status_code == 400 and "at most 10% is left" in text(r)
        assert self.used("prefinal") == 50

    def test_prefinal_and_final_together_can_never_pass_100(self, app):
        c = login(app, INSTRUCTOR)
        assert post(c, self.url(), **self.marks(assessment="Final exam", assessed_on="2026-12-20",
                                                weight_pct="40", period="final")).status_code == 302
        assert post(c, self.url(), **self.marks(assessment="Final quiz", assessed_on="2026-12-21",
                                                weight_pct="1", period="final")).status_code == 400
        assert post(c, self.url(), **self.marks(weight_pct="10.5")).status_code == 400
        assert self.used("prefinal") + self.used("final") <= 100

    def test_flexible_mix_of_assessment_types_inside_a_period(self, app):
        """Teachers choose the mix: 2 midterms + quizzes + assignments fill the prefinal exactly."""
        c = login(app, INSTRUCTOR)
        sql("DELETE FROM grade_history")
        mix = [("Midterm 1", 15), ("Midterm 2", 15), ("Quiz 1", 7.5), ("Quiz 2", 7.5),
               ("Assignment 1", 7.5), ("Assignment 2", 7.5)]
        for i, (name, weight) in enumerate(mix):
            r = post(c, self.url(), **self.marks(assessment=name, assessed_on=f"2026-10-{i + 1:02d}",
                                                 weight_pct=str(weight)))
            assert r.status_code == 302, name
        assert self.used("prefinal") == 60
        assert post(c, self.url(), **self.marks(assessment="Extra", assessed_on="2026-10-20",
                                                weight_pct="0.5")).status_code == 400

    def test_editing_an_assessment_does_not_count_against_itself(self, app):
        c = login(app, INSTRUCTOR)
        base = self.marks(assessment="Quiz 1", assessed_on="2026-09-04", weight_pct="20",
                          edit_assessment="Quiz 1", edit_assessed_on="2026-09-04")
        assert post(c, self.url(), **base).status_code == 302          # 50 - 10 + 20 = 60
        assert self.used("prefinal") == 60
        base["weight_pct"] = "20.5"
        assert post(c, self.url(), **base).status_code == 400

    def test_course_grade_is_the_weighted_average_of_all_posted_assessments(self, app):
        c = login(app, INSTRUCTOR)
        sid, course = uid(STUDENT), cid(PM)
        scores = sql("SELECT score FROM grade_history gh JOIN enrollments e ON e.id=gh.enrollment_id "
                     "WHERE e.student_id=? AND e.course_id=?", (sid, course))
        post(c, self.url(), **self.marks(assessment="Final exam", assessed_on="2026-12-20", weight_pct="40",
                                         period="final", scores=100))
        expected = (sum(s[0] for s in scores) * 10 + 100 * 40) / (len(scores) * 10 + 40)
        got = sql("SELECT grade FROM enrollments WHERE student_id=? AND course_id=?", (sid, course))[0][0]
        assert abs(got - expected) < 0.01

    def test_mark_outside_range_is_refused(self, app):
        r = post(login(app, INSTRUCTOR), self.url(), **self.marks(scores=101))
        assert r.status_code == 400 and "Enter a mark from 0 to 100" in text(r)

    def test_no_marks_at_all_is_refused(self, app):
        data = self.marks()
        for k in list(data):
            if k.startswith("score_"):
                data[k] = ""
        r = post(login(app, INSTRUCTOR), self.url(), **data)
        assert r.status_code == 400 and "at least one student" in text(r)

    def test_delete_assessment_frees_its_weight_and_recalculates_grades(self, app):
        c = login(app, INSTRUCTOR)
        r = post(c, self.url() + "/delete", assessment="Quiz 1", assessed_on="2026-09-04")
        assert r.status_code == 302
        assert self.used("prefinal") == 40
        assert "20% still free" in text(c.get(self.url()))

    def test_deleting_every_assessment_returns_grades_to_not_posted(self, app):
        c = login(app, INSTRUCTOR)
        for name, day in sql("SELECT DISTINCT assessment, assessed_on FROM grade_history gh "
                             "JOIN enrollments e ON e.id=gh.enrollment_id WHERE e.course_id=?", (cid(PM),)):
            post(c, self.url() + "/delete", assessment=name, assessed_on=day)
        assert sql("SELECT COUNT(*) FROM enrollments WHERE course_id=? AND grade IS NOT NULL", (cid(PM),))[0][0] == 0

    def test_other_instructor_cannot_open_or_delete(self, app):
        c = login(app, INSTRUCTOR2)
        assert c.get(self.url()).status_code == 404
        assert post(c, self.url() + "/delete", assessment="Quiz 1", assessed_on="2026-09-04").status_code == 404
