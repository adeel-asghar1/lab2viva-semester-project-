"""Tests for Lab2Viva Stage 5 agent tools."""

import json
import os
import tempfile
from datetime import date, timedelta
from unittest.mock import MagicMock

import pytest

from lab2viva.database import DB_PATH, get_connection, init_db
from lab2viva.schemas import TopicSchema, QuizQuestionDraft, QuizGenerationResult
from lab2viva.agent.tools import (
    ToolRegistry,
    ToolExecutor,
    ToolError,
    ToolNotFoundError,
    SearchDocumentsArgs,
    CreateStudyPlanArgs,
    GenerateQuizArgs,
    GradeQuizArgs,
    MarkTaskCompleteArgs,
)


@pytest.fixture
def tmp_db(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(str(db_path))
    yield str(db_path)


@pytest.fixture
def registry(tmp_db):
    return ToolRegistry(db_path=tmp_db)


@pytest.fixture
def executor(tmp_db):
    return ToolExecutor(registry=ToolRegistry(db_path=tmp_db))


# ---- Tool registry ----

def test_registry_has_seven_tools(registry):
    tools = registry.list_tools()
    assert len(tools) == 7


def test_registry_tool_names(registry):
    names = {t.name for t in registry.list_tools()}
    expected = {
        "search_documents",
        "extract_topics",
        "create_study_plan",
        "generate_quiz",
        "grade_quiz",
        "get_progress",
        "mark_task_complete",
    }
    assert names == expected


def test_registry_tools_have_descriptions(registry):
    for t in registry.list_tools():
        assert t.description and len(t.description) > 10


def test_registry_openai_tools_format(registry):
    tools = registry.openai_tools()
    for t in tools:
        assert t["type"] == "function"
        assert "function" in t
        assert "name" in t["function"]
        assert "description" in t["function"]
        assert "parameters" in t["function"]


def test_registry_unknown_tool_rejected(registry):
    with pytest.raises(ToolNotFoundError):
        registry.get("nonexistent_tool")


# ---- Tool argument validation ----

def test_search_documents_args_valid():
    args = SearchDocumentsArgs(query="test", top_k=3)
    assert args.query == "test"
    assert args.top_k == 3


def test_search_documents_args_defaults():
    args = SearchDocumentsArgs(query="test")
    assert args.top_k == 4


def test_search_documents_args_empty_query_rejected():
    with pytest.raises(Exception):
        SearchDocumentsArgs(query="", top_k=3)


def test_create_study_plan_args_valid():
    args = CreateStudyPlanArgs(
        exam_date="2026-12-31", daily_hours=2.0
    )
    assert args.daily_hours == 2.0


def test_create_study_plan_args_invalid_date():
    with pytest.raises(Exception):
        CreateStudyPlanArgs(exam_date="not-a-date", daily_hours=2.0)


def test_create_study_plan_args_invalid_hours():
    with pytest.raises(Exception):
        CreateStudyPlanArgs(exam_date="2026-12-31", daily_hours=0.0)


def test_generate_quiz_args_valid():
    args = GenerateQuizArgs(document_id=1, topic="Math", num_questions=5)
    assert args.num_questions == 5


def test_generate_quiz_args_defaults():
    args = GenerateQuizArgs()
    assert args.num_questions == 5
    assert args.document_id is None
    assert args.topic is None


def test_generate_quiz_args_bounds():
    with pytest.raises(Exception):
        GenerateQuizArgs(num_questions=2)
    with pytest.raises(Exception):
        GenerateQuizArgs(num_questions=11)


def test_grade_quiz_args_valid():
    args = GradeQuizArgs(
        quiz_id=1,
        answers=[{"question_id": 1, "selected_option": "A"}],
    )
    assert args.quiz_id == 1


def test_grade_quiz_args_invalid_option():
    with pytest.raises(Exception):
        GradeQuizArgs(
            quiz_id=1,
            answers=[{"question_id": 1, "selected_option": "Z"}],
        )


def test_mark_task_complete_args_valid():
    args = MarkTaskCompleteArgs(session_id=5)
    assert args.session_id == 5


# ---- Tool executor dispatch ----

def test_executor_unknown_tool_rejected(executor):
    with pytest.raises(ToolNotFoundError):
        executor.execute("nonexistent_tool", {})


def test_executor_invalid_args_rejected(executor):
    with pytest.raises(Exception):
        executor.execute("search_documents", {"query": ""})


# ---- search_documents tool ----

def test_search_documents_tool(executor, tmp_db):
    init_db(tmp_db)
    # Mock the RAG service
    mock_rag = MagicMock()
    mock_rag.search_documents.return_value = [
        {
            "content": "Photosynthesis converts light to chemical energy.",
            "filename": "bio.pdf",
            "page_number": 1,
            "source_location": "page 1",
            "distance": 0.1,
        }
    ]
    executor._rag = mock_rag

    result = executor.search_documents({"query": "photosynthesis", "top_k": 4})
    assert result["success"] is True
    assert len(result["results"]) == 1
    assert result["results"][0]["citation_id"] == "R1"
    assert result["results"][0]["filename"] == "bio.pdf"


# ---- extract_topics tool ----

def test_extract_topics_tool(executor, tmp_db):
    init_db(tmp_db)
    conn = get_connection(tmp_db)
    conn.execute(
        "INSERT INTO documents (filename, original_name, file_type, content_hash, storage_path, processing_status, char_count) VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("d.txt", "d.txt", "txt", "h", "/tmp/d.txt", "processed", 100),
    )
    doc_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    for i in range(3):
        conn.execute(
            "INSERT INTO document_chunks (document_id, chunk_index, content, page_number, source_location) VALUES (?, ?, ?, ?, ?)",
            (doc_id, i, f"Content about topic {i}.", i + 1, f"page {i + 1}"),
        )
    conn.commit()
    conn.close()

    mock_planner = MagicMock()
    mock_planner._get_all_chunks.return_value = [
        {"document_id": doc_id, "chunk_index": 0, "content": "Content about topic 0.", "page_number": 1, "source_location": "page 1", "filename": "d.txt"},
        {"document_id": doc_id, "chunk_index": 1, "content": "Content about topic 1.", "page_number": 2, "source_location": "page 2", "filename": "d.txt"},
        {"document_id": doc_id, "chunk_index": 2, "content": "Content about topic 2.", "page_number": 3, "source_location": "page 3", "filename": "d.txt"},
    ]

    mock_topics = [
        TopicSchema(
            name="Topic A",
            description="Desc A",
            priority="high",
            estimated_duration_minutes=60,
            source_identifiers=["C1"],
        )
    ]
    mock_planner.extract_topics.return_value = mock_topics
    executor._planner = mock_planner

    result = executor.extract_topics({})
    assert result["success"] is True
    assert result["count"] == 1
    assert result["topics"][0]["name"] == "Topic A"


# ---- create_study_plan tool ----

def test_create_study_plan_tool(executor, tmp_db):
    init_db(tmp_db)
    executor.extracted_topics = [
        TopicSchema(
            name="Topic A",
            description="Desc A",
            priority="high",
            estimated_duration_minutes=60,
            source_identifiers=["C1"],
        )
    ]

    mock_planner = MagicMock()
    mock_planner.generate_schedule.return_value = {
        "exam_date": "2026-12-31",
        "daily_hours": 2.0,
        "daily_minutes": 120,
        "available_days": 5,
        "total_capacity_minutes": 600,
        "scheduled_minutes": 60,
        "session_count": 1,
        "topics_identified": 1,
        "unscheduled_topics": [],
        "sessions": [
            {
                "scheduled_date": "2026-12-27",
                "topic": "Topic A",
                "description": "Desc A",
                "duration_minutes": 60,
                "priority": "high",
                "source_references": "C1",
            }
        ],
    }
    mock_planner.save_plan.return_value = 42
    executor._planner = mock_planner

    result = executor.create_study_plan(
        {"exam_date": "2026-12-31", "daily_hours": 2.0}
    )
    assert result["success"] is True
    assert result["plan_id"] == 42
    assert result["session_count"] == 1


# ---- generate_quiz tool ----

def test_generate_quiz_tool(executor, tmp_db):
    init_db(tmp_db)
    mock_questions = [
        QuizQuestionDraft(
            question_text="Q1?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="A",
            explanation="E1",
            topic="Math",
            source_identifiers=["S1"],
        )
    ]
    mock_quiz = MagicMock()
    mock_quiz.generate_quiz.return_value = QuizGenerationResult(
        questions=mock_questions
    )
    mock_quiz.save_quiz.return_value = 7
    mock_quiz.get_safe_questions.return_value = []
    executor._quiz = mock_quiz

    result = executor.generate_quiz(
        {"document_id": None, "topic": None, "num_questions": 5}
    )
    assert result["success"] is True
    assert result["quiz_id"] == 7


# ---- grade_quiz tool ----

def test_grade_quiz_tool(executor, tmp_db):
    init_db(tmp_db)
    from lab2viva.services.quiz_service import QuizResult

    mock_result = QuizResult(
        attempt_id=3,
        quiz_id=1,
        total_questions=2,
        correct_answers=1,
        incorrect_answers=1,
        score_percentage=50.0,
        question_results=[
            {
                "question_id": 1,
                "selected_option": "A",
                "correct_option": "A",
                "is_correct": True,
                "explanation": "E1",
                "source_references": "S1",
            },
            {
                "question_id": 2,
                "selected_option": "B",
                "correct_option": "A",
                "is_correct": False,
                "explanation": "E2",
                "source_references": "S1",
            },
        ],
    )
    mock_quiz = MagicMock()
    mock_quiz.create_attempt.return_value = 3
    mock_quiz.submit_attempt.return_value = mock_result
    executor._quiz = mock_quiz

    result = executor.grade_quiz(
        {
            "quiz_id": 1,
            "answers": [
                {"question_id": 1, "selected_option": "A"},
                {"question_id": 2, "selected_option": "B"},
            ],
        }
    )
    assert result["success"] is True
    assert result["score_percentage"] == 50.0


# ---- get_progress tool ----

def test_get_progress_tool(executor, tmp_db):
    init_db(tmp_db)
    result = executor.get_progress({})
    assert result["success"] is True
    assert "progress" in result
    assert "document_count" in result["progress"]


# ---- mark_task_complete tool ----

def test_mark_task_complete_tool(executor, tmp_db):
    init_db(tmp_db)
    mock_planner = MagicMock()
    mock_planner.mark_session_completed.return_value = True
    executor._planner = mock_planner

    result = executor.mark_task_complete({"session_id": 5})
    assert result["success"] is True
    assert result["session_id"] == 5


def test_mark_task_complete_not_found(executor, tmp_db):
    init_db(tmp_db)
    mock_planner = MagicMock()
    mock_planner.mark_session_completed.return_value = False
    executor._planner = mock_planner

    with pytest.raises(ToolError):
        executor.mark_task_complete({"session_id": 999})
