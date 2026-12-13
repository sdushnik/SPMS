"""Central configuration. Change business rules here, not in the views."""
import os
from getpass import getuser

# Hosting platforms (Render, Railway, Heroku...) give one DATABASE_URL; it wins when set.
DATABASE = {"dsn": os.environ["DATABASE_URL"]} if os.getenv("DATABASE_URL") else {
    "dbname": os.getenv("SPMS_DB_NAME", "spms_db"),
    "user": os.getenv("SPMS_DB_USER", getuser()),
    "password": os.getenv("SPMS_DB_PASSWORD", ""),
    "host": os.getenv("SPMS_DB_HOST", "localhost"),
    "port": int(os.getenv("SPMS_DB_PORT", "5432")),
}
# Set SPMS_SECRET_KEY in the environment for any real deployment; the default is demo-only.
SECRET_KEY = os.getenv("SPMS_SECRET_KEY", "pm-project-demo-secret")

# --- Attendance rules (Sprint 2, corrected in Sprint 6) ----------------------
# SDU policy: a student is sent to retake the course when absences exceed 30% of the
# WHOLE semester. One semester has SEMESTER_CLASSES classes (= 100%), whether or not
# they have all been held yet. With 15 classes: 4 absences (26.7%) is still allowed,
# the 5th absence (33.3%) means retake.
SEMESTER_CLASSES = 15       # classes in one semester per course = 100%
ABSENCE_LIMIT_PCT = 30      # above this -> "Retake"
ABSENCE_WARNING_PCT = 20    # from this up to the limit -> "Close to limit"

# --- Grade bands used by the instructor view (Sprint 2) --------------------
GRADE_EXCELLENT = 85        # >= 85  Excellent
GRADE_ON_TRACK = 70         # >= 70  On track
GRADE_SUPPORT = 60          # >= 60  Needs support (60-69)
GRADE_CRITICAL = 40         # 40-59 Medium; below 40 -> Critical
GRADE_RETAKE = 50           # forecast target "Reach the minimum" (50%). Not a retake: only absences cause a retake

# --- Performance trend rule (Sprint 3) -------------------------------------
# Trend = average of the latest 2 results minus average of the earliest 2.
# A change of at least this many points counts as improving / declining.
TREND_MIN_RESULTS = 3       # fewer results than this -> "Not enough data"
TREND_THRESHOLD = 3         # points of change needed to leave "Stable" (labels only)
TREND_RISK_DROP = 5         # a decline must be at least this many points to add risk points

# --- Attention and risk rules (Iteration 4: stories 10, 11, 12) --------------
# Each indicator below adds points to a course. The course risk level comes from the total:
#   0 points = Low, RISK_MEDIUM_AT or more = Medium, RISK_HIGH_AT or more = High.
# A course "requires attention" (story 10) when its risk is Medium or High.
# The student's overall risk (story 12) is the highest level among their courses.
RISK_POINTS = {
    "grade_critical": 3,     # grade below GRADE_CRITICAL (below 40)
    "grade_medium": 2,       # grade from GRADE_CRITICAL up to GRADE_SUPPORT (40-59)
    "grade_support": 2,      # grade from GRADE_SUPPORT up to GRADE_ON_TRACK (60-69)
    "absence_exceeded": 3,   # absences above ABSENCE_LIMIT_PCT
    "absence_warning": 2,    # absences from ABSENCE_WARNING_PCT up to the limit (20-30%)
    "absence_some": 0,       # a few absences below ABSENCE_WARNING_PCT (0-20%) are normal and add no risk
    "trend_declining": 1,    # performance trend is Declining by TREND_RISK_DROP points or more
}
RISK_MEDIUM_AT = 1
RISK_HIGH_AT = 4

# --- Warnings and alerts (Sprint 6: stories 17 and 18) -------------------------
# Story 17: a student gets a warning for a course when one of these conditions is true.
#   grade_critical   grade below GRADE_CRITICAL                     (critical)
#   absence_exceeded absences above ABSENCE_LIMIT_PCT of the semester (critical)
#   absence_warning  absences from ABSENCE_WARNING_PCT to the limit    (early warning)
# Remove a name from the list to switch that warning off.
# A retake is decided ONLY by attendance (absences above ABSENCE_LIMIT_PCT). A grade, the prefinal
# or the forecast never says "retake": a very low grade (below GRADE_CRITICAL) gives the "Critical grade" warning at most.
STUDENT_WARNINGS = ("grade_critical", "absence_exceeded", "absence_warning")
# Story 18: the advisor gets an alert when an assigned student's overall risk is in this list.
ADVISOR_ALERT_LEVELS = ("high",)
ALERT_HISTORY_LIMIT = 10    # how many resolved (earlier) alerts are kept on the page

