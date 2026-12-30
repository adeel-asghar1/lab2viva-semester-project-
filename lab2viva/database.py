"""SQLite database access for Lab2Viva."""

import sqlite3
from pathlib import Path

DB_PATH = Path("data") / "lab2viva.db"
UPLOAD_DIR = Path("data") / "uploads"


def get_connection(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys enabled."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    original_name TEXT NOT NULL,
    file_type TEXT NOT NULL,
    content_hash TEXT,
    storage_path TEXT,
    processing_status TEXT NOT NULL DEFAULT 'pending',
    indexing_status TEXT NOT NULL DEFAULT 'pending',
    indexed_chunks INTEGER NOT NULL DEFAULT 0,
    char_count INTEGER NOT NULL DEFAULT 0,
    uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    indexed_at TEXT
);

CREATE TABLE IF NOT EXISTS document_chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    page_number INTEGER,
    source_location TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_document_chunks_document_id
    ON document_chunks(document_id);

CREATE INDEX IF NOT EXISTS idx_document_chunks_chunk_index
    ON document_chunks(document_id, chunk_index);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER,
    conversation_id TEXT,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS study_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exam_date TEXT NOT NULL,
    daily_hours REAL NOT NULL,
    daily_minutes INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS study_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    study_plan_id INTEGER NOT NULL,
    topic TEXT NOT NULL,
    description TEXT,
    scheduled_date TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL DEFAULT 0,
    priority TEXT NOT NULL DEFAULT 'medium',
    source_references TEXT,
    completed INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT,
    FOREIGN KEY (study_plan_id) REFERENCES study_plans(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quizzes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    document_id INTEGER,
    topic TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    generated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS quiz_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    question_text TEXT NOT NULL,
    option_a TEXT NOT NULL,
    option_b TEXT NOT NULL,
    option_c TEXT NOT NULL,
    option_d TEXT NOT NULL,
    correct_option TEXT NOT NULL CHECK (correct_option IN ('A', 'B', 'C', 'D')),
    explanation TEXT,
    FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    score REAL NOT NULL,
    total_questions INTEGER NOT NULL,
    attempted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quiz_answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    selected_option TEXT NOT NULL CHECK (selected_option IN ('A', 'B', 'C', 'D')),
    is_correct INTEGER NOT NULL,
    FOREIGN KEY (attempt_id) REFERENCES quiz_attempts(id) ON DELETE CASCADE,
    FOREIGN KEY (question_id) REFERENCES quiz_questions(id) ON DELETE CASCADE
);
"""

MIGRATIONS = [
    "ALTER TABLE documents ADD COLUMN content_hash TEXT",
    "ALTER TABLE documents ADD COLUMN storage_path TEXT",
    "ALTER TABLE documents ADD COLUMN processing_status TEXT NOT NULL DEFAULT 'pending'",
    "ALTER TABLE documents ADD COLUMN char_count INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE documents ADD COLUMN indexing_status TEXT NOT NULL DEFAULT 'pending'",
    "ALTER TABLE documents ADD COLUMN indexed_chunks INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE documents ADD COLUMN indexed_at TEXT",
    "ALTER TABLE chat_messages ADD COLUMN conversation_id TEXT",
    "ALTER TABLE study_plans ADD COLUMN daily_minutes INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE study_plans ADD COLUMN status TEXT NOT NULL DEFAULT 'active'",
    "ALTER TABLE study_sessions ADD COLUMN description TEXT",
    "ALTER TABLE study_sessions ADD COLUMN duration_minutes INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE study_sessions ADD COLUMN priority TEXT NOT NULL DEFAULT 'medium'",
    "ALTER TABLE study_sessions ADD COLUMN source_references TEXT",
    "ALTER TABLE quizzes ADD COLUMN topic TEXT",
    "ALTER TABLE quizzes ADD COLUMN status TEXT NOT NULL DEFAULT 'active'",
    "ALTER TABLE quiz_questions ADD COLUMN topic TEXT",
    "ALTER TABLE quiz_questions ADD COLUMN source_references TEXT",
]


def init_db(db_path: Path | str = DB_PATH) -> None:
    """Initialize the database schema and run migrations."""
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA)
        _migrate(conn)
        conn.commit()
    finally:
        conn.close()


def _migrate(conn: sqlite3.Connection) -> None:
    """Apply additive schema migrations to existing databases."""
    existing = {
        row[1]
        for row in conn.execute("PRAGMA table_info(documents)").fetchall()
    }
    for statement in MIGRATIONS:
        column = statement.split("ADD COLUMN ")[1].split(" ")[0]
        if column not in existing:
            try:
                conn.execute(statement)
            except sqlite3.OperationalError:
                pass


def tables_exist(conn: sqlite3.Connection) -> bool:
    """Check that all expected tables exist."""
    expected = {
        "documents",
        "document_chunks",
        "chat_messages",
        "study_plans",
        "study_sessions",
        "quizzes",
        "quiz_questions",
        "quiz_attempts",
        "quiz_answers",
    }
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    actual = {row["name"] for row in rows}
    return expected.issubset(actual)
