"""Tests for Lab2Viva Stage 3 Study Planner."""

import json
import os
import tempfile
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import pytest

from lab2viva.config import (
    PLANNER_MAX_TOKENS,
    PLANNER_REQUEST_TIMEOUT_SECONDS,
)
from lab2viva.database import DB_PATH, get_connection, init_db
from lab2viva.schemas import TopicSchema, TopicExtractionResult
from lab2viva.services.planner_service import (
    DEFAULT_MAX_CONTEXT_CHUNKS,
    DEFAULT_MAX_CONTEXT_CHARS,
    LLMError,
    LLMNotConfiguredError,
    NoChunksError,
    PlannerError,
    PlannerService,
)


@pytest.fixture
def tmp_db(tmp_path):
    """Provide a temporary SQLite database path."""
    db_path = tmp_path / "test.db"
    init_db(str(db_path))
    yield str(db_path)


@pytest.fixture
def planner(tmp_db):
    """Provide a PlannerService instance with a temp DB."""
    return PlannerService(db_path=tmp_db)


# ---- Helpers ----

def _create_doc_with_chunks(db_path, num_chunks=3, filename="test.pdf"):
    """Create a document and chunks in SQLite, return document_id."""
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO documents
                (filename, original_name, file_type, content_hash,
                 storage_path, processing_status, char_count)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ("doc.txt", filename, "txt", "abc123", "/tmp/doc.txt", "processed", 100),
        )
        doc_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        for i in range(num_chunks):
            conn.execute(
                """
                INSERT INTO document_chunks
                    (document_id, chunk_index, content, page_number, source_location)
                VALUES (?, ?, ?, ?, ?)
                """,
                (doc_id, i, f"Chunk {i} content about academic topic {i}.", None, f"line {i + 1}"),
            )
        conn.commit()
        return doc_id
    finally:
        conn.close()


# ---- PlannerService initialization ----

def test_planner_init(planner):
    """PlannerService initializes without error."""
    assert planner is not None
    assert planner.db_path is not None


# ---- Context selection ----

def test_select_context_chunks_empty(planner):
    """Empty chunk list returns empty selection."""
    result = planner.select_context_chunks([])
    assert result == []


def test_select_context_chunks_limits_count(planner):
    """Context selection respects max_context_chunks limit."""
    planner.max_context_chunks = 2
    chunks = []
    for i in range(5):
        chunks.append({
            "document_id": 1,
            "chunk_index": i,
            "content": f"Content chunk {i} " * 10,
            "page_number": None,
            "source_location": f"line {i}",
            "filename": "test.pdf",
        })
    result = planner.select_context_chunks(chunks)
    assert len(result) <= 2


def test_select_context_chunks_limits_chars(planner):
    """Context selection respects max_context_chars limit."""
    planner.max_context_chars = 100
    chunks = []
    for i in range(5):
        chunks.append({
            "document_id": 1,
            "chunk_index": i,
            "content": "x" * 200,
            "page_number": None,
            "source_location": f"line {i}",
            "filename": "test.pdf",
        })
    result = planner.select_context_chunks(chunks)
    total = sum(len(c["content"]) for c in result)
    assert total <= 100


def test_select_context_chunks_preserves_diversity(planner):
    """Context selection preserves document diversity (round-robin)."""
    chunks = []
    # 3 chunks from doc 1, 3 from doc 2
    for i in range(3):
        chunks.append({
            "document_id": 1,
            "chunk_index": i,
            "content": f"Doc1 chunk {i}",
            "page_number": None,
            "source_location": f"line {i}",
            "filename": "doc1.pdf",
        })
    for i in range(3):
        chunks.append({
            "document_id": 2,
            "chunk_index": i,
            "content": f"Doc2 chunk {i}",
            "page_number": None,
            "source_location": f"line {i}",
            "filename": "doc2.pdf",
        })
    planner.max_context_chunks = 4
    planner.max_context_chars = 10000
    result = planner.select_context_chunks(chunks)
    doc_ids = {c["document_id"] for c in result}
    assert doc_ids == {1, 2}, "Should include chunks from both documents"


