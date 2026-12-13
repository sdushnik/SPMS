import psycopg2
from psycopg2.extras import RealDictCursor
from flask import current_app, g

SCHEMA_VERSION = 14  # bump when the schema changes and add a step to MIGRATIONS
REBUILD_BELOW = 4    # databases older than this are demo-only: dropped and rebuilt

# Warnings for students (story 17) and high-risk alerts for advisors (story 18).
# One row per active condition: the partial unique index stops the same alert from being
# created twice while it is active. When the condition clears, resolved_at is set (history);
# if it comes back later a new alert is created.
ALERTS_DDL = """
CREATE TABLE IF NOT EXISTS alerts (
    id SERIAL PRIMARY KEY,
    recipient_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('performance_warning','high_risk_student')),
    severity TEXT NOT NULL CHECK (severity IN ('warning','critical')),
    student_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    course_id INTEGER REFERENCES courses(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    read_at TIMESTAMP,
    resolved_at TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS alerts_active_unique
    ON alerts (recipient_id, kind, student_id, COALESCE(course_id, 0), code)
    WHERE resolved_at IS NULL;
"""


# Sprint 7: instructor messages to students (story 19) and the advisor's support history
# (story 20). A message row is written for every send attempt: status 'delivered' means it is
# in the student's inbox, 'failed' means it was NOT delivered (failure_reason says why).
# People who wrote a message / recorded an action may be deleted later; their rows stay
# (sender_id / advisor_id become NULL) so the student's history is never lost.
SPRINT7_DDL = """
CREATE TABLE IF NOT EXISTS messages (
    id SERIAL PRIMARY KEY,
    sender_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    recipient_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    course_id INTEGER REFERENCES courses(id) ON DELETE SET NULL,
    category TEXT NOT NULL CHECK (category IN ('warning','support')),
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('delivered','failed')),
    failure_reason TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    delivered_at TIMESTAMP,
    read_at TIMESTAMP
);
CREATE INDEX IF NOT EXISTS messages_recipient_idx ON messages (recipient_id, status);
CREATE TABLE IF NOT EXISTS support_actions (
    id SERIAL PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    advisor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action_type TEXT NOT NULL,
    action_date DATE NOT NULL,
    details TEXT NOT NULL,
    follow_up TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS support_actions_student_idx ON support_actions (student_id, action_date DESC);
"""


# Sprint 8: the 15-week topic plan, its materials, and the link between a class and its week.
# course_topics: one row per course and week. topic_materials: links or uploaded files of a
# topic (stored_name is the file name inside UPLOAD_DIR). class_sessions.week says which topic
# a class covered; messages.session_id ties a "missed class" message to the class, so the
# student always sees the topic and materials as they are now.
SPRINT8_DDL = """
CREATE TABLE IF NOT EXISTS course_topics (
    id SERIAL PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    week INTEGER NOT NULL CHECK (week BETWEEN 1 AND 52),
    title TEXT NOT NULL,
    description TEXT,
    updated_at TIMESTAMP NOT NULL DEFAULT now(),
    UNIQUE (course_id, week)
);
CREATE TABLE IF NOT EXISTS topic_materials (
    id SERIAL PRIMARY KEY,
    topic_id INTEGER NOT NULL REFERENCES course_topics(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    url TEXT,
    stored_name TEXT,
    original_name TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    CHECK ((url IS NOT NULL) <> (stored_name IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS topic_materials_topic_idx ON topic_materials (topic_id);
ALTER TABLE class_sessions ADD COLUMN IF NOT EXISTS week INTEGER;
ALTER TABLE messages ADD COLUMN IF NOT EXISTS session_id INTEGER
    REFERENCES class_sessions(id) ON DELETE SET NULL;
CREATE UNIQUE INDEX IF NOT EXISTS messages_absence_unique
    ON messages (recipient_id, session_id) WHERE category = 'absence';
"""
# Runs once (not on every start): lets messages.category accept 'absence', fills in the week of
# classes recorded before Sprint 8 from their date.
SPRINT8_STEPS = [
    "ALTER TABLE messages DROP CONSTRAINT IF EXISTS messages_category_check",
    "ALTER TABLE messages ADD CONSTRAINT messages_category_check "
    "CHECK (category IN ('warning','support','absence'))",
    "UPDATE class_sessions SET week = LEAST(%d, GREATEST(1, "
    "(session_date::date - DATE '2026-08-24') / 7 + 1)) WHERE week IS NULL" % 15,
]

# Profile photo (Sprint 8b): file name inside UPLOAD_DIR/avatars, NULL = initial letter shown.
PROFILE_DDL = "ALTER TABLE users ADD COLUMN IF NOT EXISTS photo TEXT;"

