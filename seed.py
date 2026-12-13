"""Demo data. Every demo account uses the password 123456."""
import os
import random
from datetime import date, timedelta
from urllib.parse import quote_plus
from werkzeug.security import generate_password_hash

import config

PASSWORD = "123456"
SESSIONS_PER_COURSE = 12            # 6 weeks x 2 classes, Aug 24 - Oct 2, 2026
SEMESTER_START = date(2026, 8, 24)  # a Monday

# code, name, instructor email, teaching weekdays (0 = Monday)
COURSES = [
    ("PM 301",  "Project Management",          "madina.serikova@sdu.edu.kz",  (0, 3)),
    ("DB 305",  "Database Systems",            "madina.serikova@sdu.edu.kz",  (1, 4)),
    ("CC 405",  "Cloud Computing",             "madina.serikova@sdu.edu.kz",  (2, 4)),
    ("NLP 402", "Natural Language Processing", "daniyar.omarov@sdu.edu.kz", (0, 2)),
    ("CN 310",  "Computer Networks",           "daniyar.omarov@sdu.edu.kz", (1, 3)),
]

INSTRUCTORS = [
    ("Dr. Madina Serikova", "madina.serikova@sdu.edu.kz"),
    ("Prof. Daniyar Omarov", "daniyar.omarov@sdu.edu.kz"),
]

# name, email, {course code: (grade, number of absences)}
# Grades/absences are chosen so every state (good, close to limit, exceeded,
# missing grade) appears in the demo. A semester has 15 classes (= 100%), 12 of them are
# held so far: 3 absences = 20% (close to limit), 4 = 26.7% (still allowed),
# 5 = 33.3% (exceeds the 30% limit, retake).
STUDENTS = [
    ("Aruzhan Zhumabayeva", "aruzhan.zhumabayeva@sdu.edu.kz", {
        "PM 301": (88, 1), "NLP 402": (79, 2), "DB 305": (85, 1),
        "CN 310": (76, 3), "CC 405": (91, 0)}),
    ("Alikhan Sadykov", "alikhan.sadykov@sdu.edu.kz", {
        "PM 301": (92, 0), "DB 305": (81, 1), "CC 405": (87, 1)}),
    ("Dana Kassymova", "dana.kassymova@sdu.edu.kz", {
        "PM 301": (74, 3), "NLP 402": (68, 2), "CN 310": (71, 4)}),
    ("Nursultan Bekov", "nursultan.bekov@sdu.edu.kz", {
        "PM 301": (55, 5), "DB 305": (61, 5), "CC 405": (58, 6)}),
    ("Madina Omarova", "madina.omarova@sdu.edu.kz", {
        "NLP 402": (95, 0), "DB 305": (90, 1), "CN 310": (88, 0), "CC 405": (93, 0)}),
    ("Yerlan Tulegenov", "yerlan.tulegenov@sdu.edu.kz", {
        "PM 301": (82, 2), "NLP 402": (77, 1), "CN 310": (69, 3)}),
    ("Aigerim Zhunusova", "aigerim.zhunusova@sdu.edu.kz", {
        "PM 301": (86, 1), "DB 305": (79, 2), "CC 405": (84, 2)}),
    ("Timur Abdrakhmanov", "timur.abdrakhmanov@sdu.edu.kz", {
        "NLP 402": (63, 4), "CN 310": (58, 5), "CC 405": (72, 3)}),
    ("Saltanat Nurpeisova", "saltanat.nurpeisova@sdu.edu.kz", {
        "PM 301": (90, 0), "DB 305": (94, 0), "CN 310": (85, 1)}),
    ("Dias Kenzhebayev", "dias.kenzhebayev@sdu.edu.kz", {
        "NLP 402": (71, 3), "DB 305": (66, 3), "CC 405": (None, 2)}),  # grade not yet posted
]