# ---- Topic extraction (mocked LLM) ----

@patch.object(PlannerService, "_get_all_chunks")
def test_extract_topics_valid(mock_get_chunks, planner, tmp_db):
    """Valid structured topic response is parsed correctly."""
    _create_doc_with_chunks(tmp_db, num_chunks=3)
    mock_get_chunks.return_value = [
        {"document_id": 1, "chunk_index": 0, "content": "Cell biology content about mitochondria.",
         "page_number": 1, "source_location": "page 1", "filename": "bio.pdf"},
        {"document_id": 1, "chunk_index": 1, "content": "DNA replication and cell division.",
         "page_number": 2, "source_location": "page 2", "filename": "bio.pdf"},
    ]
    planner.llm.api_key = "test-key"

    mock_response = json.dumps({
        "topics": [
            {
                "name": "Cell Structure",
                "description": "Mitochondria and organelles",
                "priority": "high",
                "estimated_duration_minutes": 60,
                "source_identifiers": ["C1", "C2"]
            },
            {
                "name": "DNA Replication",
                "description": "How DNA copies itself",
                "priority": "medium",
                "estimated_duration_minutes": 45,
                "source_identifiers": ["C2"]
            }
        ]
    })

    with patch.object(planner.llm, "generate_answer", return_value=mock_response):
        topics = planner.extract_topics([mock_get_chunks.return_value[0], mock_get_chunks.return_value[1]])

    assert len(topics) == 2
    assert topics[0].name == "Cell Structure"
    assert topics[0].priority == "high"
    assert topics[0].estimated_duration_minutes == 60
    assert "C1" in topics[0].source_identifiers


@patch.object(PlannerService, "_get_all_chunks")
def test_extract_topics_uses_planner_budget_and_timeout(
    mock_get_chunks, planner, tmp_db
):
    """Topic extraction requests the dedicated planner output budget/timeout."""
    _create_doc_with_chunks(tmp_db, num_chunks=3)
    mock_get_chunks.return_value = [
        {"document_id": 1, "chunk_index": 0, "content": "Cell biology content.",
         "page_number": 1, "source_location": "page 1", "filename": "bio.pdf"},
    ]
    planner.llm.api_key = "test-key"

    mock_response = json.dumps({
        "topics": [
            {
                "name": "Cell Structure",
                "description": "Mitochondria and organelles",
                "priority": "high",
                "estimated_duration_minutes": 60,
                "source_identifiers": ["C1"],
            }
        ]
    })

    with patch.object(
        planner.llm, "generate_answer", return_value=mock_response
    ) as mock_generate:
        topics = planner.extract_topics(mock_get_chunks.return_value)

    assert len(topics) == 1
    kwargs = mock_generate.call_args.kwargs
    assert kwargs["max_tokens"] == PLANNER_MAX_TOKENS == 8192
    assert kwargs["timeout"] == PLANNER_REQUEST_TIMEOUT_SECONDS == 120.0


@patch.object(PlannerService, "_get_all_chunks")
def test_extract_topics_invalid_json(mock_get_chunks, planner, tmp_db):
    """Invalid JSON from LLM raises PlannerError."""
    _create_doc_with_chunks(tmp_db, num_chunks=3)
    mock_get_chunks.return_value = [
        {"document_id": 1, "chunk_index": 0, "content": "Some content.",
         "page_number": 1, "source_location": "page 1", "filename": "bio.pdf"},
    ]
    planner.llm.api_key = "test-key"

    with patch.object(planner.llm, "generate_answer", return_value="not valid json"):
        with pytest.raises(PlannerError):
            planner.extract_topics(mock_get_chunks.return_value)


