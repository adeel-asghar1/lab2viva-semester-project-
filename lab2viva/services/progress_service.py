"""Progress service for Lab2Viva (Stage 5).

Provides database-backed student progress summaries used by the
central AI agent. Reads only from existing SQLite tables.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from lab2viva.database import DB_PATH, get_connection, init_db


class ProgressError(Exception):
    """Base exception for progress service errors."""


class ProgressService:
    """Read-only student progress summary service."""

    def __init__(self, db_path: Path | str = DB_PATH) -> None:
        self.db_path = db_path

    # ------------------------------------------------------------------
    # Document statistics
    # ------------------------------------------------------------------
    def get_document_count(self) -> int:
        conn = get_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM documents"
            ).fetchone()
            return row["c"] if row else 0
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Study session statistics
    # ------------------------------------------------------------------
    def get_session_stats(self) -> dict:
        conn = get_connection(self.db_path)
        try:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    COALESCE(SUM(CASE WHEN completed = 1 THEN 1 ELSE 0 END), 0) AS completed
                FROM study_sessions
                """
            ).fetchone()
            total = row["total"] if row else 0
            completed = row["completed"] if row else 0
            percentage = round((completed / total * 100), 1) if total > 0 else 0.0
            return {
                "total_sessions": total,
                "completed_sessions": completed,
                "remaining_sessions": total - completed,
                "completion_percentage": percentage,
            }
        finally:
            conn.close()

    def get_pending_sessions(self, limit: int = 10) -> list[dict]:
        conn = get_connection(self.db_path)
        try:
            rows = conn.execute(
                """
                SELECT ss.id, ss.topic, ss.scheduled_date, ss.duration_minutes,
                       ss.priority, sp.exam_date
                FROM study_sessions ss
                JOIN study_plans sp ON sp.id = ss.study_plan_id
                WHERE ss.completed = 0
                ORDER BY ss.scheduled_date ASC, ss.id ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def get_completed_sessions(self, limit: int = 10) -> list[dict]:
        conn = get_connection(self.db_path)
        try:
            rows = conn.execute(
                """
                SELECT ss.id, ss.topic, ss.scheduled_date, ss.duration_minutes,
                       ss.priority, sp.exam_date, ss.completed_at
                FROM study_sessions ss
                JOIN study_plans sp ON sp.id = ss.study_plan_id
                WHERE ss.completed = 1
                ORDER BY ss.completed_at DESC, ss.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Quiz statistics
    # ------------------------------------------------------------------
    def get_quiz_stats(self) -> dict:
        conn = get_connection(self.db_path)
        try:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS attempt_count,
                    AVG(score) AS average_score,
                    MAX(score) AS best_score,
                    MIN(score) AS worst_score
                FROM quiz_attempts
                """
            ).fetchone()
            attempt_count = row["attempt_count"] if row else 0
            avg = row["average_score"] if row else None
            best = row["best_score"] if row else None
            worst = row["worst_score"] if row else None
            return {
                "attempt_count": attempt_count,
                "average_score": round(avg, 1) if avg is not None else None,
                "best_score": best,
                "worst_score": worst,
            }
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Topic-wise performance from quiz attempts
    # ------------------------------------------------------------------
    def get_topic_performance(self, min_attempts: int = 2) -> list[dict]:
        """Return per-topic performance based on quiz answer data.

        Only includes topics with at least min_attempts answered questions.
        """
        conn = get_connection(self.db_path)
        try:
            rows = conn.execute(
                """
                SELECT qq.topic AS topic,
                       COUNT(*) AS question_count,
                       SUM(CASE WHEN qa.is_correct = 1 THEN 1 ELSE 0 END) AS correct_count
                FROM quiz_answers qa
                JOIN quiz_questions qq ON qq.id = qa.question_id
                JOIN quiz_attempts qa2 ON qa2.id = qa.attempt_id
                WHERE qq.topic IS NOT NULL AND qq.topic != ''
                GROUP BY qq.topic
                HAVING COUNT(*) >= ?
                ORDER BY correct_count * 1.0 / COUNT(*) ASC
                """,
                (min_attempts,),
            ).fetchall()
            results = []
            for row in rows:
                qc = row["question_count"]
                cc = row["correct_count"]
                pct = round((cc / qc * 100), 1) if qc > 0 else 0.0
                results.append(
                    {
                        "topic": row["topic"],
                        "question_count": qc,
                        "correct_count": cc,
                        "score_percentage": pct,
                    }
                )
            return results
        finally:
            conn.close()

    def get_weak_topics(self, min_attempts: int = 2) -> list[dict]:
        """Return topics identified as weak (below 50% score with enough data)."""
        performance = self.get_topic_performance(min_attempts=min_attempts)
        weak = [t for t in performance if t["score_percentage"] < 50.0]
        return weak

    # ------------------------------------------------------------------
    # Overall progress summary
    # ------------------------------------------------------------------
    def get_progress_summary(self) -> dict:
        doc_count = self.get_document_count()
        session_stats = self.get_session_stats()
        quiz_stats = self.get_quiz_stats()
        weak_topics = self.get_weak_topics()
        pending = self.get_pending_sessions()

        return {
            "document_count": doc_count,
            "session_stats": session_stats,
            "quiz_stats": quiz_stats,
            "weak_topics": weak_topics,
            "weak_topic_count": len(weak_topics),
            "pending_sessions": pending,
            "pending_session_count": len(pending),
        }