# Random demo data is keyed by e-mail; renamed accounts keep their original key so the
# generated attendance and grade history stay exactly as before.
SEED_KEY = {"aruzhan.zhumabayeva@sdu.edu.kz": "student@sdu.edu.kz"}

ADMIN = ("System Administrator", "admin@sdu.edu.kz")   # the one fixed admin account

ADVISORS = [
    ("Dr. Aigul Nurgaliyeva", "aigul.nurgaliyeva@sdu.edu.kz"),
    ("Dr. Bakhyt Sarsenov", "bakhyt.sarsenov@sdu.edu.kz"),
]
# every student has exactly one advisor
ADVISOR_OF = {
    "aigul.nurgaliyeva@sdu.edu.kz": ["aruzhan.zhumabayeva@sdu.edu.kz", "nursultan.bekov@sdu.edu.kz",
                           "dana.kassymova@sdu.edu.kz", "timur.abdrakhmanov@sdu.edu.kz",
                           "dias.kenzhebayev@sdu.edu.kz"],
    "bakhyt.sarsenov@sdu.edu.kz": ["alikhan.sadykov@sdu.edu.kz", "madina.omarova@sdu.edu.kz",
                            "yerlan.tulegenov@sdu.edu.kz", "aigerim.zhunusova@sdu.edu.kz",
                            "saltanat.nurpeisova@sdu.edu.kz"],
}

# Grade history (Stories 8, 9): 5 assessments per course. The last result equals the
# course grade; earlier ones move by "step" points per assessment (+ improving,
# - declining, missing = stable). Courses without a posted grade have no history.
ASSESSMENTS = [("Quiz 1", date(2026, 9, 4)), ("Assignment 1", date(2026, 9, 11)),
               ("Quiz 2", date(2026, 9, 18)), ("Midterm", date(2026, 9, 25)),
               ("Assignment 2", date(2026, 10, 2))]
TREND_STEP = {
    ("aruzhan.zhumabayeva@sdu.edu.kz", "NLP 402"): 2, ("aruzhan.zhumabayeva@sdu.edu.kz", "CN 310"): -3,
    ("dana.kassymova@sdu.edu.kz", "PM 301"): -3, ("dana.kassymova@sdu.edu.kz", "NLP 402"): 2,
    ("dana.kassymova@sdu.edu.kz", "CN 310"): -2,
    ("nursultan.bekov@sdu.edu.kz", "PM 301"): -4, ("nursultan.bekov@sdu.edu.kz", "DB 305"): -3,
    ("nursultan.bekov@sdu.edu.kz", "CC 405"): -3,
    ("yerlan.tulegenov@sdu.edu.kz", "PM 301"): 2,
    ("timur.abdrakhmanov@sdu.edu.kz", "NLP 402"): 3, ("timur.abdrakhmanov@sdu.edu.kz", "CN 310"): -2,
    ("dias.kenzhebayev@sdu.edu.kz", "NLP 402"): 2, ("dias.kenzhebayev@sdu.edu.kz", "DB 305"): -2,
}


def add_admin(conn):
    """Create the single fixed admin account if no admin exists yet."""
    conn.execute("SELECT 1 FROM users WHERE role = 'Admin'")
    if conn.fetchone() is None:
        conn.execute("INSERT INTO users(name,email,password_hash,role) VALUES(%s,%s,%s,'Admin')",
                     (ADMIN[0], ADMIN[1], generate_password_hash(PASSWORD)))