@patch.object(PlannerService, "_get_all_chunks")
def test_extract_topics_duplicate_merged(mock_get_all_chunks, planner, tmp_db):
    """Duplicate topics are handled (LLM is responsible, we validate)."""
    _create_doc_with_chunks(tmp_db, num_chunks=3)
    mock_get_all_chunks.return_value = [
        {"document_id": 1, "chunk_index": 0, "content": "Content about topic A.",
         "page_number": 1, "source_location": "page 1", "filename": "bio.pdf"},
    ]
    planner.llm.api_key = "test-key"

    mock_response = json.dumps({
        "topics": [
            {
                "name": "Topic A",
                "description": "First topic",
                "priority": "high",
                "estimated_duration_minutes": 30,
                "source_identifiers": ["C1"]
            },
            {
                "name": "Topic A",
                "description": "Same topic again",
                "priority": "low",
                "estimated_duration_minutes": 15,
                "source_identifiers": ["C1"]
            }
        ]
    })

    with patch.object(planner.llm, "generate_answer", return_value=mock_response):
        topics = planner.extract_topics(mock_get_all_chunks.return_value)

    # Both are returned as-is (LLM is responsible for dedup, we just validate)
    assert len(topics) == 2


@patch.object(PlannerService, "_get_all_chunks")
def test_extract_topics_invalid_priority(mock_get_chunks, planner, tmp_db):
    """Invalid priority in LLM response is handled by Pydantic validation."""
    _create_doc_with_chunks(tmp_db, num_chunks=3)
    mock_get_chunks.return_value = [
        {"document_id": 1, "chunk_index": 0, "content": "Content.",
         "page_number": 1, "source_location": "page 1", "filename": "bio.pdf"},
    ]
    planner.llm.api_key = "test-key"

    mock_response = json.dumps({
        "topics": [
            {
                "name": "Bad Topic",
                "description": "A topic",
                "priority": "invalid",
                "estimated_duration_minutes": 30,
                "source_identifiers": ["C1"]
            }
        ]
    })

    with patch.object(planner.llm, "generate_answer", return_value=mock_response):
        with pytest.raises(PlannerError):
            planner.extract_topics(mock_get_chunks.return_value)


@patch.object(PlannerService, "_get_all_chunks")
def test_extract_topics_invalid_duration(mock_get_chunks, planner, tmp_db):
    """Invalid duration (zero or negative) is rejected."""
    _create_doc_with_chunks(tmp_db, num_chunks=3)
    mock_get_chunks.return_value = [
        {"document_id": 1, "chunk_index": 0, "content": "Content.",
         "page_number": 1, "source_location": "page 1", "filename": "bio.pdf"},
    ]
    planner.llm.api_key = "test-key"

    mock_response = json.dumps({
        "topics": [
            {
                "name": "Bad Topic",
                "description": "A topic",
                "priority": "high",
                "estimated_duration_minutes": 0,
                "source_identifiers": ["C1"]
            }
        ]
    })

    with patch.object(planner.llm, "generate_answer", return_value=mock_response):
        with pytest.raises(PlannerError):
            planner.extract_topics(mock_get_chunks.return_value)


@patch.object(PlannerService, "_get_all_chunks")
def test_extract_topics_invalid_source_ids(mock_get_chunks, planner, tmp_db):
    """Invalid source identifiers are discarded."""
    _create_doc_with_chunks(tmp_db, num_chunks=3)
    mock_get_chunks.return_value = [
        {"document_id": 1, "chunk_index": 0, "content": "Content.",
         "page_number": 1, "source_location": "page 1", "filename": "bio.pdf"},
    ]
    planner.llm.api_key = "test-key"

    mock_response = json.dumps({
        "topics": [
            {
                "name": "Good Topic",
                "description": "A topic",
                "priority": "high",
                "estimated_duration_minutes": 30,
                "source_identifiers": ["C1", "C999", "C_INVALID"]
            }
        ]
    })

    with patch.object(planner.llm, "generate_answer", return_value=mock_response):
        topics = planner.extract_topics(mock_get_chunks.return_value)

    assert len(topics) == 1
    assert topics[0].source_identifiers == ["C1"]


