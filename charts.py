"""Tiny dependency-free SVG line charts for grade trends (Stories 8, 9)."""
from markupsafe import Markup, escape


def _scale(values):
    lo, hi = min(values) - 5, max(values) + 5
    if hi - lo < 20:                       # keep small changes looking small
        mid = (hi + lo) / 2
        lo, hi = mid - 10, mid + 10
    return max(0, lo), min(100, hi)


def line_chart(scores, labels=None, compare=None, status="flat", small=False):
    """Inline SVG. scores: oldest first. compare: optional second (dashed) series."""
    if not scores:
        return Markup("")
    compare = compare or []
    lo, hi = _scale(list(scores) + list(compare))
    if small:
        w, h, left, right, top, bottom = 160, 46, 6, 8, 6, 6
    else:
        w, h, left, right, top, bottom = 560, 240, 46, 44, 18, 38
    n = max(len(scores), len(compare))

    def x(i):
        return left + ((w - left - right) / 2 if n == 1 else i * (w - left - right) / (n - 1))

    def y(v):
        return top + (hi - v) * (h - top - bottom) / (hi - lo)

    def path(series):
        return " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(series))

    out = [f'<svg class="chart {"spark" if small else "chart-big"}" viewBox="0 0 {w} {h}" '
           f'role="img" aria-label="Results over time: {escape(", ".join(f"{v:.0f}" for v in scores))}">']
    if not small:
        for k in range(5):                 # horizontal grid + axis labels
            v = lo + (hi - lo) * k / 4
            out.append(f'<line class="chart-grid" x1="{left}" x2="{w - right}" '
                       f'y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
                       f'<text class="chart-text" x="{left - 8}" y="{y(v) + 4:.1f}" '
                       f'text-anchor="end">{v:.0f}</text>')
        for i, label in enumerate(labels or []):
            out.append(f'<text class="chart-text" x="{x(i):.1f}" y="{h - 12}" '
                       f'text-anchor="middle">{escape(label)}</text>')
    if len(compare) > 1:
        out.append(f'<polyline class="chart-compare" points="{path(compare)}"/>')
    if len(scores) > 1:
        out.append(f'<polyline class="chart-line chart-{status}" points="{path(scores)}"/>')
    for i, v in enumerate(scores):
        if small and i < len(scores) - 1:
            continue                       # sparkline: only mark the latest result
        tip = f"{escape(labels[i]) + ': ' if labels else ''}{v:.0f}%"
        out.append(f'<circle class="chart-dot chart-{status}" cx="{x(i):.1f}" cy="{y(v):.1f}" '
                   f'r="{3.5 if small else 5}"><title>{tip}</title></circle>')
        if not small:
            out.append(f'<text class="chart-value" x="{x(i):.1f}" y="{y(v) - 10:.1f}" '
                       f'text-anchor="middle">{v:.0f}</text>')
    out.append("</svg>")
    return Markup("".join(out))


def forecast_chart(labels, scores, expected, low, high, what_if=None, final_label="Remaining"):
    """Inline SVG: results so far, then the model's estimate for the remaining work with its range.

    labels/scores  assessments so far (oldest first), scores in percent
    expected/low/high  estimate and 80% range for the average score on the remaining work
    what_if        optional hypothetical score, drawn as a ring
    """
    pts = list(scores) + [expected, low, high] + ([what_if] if what_if is not None else [])
    lo, hi = _scale(pts)
    w, h, left, right, top, bottom = 560, 260, 46, 44, 18, 40
    n = len(scores) + 1                         # past results + the remaining-work column

    def x(i):
        return left + (w - left - right) / 2 if n == 1 else left + i * (w - left - right) / (n - 1)

    def y(v):
        return top + (hi - v) * (h - top - bottom) / (hi - lo)

    out = [f'<svg class="chart chart-big" viewBox="0 0 {w} {h}" role="img" aria-label="Your results so far and the '
           f'expected score on the remaining work: {expected:.0f}%, likely between {low:.0f}% and {high:.0f}%">']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        out.append(f'<line class="chart-grid" x1="{left}" x2="{w - right}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
                   f'<text class="chart-text" x="{left - 8}" y="{y(v) + 4:.1f}" text-anchor="end">{v:.0f}</text>')
    for i, label in enumerate(list(labels) + [final_label]):
        out.append(f'<text class="chart-text" x="{x(i):.1f}" y="{h - 14}" text-anchor="middle">'
                   f'{escape(label if len(label) <= 12 else label[:11] + '.')}</text>')
    last = len(scores) - 1
    if scores:
        out.append(f'<polyline class="chart-line chart-flat" points="'
                   + " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(scores)) + '"/>')
        out.append(f'<line class="fc-link" x1="{x(last):.1f}" y1="{y(scores[last]):.1f}" '
                   f'x2="{x(n - 1):.1f}" y2="{y(expected):.1f}"/>')
    out.append(f'<rect class="fc-range" x="{x(n - 1) - 11:.1f}" y="{y(high):.1f}" width="22" '
               f'height="{max(2.0, y(low) - y(high)):.1f}" rx="6"><title>Likely range {low:.0f}% to {high:.0f}%</title></rect>')
    for i, v in enumerate(scores):
        out.append(f'<circle class="chart-dot chart-flat" cx="{x(i):.1f}" cy="{y(v):.1f}" r="5"><title>{v:.0f}%</title></circle>'
                   f'<text class="chart-value" x="{x(i):.1f}" y="{y(v) - 10:.1f}" text-anchor="middle">{v:.0f}</text>')
    out.append(f'<circle class="fc-dot" cx="{x(n - 1):.1f}" cy="{y(expected):.1f}" r="6"><title>Expected {expected:.0f}%</title></circle>'
               f'<text class="chart-value" x="{x(n - 1) - 18:.1f}" y="{y(expected) + 4:.1f}" text-anchor="end">{expected:.0f}</text>')
    if what_if is not None:
        out.append(f'<circle class="fc-whatif" cx="{x(n - 1):.1f}" cy="{y(what_if):.1f}" r="8"><title>What-if {what_if:.0f}%</title></circle>')
    out.append("</svg>")
    return Markup("".join(out))
