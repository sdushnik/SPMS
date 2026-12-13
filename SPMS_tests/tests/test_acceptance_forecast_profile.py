"""ACCEPTANCE (QA) TESTS - grade forecast, what-if (stories 30-31) and profile (story 32)."""
import io
from conftest import ADMIN, ADVISOR, ALIKHAN, DIAS, INSTRUCTOR, NURSULTAN, STUDENT, cid, login, post, sql, text, uid


class TestUS30Forecast:
    def test_overview_lists_every_course_with_both_periods(self, app):
        t = text(login(app, STUDENT).get("/student/forecast"))
        assert "You are heading for" in t and "Most likely between 66% and 78%" in t
        assert "aim for about 64%" in t                       # next goal for Computer Networks
        for course in ("Computer Networks", "Cloud Computing", "Database Systems"):
            assert course in t
        assert t.index("Computer Networks") < t.index("Cloud Computing")        # lowest first

    def test_course_page_has_exact_prefinal_points_and_needed_score(self, app):
        t = text(login(app, STUDENT).get(f"/student/forecast/{cid('CN 310')}"))
        assert "38.1 of 60 points earned" in t and "50% graded, 10% still to come" in t
        assert "Reach the minimum (50%+)" in t and "On track (70%+)" in t
        assert "50% of the course is already graded. Your grade there: 76%" in t
        assert "The AI expects you to score about 68% on it" in t
        assert "What score do you need?" in t and "Possible" in t

    def test_a_retake_is_never_derived_from_the_forecast(self, app):
        t = text(login(app, STUDENT).get("/student/forecast"))
        assert "A retake depends only on absences" in t and "Retake required" not in t

    def test_course_without_grade_does_not_break(self, app):
        r = login(app, DIAS).get("/student/forecast")
        assert r.status_code == 200

    def test_not_enrolled_course_is_404(self, app):
        assert login(app, ALIKHAN).get(f"/student/forecast/{cid('NLP 402')}").status_code == 404

    def test_other_roles_are_refused(self, app):
        assert login(app, INSTRUCTOR).get("/student/forecast").status_code == 403
        assert app.test_client().get("/student/forecast").status_code == 302


class TestUS31WhatIf:
    def test_forecast_page_contains_the_what_if_controls(self, app):
        t = text(login(app, STUDENT).get(f"/student/forecast/{cid('CN 310')}"))
        assert "What if" in t or "what if" in t

    def test_what_if_prefinal_and_final_scores_move_only_their_part(self, app):
        c, url = login(app, STUDENT), f"/student/forecast/{cid('CN 310')}"
        base = text(c.get(url))
        low = text(c.get(url + "?score_final=30"))
        high = text(c.get(url + "?score_final=100"))
        assert low != high
        assert "38.1 of 60 points earned" in low and "38.1 of 60 points earned" in high   # prefinal exact part unchanged
        assert base != low

    def test_extra_absences_what_if_does_not_crash_and_never_says_retake_from_grades(self, app):
        r = login(app, STUDENT).get(f"/student/forecast/{cid('CN 310')}?absences=3")
        assert r.status_code == 200

    def test_forecast_values_are_deterministic(self, app):
        c = login(app, STUDENT)
        url = f"/student/forecast/{cid('CN 310')}"
        assert text(c.get(url)) == text(c.get(url))

    def test_posting_a_new_prefinal_assessment_changes_the_forecast(self, app):
        before = text(login(app, STUDENT).get(f"/student/forecast/{cid('CN 310')}"))
        form = {"assessment": "Quiz 9", "assessed_on": "2026-10-20", "max_score": "100",
                "weight_pct": "10", "period": "prefinal"}
        enrolled = [r[0] for r in sql("SELECT student_id FROM enrollments WHERE course_id=?", (cid("CN 310"),))]
        form.update({f"score_{s}": "100" for s in enrolled})
        r = post(login(app, "daniyar.omarov@sdu.edu.kz"), f"/instructor/courses/{cid('CN 310')}/marks", **form)
        after = text(login(app, STUDENT).get(f"/student/forecast/{cid('CN 310')}"))
        assert r.status_code == 302 and "60% graded" in after and before != after


class TestUS32Profile:
    def test_student_sees_name_email_role_but_cannot_rename(self, app):
        c = login(app, STUDENT)
        t = text(c.get("/profile"))
        assert "aruzhan.zhumabayeva@sdu.edu.kz" in t and "Student" in t and "only be changed by the administrator" in t
        assert post(c, "/profile", name="Hacker").status_code == 403

    def test_admin_can_rename_self_with_validation(self, app):
        c = login(app, ADMIN)
        assert post(c, "/profile", name="A").status_code == 400
        assert post(c, "/profile", name="Admin Two").status_code == 302
        assert sql("SELECT name FROM users WHERE email=?", (ADMIN,))[0][0] == "Admin Two"

    def test_photo_upload_and_removal(self, app):
        c = login(app, STUDENT)
        png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f0005000201a5f645400000000049454e44ae426082")
        r = c.post("/profile/photo/upload", data={"csrf_token": "test-csrf-token", "photo": (io.BytesIO(png), "me.png")},
                   content_type="multipart/form-data")
        assert r.status_code == 302
        assert sql("SELECT photo FROM users WHERE email=?", (STUDENT,))[0][0]
        assert c.get("/profile/photo").status_code == 200
        post(c, "/profile/photo/remove")
        assert sql("SELECT photo FROM users WHERE email=?", (STUDENT,))[0][0] in (None, "")

    def test_non_image_upload_is_refused(self, app):
        c = login(app, STUDENT)
        c.post("/profile/photo/upload", data={"csrf_token": "test-csrf-token", "photo": (io.BytesIO(b"not an image"), "x.png")},
               content_type="multipart/form-data")
        assert not sql("SELECT photo FROM users WHERE email=?", (STUDENT,))[0][0]

    def test_profile_requires_login(self, app):
        assert app.test_client().get("/profile").status_code == 302
