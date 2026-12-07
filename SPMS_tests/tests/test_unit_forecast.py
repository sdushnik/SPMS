"""UNIT TESTS: grade forecast and what-if (stories 30 and 31). Pure functions, no web, no database."""
import pytest

from forecast import features, predict

TARGETS = [("Reach the minimum", 50), ("Pass without support", 60), ("On track", 70), ("Excellent", 85)]


class TestFeatures:
    def test_slope_of_rising_results_is_positive(self):
        assert features.slope([60, 70, 80, 90]) == pytest.approx(10.0)

    def test_slope_needs_three_results(self):
        assert features.slope([60, 90]) == 0.0

    def test_spread_is_the_standard_deviation(self):
        assert features.spread([70, 70, 70]) == 0.0
        assert features.spread([60, 80]) == pytest.approx(14.142, abs=0.01)

    def test_build_features_uses_the_latest_two_results(self):
        f = features.build_features([50, 60, 70, 90], grade=67.5, absence_pct=6.7, class_avg=70)
        assert f["recent_avg"] == 80 and f["grade"] == 67.5 and f["class_avg"] == 70


class TestExactArithmetic:
    def test_final_grade_formula(self):
        # 74% on the 50% already graded, 80% on the remaining 50%  ->  77%
        assert predict.final_from(74, 50, 80) == pytest.approx(77.0)

    def test_score_needed_for_a_target(self):
        # 70% needed overall, 60% so far on 50% of the grade: needs 80% on the rest
        assert predict.required_score(60, 50, 70) == pytest.approx(80.0)

    def test_nothing_remaining_means_no_required_score(self):
        assert predict.required_score(70, 100, 70) is None

    def test_what_if_is_clipped_to_0_100(self):
        assert predict.scenario(60, 50, 140) == predict.scenario(60, 50, 100)
        assert predict.scenario(60, 50, -20) == predict.scenario(60, 50, 0)

    def test_grade_can_never_exceed_100(self):
        assert predict.scenario(100, 60, 100) == pytest.approx(100.0)


class TestForecast:
    PERIODS = [dict(key="prefinal", label="Prefinal", cap=60, recorded=50, points=37.0),
               dict(key="final", label="Final", cap=40, recorded=0, points=0.0)]

    def run(self, periods=None, **kw):
        args = dict(scores=[72, 74, 73, 75, 76], grade=74.0, recorded=50, absence_pct=6.7,
                    class_avg=68, targets=TARGETS, total=100, periods=periods or self.PERIODS)
        args.update(kw)
        return predict.forecast(**args)

    def test_range_surrounds_the_expected_grade(self):
        f = self.run()
        assert f["available"] and f["final"]["low"] <= f["final"]["mean"] <= f["final"]["high"]

    def test_period_points_add_up_to_the_course_grade(self):
        f = self.run()
        points = sum(p["result"]["mean"] * p["cap"] / 100 for p in f["periods"])
        assert points == pytest.approx(f["final"]["mean"], abs=0.01)

    def test_a_finished_period_is_exact_and_the_other_is_still_forecast(self):
        periods = [dict(self.PERIODS[0], recorded=60, points=44.0), self.PERIODS[1]]
        f = self.run(periods=periods, grade=73.3, recorded=60)
        pre, fin = f["periods"]
        assert pre["complete"] and pre["result"]["mean"] == pytest.approx(73.3, abs=0.05)
        assert pre["result"]["low"] == pre["result"]["high"]
        assert not fin["complete"] and fin["result"]["low"] < fin["result"]["high"]

    def test_everything_graded_means_nothing_to_forecast(self):
        periods = [dict(self.PERIODS[0], recorded=60, points=44.0),
                   dict(self.PERIODS[1], recorded=40, points=29.0)]
        f = self.run(periods=periods, grade=73.0, recorded=100)
        assert f["complete"] and f["final"]["mean"] == pytest.approx(73.0)

    def test_no_results_gives_no_forecast(self):
        f = predict.forecast([], None, 0, 0, None, TARGETS)
        assert not f["available"] and f["reason"] == "no_results"

    def test_target_states(self):
        f = self.run()
        states = {t["name"]: t["state"] for t in f["targets"]}
        assert states["Reach the minimum"] == "secured" or states["Reach the minimum"] == "likely"
        assert states["Excellent"] in ("unlikely", "impossible")

    def test_chances_are_probabilities(self):
        for t in self.run()["targets"]:
            assert 0.0 <= t["chance"] <= 1.0

    def test_more_absences_lower_the_expected_score(self):
        feats = features.build_features([72, 74, 73, 75, 76], 74.0, 6.7, 68)
        base = predict.expected_remaining(feats)[0]
        worse = predict.expected_with_absences(feats, 20.0)
        assert worse < base
