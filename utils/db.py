import os
import sqlite3

from config import DATABASE_PATH


def hash_password(password):
    """Kept so older imports keep working. Hashing now lives in utils.auth."""
    from utils.auth import hash_password as _hash   # imported lazily to avoid a circular import
    return _hash(password)


def get_connection():
    folder = os.path.dirname(DATABASE_PATH)
    if folder:
        os.makedirs(folder, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    conn = get_connection()
    try:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS screenings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            job_role TEXT,
            job_description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            screening_id INTEGER,
            name TEXT,
            resume_filename TEXT,
            ats_score REAL,
            semantic_score REAL,
            overall_score REAL
        );
        """)

        existing = conn.execute(
            "SELECT id FROM users WHERE username = ?",
            ("admin",)
        ).fetchone()

        if not existing:
            # The admin password comes from .env. The default only suits local demos.
            # It is used once, when the account is first created. Changing ADMIN_PASSWORD
            # later does not change an existing account.
            admin_password = os.getenv("ADMIN_PASSWORD", "admin123")
            conn.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                ("admin", hash_password(admin_password))
            )

        conn.commit()
    finally:
        conn.close()


def save_screening(user_id, job_role, job_description, candidates):
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO screenings (user_id, job_role, job_description)
            VALUES (?, ?, ?)
            """,
            (user_id, job_role, job_description)
        )
        screening_id = cur.lastrowid

        for candidate in candidates:
            conn.execute(
                """
                INSERT INTO candidates
                (screening_id, name, resume_filename,
                 ats_score, semantic_score, overall_score)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    screening_id,
                    candidate["name"],
                    candidate["file_name"],
                    candidate["ats"],
                    # results use "semantic"; "similarity" is accepted for older callers
                    candidate.get("semantic", candidate.get("similarity")),
                    candidate["overall"],
                )
            )

        conn.commit()
        return screening_id
    finally:
        conn.close()


def get_screening_history(user_id, limit=20):
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT *
            FROM screenings
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (user_id, limit)
        ).fetchall()
    finally:
        conn.close()


def get_history_summary(user_id, limit=20):
    """One row per screening: date, role, number of candidates and the top candidate."""
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT s.id, s.job_role, s.created_at,
                   COUNT(c.id) AS n_candidates,
                   (SELECT name FROM candidates
                     WHERE screening_id = s.id
                     ORDER BY overall_score DESC, id ASC LIMIT 1) AS top_name,
                   MAX(c.overall_score) AS top_score
            FROM screenings s
            LEFT JOIN candidates c ON c.screening_id = s.id
            WHERE s.user_id = ?
            GROUP BY s.id
            ORDER BY s.created_at DESC, s.id DESC
            LIMIT ?
            """,
            (user_id, limit)
        ).fetchall()
    finally:
        conn.close()


def get_screening_candidates(screening_id, user_id):
    """Candidates of one screening, best first. user_id stops users reading each other's data."""
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT c.*
            FROM candidates c
            JOIN screenings s ON s.id = c.screening_id
            WHERE c.screening_id = ? AND s.user_id = ?
            ORDER BY c.overall_score DESC
            """,
            (screening_id, user_id)
        ).fetchall()
    finally:
        conn.close()


def delete_screening(screening_id, user_id):
    """Delete one screening and its candidates. Returns how many screenings were removed (0 or 1)."""
    conn = get_connection()
    try:
        conn.execute(
            """
            DELETE FROM candidates
            WHERE screening_id IN (SELECT id FROM screenings WHERE id = ? AND user_id = ?)
            """,
            (screening_id, user_id)
        )
        cur = conn.execute(
            "DELETE FROM screenings WHERE id = ? AND user_id = ?",
            (screening_id, user_id)
        )
        conn.commit()
        return cur.rowcount
    finally:
        conn.close()


def delete_screening_history(user_id):
    """Delete every saved screening of this user. Returns how many screenings were removed."""
    conn = get_connection()
    try:
        conn.execute(
            """
            DELETE FROM candidates
            WHERE screening_id IN (SELECT id FROM screenings WHERE user_id = ?)
            """,
            (user_id,)
        )
        cur = conn.execute("DELETE FROM screenings WHERE user_id = ?", (user_id,))
        conn.commit()
        return cur.rowcount
    finally:
        conn.close()