@patch.object(PlannerService, "_get_all_chunks")
def test_extract_topics_empty(mock_get_chunks, planner, tmp_db):
    """Empty topic list from LLM raises PlannerError."""
    _create_doc_with_chunks(tmp_db, num_chunks=3)
    mock_get_chunks.return_value = [
        {"document_id": 1, "chunk_index": 0, "content": "Content.",
         "page_number": 1, "source_location": "page 1", "filename": "bio.pdf"},
    ]
    planner.llm.api_key = "test-key"

    mock_response = json.dumps({"topics": []})

    with patch.object(planner.llm, "generate_answer", return_value=mock_response):
        with pytest.raises(PlannerError):
            planner.extract_topics(mock_get_chunks.return_value)


def test_extract_topics_no_chunks(planner, tmp_db):
    """No chunks available raises NoChunksError."""
    planner.llm.api_key = "test-key"
    with pytest.raises(NoChunksError):
        planner.extract_topics([])


@patch.object(PlannerService, "_get_all_chunks")
def test_extract_topics_no_api_key(mock_get_all_chunks, planner, tmp_db):
    """Missing API key raises LLMNotConfiguredError."""
    _create_doc_with_chunks(tmp_db, num_chunks=3)
    mock_get_all_chunks.return_value = [
        {"document_id": 1, "chunk_index": 0, "content": "Content.",
         "page_number": 1, "source_location": "page 1", "filename": "bio.pdf"},
    ]
    planner.llm.api_key = ""

    with pytest.raises(LLMNotConfiguredError):
        planner.extract_topics(mock_get_all_chunks.return_value)


# ---- Scheduling algorithm ----

def test_generate_schedule_valid(planner):
    """Valid schedule generation with multiple topics."""
    today = date.today()
    exam = today + timedelta(days=5)
    topics = [
        TopicSchema(name="Topic A", description="Desc A", priority="high",
                    estimated_duration_minutes=60, source_identifiers=["C1"]),
        TopicSchema(name="Topic B", description="Desc B", priority="medium",
                    estimated_duration_minutes=30, source_identifiers=["C2"]),
    ]
    result = planner.generate_schedule(exam, 2.0, topics)

    assert result["session_count"] > 0
    assert result["daily_minutes"] == 120
    assert result["available_days"] == 5
    assert len(result["sessions"]) <= 5  # at most one per day for 90 min total

    # Verify chronological ordering
    dates = [s["scheduled_date"] for s in result["sessions"]]
    assert dates == sorted(dates)

    # Verify daily time limit not exceeded
    by_date = {}
    for s in result["sessions"]:
        by_date[s["scheduled_date"]] = by_date.get(s["scheduled_date"], 0) + s["duration_minutes"]
    for d, total in by_date.items():
        assert total <= 120, f"Daily limit exceeded on {d}: {total} min"


def test_generate_schedule_daily_time_limit(planner):
    """Daily time limit is strictly enforced."""
    today = date.today()
    exam = today + timedelta(days=2)
    topics = [
        TopicSchema(name="Long Topic", description="Very long topic",
                    priority="high", estimated_duration_minutes=500, source_identifiers=["C1"]),
    ]
    result = planner.generate_schedule(exam, 1.0, topics)

    # 1 hour/day = 60 min/day, 2 days = 120 min total, topic is 500 min
    # Should split across days and not exceed daily limit
    by_date = {}
    for s in result["sessions"]:
        by_date[s["scheduled_date"]] = by_date.get(s["scheduled_date"], 0) + s["duration_minutes"]
    for d, total in by_date.items():
        assert total <= 60, f"Daily limit exceeded on {d}: {total} min"