SCHEMA = """
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('Student','Instructor','Academic Advisor','Admin')),
    -- students only: their one academic advisor (Story 7)
    advisor_id INTEGER REFERENCES users(id) ON DELETE SET NULL
);
CREATE TABLE courses (
    id SERIAL PRIMARY KEY,
    course_code TEXT NOT NULL,
    course_name TEXT NOT NULL,
    instructor_id INTEGER,
    -- an instructor who still teaches courses cannot be deleted (Admin must reassign first)
    FOREIGN KEY (instructor_id) REFERENCES users(id) ON DELETE RESTRICT
);
CREATE TABLE enrollments (
    id SERIAL PRIMARY KEY,
    student_id INTEGER NOT NULL,
    course_id INTEGER NOT NULL,
    grade REAL,
    UNIQUE (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE
);
CREATE TABLE class_sessions (
    id SERIAL PRIMARY KEY,
    course_id INTEGER NOT NULL,
    session_date TEXT NOT NULL,
    UNIQUE (course_id, session_date),
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE
);
CREATE TABLE attendance_records (
    id SERIAL PRIMARY KEY,
    session_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('present','absent')),
    UNIQUE (session_id, student_id),
    FOREIGN KEY (session_id) REFERENCES class_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE
);
-- one row per graded assessment; the history behind the trend (Stories 8, 9)
CREATE TABLE grade_history (
    id SERIAL PRIMARY KEY,
    enrollment_id INTEGER NOT NULL REFERENCES enrollments(id) ON DELETE CASCADE,
    assessment TEXT NOT NULL,
    assessed_on TEXT NOT NULL,
    score REAL NOT NULL CHECK (score BETWEEN 0 AND 1000),
    max_score REAL NOT NULL DEFAULT 100 CHECK (max_score BETWEEN 0.01 AND 1000),
    weight_pct REAL NOT NULL DEFAULT 20 CHECK (weight_pct BETWEEN 0.01 AND 100),
    period TEXT NOT NULL DEFAULT 'prefinal' CHECK (period IN ('prefinal','final')),
    UNIQUE (enrollment_id, assessment, assessed_on)
);
""" + ALERTS_DDL + SPRINT7_DDL + SPRINT8_DDL + PROFILE_DDL


# Upgrade steps for databases that already hold data (the Admin may have added real
# records, so these ALTER the schema instead of rebuilding it). Key = version reached.
MIGRATIONS = {
    14: [
        # staff log in with personal addresses instead of role placeholders; the demo student
        # gets a real surname
        "UPDATE users SET email = 'madina.serikova@sdu.edu.kz' WHERE email = 'instructor@sdu.edu.kz'",
        "UPDATE users SET email = 'daniyar.omarov@sdu.edu.kz' WHERE email = 'instructor2@sdu.edu.kz'",
        "UPDATE users SET email = 'aigul.nurgaliyeva@sdu.edu.kz' WHERE email = 'advisor@sdu.edu.kz'",
        "UPDATE users SET email = 'bakhyt.sarsenov@sdu.edu.kz' WHERE email = 'advisor2@sdu.edu.kz'",
        "UPDATE users SET email = 'aruzhan.zhumabayeva@sdu.edu.kz' WHERE email = 'student@sdu.edu.kz'",
        "UPDATE users SET name = 'Aruzhan Zhumabayeva' WHERE name IN ('Aruzhan Student', 'Aruzhan Sultanova')",
    ],
    13: [
        # every assessment belongs to the prefinal (60%) or the final (40%) part of the grade;
        # existing rows are semester work, so they start as prefinal
        "ALTER TABLE grade_history ADD COLUMN IF NOT EXISTS period TEXT NOT NULL DEFAULT 'prefinal'",
        "ALTER TABLE grade_history DROP CONSTRAINT IF EXISTS grade_history_period_check",
        "ALTER TABLE grade_history ADD CONSTRAINT grade_history_period_check "
        "CHECK (period IN ('prefinal','final'))",
    ],
    12: [PROFILE_DDL],
    11: [SPRINT8_DDL] + SPRINT8_STEPS,
    10: [SPRINT7_DDL],
    9: [
        "ALTER TABLE grade_history DROP CONSTRAINT IF EXISTS grade_history_score_check",
        "ALTER TABLE grade_history ADD CONSTRAINT grade_history_score_check "
        "CHECK (score BETWEEN 0 AND 1000)",
    ],
    8: [
        "ALTER TABLE grade_history DROP CONSTRAINT IF EXISTS grade_history_score_check",
        "ALTER TABLE grade_history ADD CONSTRAINT grade_history_score_check "
        "CHECK (score BETWEEN 0 AND 1000)",
        "ALTER TABLE grade_history ADD COLUMN IF NOT EXISTS weight_pct REAL "
        "NOT NULL DEFAULT 20",
        "ALTER TABLE grade_history DROP CONSTRAINT IF EXISTS grade_history_weight_pct_check",
        "ALTER TABLE grade_history ADD CONSTRAINT grade_history_weight_pct_check "
        "CHECK (weight_pct BETWEEN 0.01 AND 100)",
        "ALTER TABLE grade_history DROP CONSTRAINT IF EXISTS grade_history_enrollment_id_assessed_on_key",
        "ALTER TABLE grade_history DROP CONSTRAINT IF EXISTS grade_history_enrollment_id_assessment_assessed_on_key",
        "ALTER TABLE grade_history ADD CONSTRAINT grade_history_enrollment_id_assessment_assessed_on_key "
        "UNIQUE (enrollment_id, assessment, assessed_on)",
    ],
    7: [
        "ALTER TABLE grade_history ADD COLUMN IF NOT EXISTS max_score REAL "
        "NOT NULL DEFAULT 100",
        "ALTER TABLE grade_history DROP CONSTRAINT IF EXISTS grade_history_max_score_check",
        "ALTER TABLE grade_history ADD CONSTRAINT grade_history_max_score_check "
        "CHECK (max_score BETWEEN 0.01 AND 1000)",
    ],
    6: [ALERTS_DDL],
    5: [
        "ALTER TABLE users DROP CONSTRAINT IF EXISTS users_role_check",
        "ALTER TABLE users ADD CONSTRAINT users_role_check CHECK "
        "(role IN ('Student','Instructor','Academic Advisor','Admin'))",
        "ALTER TABLE courses DROP CONSTRAINT IF EXISTS courses_instructor_id_fkey",
        "ALTER TABLE courses ADD CONSTRAINT courses_instructor_id_fkey "
        "FOREIGN KEY (instructor_id) REFERENCES users(id) ON DELETE RESTRICT",
        "ALTER TABLE enrollments DROP CONSTRAINT IF EXISTS enrollments_student_id_fkey",
        "ALTER TABLE enrollments ADD CONSTRAINT enrollments_student_id_fkey "
        "FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE",
        "ALTER TABLE enrollments DROP CONSTRAINT IF EXISTS enrollments_course_id_fkey",
        "ALTER TABLE enrollments ADD CONSTRAINT enrollments_course_id_fkey "
        "FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE",
        "ALTER TABLE class_sessions DROP CONSTRAINT IF EXISTS class_sessions_course_id_fkey",
        "ALTER TABLE class_sessions ADD CONSTRAINT class_sessions_course_id_fkey "
        "FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE",
        "ALTER TABLE attendance_records DROP CONSTRAINT IF EXISTS attendance_records_session_id_fkey",
        "ALTER TABLE attendance_records ADD CONSTRAINT attendance_records_session_id_fkey "
        "FOREIGN KEY (session_id) REFERENCES class_sessions(id) ON DELETE CASCADE",
        "ALTER TABLE attendance_records DROP CONSTRAINT IF EXISTS attendance_records_student_id_fkey",
        "ALTER TABLE attendance_records ADD CONSTRAINT attendance_records_student_id_fkey "
        "FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE",
    ],
}


