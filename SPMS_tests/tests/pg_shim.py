"""Test-only stand-in for psycopg2 that stores everything in an in-memory SQLite database.

Why it exists: the automated tests must run on any machine, without installing PostgreSQL.
The application code is NOT changed: this module is installed as ``psycopg2`` (see conftest.py)
and translates the handful of PostgreSQL-only constructs the app uses into SQLite:

    %s placeholders, = ANY(%s), ::int casts, now(), SERIAL, DELETE ... USING,
    UPDATE t alias ... FROM, ALTER TABLE ... ADD COLUMN IF NOT EXISTS, DROP/ADD CONSTRAINT.

It is only good enough for the SPMS queries. The manual QA script (docs/QA_TEST_CASES.md)
must still be run on a real PostgreSQL database before the defense.
"""
import datetime
import re
import sqlite3
import sys
import types
import warnings

warnings.filterwarnings("ignore", category=DeprecationWarning)


class Error(Exception):
    """psycopg2.Error: the app catches this around database calls."""


sqlite3.register_adapter(datetime.date, lambda d: d.isoformat())
sqlite3.register_adapter(datetime.datetime, lambda d: d.isoformat(" "))
sqlite3.register_converter("date", lambda b: datetime.date.fromisoformat(b.decode()))
sqlite3.register_converter("timestamp", lambda b: datetime.datetime.fromisoformat(b.decode()))

_RAW = None


def reset():
    """Throw the in-memory database away (the next connect() starts empty)."""
    global _RAW
    if _RAW is not None:
        _RAW.close()
    _RAW = None


def _raw():
    global _RAW
    if _RAW is None:
        _RAW = sqlite3.connect(":memory:", check_same_thread=False,
                               detect_types=sqlite3.PARSE_DECLTYPES)
        _RAW.execute("PRAGMA foreign_keys = ON")
    return _RAW


def _split(sql):
    sql = re.sub(r"--[^\n]*", "", sql)                   # comments may contain ';'
    return [s.strip() for s in sql.split(";") if s.strip()]


def _translate(sql, params):
    """One PostgreSQL statement + params -> (sqlite statement or None, params)."""
    s = sql.strip()
    up = " ".join(s.upper().split())
    if re.match(r"ALTER TABLE \w+ (DROP|ADD) CONSTRAINT", up):
        return None, params                              # constraints are created with the table
    s = re.sub(r"(?i)^(DROP TABLE IF EXISTS \w+) CASCADE", r"\1", s)
    s = re.sub(r"(?i)\bSERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT", s)
    s = re.sub(r"(?i)\bnow\(\)", "CURRENT_TIMESTAMP", s)
    s = re.sub(r"::\w+", "", s)
    if up.startswith("CREATE TABLE") and "MESSAGES" in up.split("(")[0]:
        s = s.replace("('warning','support')", "('warning','support','absence')")
    # UPDATE t alias SET ...  ->  UPDATE t AS alias SET ...
    s = re.sub(r"(?is)^UPDATE (\w+) (?!SET\b)(\w+)\s+SET", r"UPDATE \1 AS \2 SET", s)
    # DELETE FROM t USING u a WHERE ... [RETURNING ...]
    m = re.match(r"(?is)^DELETE FROM (\w+) USING (\w+) (\w+) WHERE (.*?)(\s+RETURNING\s+(.*))?$", s)
    if m:
        table, other, alias, cond, _, ret = m.groups()
        s = f"DELETE FROM {table} WHERE EXISTS (SELECT 1 FROM {other} {alias} WHERE {cond})"
        if ret:
            s += " RETURNING " + ret.replace(table + ".", "")
    if isinstance(params, dict):                         # %(name)s -> :name
        return re.sub(r"%\((\w+)\)s", r":\1", s).replace("%%", "%"), params
    # = ANY(%s) with a Python list -> IN (?, ?, ...)
    out, new_params, i, params = [], [], 0, list(params or [])
    for part in re.split(r"(= ANY\(%s\)|%s)", s):
        if part == "%s":
            out.append("?")
            new_params.append(params[i]); i += 1
        elif part == "= ANY(%s)":
            values = list(params[i]); i += 1
            out.append("IN (" + ",".join("?" * len(values)) + ")" if values else "IN (NULL)")
            new_params.extend(values)
        else:
            out.append(part)
    return "".join(out).replace("%%", "%"), new_params


class Cursor:
    _dict = False

    def __init__(self, conn):
        self._conn, self._c = conn, conn._raw.cursor()

    def execute(self, sql, vars=None):
        statements = _split(sql) if vars is None else [sql]
        try:
            for st in statements:
                m = re.match(r"(?is)^ALTER TABLE (\w+) ADD COLUMN IF NOT EXISTS (\w+) (.*)$", st.strip())
                if m:                                            # SQLite has no IF NOT EXISTS here
                    table, col, rest = m.groups()
                    have = [r[1] for r in self._conn._raw.execute(f"PRAGMA table_info({table})")]
                    if col not in have:
                        self._c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {rest}")
                    continue
                text, params = _translate(st, vars)
                if text:
                    self._c.execute(text, params)
        except sqlite3.Error as exc:
            raise Error(str(exc)) from exc

    def _row(self, row):
        if row is None or not self._dict:
            return row
        return dict(zip([d[0] for d in self._c.description], row))

    def fetchone(self):
        return self._row(self._c.fetchone())

    def fetchall(self):
        return [self._row(r) for r in self._c.fetchall()]

    def close(self):
        self._c.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class RealDictCursor(Cursor):
    _dict = True


class Connection:
    def __init__(self):
        self._raw = _raw()

    def cursor(self, cursor_factory=None):
        return (cursor_factory or Cursor)(self)

    def commit(self):
        self._raw.commit()

    def rollback(self):
        self._raw.rollback()

    def close(self):
        self._raw.rollback()                 # like psycopg2: uncommitted work is lost


def connect(**_config):
    return Connection()


def install():
    """Make `import psycopg2` (and psycopg2.extras) use this module."""
    pg = types.ModuleType("psycopg2")
    pg.Error, pg.connect = Error, connect
    extras = types.ModuleType("psycopg2.extras")
    extras.RealDictCursor = RealDictCursor
    pg.extras = extras
    sys.modules["psycopg2"], sys.modules["psycopg2.extras"] = pg, extras