def test_generate_schedule_exam_date_exclusion(planner):
    """No sessions scheduled on or after exam date."""
    today = date.today()
    exam = today + timedelta(days=3)
    topics = [
        TopicSchema(name="Topic", description="Desc", priority="high",
                    estimated_duration_minutes=30, source_identifiers=["C1"]),
    ]
    result = planner.generate_schedule(exam, 2.0, topics)

    exam_str = exam.isoformat()
    for s in result["sessions"]:
        assert s["scheduled_date"] < exam_str, f"Session on exam date: {s['scheduled_date']}"


def test_generate_schedule_chronological_ordering(planner):
    """Sessions are in chronological order."""
    today = date.today()
    exam = today + timedelta(days=5)
    topics = [
        TopicSchema(name=f"Topic {i}", description=f"Desc {i}",
                    priority="medium", estimated_duration_minutes=30, source_identifiers=["C1"])
        for i in range(5)
    ]
    result = planner.generate_schedule(exam, 2.0, topics)

    dates = [s["scheduled_date"] for s in result["sessions"]]
    assert dates == sorted(dates)


def test_generate_schedule_long_topic_splitting(planner):
    """Long topics are split across multiple days."""
    today = date.today()
    exam = today + timedelta(days=3)
    topics = [
        TopicSchema(name="Huge Topic", description="Massive topic",
                    priority="high", estimated_duration_minutes=200, source_identifiers=["C1"]),
    ]
    result = planner.generate_schedule(exam, 1.0, topics)

    assert len(result["sessions"]) > 1, "Long topic should be split into multiple sessions"


def test_generate_schedule_insufficient_time(planner):
    """Insufficient preparation time reports unscheduled topics."""
    today = date.today()
    exam = today + timedelta(days=1)  # only 1 day
    topics = [
        TopicSchema(name="Big Topic", description="Very big",
                    priority="high", estimated_duration_minutes=500, source_identifiers=["C1"]),
    ]
    result = planner.generate_schedule(exam, 0.5, topics)  # 30 min available

    assert len(result["unscheduled_topics"]) > 0, "Should report unscheduled topics"


def test_generate_schedule_high_priority_first(planner):
    """High priority topics are scheduled first."""
    today = date.today()
    exam = today + timedelta(days=2)
    topics = [
        TopicSchema(name="Low Topic", description="Low",
                    priority="low", estimated_duration_minutes=30, source_identifiers=["C1"]),
        TopicSchema(name="High Topic", description="High",
                    priority="high", estimated_duration_minutes=30, source_identifiers=["C1"]),
    ]
    result = planner.generate_schedule(exam, 0.5, topics)  # 30 min/day, 2 days = 60 min total

    # Both should fit in 60 min total, high priority should be first
    assert len(result["sessions"]) == 2
    assert result["sessions"][0]["topic"] == "High Topic"


def test_generate_schedule_exam_date_past(planner):
    """Exam date in the past is rejected."""
    today = date.today()
    past = today - timedelta(days=1)
    topics = [
        TopicSchema(name="Topic", description="Desc", priority="medium",
                    estimated_duration_minutes=30, source_identifiers=["C1"]),
    ]
    with pytest.raises(PlannerError):
        planner.generate_schedule(past, 2.0, topics)


def test_generate_schedule_exam_date_today(planner):
    """Exam date today is rejected."""
    today = date.today()
    topics = [
        TopicSchema(name="Topic", description="Desc", priority="medium",
                    estimated_duration_minutes=30, source_identifiers=["C1"]),
    ]
    with pytest.raises(PlannerError):
        planner.generate_schedule(today, 2.0, topics)


def test_generate_schedule_invalid_hours(planner):
    """Invalid daily hours are rejected."""
    today = date.today()
    exam = today + timedelta(days=2)
    topics = [
        TopicSchema(name="Topic", description="Desc", priority="medium",
                    estimated_duration_minutes=30, source_identifiers=["C1"]),
    ]
    with pytest.raises(PlannerError):
        planner.generate_schedule(exam, 0.0, topics)