def seed(conn):
    pw = generate_password_hash(PASSWORD)
    add_admin(conn)
    add_user = "INSERT INTO users(name,email,password_hash,role) VALUES(%s,%s,%s,%s) RETURNING id"

    instructor_ids = {}
    for name, email in INSTRUCTORS:
        conn.execute(add_user, (name, email, pw, "Instructor"))
        instructor_ids[email] = conn.fetchone()[0]

    advisor_ids = {}
    for name, email in ADVISORS:
        conn.execute(add_user, (name, email, pw, "Academic Advisor"))
        advisor_ids[email] = conn.fetchone()[0]
    advisor_for = {stu: adv for adv, stus in ADVISOR_OF.items() for stu in stus}

    course_ids, session_ids = {}, {}
    for code, name, inst_email, weekdays in COURSES:
        conn.execute(
            "INSERT INTO courses(course_code,course_name,instructor_id) VALUES(%s,%s,%s) RETURNING id",
            (code, name, instructor_ids[inst_email]))
        cid = conn.fetchone()[0]
        course_ids[code] = cid
        sessions = []
        for week in range(SESSIONS_PER_COURSE // 2):
            for wd in weekdays:
                d = SEMESTER_START + timedelta(weeks=week, days=wd)
                conn.execute(
                    "INSERT INTO class_sessions(course_id,session_date,week) VALUES(%s,%s,%s) "
                    "RETURNING id", (cid, d.isoformat(), week + 1))
                sessions.append(conn.fetchone()[0])
        session_ids[code] = sessions

    for name, email, enrolled in STUDENTS:
        conn.execute(
            "INSERT INTO users(name,email,password_hash,role,advisor_id) "
            "VALUES(%s,%s,%s,'Student',%s) RETURNING id",
            (name, email, pw, advisor_ids[advisor_for[email]]))
        sid = conn.fetchone()[0]
        for code, (grade, absences) in enrolled.items():
            conn.execute("INSERT INTO enrollments(student_id,course_id,grade) VALUES(%s,%s,%s) "
                         "RETURNING id", (sid, course_ids[code], grade))
            enrollment_id = conn.fetchone()[0]
            add_history(conn, enrollment_id, email, code, grade)
            rng = random.Random(f"{SEED_KEY.get(email, email)}-{code}")           # repeatable demo data
            absent_idx = set(rng.sample(range(SESSIONS_PER_COURSE), absences))
            for i, session_id in enumerate(session_ids[code]):
                conn.execute(
                    "INSERT INTO attendance_records(session_id,student_id,status) VALUES(%s,%s,%s)",
                    (session_id, sid, "absent" if i in absent_idx else "present"))

    seed_sprint7(conn, instructor_ids, advisor_ids, course_ids)
    seed_topics(conn)


def seed_sprint7(conn, instructor_ids, advisor_ids, course_ids):
    """Sprint 7 demo: a few delivered messages and support actions (stories 19, 20)."""
    def user(email):
        conn.execute("SELECT id FROM users WHERE email = %s", (email,))
        return conn.fetchone()[0]

    inst, adv = instructor_ids["madina.serikova@sdu.edu.kz"], advisor_ids["aigul.nurgaliyeva@sdu.edu.kz"]
    nursultan, dana = user("nursultan.bekov@sdu.edu.kz"), user("dana.kassymova@sdu.edu.kz")
    messages = [
        (nursultan, "PM 301", "warning", "Attendance concern in Project Management",
         "Dear Nursultan, you have missed 5 of 15 semester classes in Project Management "
         "(33%). More than 30% means a retake. Please contact me as soon as possible."),
        (dana, "PM 301", "support", "Support in Project Management",
         "Dear Dana, your results are slipping a little. Come to my office hours and "
         "we will plan how to get back on track."),
    ]
    for student_id, code, category, subject, body in messages:
        conn.execute(
            "INSERT INTO messages(sender_id, recipient_id, course_id, category, subject, body,"
            " status, delivered_at) VALUES (%s,%s,%s,%s,%s,%s,'delivered', now())",
            (inst, student_id, course_ids[code], category, subject, body))
    actions = [
        (nursultan, "Meeting with student", date(2026, 10, 5),
         "Talked about the 5 absences in three courses. Nursultan said he was ill and "
         "will bring a medical note to the dean's office.", "Meet again after the midterm"),
        (nursultan, "Contact with instructor", date(2026, 10, 8),
         "Asked Dr. Serikova whether the missed classes can be excused with the note.", None),
        (dana, "Study plan agreed", date(2026, 10, 12),
         "Agreed a weekly study plan for Project Management and Computer Networks.",
         "Check progress in two weeks"),
    ]
    for student_id, kind, day, details, follow_up in actions:
        conn.execute(
            "INSERT INTO support_actions(student_id, advisor_id, action_type, action_date,"
            " details, follow_up) VALUES (%s,%s,%s,%s,%s,%s)",
            (student_id, adv, kind, day, details, follow_up))


# The five semester assessments are worth 10% each = 50% of the course grade. The prefinal part is
# 60%, so 10% of it (for example one more quiz) is still to come, and the whole 40% final is not
# taken yet: the forecast and what-if have something left to look at in BOTH periods.
SEMESTER_WORK_WEIGHT = 10


def add_history(conn, enrollment_id, email, code, grade):
    """Insert the assessment results that lead up to the current course grade."""
    if grade is None:
        return                                   # nothing graded yet
    step = TREND_STEP.get((email, code), 0)
    rng = random.Random(f"history-{SEED_KEY.get(email, email)}-{code}")   # separate stream: attendance data unchanged
    last = len(ASSESSMENTS) - 1
    raw = [grade - step * (last - i) + (0 if i == last else rng.choice((-1, 0, 1)))
           for i in range(len(ASSESSMENTS))]
    shift = grade - sum(raw) / len(raw)          # equal weights: the results average to the grade
    for (name, day), value in zip(ASSESSMENTS, raw):
        score = max(0, min(100, round(value + shift)))
        conn.execute(
            "INSERT INTO grade_history(enrollment_id,assessment,assessed_on,score,max_score,"
            "weight_pct,period) VALUES(%s,%s,%s,%s,100,%s,'prefinal')",
            (enrollment_id, name, day.isoformat(), score, SEMESTER_WORK_WEIGHT))

# Sprint 8: demo 15-week plans. Every week has a description and at least one material, so a
# "missed class" message always has something to study.
TOPICS = {
    "PM 301": ["Introduction to project management", "Project life cycle and methodologies",
               "Project charter and stakeholders", "Scope and work breakdown structure",
               "Scheduling: Gantt and critical path", "Cost estimation and budgeting",
               "Risk management", "Midterm review", "Quality management",
               "Resource and team management", "Communication management",
               "Agile and Scrum", "Procurement and contracts", "Project closure",
               "Final review"],
    "DB 305": ["Relational model and SQL basics", "Joins and subqueries",
               "Data modelling and ER diagrams", "Normalization", "Indexes and query plans",
               "Transactions and ACID", "Concurrency control", "Midterm review",
               "Stored procedures and triggers", "Views and security", "Backup and recovery",
               "NoSQL databases", "Distributed databases", "Data warehousing", "Final review"],
    "CC 405": ["Cloud computing overview", "Virtualization", "Containers and Docker",
               "Cloud service models (IaaS, PaaS, SaaS)", "Cloud storage and databases",
               "Networking in the cloud", "Identity and security", "Midterm review",
               "Orchestration with Kubernetes", "Serverless computing", "Monitoring and logging",
               "CI/CD pipelines", "Cost optimisation", "Cloud architecture patterns",
               "Final review"],
    "NLP 402": ["What is NLP?", "Text preprocessing and tokenization", "Language models and n-grams",
                "Word embeddings", "Text classification", "Sequence labelling",
                "Neural networks for text", "Midterm review", "Attention and transformers",
                "Pretrained language models", "Machine translation", "Question answering",
                "Evaluation of NLP systems", "Ethics and bias in NLP", "Final review"],
    "CN 310": ["Networks and the Internet", "Layered models: OSI and TCP/IP", "Physical and link layer",
               "Switching and Ethernet", "IP addressing and subnetting", "Routing algorithms",
               "Transport layer: TCP and UDP", "Midterm review", "Congestion control",
               "Application layer: HTTP and DNS", "Network security basics", "Wireless networks",
               "Network management", "Software-defined networking", "Final review"],
}
DEMO_DESCRIPTIONS = (
    "Read the chapter before class and bring your questions. Slides and an exercise sheet are attached.",
    "We build on last week's topic. The practice task is part of the next quiz.",
    "Short lecture followed by a group exercise. Notes and a reading list are attached.",
)


def _wiki_link(text):
    """A real, working page: Wikipedia's search for the topic."""
    return "https://en.wikipedia.org/wiki/Special:Search?search=" + quote_plus(text)


def _notes_text(course_name, code, week, title, description):
    return (f"{course_name} ({code})\nWeek {week}: {title}\n" + "=" * 60 + "\n\n"
            f"ABOUT THIS WEEK\n{description}\n\n"
            "IF YOU MISSED THIS CLASS\n"
            "1. Read the 'Read more' link attached to this week.\n"
            "2. Copy the lecture slides or notes from a classmate.\n"
            "3. Write a short summary of the topic in your own words (5-8 sentences).\n"
            "4. Note down anything unclear and ask your instructor in the next class.\n\n"
            f"CHECK YOURSELF\n- What is the main idea of \"{title}\"?\n"
            "- Which terms from this week do you need to be able to explain?\n"
            "- Where could you use this topic in a real project?\n")


def seed_topics(conn):
    """Give every demo course a full 15-week plan where EVERY week has a description and
    working materials (a study-notes file and a real reading link), so a student marked
    absent can always study what was missed.

    Safe to run on every start: it only adds what is missing and replaces the old fake
    example.com links; nothing an instructor added is changed or removed.
    """
    os.makedirs(config.UPLOAD_DIR, exist_ok=True)
    for code, titles in TOPICS.items():
        conn.execute("SELECT id, course_name FROM courses WHERE course_code = %s", (code,))
        row = conn.fetchone()
        if row is None:
            continue
        course_id, course_name = row
        for week, title in enumerate(titles, start=1):
            description = DEMO_DESCRIPTIONS[(week - 1) % 3]
            conn.execute(
                "INSERT INTO course_topics(course_id, week, title, description) "
                "VALUES(%s,%s,%s,%s) ON CONFLICT (course_id, week) DO NOTHING",
                (course_id, week, title, description))
            conn.execute("SELECT id FROM course_topics WHERE course_id = %s AND week = %s",
                         (course_id, week))
            topic_id = conn.fetchone()[0]
            topic = course_name if "review" in title.lower() else title
            conn.execute("SELECT 1 FROM topic_materials WHERE topic_id = %s LIMIT 1", (topic_id,))
            had_any = conn.fetchone() is not None
            link = _wiki_link(topic)
            link_title = f"Read more: {topic}"
            # old demo data pointed to example.com pages that do not exist: make them real
            conn.execute("UPDATE topic_materials SET url = %s, title = %s "
                         "WHERE topic_id = %s AND url LIKE 'https://example.com/%%'",
                         (link, link_title, topic_id))
            if not had_any:                      # a week without any material gets a full set
                conn.execute("INSERT INTO topic_materials(topic_id, title, url) VALUES(%s,%s,%s)",
                             (topic_id, link_title, link))
                stored = f"demo-{code.split()[0].lower()}-week-{week}.txt"
                conn.execute(
                    "INSERT INTO topic_materials(topic_id, title, stored_name, original_name) "
                    "VALUES(%s,%s,%s,%s)",
                    (topic_id, f"Week {week} study notes", stored,
                     f"{code.replace(' ', '')}-week-{week}-notes.txt"))
            # (re)create the demo notes file if a material points to it but it is missing
            conn.execute("SELECT stored_name FROM topic_materials "
                         "WHERE topic_id = %s AND stored_name LIKE 'demo-%%'", (topic_id,))
            stored_row = conn.fetchone()
            if stored_row:
                path = os.path.join(config.UPLOAD_DIR, stored_row[0])
                if not os.path.exists(path):
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(_notes_text(course_name, code, week, title, description))
