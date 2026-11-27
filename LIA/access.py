import hashlib
import secrets
import time
from contextlib import closing


def initialize(connect):
    with closing(connect()) as conn, conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, seen INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS challenges(token TEXT PRIMARY KEY, purpose TEXT, value BLOB, expires INTEGER);
            CREATE TABLE IF NOT EXISTS device_key(slot INTEGER PRIMARY KEY CHECK(slot=1), id BLOB UNIQUE, pub BLOB, counter INTEGER);
        """)


def fingerprint(token):
    return hashlib.sha256(token.encode()).hexdigest()


def start(connect, session):
    end(connect, session)
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with closing(connect()) as conn, conn:
        conn.execute("DELETE FROM sessions WHERE seen <= ?", (now-900,))
        conn.execute("INSERT INTO sessions VALUES (?,?)", (fingerprint(token), now))
    session["sid"] = token


def active(connect, session, touch=True):
    token = session.get("sid")
    if not token:
        return False
    now = int(time.time())
    with closing(connect()) as conn, conn:
        if not touch:
            return conn.execute("SELECT 1 FROM sessions WHERE token=? AND seen>?",(fingerprint(token),now-900)).fetchone() is not None
        return conn.execute("UPDATE sessions SET seen=? WHERE token=? AND seen>?",
                            (now, fingerprint(token), now-900)).rowcount == 1


def end(connect, session):
    with closing(connect()) as conn, conn:
        if session.get("sid"):
            conn.execute("DELETE FROM sessions WHERE token=?", (fingerprint(session["sid"]),))
        if session.get("ceremony"):
            conn.execute("DELETE FROM challenges WHERE token=?", (session["ceremony"],))
    session.clear()


def issue(connect, session, purpose):
    token = secrets.token_urlsafe(32)
    value = secrets.token_bytes(32)
    with closing(connect()) as conn, conn:
        conn.execute("DELETE FROM challenges WHERE expires<=? OR token=?", (time.time(), session.get("ceremony")))
        conn.execute("INSERT INTO challenges VALUES (?,?,?,?)", (token,purpose,value,time.time()+120))
    session["ceremony"] = token
    return value


def consume(connect, session, purpose):
    with closing(connect()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        token = session.pop("ceremony", None)
        row = conn.execute("SELECT value FROM challenges WHERE token=? AND purpose=? AND expires>?",
                           (token,purpose,time.time())).fetchone()
        conn.execute("DELETE FROM challenges WHERE token=?", (token,))
        return row[0] if row else None