def test_generate_schedule_no_topics(planner):
    """Empty topic list raises PlannerError."""
    today = date.today()
    exam = today + timedelta(days=2)
    with pytest.raises(PlannerError):
        planner.generate_schedule(exam, 2.0, [])


def test_generate_schedule_no_available_days(planner):
    """Exam date tomorrow with no time to study."""
    today = date.today()
    exam = today + timedelta(days=1)  # only today available
    topics = [
        TopicSchema(name="Topic", description="Desc", priority="medium",
                    estimated_duration_minutes=30, source_identifiers=["C1"]),
    ]
    # 1 day, 2 hours = 120 min, topic is 30 min - should work
    result = planner.generate_schedule(exam, 2.0, topics)
    assert result["session_count"] >= 1


# ---- Database persistence ----

def test_save_and_retrieve_plan(tmp_db):
    """Plan creation and retrieval."""
    planner = PlannerService(db_path=tmp_db)
    today = date.today()
    exam = today + timedelta(days=5)
    sessions = [
        {
            "scheduled_date": (today + timedelta(days=1)).isoformat(),
            "topic": "Topic A",
            "description": "Desc A",
            "duration_minutes": 60,
            "priority": "high",
            "source_references": "C1",
        }
    ]
    plan_id = planner.save_plan(exam, 2.0, sessions)
    assert plan_id is not None

    plan = planner.get_plan(plan_id)
    assert plan is not None
    assert plan["exam_date"] == exam.isoformat()
    assert plan["daily_hours"] == 2.0


def test_get_plans_newest_first(tmp_db):
    """Plans are retrieved newest first."""
    planner = PlannerService(db_path=tmp_db)
    today = date.today()
    sessions = [
        {
            "scheduled_date": (today + timedelta(days=1)).isoformat(),
            "topic": "Topic A",
            "description": "Desc",
            "duration_minutes": 30,
            "priority": "medium",
            "source_references": "",
        }
    ]
    p1 = planner.save_plan(today + timedelta(days=1), 1.0, sessions)
    p2 = planner.save_plan(today + timedelta(days=2), 2.0, sessions)

    plans = planner.get_plans()
    assert len(plans) == 2
    assert plans[0]["id"] == p2  # newest first


def test_historical_plan_preservation(tmp_db):
    """Creating a new plan doesn't delete old ones."""
    planner = PlannerService(db_path=tmp_db)
    today = date.today()
    sessions = [
        {
            "scheduled_date": (today + timedelta(days=1)).isoformat(),
            "topic": "Topic A",
            "description": "Desc",
            "duration_minutes": 30,
            "priority": "medium",
            "source_references": "",
        }
    ]
    p1 = planner.save_plan(today + timedelta(days=1), 1.0, sessions)
    p2 = planner.save_plan(today + timedelta(days=2), 2.0, sessions)

    plans = planner.get_plans()
    assert len(plans) == 2


def test_session_retrieval_and_ordering(tmp_db):
    """Sessions are retrieved in chronological order."""
    planner = PlannerService(db_path=tmp_db)
    today = date.today()
    sessions = [
        {
            "scheduled_date": (today + timedelta(days=3)).isoformat(),
            "topic": "Topic C",
            "description": "Desc C",
            "duration_minutes": 30,
            "priority": "medium",
            "source_references": "",
        },
        {
            "scheduled_date": (today + timedelta(days=1)).isoformat(),
            "topic": "Topic A",
            "description": "Desc A",
            "duration_minutes": 60,
            "priority": "high",
            "source_references": "C1",
        },
        {
            "scheduled_date": (today + timedelta(days=2)).isoformat(),
            "topic": "Topic B",
            "description": "Desc B",
            "duration_minutes": 45,
            "priority": "medium",
            "source_references": "C2",
        },
    ]
    plan_id = planner.save_plan(today + timedelta(days=5), 2.0, sessions)
    retrieved = planner.get_sessions(plan_id)

    assert len(retrieved) == 3
    assert retrieved[0]["topic"] == "Topic A"  # day 1
    assert retrieved[1]["topic"] == "Topic B"  # day 2
    assert retrieved[2]["topic"] == "Topic C"  # day 3


