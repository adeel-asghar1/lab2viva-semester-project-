"""Tests for Lab2Viva Stage 5 agent orchestration."""

import json
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import pytest

from lab2viva.database import DB_PATH, get_connection, init_db
from lab2viva.services.llm_service import LLMNotConfiguredError
from lab2viva.agent.orchestrator import (
    AgentOrchestrator,
    OrchestratorError,
    AgentTurn,
)
from lab2viva.schemas import TopicSchema


@pytest.fixture
def tmp_db(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(str(db_path))
    yield str(db_path)


@pytest.fixture
def orchestrator(tmp_db):
    return AgentOrchestrator(db_path=tmp_db)


def _make_mock_response(content=None, tool_calls=None):
    message = MagicMock()
    message.content = content
    message.tool_calls = tool_calls
    choice = MagicMock()
    choice.message = message
    response = MagicMock()
    response.choices = [choice]
    return response


def _make_tool_call(call_id, name, arguments):
    tc = MagicMock()
    tc.id = call_id
    tc.type = "function"
    tc.function.name = name
    tc.function.arguments = arguments
    return tc


# ---- Orchestrator initialization ----

def test_orchestrator_init(orchestrator, tmp_db):
    assert orchestrator is not None
    assert orchestrator.conversation_id is not None
    assert orchestrator.registry is not None
    assert orchestrator.executor is not None


# ---- Conversation ID ----

def test_conversation_id_generated(tmp_db):
    o1 = AgentOrchestrator(db_path=tmp_db)
    o2 = AgentOrchestrator(db_path=tmp_db)
    assert o1.conversation_id != o2.conversation_id


def test_custom_conversation_id(tmp_db):
    o = AgentOrchestrator(db_path=tmp_db, conversation_id="custom_conv")
    assert o.conversation_id == "custom_conv"


# ---- Memory ----

def test_save_and_retrieve_message(orchestrator, tmp_db):
    orchestrator.save_message("user", "Hello")
    messages = orchestrator.get_recent_messages()
    assert len(messages) == 1
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Hello"


def test_message_ordering(orchestrator, tmp_db):
    orchestrator.save_message("user", "First")
    orchestrator.save_message("assistant", "Second")
    orchestrator.save_message("user", "Third")
    messages = orchestrator.get_recent_messages()
    assert len(messages) == 3
    assert messages[0]["content"] == "First"
    assert messages[1]["content"] == "Second"
    assert messages[2]["content"] == "Third"


def test_conversation_isolation(tmp_db):
    o1 = AgentOrchestrator(db_path=tmp_db, conversation_id="conv-a")
    o2 = AgentOrchestrator(db_path=tmp_db, conversation_id="conv-b")
    o1.save_message("user", "Message A")
    o2.save_message("user", "Message B")
    assert len(o1.get_recent_messages()) == 1
    assert o1.get_recent_messages()[0]["content"] == "Message A"
    assert len(o2.get_recent_messages()) == 1
    assert o2.get_recent_messages()[0]["content"] == "Message B"


def test_clear_conversation(orchestrator, tmp_db):
    orchestrator.save_message("user", "To be deleted")
    assert len(orchestrator.get_recent_messages()) == 1
    orchestrator.clear_conversation()
    assert len(orchestrator.get_recent_messages()) == 0


# ---- LLM not configured ----

def test_run_without_api_key(orchestrator, tmp_db):
    orchestrator.llm.api_key = ""
    with pytest.raises(LLMNotConfiguredError):
        orchestrator.run("Hello")


# ---- Mocked LLM tool calling ----

def _setup_mock_client(orchestrator, responses):
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = responses
    orchestrator.llm._get_client = MagicMock(return_value=mock_client)
    return mock_client


def test_agent_normal_response_no_tool(orchestrator, tmp_db):
    """Agent returns a normal answer without calling tools."""
    orchestrator.llm.api_key = "test-key"
    mock_response = _make_mock_response(
        content="Hello! How can I help you with your studies today?"
    )
    _setup_mock_client(orchestrator, [mock_response])

    turn = orchestrator.run("Hello")

    assert isinstance(turn, AgentTurn)
    assert turn.tool_executions == 0
    assert turn.model_rounds == 1

    messages = orchestrator.get_recent_messages()
    assert len(messages) == 2


def test_agent_single_tool_call(orchestrator, tmp_db):
    """Agent makes a single tool call and returns final answer."""
    orchestrator.llm.api_key = "test-key"

    tool_call = _make_tool_call("call_1", "get_progress", "{}")
    mock_response_1 = _make_mock_response(content=None, tool_calls=[tool_call])
    mock_response_2 = _make_mock_response(
        content="You have no documents or study sessions yet."
    )
    _setup_mock_client(orchestrator, [mock_response_1, mock_response_2])

    turn = orchestrator.run("What is my progress?")

    assert turn.tool_executions == 1
    assert turn.model_rounds == 2


def test_agent_multi_step_tool_calls(orchestrator, tmp_db):
    """Agent makes multiple sequential tool calls."""
    orchestrator.llm.api_key = "test-key"

    tc1 = _make_tool_call("call_1", "extract_topics", "{}")
    resp1 = _make_mock_response(content=None, tool_calls=[tc1])
    tc2 = _make_tool_call(
        "call_2",
        "create_study_plan",
        json.dumps({"exam_date": "2026-12-31", "daily_hours": 2.0}),
    )
    resp2 = _make_mock_response(content=None, tool_calls=[tc2])
    resp3 = _make_mock_response(
        content="I've created a study plan for you."
    )
    _setup_mock_client(orchestrator, [resp1, resp2, resp3])

    with patch_planner_services(orchestrator):
        turn = orchestrator.run(
            "Create a study plan for my exam on Dec 31, 2 hours daily."
        )

    assert turn.tool_executions == 2
    assert turn.model_rounds == 3


def test_agent_tool_limit(orchestrator, tmp_db):
    """Agent stops after max 3 tool executions."""
    orchestrator.llm.api_key = "test-key"

    tc = _make_tool_call("call_x", "get_progress", "{}")
    resp = _make_mock_response(content=None, tool_calls=[tc])
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = resp
    orchestrator.llm._get_client = MagicMock(return_value=mock_client)

    turn = orchestrator.run("What is my progress?")

    assert turn.tool_executions == 3


def test_agent_invalid_tool_name(orchestrator, tmp_db):
    """Agent handles invalid tool names gracefully."""
    orchestrator.llm.api_key = "test-key"

    tc = _make_tool_call("call_1", "nonexistent_tool", "{}")
    resp1 = _make_mock_response(content=None, tool_calls=[tc])
    resp2 = _make_mock_response(content="I couldn't find that tool.")
    _setup_mock_client(orchestrator, [resp1, resp2])

    turn = orchestrator.run("Do something with nonexistent tool")

    assert turn.tool_executions == 1
    assert any(a["tool"] == "nonexistent_tool" for a in turn.activity)
    assert turn.activity[0]["status"] == "failed"


def test_agent_invalid_json_args(orchestrator, tmp_db):
    """Agent handles invalid JSON arguments gracefully."""
    orchestrator.llm.api_key = "test-key"

    tc = _make_tool_call("call_1", "get_progress", "{invalid json")
    resp1 = _make_mock_response(content=None, tool_calls=[tc])
    resp2 = _make_mock_response(content="The tool arguments were invalid.")
    _setup_mock_client(orchestrator, [resp1, resp2])

    turn = orchestrator.run("Check progress")

    assert turn.tool_executions == 1
    assert turn.activity[0]["status"] == "failed"


def test_agent_tool_failure_returned_to_model(orchestrator, tmp_db):
    """Agent reports tool failure to the model."""
    orchestrator.llm.api_key = "test-key"

    tc = _make_tool_call("call_1", "search_documents", json.dumps({"query": "test"}))
    resp1 = _make_mock_response(content=None, tool_calls=[tc])
    resp2 = _make_mock_response(content="Search failed, but I tried.")
    _setup_mock_client(orchestrator, [resp1, resp2])

    with patch.object(
        orchestrator.executor._rag, "search_documents", side_effect=Exception("RAG down")
    ):
        turn = orchestrator.run("Search for something")

    assert turn.tool_executions == 1
    assert turn.activity[0]["status"] == "failed"


def test_activity_records_tool_name_and_status(orchestrator, tmp_db):
    orchestrator.llm.api_key = "test-key"
    tc = _make_tool_call("call_1", "get_progress", "{}")
    resp1 = _make_mock_response(content=None, tool_calls=[tc])
    resp2 = _make_mock_response(content="Done.")
    _setup_mock_client(orchestrator, [resp1, resp2])

    turn = orchestrator.run("Check progress")

    assert len(turn.activity) == 1
    assert turn.activity[0]["tool"] == "get_progress"
    assert turn.activity[0]["status"] == "success"
    assert "summary" in turn.activity[0]


def test_llm_connection_error(orchestrator, tmp_db):
    import httpx
    orchestrator.llm.api_key = "test-key"

    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = httpx.ConnectTimeout("timeout")
    orchestrator.llm._get_client = MagicMock(return_value=mock_client)

    with pytest.raises(OrchestratorError):
        orchestrator.run("Hello")


# ---- Multi-step workflow: extract_topics -> create_study_plan ----

def test_extract_topics_then_create_study_plan(orchestrator, tmp_db):
    """Multi-step: extract topics, then create plan from those topics."""
    orchestrator.llm.api_key = "test-key"

    tc1 = _make_tool_call("call_1", "extract_topics", "{}")
    resp1 = _make_mock_response(content=None, tool_calls=[tc1])
    tc2 = _make_tool_call(
        "call_2",
        "create_study_plan",
        json.dumps({"exam_date": "2026-12-31", "daily_hours": 2.0}),
    )
    resp2 = _make_mock_response(content=None, tool_calls=[tc2])
    resp3 = _make_mock_response(content="Plan created successfully.")
    _setup_mock_client(orchestrator, [resp1, resp2, resp3])

    with patch_planner_services(orchestrator):
        turn = orchestrator.run(
            "Extract topics and create a study plan for Dec 31, 2 hours daily."
        )

    assert turn.tool_executions == 2
    # Verify extracted topics were used for planning
    assert orchestrator.executor.extracted_topics is not None
    assert len(orchestrator.executor.extracted_topics) > 0


# ---- Helper context manager for planner mocking ----

from contextlib import contextmanager


@contextmanager
def patch_planner_services(orchestrator):
    """Mock planner service methods for testing."""
    orchestrator.executor._planner._get_all_chunks = MagicMock(return_value=[
        {
            "document_id": 1,
            "chunk_index": 0,
            "content": "Sample content.",
            "page_number": 1,
            "source_location": "page 1",
            "filename": "test.pdf",
        }
    ])
    from lab2viva.schemas import TopicSchema

    orchestrator.executor._planner.extract_topics = MagicMock(return_value=[
        TopicSchema(
            name="Topic A",
            description="Desc",
            priority="high",
            estimated_duration_minutes=60,
            source_identifiers=["C1"],
        )
    ])
    orchestrator.executor._planner.generate_schedule = MagicMock(return_value={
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
                "description": "Desc",
                "duration_minutes": 60,
                "priority": "high",
                "source_references": "C1",
            }
        ],
    })
    orchestrator.executor._planner.save_plan = MagicMock(return_value=10)
    yield
