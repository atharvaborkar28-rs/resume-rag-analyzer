CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL
);

CREATE TABLE screenings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    job_role TEXT,
    job_description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE candidates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    screening_id INTEGER,
    name TEXT,
    resume_filename TEXT,
    ats_score REAL,
    semantic_score REAL,
    overall_score REAL
);