# --- Demo quick-login buttons on the login page (Sprint 3) ------------------
# Set to [] before a real deployment. Label, e-mail (password is the demo one).
DEMO_PASSWORD = "123456"
DEMO_LOGINS = [
    ("Student", "student@sdu.edu.kz"),
    ("Instructor", "instructor@sdu.edu.kz"),
    ("Advisor", "advisor@sdu.edu.kz"),
    ("Admin", "admin@sdu.edu.kz"),
]

# --- Messages and support history (Sprint 7: stories 19, 20, 21) -----------------
# Story 19: set to False to simulate the messaging service being down. Every send then fails,
# is recorded as "Failed" and is never shown to the student as delivered.
MESSAGING_ENABLED = True
MESSAGE_SUBJECT_MAX = 120
MESSAGE_BODY_MIN = 10
MESSAGE_BODY_MAX = 1000
MESSAGE_CATEGORIES = {"warning": "Warning", "support": "Support message"}
# Labels for every category shown in lists ("absence" messages are automatic, Sprint 8).
MESSAGE_LABELS = {"warning": "Warning", "support": "Support message", "absence": "Missed class"}
# Story 20: kinds of support an advisor can record, and the length of the details text.
SUPPORT_ACTION_TYPES = (
    "Meeting with student", "Academic counselling", "Tutoring or peer-help referral",
    "Study plan agreed", "Contact with instructor", "Contact with family",
    "Referral to student services", "Other")
SUPPORT_DETAILS_MIN = 10
SUPPORT_DETAILS_MAX = 1000
SUPPORT_FOLLOWUP_MAX = 300

# --- Course topics and missed-class notifications (Sprint 8) ---------------------
# Instructors plan one topic per week for SEMESTER_WEEKS weeks and attach materials (links or
# uploaded files). When a student is marked absent, they get a message naming the topic they
# missed and the materials for it.
SEMESTER_WEEKS = 15
SEMESTER_START = "2026-08-24"   # Monday of week 1; used to suggest the week for a class date
TOPIC_TITLE_MAX = 150
TOPIC_DESCRIPTION_MAX = 1000
MATERIAL_TITLE_MAX = 120
MATERIAL_URL_MAX = 500
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
MAX_CONTENT_LENGTH = 15 * 1024 * 1024        # largest upload: 15 MB
ALLOWED_UPLOAD_EXTENSIONS = ("pdf", "doc", "docx", "ppt", "pptx", "xls", "xlsx", "txt",
                             "zip", "png", "jpg", "jpeg")
NOTIFY_ABSENCE = True       # set to False to stop sending missed-class messages

# --- Profile (Sprint 8b) -----------------------------------------------------------
NAME_MIN = 2
NAME_MAX = 80
PHOTO_MAX_BYTES = 2 * 1024 * 1024   # profile photo: png, jpg, gif or webp, up to 2 MB

# --- Final-grade forecast and what-if (forecast/ package) ----------------------------------
# The grade is out of GRADING_TOTAL_WEIGHT percent. Assessments already posted use up part of
# it (their weight_pct); what is left (for example a 40% final exam) is what the forecast and the
# what-if look at. A trained model (forecast/model.json, made by forecast/train.py) estimates the
# score on that remaining work. Nothing here changes a grade: it is an estimate for planning.
FORECAST_ENABLED = True
GRADING_TOTAL_WEIGHT = 100
# The course grade is split into periods. Each period has a cap (its share of the course grade);
# the caps add up to GRADING_TOTAL_WEIGHT, so the whole grade can never go over 100%. Inside a
# period an instructor may record ANY number and mix of assessments (quizzes, assignments,
# midterms, labs, ...) as long as their weights add up to at most the cap of that period.
# key, label shown to people, cap in percent of the course grade
GRADING_PERIODS = (("prefinal", "Prefinal", 60), ("final", "Final", 40))
# Suggestions offered when naming an assessment (free text is still allowed).
ASSESSMENT_TYPES = ("Quiz", "Assignment", "Midterm", "Lab", "Project", "Presentation",
                    "Participation", "Final exam")
FORECAST_TARGETS = (("Reach the minimum", GRADE_RETAKE), ("Pass without support", GRADE_SUPPORT),
                    ("On track", GRADE_ON_TRACK), ("Excellent", GRADE_EXCELLENT))
