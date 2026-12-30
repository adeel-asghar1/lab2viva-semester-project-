"""Tests for Lab2Viva Stage 6 Dashboard and Progress functionality."""

import tempfile
from datetime import date, timedelta
from unittest.mock import MagicMock

import pytest

from lab2viva.database import DB_PATH, get_connection, init_db
from lab2viva.services.progress_service import ProgressService


@pytest.fixture
def tmp_db(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(str(db_path))
    yield str(db_path)


def _create_doc(db_path, filename="test.pdf", original_name="test.pdf"):
    conn = get_connection(db_path)
    conn.execute(
        "INSERT INTO documents (filename, original_name, file_type, content_hash, storage_path, processing_status, char_count) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (filename, original_name, "pdf", "hash123", "/tmp/test.pdf", "processed", 500),
    )
    doc_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.commit()
    conn.close()
    return doc_id


def _create_study_plan(db_path, exam_date=None, daily_hours=2.0):
    if exam_date is None:
        exam_date = date.today() + timedelta(days=7)
    conn = get_connection(db_path)
    conn.execute(
        "INSERT INTO study_plans (exam_date, daily_hours, daily_minutes, status, created_at) VALUES (?, ?, ?, ?, ?)",
        (exam_date.isoformat(), daily_hours, int(daily_hours * 60), "active", "2026-01-01T00:00:00+00:00"),
    )
    plan_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.commit()
    conn.close()
    return plan_id


def _create_study_session(db_path, plan_id, topic, scheduled_date, duration_minutes, priority="medium", completed=False):
    conn = get_connection(db_path)
    conn.execute(
        "INSERT INTO study_sessions (study_plan_id, topic, description, scheduled_date, duration_minutes, priority, source_references, completed, completed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (plan_id, topic, "Description", scheduled_date.isoformat(), duration_minutes, priority, "C1", 1 if completed else 0, None),
    )
    conn.commit()
    conn.close()


def _create_quiz(db_path, title="Test Quiz"):
    conn = get_connection(db_path)
    conn.execute(
        "INSERT INTO quizzes (title, document_id, topic, status, generated_at) VALUES (?, ?, ?, ?, ?)",
        (title, None, "Math", "active", "2026-01-01T00:00:00+00:00"),
    )
    quiz_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.commit()
    conn.close()
    return quiz_id


def _create_quiz_question(db_path, quiz_id, question_text="Q?", topic="Math", correct_option="A"):
    conn = get_connection(db_path)
    conn.execute(
        "INSERT INTO quiz_questions (quiz_id, question_text, option_a, option_b, option_c, option_d, correct_option, explanation, topic, source_references) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (quiz_id, question_text, "A", "B", "C", "D", correct_option, "Explanation", topic, "S1"),
    )
    question_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.commit()
    conn.close()
    return question_id


def _create_quiz_attempt(db_path, quiz_id, score, total_questions, attempted_at):
    conn = get_connection(db_path)
    conn.execute(
        "INSERT INTO quiz_attempts (quiz_id, score, total_questions, attempted_at) VALUES (?, ?, ?, ?)",
        (quiz_id, score, total_questions, attempted_at),
    )
    attempt_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.commit()
    conn.close()
    return attempt_id


def _create_quiz_answer(db_path, attempt_id, question_id, selected_option, is_correct):
    conn = get_connection(db_path)
    conn.execute(
        "INSERT INTO quiz_answers (attempt_id, question_id, selected_option, is_correct) VALUES (?, ?, ?, ?)",
        (attempt_id, question_id, selected_option, 1 if is_correct else 0),
    )
    conn.commit()
    conn.close()


# ---- ProgressService tests ----

def test_document_count(tmp_db):
    progress = ProgressService(db_path=tmp_db)
    assert progress.get_document_count() == 0
    _create_doc(tmp_db)
    assert progress.get_document_count() == 1


def test_session_stats_empty(tmp_db):
    progress = ProgressService(db_path=tmp_db)
    stats = progress.get_session_stats()
    assert stats["total_sessions"] == 0
    assert stats["completed_sessions"] == 0
    assert stats["remaining_sessions"] == 0
    assert stats["completion_percentage"] == 0.0


def test_session_stats_with_sessions(tmp_db):
    plan_id = _create_study_plan(tmp_db)
    today = date.today()
    _create_study_session(tmp_db, plan_id, "Topic A", today + timedelta(days=1), 60, "high", completed=True)
    _create_study_session(tmp_db, plan_id, "Topic B", today + timedelta(days=2), 45, "medium", completed=False)
    _create_study_session(tmp_db, plan_id, "Topic C", today + timedelta(days=3), 30, "low", completed=False)

    progress = ProgressService(db_path=tmp_db)
    stats = progress.get_session_stats()
    assert stats["total_sessions"] == 3
    assert stats["completed_sessions"] == 1
    assert stats["remaining_sessions"] == 2
    assert stats["completion_percentage"] == pytest.approx(33.3, rel=0.1)


def test_quiz_stats_empty(tmp_db):
    progress = ProgressService(db_path=tmp_db)
    stats = progress.get_quiz_stats()
    assert stats["attempt_count"] == 0
    assert stats["average_score"] is None
    assert stats["best_score"] is None
    assert stats["worst_score"] is None


def test_quiz_stats_with_attempts(tmp_db):
    quiz_id = _create_quiz(tmp_db)
    today = date.today()
    _create_quiz_attempt(tmp_db, quiz_id, 80.0, 5, f"{today.isoformat()}T10:00:00")
    _create_quiz_attempt(tmp_db, quiz_id, 60.0, 5, f"{today.isoformat()}T11:00:00")
    _create_quiz_attempt(tmp_db, quiz_id, 100.0, 5, f"{today.isoformat()}T12:00:00")

    progress = ProgressService(db_path=tmp_db)
    stats = progress.get_quiz_stats()
    assert stats["attempt_count"] == 3
    assert stats["average_score"] == 80.0
    assert stats["best_score"] == 100.0
    assert stats["worst_score"] == 60.0


def test_topic_performance_empty(tmp_db):
    progress = ProgressService(db_path=tmp_db)
    perf = progress.get_topic_performance()
    assert perf == []


def test_topic_performance_with_data(tmp_db):
    quiz_id = _create_quiz(tmp_db)
    today = date.today()
    attempt_id = _create_quiz_attempt(tmp_db, quiz_id, 50.0, 4, f"{today.isoformat()}T10:00:00")
    q1 = _create_quiz_question(tmp_db, quiz_id, "Q1?", "Math", "A")
    q2 = _create_quiz_question(tmp_db, quiz_id, "Q2?", "Math", "B")
    q3 = _create_quiz_question(tmp_db, quiz_id, "Q3?", "Science", "A")
    _create_quiz_answer(tmp_db, attempt_id, q1, "A", True)
    _create_quiz_answer(tmp_db, attempt_id, q2, "C", False)
    _create_quiz_answer(tmp_db, attempt_id, q3, "A", True)

    progress = ProgressService(db_path=tmp_db)
    perf = progress.get_topic_performance(min_attempts=1)
    topics = {p["topic"]: p for p in perf}
    assert "Math" in topics
    assert topics["Math"]["question_count"] == 2
    assert topics["Math"]["correct_count"] == 1
    assert topics["Math"]["score_percentage"] == 50.0
    assert "Science" in topics
    assert topics["Science"]["score_percentage"] == 100.0


def test_weak_topics_empty(tmp_db):
    progress = ProgressService(db_path=tmp_db)
    weak = progress.get_weak_topics()
    assert weak == []


def test_weak_topics_identified(tmp_db):
    quiz_id = _create_quiz(tmp_db)
    today = date.today()
    attempt_id = _create_quiz_attempt(tmp_db, quiz_id, 40.0, 4, f"{today.isoformat()}T10:00:00")
    q1 = _create_quiz_question(tmp_db, quiz_id, "Q1?", "WeakTopic", "A")
    q2 = _create_quiz_question(tmp_db, quiz_id, "Q2?", "WeakTopic", "A")
    _create_quiz_answer(tmp_db, attempt_id, q1, "B", False)
    _create_quiz_answer(tmp_db, attempt_id, q2, "C", False)

    progress = ProgressService(db_path=tmp_db)
    weak = progress.get_weak_topics()
    assert len(weak) == 1
    assert weak[0]["topic"] == "WeakTopic"
    assert weak[0]["score_percentage"] == 0.0


def test_get_progress_summary(tmp_db):
    _create_doc(tmp_db)
    plan_id = _create_study_plan(tmp_db)
    today = date.today()
    _create_study_session(tmp_db, plan_id, "Topic A", today + timedelta(days=1), 60, "high", completed=True)

    progress = ProgressService(db_path=tmp_db)
    summary = progress.get_progress_summary()
    assert summary["document_count"] == 1
    assert summary["session_stats"]["total_sessions"] == 1
    assert summary["session_stats"]["completed_sessions"] == 1
    assert summary["quiz_stats"]["attempt_count"] == 0
    assert summary["weak_topic_count"] == 0


# ---- Dashboard integration tests ----

def test_dashboard_empty_state(tmp_db):
    """Dashboard handles empty database without errors."""
    progress = ProgressService(db_path=tmp_db)
    summary = progress.get_progress_summary()
    assert summary["document_count"] == 0
    assert summary["session_stats"]["total_sessions"] == 0
    assert summary["quiz_stats"]["attempt_count"] == 0


def test_dashboard_with_full_data(tmp_db):
    """Dashboard displays correct metrics with full data."""
    _create_doc(tmp_db)
    plan_id = _create_study_plan(tmp_db)
    today = date.today()
    _create_study_session(tmp_db, plan_id, "Topic A", today + timedelta(days=1), 60, "high", completed=True)
    _create_study_session(tmp_db, plan_id, "Topic B", today + timedelta(days=2), 45, "medium", completed=False)

    quiz_id = _create_quiz(tmp_db)
    _create_quiz_attempt(tmp_db, quiz_id, 75.0, 4, f"{today.isoformat()}T10:00:00")

    progress = ProgressService(db_path=tmp_db)
    summary = progress.get_progress_summary()

    assert summary["document_count"] == 1
    assert summary["session_stats"]["total_sessions"] == 2
    assert summary["session_stats"]["completed_sessions"] == 1
    assert summary["session_stats"]["completion_percentage"] == 50.0
    assert summary["quiz_stats"]["attempt_count"] == 1
    assert summary["quiz_stats"]["average_score"] == 75.0

    pending = summary["pending_sessions"]
    assert len(pending) == 1
    assert pending[0]["topic"] == "Topic B"


# ---- Import verification ----

def test_progress_service_import():
    from lab2viva.services.progress_service import ProgressService, ProgressError
    assert ProgressService is not None
    assert ProgressError is not None


def test_ui_components_import():
    from lab2viva.ui.components import (
        page_header, section_heading, metric_card, empty_state,
        status_badge, study_session_card, citation_card,
    )
    assert page_header is not None
    assert section_heading is not None
    assert metric_card is not None
    assert empty_state is not None
    assert status_badge is not None
    assert study_session_card is not None
    assert citation_card is not None


# ---- Progress Study Activity distinction tests ----

def test_get_completed_sessions_returns_only_completed(tmp_db):
    """get_completed_sessions must not include pending sessions."""
    plan_id = _create_study_plan(tmp_db)
    today = date.today()
    _create_study_session(tmp_db, plan_id, "Completed Topic", today - timedelta(days=1), 60, "high", completed=True)
    _create_study_session(tmp_db, plan_id, "Pending Topic", today + timedelta(days=1), 45, "medium", completed=False)

    progress = ProgressService(db_path=tmp_db)
    completed = progress.get_completed_sessions()

    assert len(completed) == 1
    assert completed[0]["topic"] == "Completed Topic"


def test_get_pending_sessions_returns_only_pending(tmp_db):
    """get_pending_sessions must not include completed sessions."""
    plan_id = _create_study_plan(tmp_db)
    today = date.today()
    _create_study_session(tmp_db, plan_id, "Completed Topic", today - timedelta(days=1), 60, "high", completed=True)
    _create_study_session(tmp_db, plan_id, "Pending Topic", today + timedelta(days=1), 45, "medium", completed=False)

    progress = ProgressService(db_path=tmp_db)
    pending = progress.get_pending_sessions()

    assert len(pending) == 1
    assert pending[0]["topic"] == "Pending Topic"


def test_completed_and_pending_are_disjoint(tmp_db):
    """No session should appear in both completed and pending lists."""
    plan_id = _create_study_plan(tmp_db)
    today = date.today()
    _create_study_session(tmp_db, plan_id, "Topic A", today - timedelta(days=2), 60, "high", completed=True)
    _create_study_session(tmp_db, plan_id, "Topic B", today + timedelta(days=1), 45, "medium", completed=False)

    progress = ProgressService(db_path=tmp_db)
    completed_topics = {s["topic"] for s in progress.get_completed_sessions()}
    pending_topics = {s["topic"] for s in progress.get_pending_sessions()}

    assert completed_topics.isdisjoint(pending_topics)


def test_get_completed_sessions_orders_by_completed_at_desc(tmp_db):
    """Completed sessions should be ordered by completed_at descending."""
    plan_id = _create_study_plan(tmp_db)
    today = date.today()
    _create_study_session(tmp_db, plan_id, "Older", today - timedelta(days=2), 30, "low", completed=True)
    _create_study_session(tmp_db, plan_id, "Newer", today - timedelta(days=1), 60, "high", completed=True)

    progress = ProgressService(db_path=tmp_db)
    completed = progress.get_completed_sessions()

    assert len(completed) == 2
    assert completed[0]["topic"] == "Newer"
    assert completed[1]["topic"] == "Older"


def test_get_progress_summary_includes_pending_not_as_activity(tmp_db):
    """get_progress_summary includes pending_sessions separately, not as completed activity."""
    plan_id = _create_study_plan(tmp_db)
    today = date.today()
    _create_study_session(tmp_db, plan_id, "Completed Topic", today - timedelta(days=1), 60, "high", completed=True)
    _create_study_session(tmp_db, plan_id, "Pending Topic", today + timedelta(days=1), 45, "medium", completed=False)

    progress = ProgressService(db_path=tmp_db)
    summary = progress.get_progress_summary()

    assert summary["session_stats"]["completed_sessions"] == 1
    assert summary["pending_session_count"] == 1
    assert summary["pending_sessions"][0]["topic"] == "Pending Topic"
