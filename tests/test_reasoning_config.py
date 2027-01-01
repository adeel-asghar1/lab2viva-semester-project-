"""Offline loopback tests for model-specific OpenRouter reasoning config."""

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

import pytest

from lab2viva.agent.orchestrator import AgentOrchestrator
from lab2viva.config import get_model_extra_body, get_settings
from lab2viva.database import init_db
from lab2viva.schemas import QuizGenerationRequest
from lab2viva.services.llm_service import LLMService
from lab2viva.services.planner_service import PlannerService
from lab2viva.services.quiz_service import QuizService

PARTICLE_MODEL = "particle-ai/particle-1:free"
NEMOTRON_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
OTHER_MODEL = "openrouter/free"
TEST_KEY = "test-key-not-real"
EXPECTED_TOOLS = {
    "search_documents",
    "extract_topics",
    "create_study_plan",
    "generate_quiz",
    "grade_quiz",
    "get_progress",
    "mark_task_complete",
}


def _completion_payload(content="ok", *, tool_calls=None):
    message = {"role": "assistant", "content": content}
    if tool_calls is not None:
        message["tool_calls"] = tool_calls
    return {
        "id": "gen-loopback",
        "object": "chat.completion",
        "created": 0,
        "model": "test-model",
        "provider": "TestProvider",
        "choices": [
            {
                "index": 0,
                "finish_reason": "tool_calls" if tool_calls else "stop",
                "message": message,
            }
        ],
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "total_tokens": 15,
            "completion_tokens_details": {"reasoning_tokens": 0},
        },
    }


class _LoopbackHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length) or b"{}")
        self.server.requests.append({"path": self.path, "body": body})
        response = (
            self.server.responses.pop(0)
            if self.server.responses
            else _completion_payload("ok")
        )
        payload = json.dumps(response).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-Generation-Id", "gen-loopback")
        self.send_header("X-Request-Id", "req-loopback")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


@pytest.fixture
def loopback_openrouter():
    """Start a local OpenAI-compatible endpoint and configure env for tests."""
    server = HTTPServer(("127.0.0.1", 0), _LoopbackHandler)
    server.requests = []
    server.responses = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    env_names = (
        "OPENROUTER_API_KEY",
        "OPENROUTER_MODEL",
        "OPENROUTER_BASE_URL",
    )
    saved_env = {name: os.environ.get(name) for name in env_names}

    def configure(model):
        server.requests.clear()
        server.responses.clear()
        os.environ["OPENROUTER_API_KEY"] = TEST_KEY
        os.environ["OPENROUTER_MODEL"] = model
        os.environ["OPENROUTER_BASE_URL"] = (
            f"http://127.0.0.1:{server.server_address[1]}/api/v1"
        )
        get_settings.cache_clear()

    yield server, configure

    server.shutdown()
    server.server_close()
    thread.join(timeout=5)
    for name, value in saved_env.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
    get_settings.cache_clear()


def _assert_reasoning(body, expected_effort):
    if expected_effort is None:
        assert "reasoning" not in body
        assert "reasoning_effort" not in body
    else:
        assert body["reasoning"] == {"effort": expected_effort}
        assert "reasoning_effort" not in body


def _quiz_json(count=5):
    return json.dumps(
        {
            "questions": [
                {
                    "question_text": f"Question {i}?",
                    "option_a": "Option A",
                    "option_b": "Option B",
                    "option_c": "Option C",
                    "option_d": "Option D",
                    "correct_option": "A",
                    "explanation": f"Explanation {i}.",
                    "topic": "Biology",
                    "source_identifiers": ["S1"],
                }
                for i in range(1, count + 1)
            ]
        }
    )


def _chunks():
    return [
        {
            "document_id": 1,
            "chunk_index": 0,
            "content": "Photosynthesis converts light energy into chemical energy.",
            "page_number": 1,
            "source_location": "page 1",
            "filename": "bio.pdf",
        }
    ]


MODEL_CASES = [
    pytest.param(PARTICLE_MODEL, "none", id="particle"),
    pytest.param(NEMOTRON_MODEL, "none", id="nemotron-ultra"),
    pytest.param(OTHER_MODEL, None, id="openrouter-free"),
]


def test_get_model_extra_body_is_model_specific_and_returns_copy():
    assert get_model_extra_body(PARTICLE_MODEL) == {
        "reasoning": {"effort": "none"}
    }
    assert get_model_extra_body(NEMOTRON_MODEL) == {
        "reasoning": {"effort": "none"}
    }
    assert get_model_extra_body(OTHER_MODEL) == {}

    options = get_model_extra_body(PARTICLE_MODEL)
    options["reasoning"]["effort"] = "high"
    assert get_model_extra_body(PARTICLE_MODEL)["reasoning"]["effort"] == "none"


