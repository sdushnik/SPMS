"""UNIT TESTS: the business rules as plain functions (no web pages, no database).

Each class lists the user stories whose rule it checks. Thresholds come from config.py.
"""
import pytest

import services as svc


@pytest.fixture
def ctx(app):
    with app.app_context():
        yield app


# ---- Stories 4, 6, 14, 17: attendance rule (15 classes = 100%, retake above 30%) -------------
class TestAttendanceRule:
    @pytest.mark.parametrize("absent,status,pct", [
        (0, "ok", 0.0), (2, "ok", 13.3), (3, "warning", 20.0),
        (4, "warning", 26.7), (5, "exceeded", 33.3), (15, "exceeded", 100.0)])
    def test_status_by_number_of_absences(self, ctx, absent, status, pct):
        stats = svc.attendance_stats(held=15, present=15 - absent)
        assert stats["status"] == status
        assert round(stats["absence_pct"], 1) == pct

    def test_exactly_30_percent_is_still_allowed(self, ctx):
        # 4 of 15 = 26.7% is allowed, the 5th absence (33.3%) is the first over the limit
        assert svc.attendance_stats(15, 11)["status"] != "exceeded"
        assert svc.attendance_stats(15, 10)["status"] == "exceeded"

    def test_denominator_is_the_whole_semester_not_classes_held(self, ctx):
        stats = svc.attendance_stats(held=3, present=2)       # 1 absence after only 3 classes
        assert round(stats["absence_pct"], 1) == 6.7 and stats["status"] == "ok"
        assert stats["total"] == 15 and stats["remaining"] == 12

    def test_can_miss_counts_down_to_zero(self, ctx):
        assert svc.attendance_stats(12, 9)["can_miss"] == 1   # 3 absent, 4 allowed
        assert svc.attendance_stats(12, 8)["can_miss"] == 0
        assert svc.attendance_stats(12, 7)["can_miss"] == 0   # never negative

    def test_no_records_is_not_reported_as_good_standing(self, ctx):
        stats = svc.attendance_stats(0, 0)
        assert stats["status"] == "none" and stats["absence_pct"] is None

    def test_limit_comes_from_config(self, ctx):
        ctx.config["ABSENCE_LIMIT_PCT"] = 25                  # Story 6 / test 6.7
        assert svc.attendance_stats(15, 11)["status"] == "exceeded"   # 4 of 15 = 26.7% > 25%


# ---- Stories 3, 5: grade bands ---------------------------------------------------------------
class TestGradeBands:
    @pytest.mark.parametrize("grade,band", [
        (None, "none"), (100, "excellent"), (85, "excellent"), (84.9, "ontrack"), (70, "ontrack"),
        (69.9, "support"), (60, "support"), (59.9, "medium"), (40, "medium"), (39.9, "critical"), (0, "critical")])
    def test_band_edges(self, ctx, grade, band):
        assert svc.grade_band(grade)[0] == band


# ---- Stories 8, 9: performance trend ---------------------------------------------------------
class TestTrendRule:
    def test_improving_at_plus_3(self, ctx):
        assert svc.trend_stats([70, 70, 73, 73])["status"] == "up"

    def test_stable_at_plus_2_5(self, ctx):
        assert svc.trend_stats([70, 70, 72, 73])["status"] == "flat"

    def test_declining_at_minus_3(self, ctx):
        assert svc.trend_stats([80, 80, 77, 77])["status"] == "down"

    def test_fewer_than_three_results_is_not_enough_data(self, ctx):
        assert svc.trend_stats([70, 90])["status"] == "none"
        assert svc.trend_stats([])["label"] == "Not enough data"

    def test_threshold_comes_from_config(self, ctx):
        ctx.config["TREND_THRESHOLD"] = 7                     # Story 8 / test 8.7
        assert svc.trend_stats([70, 70, 76, 77])["status"] == "flat"


# ---- Stories 10-16: course risk points -------------------------------------------------------
def course(grade, held, present, scores):
    return {"grade": grade, "att": svc.attendance_stats(held, present),
            "trend": svc.trend_stats(scores)}