def test_mark_session_completed(tmp_db):
    """Marking a session completed persists correctly."""
    planner = PlannerService(db_path=tmp_db)
    today = date.today()
    sessions = [
        {
            "scheduled_date": (today + timedelta(days=1)).isoformat(),
            "topic": "Topic A",
            "description": "Desc",
            "duration_minutes": 30,
            "priority": "medium",
            "source_references": "",
        }
    ]
    plan_id = planner.save_plan(today + timedelta(days=2), 1.0, sessions)
    sessions_retrieved = planner.get_sessions(plan_id)
    session_id = sessions_retrieved[0]["id"]

    assert not sessions_retrieved[0]["completed"]

    result = planner.mark_session_completed(session_id)
    assert result is True

    updated = planner.get_sessions(plan_id)
    assert updated[0]["completed"] == 1
    assert updated[0]["completed_at"] is not None


def test_mark_session_completed_idempotent(tmp_db):
    """Marking an already-completed session returns False."""
    planner = PlannerService(db_path=tmp_db)
    today = date.today()
    sessions = [
        {
            "scheduled_date": (today + timedelta(days=1)).isoformat(),
            "topic": "Topic A",
            "description": "Desc",
            "duration_minutes": 30,
            "priority": "medium",
            "source_references": "",
        }
    ]
    plan_id = planner.save_plan(today + timedelta(days=2), 1.0, sessions)
    session_id = planner.get_sessions(plan_id)[0]["id"]

    planner.mark_session_completed(session_id)
    result = planner.mark_session_completed(session_id)
    assert result is False  # already completed


def test_completion_stats(tmp_db):
    """Completion percentage is calculated correctly."""
    planner = PlannerService(db_path=tmp_db)
    today = date.today()
    sessions = [
        {
            "scheduled_date": (today + timedelta(days=i)).isoformat(),
            "topic": f"Topic {i}",
            "description": "Desc",
            "duration_minutes": 30,
            "priority": "medium",
            "source_references": "",
        }
        for i in range(1, 5)
    ]
    plan_id = planner.save_plan(today + timedelta(days=10), 1.0, sessions)

    stats = planner.get_completion_stats(plan_id)
    assert stats["total_sessions"] == 4
    assert stats["completed_sessions"] == 0
    assert stats["remaining_sessions"] == 4
    assert stats["completion_percentage"] == 0.0

    # Mark 2 complete
    retrieved = planner.get_sessions(plan_id)
    planner.mark_session_completed(retrieved[0]["id"])
    planner.mark_session_completed(retrieved[1]["id"])

    stats = planner.get_completion_stats(plan_id)
    assert stats["completed_sessions"] == 2
    assert stats["remaining_sessions"] == 2
    assert stats["completion_percentage"] == 50.0


def test_completion_stats_zero_sessions(tmp_db):
    """Zero sessions handled safely (0% completion)."""
    planner = PlannerService(db_path=tmp_db)
    today = date.today()
    sessions = [
        {
            "scheduled_date": (today + timedelta(days=1)).isoformat(),
            "topic": "Topic A",
            "description": "Desc",
            "duration_minutes": 30,
            "priority": "medium",
            "source_references": "",
        }
    ]
    plan_id = planner.save_plan(today + timedelta(days=2), 1.0, sessions)
    # Delete the session manually to test zero-session edge case
    conn = get_connection(tmp_db)
    try:
        conn.execute("DELETE FROM study_sessions WHERE study_plan_id = ?", (plan_id,))
        conn.commit()
    finally:
        conn.close()

    stats = planner.get_completion_stats(plan_id)
    assert stats["total_sessions"] == 0
    assert stats["completion_percentage"] == 0.0


