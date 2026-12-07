"""Train the final-grade forecast model and write forecast/model.json.

    pip install -r requirements-ml.txt
    python forecast/train.py                 # simulated students (default)
    python forecast/train.py --csv data.csv  # real history, see below

WHAT IS PREDICTED
    The student's average score on the work that is still to come (for example the final exam).
    forecast/predict.py then turns it into an expected FINAL grade by weighting it with the
    part of the grade that is already posted.

THE MODEL
    Ridge regression (linear, regularised) on six inputs (forecast/features.py), plus a second small
    linear model that predicts the size of the error from how much the student's results vary, so
    steady students get a narrow range and erratic ones a wide range. Runtime needs no ML library.

DATA
    The prototype has ~10 students, far too few to learn from. By default the script simulates
    courses (class level, student ability, drift, noise, absence habits). The reported errors are
    therefore about the simulator, NOT about real students. With real history export one row per
    student-course to a CSV with the columns
        grade, recent_avg, slope, spread, absence_pct, class_avg, target
    (target = the student's real average on the work that was still to come) and run with --csv.
"""
import argparse
import csv
import json
import os
import sys

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from forecast.features import FEATURE_KEYS, slope, spread  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CLASSES = 15            # classes per semester (config.SEMESTER_CLASSES)
Z80 = 1.2816            # 80% two-sided interval


def simulate(n, seed):
    """n simulated student-course records, observed after 2-5 of 5 semester assessments."""
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(n):
        cohort = np.clip(rng.normal(68, 7), 45, 90)               # level of the class
        ability = np.clip(rng.normal(cohort, 12), 20, 98)
        drift = rng.normal(0, 2.5)                                # gain/loss per assessment
        scores = np.clip(ability + drift * (np.arange(5) - 2) + rng.normal(0, 6, 5), 0, 100)
        seen = int(rng.choice([2, 3, 4, 5]))
        habit = np.clip(0.12 + (70 - ability) / 250 + rng.normal(0, 0.07), 0.01, 0.6)
        absent_now = rng.binomial(round(CLASSES * seen / 5), habit)
        absent_later = rng.binomial(CLASSES - round(CLASSES * seen / 5), habit)
        total_abs_pct = (absent_now + absent_later) * 100 / CLASSES
        # the work still to come: results keep drifting a little, absences cost points, exams are noisier
        remaining = np.clip(ability + drift * 1.5 - 0.2 * total_abs_pct + rng.normal(0, 8), 0, 100)
        seen_scores = scores[:seen]
        rows.append((seen_scores.mean(), seen_scores[-2:].mean(), slope(list(seen_scores)),
                     spread(list(seen_scores)), absent_now * 100 / CLASSES,
                     cohort + rng.normal(0, 2), remaining))
    return np.array(rows, dtype=float)


def load_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return np.array([[float(r[k]) for k in FEATURE_KEYS] + [float(r["target"])]
                         for r in csv.DictReader(fh)], dtype=float)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv")
    ap.add_argument("--n", type=int, default=8000)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    data = load_csv(args.csv) if args.csv else simulate(args.n, args.seed)
    source = f"csv:{os.path.basename(args.csv)}" if args.csv else f"simulated (n={len(data)}, seed={args.seed})"
    X, y = data[:, :-1], data[:, -1]
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25, random_state=args.seed)

    scaler = StandardScaler().fit(Xtr)
    reg = Ridge(alpha=1.0).fit(scaler.transform(Xtr), ytr)
    res_tr = ytr - reg.predict(scaler.transform(Xtr))
    # error size ~ a + b * spread  (mean |error| fitted linearly; x1.2533 turns it into a std)
    spread_col = FEATURE_KEYS.index("spread")
    b, a = np.polyfit(Xtr[:, spread_col], np.abs(res_tr), 1)
    pred = np.clip(reg.predict(scaler.transform(Xte)), 0, 100)
    sd = np.maximum(4.0, (a + b * Xte[:, spread_col]) * 1.2533)
    err = yte - pred
    grade_col, recent_col = FEATURE_KEYS.index("grade"), FEATURE_KEYS.index("recent_avg")
    metrics = {
        "test_records": int(len(yte)),
        "mae": round(float(np.abs(err).mean()), 2),
        "baseline_mae_grade_so_far": round(float(np.abs(yte - Xte[:, grade_col]).mean()), 2),
        "baseline_mae_latest_results": round(float(np.abs(yte - Xte[:, recent_col]).mean()), 2),
        "interval80_coverage": round(float((np.abs(err) <= Z80 * sd).mean()), 3),
        "interval80_mean_width": round(float((2 * Z80 * sd).mean()), 1),
    }
    model = {
        "type": "ridge_regression",
        "trained_on": source,
        "target": "average score on the work still to come",
        "features": list(FEATURE_KEYS),
        "mean": scaler.mean_.round(6).tolist(),
        "scale": scaler.scale_.round(6).tolist(),
        "coef": reg.coef_.round(6).tolist(),
        "intercept": round(float(reg.intercept_), 6),
        "sd_intercept": round(float(a), 6),
        "sd_per_spread": round(float(b), 6),
        "sd_min": 4.0,
        "metrics": metrics,
    }
    path = os.path.join(HERE, "model.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(model, fh, indent=2)
    print("Saved", path)
    print(json.dumps(metrics, indent=2))
    print("coefficients (per 1 std):", dict(zip(FEATURE_KEYS, model["coef"])))
    print("error size: a=%.2f b=%.3f" % (a, b))


if __name__ == "__main__":
    main()