class TestRiskRule:
    def test_healthy_course_is_low(self, ctx):
        risk = svc.course_risk(course(88, 12, 12, [86, 87, 88, 88, 88]))
        assert (risk["level"], risk["points"]) == ("low", 0)

    def test_grade_below_40_is_three_points(self, ctx):
        assert svc.course_risk(course(35, 12, 12, [35, 35, 35]))["points"] == 3

    def test_grade_40_to_59_is_two_points(self, ctx):
        assert svc.course_risk(course(55, 12, 12, [55, 55, 55]))["points"] == 2

    def test_grade_60_to_69_is_two_points(self, ctx):
        assert svc.course_risk(course(65, 12, 12, [65, 65, 65]))["points"] == 2

    def test_absences_over_limit_add_three_points(self, ctx):
        assert svc.course_risk(course(88, 12, 7, [88, 88, 88]))["points"] == 3   # 5 of 15

    def test_close_to_limit_adds_two_and_few_absences_add_none(self, ctx):
        assert svc.course_risk(course(88, 12, 9, [88, 88, 88]))["points"] == 2   # 3 of 15
        assert svc.course_risk(course(88, 12, 11, [88, 88, 88]))["points"] == 0  # 1 of 15

    def test_declining_trend_adds_one_point_only_from_five_points_drop(self, ctx):
        assert svc.course_risk(course(88, 12, 12, [90, 90, 85, 85]))["points"] == 1   # -5
        assert svc.course_risk(course(88, 12, 12, [90, 90, 86, 86]))["points"] == 0   # -4

    def test_high_from_four_points_medium_from_one(self, ctx):
        assert svc.course_risk(course(55, 12, 7, [60, 60, 55, 55]))["level"] == "high"    # 2+3+1
        assert svc.course_risk(course(88, 12, 9, [88, 88, 88]))["level"] == "medium"

    def test_no_grade_and_no_warning_cannot_be_calculated(self, ctx):
        risk = svc.course_risk(course(None, 0, 0, []))
        assert risk["level"] == "none"

    def test_factor_points_always_add_up_to_course_points(self, ctx):
        c = course(55, 12, 7, [60, 60, 55, 55])
        risk = svc.course_risk(c)
        assert sum(f["points"] for f in svc.risk_factors(c)) == risk["points"]

    def test_high_threshold_comes_from_config(self, ctx):
        ctx.config["RISK_HIGH_AT"] = 2                        # Story 12 / test 12.8
        assert svc.course_risk(course(88, 12, 9, [88, 88, 88]))["level"] == "high"


# ---- Story 17: student warnings ---------------------------------------------------------------
class TestWarningRules:
    def row(self, grade, held, present):
        return {"course_id": 1, "course_name": "Cloud Computing", "grade": grade,
                "att": svc.attendance_stats(held, present)}

    def codes(self, *rows):
        return sorted(code for (_cid, code) in svc.student_warning_conditions(list(rows)))

    def test_no_warning_for_a_healthy_course(self, ctx):
        assert self.codes(self.row(88, 12, 12)) == []

    def test_critical_grade_warning_below_40(self, ctx):
        assert self.codes(self.row(39, 12, 12)) == ["grade_critical"]

    def test_grade_between_40_and_59_gives_no_retake_and_no_critical_warning(self, ctx):
        assert self.codes(self.row(46, 12, 12)) == []

    def test_early_warning_at_20_percent_absences(self, ctx):
        assert self.codes(self.row(88, 12, 9)) == ["absence_warning"]

    def test_retake_warning_only_from_attendance(self, ctx):
        assert self.codes(self.row(88, 12, 7)) == ["absence_exceeded"]
        assert "grade_retake" not in self.codes(self.row(5, 12, 12))   # a grade never means retake

    def test_nothing_without_grade_and_records(self, ctx):
        assert self.codes(self.row(None, 0, 0)) == []
