"""Tiny SQLite store for per-concept progress (powers the progress view and teacher dashboard)."""
import os
import sqlite3
import time

DB_PATH = os.environ.get("ECHOLEARN_DB", "echolearn.db")


def _conn():
    con = sqlite3.connect(DB_PATH)
    con.execute(
        """CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts REAL, student TEXT, topic TEXT, language TEXT,
            concept TEXT, covered INTEGER, round INTEGER, score INTEGER
        )"""
    )
    return con


def log_attempt(student, topic, language, concepts, covered, round_no, score):
    con = _conn()
    with con:
        for c in concepts:
            con.execute(
                "INSERT INTO attempts (ts, student, topic, language, concept, covered, round, score)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (time.time(), student, topic, language, c, int(c in covered), round_no, score),
            )
    con.close()


def student_progress(student):
    """Latest result per (topic, concept) for one student."""
    con = _conn()
    rows = con.execute(
        """SELECT topic, concept, covered, score FROM attempts
           WHERE student = ? AND id IN (
               SELECT MAX(id) FROM attempts WHERE student = ? GROUP BY topic, concept)
           ORDER BY topic, concept""",
        (student, student),
    ).fetchall()
    con.close()
    return rows


def class_gaps():
    """Concepts most often missed across all students (teacher view)."""
    con = _conn()
    rows = con.execute(
        """SELECT topic, concept, COUNT(*) AS tries, SUM(1 - covered) AS misses
           FROM attempts WHERE round = 1
           GROUP BY topic, concept ORDER BY misses * 1.0 / tries DESC, tries DESC"""
    ).fetchall()
    con.close()
    return rows


def before_after():
    """Average first-round vs latest-round score per student and topic (for the pilot report)."""
    con = _conn()
    rows = con.execute(
        """SELECT student, topic,
                  AVG(CASE WHEN round = 1 THEN score END) AS before_score,
                  AVG(CASE WHEN round = (SELECT MAX(round) FROM attempts a2
                       WHERE a2.student = a.student AND a2.topic = a.topic) THEN score END) AS after_score
           FROM attempts a GROUP BY student, topic"""
    ).fetchall()
    con.close()
    return rows
