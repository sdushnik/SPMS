"""Shared fixtures. Every test gets a fresh app and a fresh, freshly seeded in-memory database."""
import os
import re
import sys

import pytest
from werkzeug.security import generate_password_hash

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

import pg_shim  # noqa: E402

pg_shim.install()                      # must happen before the app imports psycopg2
os.environ.setdefault("SPMS_SECRET_KEY", "test-secret-key")

PASSWORD = "123456"
CSRF = "test-csrf-token"


@pytest.fixture
def app(tmp_path):
    """A new Flask app on a brand-new seeded database (about 0.3 s)."""
    pg_shim.reset()
    import app as appmod
    pg_shim.reset()
    flask_app = appmod.create_app()
    flask_app.config.update(TESTING=True, UPLOAD_DIR=str(tmp_path))
    os.makedirs(os.path.join(str(tmp_path), "avatars"), exist_ok=True)
    return flask_app


def sql(query, params=()):
    """Run a query directly on the test database (to check what the pages stored)."""
    cur = pg_shim._raw().execute(query, params)
    rows = cur.fetchall()
    pg_shim._raw().commit()
    return rows


def uid(email):
    return sql("SELECT id FROM users WHERE email = ?", (email,))[0][0]


def cid(code):
    return sql("SELECT id FROM courses WHERE course_code = ?", (code,))[0][0]


def login(app, email, password=PASSWORD):
    """A test browser that is logged in; it also knows the CSRF token for POST forms."""
    client = app.test_client()
    client.post("/", data={"email": email, "password": password})
    with client.session_transaction() as s:
        s["csrf"] = CSRF
    return client


def post(client, url, **data):
    data["csrf_token"] = CSRF
    return client.post(url, data=data)


def text(response):
    """Visible text of a page (tags, scripts and styles removed, spaces collapsed)."""
    html = response.get_data(as_text=True)
    html = re.sub(r"(?s)<(script|style).*?</\1>", "", html)
    html = re.sub(r"<[^>]+>", " ", html)
    html = re.sub(r"&[a-z#0-9]+;", " ", html)
    return re.sub(r"\s+", " ", html).strip()


def add_student(email="new.student@sdu.edu.kz", name="New Student", advisor="aigul.nurgaliyeva@sdu.edu.kz"):
    """Insert a student with no courses (for the 'no data' scenarios)."""
    pg_shim._raw().execute(
        "INSERT INTO users(name,email,password_hash,role,advisor_id) VALUES(?,?,?,'Student',?)",
        (name, email, generate_password_hash(PASSWORD), uid(advisor)))
    pg_shim._raw().commit()
    return uid(email)


STUDENT, INSTRUCTOR, INSTRUCTOR2 = "aruzhan.zhumabayeva@sdu.edu.kz", "madina.serikova@sdu.edu.kz", "daniyar.omarov@sdu.edu.kz"
ADVISOR, ADVISOR2, ADMIN = "aigul.nurgaliyeva@sdu.edu.kz", "bakhyt.sarsenov@sdu.edu.kz", "admin@sdu.edu.kz"
NURSULTAN, DIAS, ALIKHAN = "nursultan.bekov@sdu.edu.kz", "dias.kenzhebayev@sdu.edu.kz", "alikhan.sadykov@sdu.edu.kz"