@pytest.mark.parametrize("model, expected_effort", MODEL_CASES)
def test_llm_service_loopback_request_body(
    loopback_openrouter, model, expected_effort
):
    server, configure = loopback_openrouter
    configure(model)
    server.responses.append(_completion_payload("pong"))

    service = LLMService()
    assert service.generate_answer("ping") == "pong"

    assert len(server.requests) == 1
    request = server.requests[0]
    assert request["path"] == "/api/v1/chat/completions"
    body = request["body"]
    assert body["model"] == model
    assert body["max_tokens"] == 1000
    _assert_reasoning(body, expected_effort)


@pytest.mark.parametrize("model, expected_effort", MODEL_CASES)
def test_quiz_generation_loopback_request_body(
    loopback_openrouter, model, expected_effort, tmp_path
):
    server, configure = loopback_openrouter
    configure(model)
    server.responses.append(_completion_payload(_quiz_json()))

    quiz = QuizService(db_path=str(tmp_path / "quiz.db"))
    with patch.object(
        QuizService, "_get_chunks_for_scope", return_value=_chunks()
    ):
        result = quiz.generate_quiz(
            QuizGenerationRequest(document_id=1, topic=None, num_questions=5)
        )

    assert len(result.questions) == 5
    assert len(server.requests) == 1
    body = server.requests[0]["body"]
    assert body["model"] == model
    assert body["max_tokens"] == 8192
    _assert_reasoning(body, expected_effort)


@pytest.mark.parametrize("model, expected_effort", MODEL_CASES)
def test_planner_topic_extraction_loopback_request_body(
    loopback_openrouter, model, expected_effort, tmp_path
):
    server, configure = loopback_openrouter
    configure(model)
    server.responses.append(
        _completion_payload(
            json.dumps(
                {
                    "topics": [
                        {
                            "name": "Photosynthesis",
                            "description": "Light to chemical energy",
                            "priority": "high",
                            "estimated_duration_minutes": 60,
                            "source_identifiers": ["C1"],
                        }
                    ]
                }
            )
        )
    )

    planner = PlannerService(db_path=str(tmp_path / "planner.db"))
    topics = planner.extract_topics(_chunks())

    assert len(topics) == 1
    assert len(server.requests) == 1
    body = server.requests[0]["body"]
    assert body["model"] == model
    assert body["max_tokens"] == 8192
    _assert_reasoning(body, expected_effort)


def test_agent_orchestrator_particle_sends_reasoning_on_all_rounds(
    loopback_openrouter, tmp_path
):
    server, configure = loopback_openrouter
    configure(PARTICLE_MODEL)
    tool_call = {
        "id": "call_1",
        "type": "function",
        "function": {"name": "get_progress", "arguments": "{}"},
    }
    server.responses.extend(
        [
            _completion_payload(None, tool_calls=[tool_call]),
            _completion_payload("You have no progress yet."),
        ]
    )

    db_path = str(tmp_path / "agent.db")
    init_db(db_path)
    orchestrator = AgentOrchestrator(db_path=db_path)
    turn = orchestrator.run("What is my progress?")

    assert turn.tool_executions == 1
    assert turn.model_rounds == 2
    assert len(server.requests) == 2
    for request in server.requests:
        body = request["body"]
        assert body["model"] == PARTICLE_MODEL
        assert body["max_tokens"] == 1000
        assert body["temperature"] == 0.2
        assert body["tool_choice"] == "auto"
        assert body["parallel_tool_calls"] is False
        assert len(body["tools"]) == 7
        tool_names = {tool["function"]["name"] for tool in body["tools"]}
        assert tool_names == EXPECTED_TOOLS
        _assert_reasoning(body, "none")

    second_messages = server.requests[1]["body"]["messages"]
    assert any(m.get("role") == "assistant" and m.get("tool_calls") for m in second_messages)
    assert any(
        m.get("role") == "tool" and m.get("tool_call_id") == "call_1"
        for m in second_messages
    )


def test_agent_orchestrator_other_model_omits_reasoning(
    loopback_openrouter, tmp_path
):
    server, configure = loopback_openrouter
    configure(OTHER_MODEL)
    server.responses.append(_completion_payload("Hello!"))

    db_path = str(tmp_path / "agent.db")
    init_db(db_path)
    orchestrator = AgentOrchestrator(db_path=db_path)
    turn = orchestrator.run("Hello")

    assert turn.model_rounds == 1
    assert len(server.requests) == 1
    body = server.requests[0]["body"]
    assert body["model"] == OTHER_MODEL
    assert body["max_tokens"] == 1000
    assert len(body["tools"]) == 7
    _assert_reasoning(body, None)