def test_delete_plan(tmp_db):
    """Deleting a plan removes it and its sessions."""
    planner = PlannerService(db_path=tmp_db)
    today = date.today()
    sessions = [
        {
            "scheduled_date": (today + timedelta(days=1)).isoformat(),
            "topic": "Topic A",
            "description": "Desc",
            "duration_minutes": 30,
            "priority": "medium",
            "source_references": "",
        }
    ]
    plan_id = planner.save_plan(today + timedelta(days=2), 1.0, sessions)

    assert planner.get_plan(plan_id) is not None
    assert len(planner.get_sessions(plan_id)) == 1

    result = planner.delete_plan(plan_id)
    assert result is True
    assert planner.get_plan(plan_id) is None
    assert len(planner.get_sessions(plan_id)) == 0


# ---- TopicSchema validation ----

def test_topic_schema_valid():
    """Valid TopicSchema passes validation."""
    topic = TopicSchema(
        name="Cell Biology",
        description="Study of cells",
        priority="high",
        estimated_duration_minutes=60,
        source_identifiers=["C1", "C2"],
    )
    assert topic.name == "Cell Biology"
    assert topic.priority == "high"


def test_topic_schema_invalid_priority():
    """Invalid priority is rejected."""
    with pytest.raises(Exception):
        TopicSchema(
            name="Topic",
            description="Desc",
            priority="urgent",
            estimated_duration_minutes=30,
        )


def test_topic_schema_invalid_duration():
    """Zero duration is rejected."""
    with pytest.raises(Exception):
        TopicSchema(
            name="Topic",
            description="Desc",
            priority="medium",
            estimated_duration_minutes=0,
        )


# ---- Integration behavior (mocked) ----

@patch.object(PlannerService, "_get_all_chunks")
def test_successful_mocked_topic_extraction(mock_get_chunks, planner, tmp_db):
    """Full flow with mocked LLM response."""
    _create_doc_with_chunks(tmp_db, num_chunks=2)
    mock_get_chunks.return_value = [
        {"document_id": 1, "chunk_index": 0, "content": "Content.",
         "page_number": 1, "source_location": "page 1", "filename": "bio.pdf"},
    ]
    planner.llm.api_key = "test-key"

    mock_response = json.dumps({
        "topics": [
            {
                "name": "Photosynthesis",
                "description": "How plants convert light to energy",
                "priority": "high",
                "estimated_duration_minutes": 45,
                "source_identifiers": ["C1"]
            }
        ]
    })

    with patch.object(planner.llm, "generate_answer", return_value=mock_response):
        topics = planner.extract_topics(mock_get_chunks.return_value)

    assert len(topics) == 1
    assert topics[0].name == "Photosynthesis"

    # Now generate schedule
    today = date.today()
    exam = today + timedelta(days=3)
    schedule = planner.generate_schedule(exam, 1.0, topics)
    assert schedule["session_count"] >= 1

    # Save plan
    plan_id = planner.save_plan(exam, 1.0, schedule["sessions"])
    assert plan_id is not None

    # Verify persistence
    plan = planner.get_plan(plan_id)
    assert plan is not None
    sessions = planner.get_sessions(plan_id)
    assert len(sessions) >= 1


@patch.object(PlannerService, "_get_all_chunks")
def test_llm_failure_during_extraction(mock_get_all_chunks, planner, tmp_db):
    """LLM failure during topic extraction raises PlannerError."""
    _create_doc_with_chunks(tmp_db, num_chunks=2)
    mock_get_all_chunks.return_value = [
        {"document_id": 1, "chunk_index": 0, "content": "Content.",
         "page_number": 1, "source_location": "page 1", "filename": "bio.pdf"},
    ]
    planner.llm.api_key = "test-key"

    with patch.object(planner.llm, "generate_answer", side_effect=LLMError("API failed")):
        with pytest.raises(PlannerError):
            planner.extract_topics(mock_get_all_chunks.return_value)

