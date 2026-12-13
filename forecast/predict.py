"""Runtime side of the forecast: pure Python (no Flask, no ML library); reads forecast/model.json.

Four things are computed here:
  * forecast()      expected final grade, a likely range and the chance of reaching each target,
                    for the whole course AND for every grading period (prefinal and final)
  * period_forecast() the same for one period (for example 60% prefinal, 40% final)
  * required_score() what a student must average on the remaining work to reach a target (exact maths)
  * scenario()      a what-if: the final grade if the student scores X on the remaining work
Grades follow the app's rule: final = (grade so far x posted weight + remaining score x remaining weight) / 100.
"""
import json
import math
import os
from functools import lru_cache

from forecast.features import FEATURE_HINTS, FEATURES, build_features

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model.json")
Z80 = 1.2816                                    # two-sided 80% interval
_LABELS = {key: (label, unit) for key, label, unit in FEATURES}


@lru_cache(maxsize=1)
def load_model():
    """The trained model, or None when forecast/model.json is missing (the app still works)."""
    try:
        with open(MODEL_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def model_info():
    m = load_model()
    if m is None:
        return None
    return {"trained_on": m["trained_on"], "target": m["target"], "metrics": m["metrics"]}


def _cdf(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def _clip(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def expected_remaining(feats):
    """Model estimate of the average score on the remaining work: (score, sd, drivers) or None."""
    m = load_model()
    if m is None:
        return None
    z, drivers = m["intercept"], []
    for key, mean, scale, coef in zip(m["features"], m["mean"], m["scale"], m["coef"]):
        effect = coef * (feats[key] - mean) / scale            # points versus an average student
        z += effect
        label, unit = _LABELS[key]
        value = f"{feats[key]:+.1f}" if key == "slope" else f"{feats[key]:.0f}"
        drivers.append({"key": key, "name": label, "value": value + unit, "effect": effect,
                        "hint": FEATURE_HINTS.get(key, "")})
    score = _clip(z)
    sd = max(m["sd_min"], (m["sd_intercept"] + m["sd_per_spread"] * feats["spread"]) * 1.2533)
    # direction and relative size of every driver, strongest first
    big = max((abs(d["effect"]) for d in drivers), default=0) or 1.0
    for d in drivers:
        d["direction"] = "up" if d["effect"] > 0.3 else "down" if d["effect"] < -0.3 else "flat"
        d["share"] = round(abs(d["effect"]) * 100 / big)
    drivers.sort(key=lambda d: -abs(d["effect"]))
    return score, sd, drivers


def final_from(grade, recorded, remaining_score, total=100.0):
    """Final grade if the remaining work averages `remaining_score` (the app's weighting rule)."""
    rest = max(0.0, total - recorded)
    return (grade * min(recorded, total) + remaining_score * rest) / total


def required_score(grade, recorded, target, total=100.0):
    """Average score needed on the remaining work to reach `target`; None when nothing remains."""
    rest = total - recorded
    if rest <= 0:
        return None
    return (target * total - grade * recorded) / rest


def forecast(scores, grade, recorded, absence_pct, class_avg, targets, total=100.0, periods=None):
    """Forecast for one course.

    scores    results so far in percent, oldest first
    grade     grade so far (weighted over the posted assessments)
    recorded  total weight of the posted assessments, in percent of the course grade
    targets   [(name, threshold)], for example [("Reach the minimum", 50), ("On track", 70)]
    periods   optional [{key, label, cap, recorded, points}]: the grading periods. `cap` is the share
              of the course grade, `recorded` the weight already posted in it and `points` the
              course-grade points already earned in it (so prefinal 42 of 60 and final 0 of 40).
              Their caps add up to `total`, which keeps the whole grade at or below 100%.
    """
    rest = max(0.0, total - recorded)
    out = {"available": False, "reason": None, "recorded": recorded, "remaining": rest,
           "complete": rest <= 0 and grade is not None, "targets": [], "grade": grade}
    if grade is None or not scores:
        out["reason"] = "no_results"
        return out
    feats = build_features(scores, grade, absence_pct, class_avg)
    out["features"] = feats
    est = expected_remaining(feats)
    if out["complete"]:                            # every assessment is posted: nothing to forecast
        out.update(available=True, final=_band_range(grade, grade, grade))
        out["targets"] = [_target(n, t, grade, recorded, None, None, total) for n, t in targets]
        out["periods"] = [period_forecast(p, None, None, targets) for p in periods or []]
        return out
    if est is None:
        out["reason"] = "no_model"
        return out
    exp, sd, drivers = est
    mean_final = final_from(grade, recorded, exp, total)
    sd_final = sd * rest / total
    out.update(available=True, expected_remaining=exp, remaining_sd=sd, drivers=drivers,
               baseline=load_model()["intercept"],          # model's estimate for an average student
               final=_band_range(mean_final, _clip(mean_final - Z80 * sd_final),
                                 _clip(mean_final + Z80 * sd_final)),
               final_sd=sd_final, feats=feats)
    out["targets"] = [_target(n, t, grade, recorded, exp, sd, total) for n, t in targets]
    out["periods"] = [period_forecast(p, exp, sd, targets) for p in periods or []]
    return out


def period_forecast(period, exp, sd, targets):
    """Forecast for ONE grading period, as a percentage of that period.

    period   {key, label, cap, recorded, points}; points are course-grade points (0..cap)
    exp, sd  model estimate (and its error) for the average score on work still to come, or None
    A period that is fully posted is exact. Otherwise the earned points are added to what the
    remaining part of the period is expected to give, the same way the course grade is made.
    """
    cap = float(period["cap"])
    rec = max(0.0, min(float(period["recorded"]), cap))
    pts = float(period["points"])
    rest = max(0.0, cap - rec)
    out = dict(period, recorded=rec, remaining=rest, available=False, targets=[],
               graded_avg=(pts * 100 / rec) if rec else None,
               complete=rest <= 1e-9 and rec > 0, result=None)
    if out["complete"]:
        mean = pts * 100 / cap
        out.update(available=True, result=_band_range(mean, mean, mean))
        out["targets"] = [{"name": n, "threshold": t, "need": None, "reached": mean >= t,
                           "chance": 1.0 if mean >= t else 0.0, "state": "done"}
                          for n, t in targets]
        return out
    if exp is None or rest <= 0:
        return out
    mean = (pts + exp * rest / 100) * 100 / cap
    sd_pct = sd * rest / cap                       # error on the period's own percentage scale
    out.update(available=True, expected_remaining=exp,
               result=_band_range(mean, _clip(mean - Z80 * sd_pct), _clip(mean + Z80 * sd_pct)))
    for name, thr in targets:
        need = (thr * cap / 100 - pts) * 100 / rest          # score needed on this period's rest
        state, chance = _chance(need, exp, sd)
        out["targets"].append({"name": name, "threshold": thr, "need": need, "chance": chance,
                               "state": state})
    return out


def _chance(need, exp, sd):
    """(state, chance) of averaging at least `need` on the work still to come."""
    if need <= 0:
        return "secured", 1.0
    if need > 100:
        return "impossible", 0.0
    chance = 1 - _cdf((need - exp) / sd) if sd else float(exp >= need)
    return ("likely" if chance >= 0.7 else "possible" if chance >= 0.3 else "unlikely"), chance


def _band_range(mean, low, high):
    return {"mean": mean, "low": low, "high": high}


def _target(name, threshold, grade, recorded, exp, sd, total):
    """Chance of reaching `threshold` and the score needed on the remaining work."""
    need = required_score(grade, recorded, threshold, total)
    if need is None:                               # everything posted: it is already decided
        return {"name": name, "threshold": threshold, "need": None, "reached": grade >= threshold,
                "chance": 1.0 if grade >= threshold else 0.0, "state": "done"}
    state, chance = _chance(need, exp, sd)
    return {"name": name, "threshold": threshold, "need": need, "chance": chance, "state": state}


def scenario(grade, recorded, remaining_score, total=100.0):
    """What-if: final grade if the remaining work averages `remaining_score` (0-100)."""
    return final_from(grade, recorded, _clip(remaining_score), total)


def expected_with_absences(feats, extra_absence_pct):
    """Model estimate of the remaining score if the student misses more classes (what-if)."""
    changed = dict(feats, absence_pct=feats["absence_pct"] + extra_absence_pct)
    est = expected_remaining(changed)
    return est[0] if est else None
