"""Inputs of the forecast model. Shared by training (forecast/train.py) and the app."""
import math

# key, label shown to the student, unit
FEATURES = (
    ("grade", "Your grade so far", "%"),
    ("recent_avg", "Average of your latest 2 results", "%"),
    ("slope", "Direction of your results", " pts per assessment"),
    ("spread", "How much your results vary", " pts"),
    ("absence_pct", "Your absences (share of the semester)", "%"),
    ("class_avg", "Average grade of your class", "%"),
)
FEATURE_KEYS = tuple(f[0] for f in FEATURES)


def slope(scores):
    """Least-squares change per assessment (oldest first); 0 with fewer than 3 results."""
    n = len(scores)
    if n < 3:
        return 0.0
    mx, my = (n - 1) / 2, sum(scores) / n
    den = sum((i - mx) ** 2 for i in range(n))
    return sum((i - mx) * (s - my) for i, s in enumerate(scores)) / den


def spread(scores):
    """Standard deviation of the results; 0 with fewer than 2 results."""
    n = len(scores)
    if n < 2:
        return 0.0
    mean = sum(scores) / n
    return math.sqrt(sum((s - mean) ** 2 for s in scores) / (n - 1))


def build_features(scores, grade, absence_pct, class_avg):
    """Feature dict from a student's results (percent, oldest first) in one course."""
    recent = sum(scores[-2:]) / len(scores[-2:]) if scores else grade
    return {"grade": float(grade), "recent_avg": float(recent), "slope": slope(scores),
            "spread": spread(scores), "absence_pct": float(absence_pct or 0.0),
            "class_avg": float(class_avg if class_avg is not None else grade)}