class QueryCursor(RealDictCursor):
    def execute(self, query, vars=None):
        super().execute(query, vars)
        return self


def get_db():
    if "db" not in g:
        g.db_connection = psycopg2.connect(**current_app.config["DATABASE"])
        g.db = g.db_connection.cursor(cursor_factory=QueryCursor)
    return g.db


def close_db(_exc=None):
    cursor = g.pop("db", None)
    if cursor is not None:
        cursor.close()
    conn = g.pop("db_connection", None)
    if conn is not None:
        conn.close()


def commit_db():
    """Save the changes made through get_db() (reads never need this)."""
    g.db_connection.commit()


def rollback_db():
    g.db_connection.rollback()


def init_db(app):
    """Create the schema and demo data if the DB is missing or outdated."""
    from seed import add_admin, seed, seed_topics

    conn = psycopg2.connect(**app.config["DATABASE"])
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "CREATE TABLE IF NOT EXISTS spms_schema_version "
                "(version INTEGER NOT NULL)"
            )
            cursor.execute("SELECT version FROM spms_schema_version")
            row = cursor.fetchone()
            version = row[0] if row else 0
            if version < SCHEMA_VERSION:
                if version < REBUILD_BELOW:          # new or old demo DB: start clean
                    for table in (
                        "topic_materials", "course_topics", "messages", "support_actions", "alerts", "grade_history", "attendance_records", "class_sessions",
                        "enrollments", "courses", "users",
                    ):
                        cursor.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
                    cursor.execute(SCHEMA)
                    for statement in SPRINT8_STEPS[:2]:
                        cursor.execute(statement)
                    seed(cursor)
                else:                                # keep the data, upgrade in place
                    for step in range(version + 1, SCHEMA_VERSION + 1):
                        for statement in MIGRATIONS[step]:
                            cursor.execute(statement)
                    add_admin(cursor)
                    if version < 11:
                        seed_topics(cursor)
                cursor.execute("DELETE FROM spms_schema_version")
                cursor.execute(
                    "INSERT INTO spms_schema_version(version) VALUES (%s)",
                    (SCHEMA_VERSION,),
                )
            # Self-healing: these statements are all CREATE ... IF NOT EXISTS, so running them
            # on every start is harmless. It repairs a database whose version number says it
            # is up to date but whose tables are missing (e.g. it was stamped by another build).
            if version >= REBUILD_BELOW:
                cursor.execute(ALERTS_DDL)
                cursor.execute(SPRINT7_DDL)
                cursor.execute(SPRINT8_DDL)
                cursor.execute(PROFILE_DDL)
                seed_topics(cursor)      # every demo week keeps a topic and a material
        conn.commit()
    finally:
        conn.close()
