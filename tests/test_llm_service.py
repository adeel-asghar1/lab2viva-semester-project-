"""Tests for Lab2Viva Stage 2 LLM service."""

import logging
import os
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import pytest
from openai import APIStatusError, RateLimitError

from lab2viva.config import get_settings
from lab2viva.services.llm_service import (
    LLMEmptyResponseError,
    LLMError,
    LLMNotConfiguredError,
    LLMOutputLimitError,
    LLMRateLimitError,
    LLMResponseError,
    LLMService,
    LLMUnavailableError,
)


def _clear_settings_cache():
    get_settings.cache_clear()


def test_missing_api_key():
    """LLM service should not be configured without an API key."""
    _clear_settings_cache()
    with patch.dict(os.environ, {}, clear=True):
        service = LLMService()
        assert service.is_configured is False


def test_client_configuration():
    """LLM service creates an OpenAI client when configured."""
    _clear_settings_cache()
    with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key-123"}):
        service = LLMService()
        assert service.is_configured is True
        assert service.api_key == "test-key-123"


@patch.object(LLMService, "_get_client")
def test_successful_mocked_response(mock_get_client):
    """LLM service returns clean text from a mocked response."""
    _clear_settings_cache()
    with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key-123"}):
        mock_client = MagicMock()
        mock_message = MagicMock()
        mock_message.content = "The answer is 42."
        mock_choice = MagicMock()
        mock_choice.message = mock_message
        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        mock_client.chat.completions.create.return_value = mock_response
        mock_get_client.return_value = mock_client

        service = LLMService()
        result = service.generate_answer("What is the answer?")
        assert result == "The answer is 42."


@patch.object(LLMService, "_get_client")
def test_empty_response(mock_get_client):
    """LLM service raises LLMResponseError on empty response."""
    _clear_settings_cache()
    with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key-123"}):
        mock_client = MagicMock()
        mock_message = MagicMock()
        mock_message.content = ""
        mock_choice = MagicMock()
        mock_choice.message = mock_message
        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        mock_client.chat.completions.create.return_value = mock_response
        mock_get_client.return_value = mock_client

        service = LLMService()
        with pytest.raises(LLMResponseError):
            service.generate_answer("Question?")


@patch.object(LLMService, "_get_client")
def test_api_error(mock_get_client):
    """LLM service handles API errors gracefully."""
    _clear_settings_cache()
    with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key-123"}):
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = httpx.ConnectTimeout(
            "connection failed"
        )
        mock_get_client.return_value = mock_client

        service = LLMService()
        with pytest.raises(LLMError):
            service.generate_answer("Question?")


@patch.object(LLMService, "_get_client")
def test_rate_limit_error(mock_get_client):
    """LLM service handles rate limit errors."""
    _clear_settings_cache()
    with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key-123"}):
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = RateLimitError(
            "rate limited", response=MagicMock(), body=None
        )
        mock_get_client.return_value = mock_client

        service = LLMService()
        with pytest.raises(LLMError):
            service.generate_answer("Question?")


@patch.object(LLMService, "_get_client")
def test_unauthorized_error(mock_get_client):
    """LLM service handles 401 invalid credentials."""
    _clear_settings_cache()
    with patch.dict(os.environ, {"OPENROUTER_API_KEY": "bad-key"}):
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = APIStatusError(
            "unauthorized", response=MagicMock(status_code=401), body=None
        )
        mock_get_client.return_value = mock_client

        service = LLMService()
        with pytest.raises(LLMError):
            service.generate_answer("Question?")


@patch.object(LLMService, "_get_client")
def test_model_not_found(mock_get_client):
    """LLM service handles 404 model availability errors."""
    _clear_settings_cache()
    with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key-123"}):
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = APIStatusError(
            "not found", response=MagicMock(status_code=404), body=None
        )
        mock_get_client.return_value = mock_client

        service = LLMService()
        with pytest.raises(LLMError):
            service.generate_answer("Question?")


@patch.object(LLMService, "_get_client")
def test_timeout_handling(mock_get_client):
    """LLM service handles timeout errors."""
    _clear_settings_cache()
    with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key-123"}):
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = httpx.ConnectTimeout("timeout")
        mock_get_client.return_value = mock_client

        service = LLMService()
        with pytest.raises(LLMError):
            service.generate_answer("Question?")


def test_no_api_call_when_not_configured():
    """LLM service raises without making an API call when no key."""
    _clear_settings_cache()
    with patch.dict(os.environ, {}, clear=True):
        service = LLMService()
        assert service.is_configured is False
        with pytest.raises(LLMNotConfiguredError):
            service.generate_answer("Question?")


def test_model_from_env():
    """Model is read from OPENROUTER_MODEL env var."""
    _clear_settings_cache()
    with patch.dict(
        os.environ,
        {"OPENROUTER_API_KEY": "key", "OPENROUTER_MODEL": "custom-model"},
    ):
        service = LLMService()
        assert service.model == "custom-model"


def test_default_model_when_not_configured():
    """Default model is used when OPENROUTER_MODEL is not set."""
    _clear_settings_cache()
    with patch.dict(
        os.environ, {"OPENROUTER_API_KEY": "key"}, clear=True
    ):
        service = LLMService()
        assert service.model == "nvidia/nemotron-3.5-super-vl:free"


def test_no_credentials_in_error_messages():
    """Error messages do not expose API keys."""
    _clear_settings_cache()
    with patch.object(LLMService, "_get_client") as mock_get_client:
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = httpx.ConnectTimeout(
            "failed"
        )
        mock_get_client.return_value = mock_client

        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "secret-key-12345"}):
            service = LLMService()
            try:
                service.generate_answer("Question?")
            except LLMError as exc:
                assert "secret-key-12345" not in str(exc)


# ---- Response diagnostics and empty/output-limit classification ----

TEST_KEY = "test-key-not-real"
SECRET_PROMPT = "SECRET_PROMPT_BODY do not log this"
SECRET_ANSWER = "VISIBLE_ANSWER_SHOULD_NOT_BE_LOGGED"


def _completion_response(
    *,
    content=None,
    finish_reason="stop",
    model="deepseek/deepseek-r1:free",
    provider="DeepSeek",
    generation_id="gen-test-123",
    request_id="req-test-456",
    prompt_tokens=2000,
    completion_tokens=1000,
    reasoning_tokens=0,
    error=None,
):
    usage = SimpleNamespace(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
    )
    if reasoning_tokens is not None:
        usage.completion_tokens_details = SimpleNamespace(
            reasoning_tokens=reasoning_tokens
        )
    message = SimpleNamespace(content=content)
    choice = SimpleNamespace(finish_reason=finish_reason, message=message)
    response = SimpleNamespace(
        id=generation_id,
        model=model,
        provider=provider,
        choices=[choice],
        usage=usage,
        _request_id=request_id,
        _raw_response=SimpleNamespace(
            headers={
                "x-generation-id": generation_id,
                "x-request-id": request_id,
            }
        ),
    )
    if error is not None:
        response.error = error
    return response


def _generate_with(response):
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = response
    _clear_settings_cache()
    with patch.object(LLMService, "_get_client", return_value=mock_client):
        with patch.dict(
            os.environ,
            {"OPENROUTER_API_KEY": TEST_KEY, "OPENROUTER_MODEL": "openrouter/free"},
            clear=True,
        ):
            service = LLMService()
            return service.generate_answer(SECRET_PROMPT)


def test_reasoning_tokens_exhausted_output_budget(caplog):
    """Empty content + finish_reason=length + dominant reasoning is classified."""
    response = _completion_response(
        content=None,
        finish_reason="length",
        completion_tokens=1000,
        reasoning_tokens=1000,
    )
    with caplog.at_level(
        logging.WARNING, logger="lab2viva.services.llm_service"
    ):
        with pytest.raises(LLMOutputLimitError) as exc_info:
            _generate_with(response)

    exc = exc_info.value
    assert isinstance(exc, LLMResponseError)
    assert "reasoning" in str(exc).lower()
    diag = exc.diagnostics
    assert diag is not None
    assert diag.reasoning_exhausted is True
    assert diag.model == "deepseek/deepseek-r1:free"
    assert diag.provider == "DeepSeek"
    assert diag.finish_reason == "length"
    assert diag.completion_tokens == 1000
    assert diag.reasoning_tokens == 1000
    assert diag.generation_id == "gen-test-123"
    assert diag.request_id == "req-test-456"
    assert diag.content_state == "none"

    log_text = caplog.text
    assert "llm_reasoning_budget_exhausted" in log_text
    assert "deepseek/deepseek-r1:free" in log_text
    assert "gen-test-123" in log_text
    assert "req-test-456" in log_text
    assert '"reasoning_tokens": 1000' in log_text
    assert '"reasoning_exhausted": true' in log_text
    for forbidden in (SECRET_PROMPT, TEST_KEY):
        assert forbidden not in log_text
        assert forbidden not in str(exc)


def test_output_limit_without_reasoning_is_not_reasoning_exhaustion(caplog):
    """finish_reason=length with no reasoning tokens is an output-limit error."""
    response = _completion_response(
        content="",
        finish_reason="length",
        completion_tokens=1000,
        reasoning_tokens=0,
    )
    with caplog.at_level(
        logging.WARNING, logger="lab2viva.services.llm_service"
    ):
        with pytest.raises(LLMOutputLimitError) as exc_info:
            _generate_with(response)

    exc = exc_info.value
    assert exc.diagnostics.reasoning_exhausted is False
    assert "output token limit" in str(exc).lower()
    assert "reasoning" not in str(exc).lower()
    assert "llm_output_limit" in caplog.text


def test_empty_response_without_limit_is_classified_separately(caplog):
    """Empty content with finish_reason=stop is a provider empty response."""
    response = _completion_response(
        content="",
        finish_reason="stop",
        completion_tokens=42,
        reasoning_tokens=0,
    )
    with caplog.at_level(
        logging.WARNING, logger="lab2viva.services.llm_service"
    ):
        with pytest.raises(LLMEmptyResponseError) as exc_info:
            _generate_with(response)

    exc = exc_info.value
    assert isinstance(exc, LLMResponseError)
    assert "empty response" in str(exc).lower()
    assert exc.diagnostics.reasoning_exhausted is False
    assert exc.diagnostics.content_state == "empty"
    assert "llm_empty_response" in caplog.text


def test_null_and_whitespace_content_are_empty_responses():
    """None and whitespace-only content are diagnosed as empty responses."""
    for content, expected_state in ((None, "none"), ("   ", "whitespace_only")):
        response = _completion_response(
            content=content,
            finish_reason="stop",
            reasoning_tokens=0,
        )
        with pytest.raises(LLMEmptyResponseError) as exc_info:
            _generate_with(response)
        assert exc_info.value.diagnostics.content_state == expected_state


def test_truncated_content_is_output_limit_error():
    """finish_reason=length with partial content reports truncation, not JSON."""
    response = _completion_response(
        content='{"questions": [{"question_text": "partial',
        finish_reason="length",
        completion_tokens=1000,
        reasoning_tokens=100,
    )
    with pytest.raises(LLMOutputLimitError) as exc_info:
        _generate_with(response)

    exc = exc_info.value
    assert exc.diagnostics.content_state == "present"
    assert exc.diagnostics.reasoning_exhausted is False
    assert "before it finished" in str(exc).lower()


def test_success_logs_safe_metadata_without_content_or_key(caplog):
    """Successful responses log metadata only, never prompt/answer/key."""
    response = _completion_response(
        content=SECRET_ANSWER,
        finish_reason="stop",
        model="google/gemma-4-31b-it:free",
        provider="Google",
        prompt_tokens=321,
        completion_tokens=123,
        reasoning_tokens=0,
    )
    with caplog.at_level(
        logging.INFO, logger="lab2viva.services.llm_service"
    ):
        result = _generate_with(response)

    assert result == SECRET_ANSWER
    log_text = caplog.text
    assert "llm_response" in log_text
    assert "google/gemma-4-31b-it:free" in log_text
    assert "Google" in log_text
    assert "gen-test-123" in log_text
    assert "req-test-456" in log_text
    assert '"prompt_tokens": 321' in log_text
    assert '"completion_tokens": 123' in log_text
    assert '"content_state": "present"' in log_text
    assert SECRET_PROMPT not in log_text
    assert SECRET_ANSWER not in log_text
    assert TEST_KEY not in log_text


def test_response_level_error_is_provider_unavailable_without_raw_body(caplog):
    """An error object on a 200 response is surfaced safely."""
    response = _completion_response(
        content=None,
        finish_reason="stop",
        error={
            "code": 502,
            "message": "RAW_UPSTREAM_ERROR_WITH_PRIVATE_DETAILS",
            "metadata": {"provider_name": "TestProvider"},
        },
    )
    with caplog.at_level(
        logging.WARNING, logger="lab2viva.services.llm_service"
    ):
        with pytest.raises(LLMUnavailableError) as exc_info:
            _generate_with(response)

    exc = exc_info.value
    assert exc.diagnostics.provider_error_code == "502"
    assert exc.diagnostics.provider_name == "TestProvider"
    assert exc.diagnostics.model == "deepseek/deepseek-r1:free"
    assert "RAW_UPSTREAM_ERROR" not in str(exc)
    assert "RAW_UPSTREAM_ERROR" not in caplog.text
    assert "llm_response_error" in caplog.text
    assert "TestProvider" in caplog.text


def test_http_502_provider_error_is_temporarily_unavailable(caplog):
    """HTTP 5xx errors distinguish temporary provider unavailability."""
    response = MagicMock(status_code=502)
    response.headers.get.side_effect = lambda name, default=None: {
        "x-request-id": "req-http-502",
        "x-generation-id": "gen-http-502",
    }.get(name, default)
    error = APIStatusError(
        "provider returned error",
        response=response,
        body={
            "code": 502,
            "type": "provider_error",
            "message": "RAW_PROVIDER_BODY_SHOULD_NOT_LEAK",
            "metadata": {"provider_name": "TestProvider"},
        },
    )
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = error
    _clear_settings_cache()
    with caplog.at_level(
        logging.WARNING, logger="lab2viva.services.llm_service"
    ):
        with patch.object(LLMService, "_get_client", return_value=mock_client):
            with patch.dict(
                os.environ,
                {
                    "OPENROUTER_API_KEY": TEST_KEY,
                    "OPENROUTER_MODEL": "openrouter/free",
                },
                clear=True,
            ):
                service = LLMService()
                with pytest.raises(LLMUnavailableError) as exc_info:
                    service.generate_answer(SECRET_PROMPT)

    exc = exc_info.value
    assert "temporarily unavailable" in str(exc).lower()
    assert "502" in str(exc)
    assert exc.diagnostics.http_status == 502
    assert exc.diagnostics.request_id == "req-http-502"
    assert exc.diagnostics.provider_name == "TestProvider"
    assert exc.diagnostics.provider_error_code == "502"
    assert "llm_provider_unavailable" in caplog.text
    assert "RAW_PROVIDER_BODY_SHOULD_NOT_LEAK" not in caplog.text
    assert "RAW_PROVIDER_BODY_SHOULD_NOT_LEAK" not in str(exc)
    assert TEST_KEY not in caplog.text
    assert SECRET_PROMPT not in caplog.text


def test_rate_limit_error_is_classified_without_raw_body(caplog):
    """HTTP 429 is classified as a rate limit with provider metadata."""
    response = MagicMock(status_code=429)
    response.headers.get.side_effect = lambda name, default=None: {
        "x-request-id": "req-rate-429",
    }.get(name, default)
    error = RateLimitError(
        "rate limited",
        response=response,
        body={
            "code": 429,
            "type": "rate_limit_exceeded",
            "message": "RAW_RATE_LIMIT_BODY_SHOULD_NOT_LEAK",
            "metadata": {"provider_name": "TestProvider"},
        },
    )
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = error
    _clear_settings_cache()
    with caplog.at_level(
        logging.WARNING, logger="lab2viva.services.llm_service"
    ):
        with patch.object(LLMService, "_get_client", return_value=mock_client):
            with patch.dict(
                os.environ,
                {
                    "OPENROUTER_API_KEY": TEST_KEY,
                    "OPENROUTER_MODEL": "openrouter/free",
                },
                clear=True,
            ):
                service = LLMService()
                with pytest.raises(LLMRateLimitError) as exc_info:
                    service.generate_answer(SECRET_PROMPT)

    exc = exc_info.value
    assert "rate-limited" in str(exc).lower()
    assert "429" in str(exc)
    assert exc.diagnostics.http_status == 429
    assert exc.diagnostics.request_id == "req-rate-429"
    assert exc.diagnostics.provider_name == "TestProvider"
    assert exc.diagnostics.provider_error_type == "rate_limit_exceeded"
    assert "llm_rate_limited" in caplog.text
    assert "RAW_RATE_LIMIT_BODY_SHOULD_NOT_LEAK" not in caplog.text
    assert TEST_KEY not in caplog.text


@patch("lab2viva.services.llm_service.OpenAI")
def test_client_disables_automatic_sdk_retries(mock_openai):
    """Failed requests are not silently re-sent by the SDK."""
    _clear_settings_cache()
    with patch.dict(
        os.environ,
        {"OPENROUTER_API_KEY": TEST_KEY, "OPENROUTER_MODEL": "openrouter/free"},
        clear=True,
    ):
        service = LLMService()
        service._get_client()

    kwargs = mock_openai.call_args.kwargs
    assert kwargs["api_key"] == TEST_KEY
    assert kwargs["timeout"] == 60.0
    assert kwargs["max_retries"] == 0


def test_particle_model_automatically_sends_reasoning_none():
    """Configured Particle-1 model automatically sends reasoning effort none."""
    response = _completion_response(content="ok", reasoning_tokens=0)
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = response
    _clear_settings_cache()
    with patch.object(LLMService, "_get_client", return_value=mock_client):
        with patch.dict(
            os.environ,
            {
                "OPENROUTER_API_KEY": TEST_KEY,
                "OPENROUTER_MODEL": "particle-ai/particle-1:free",
            },
            clear=True,
        ):
            service = LLMService()
            assert service.generate_answer(SECRET_PROMPT) == "ok"

    kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert kwargs["model"] == "particle-ai/particle-1:free"
    assert kwargs["extra_body"] == {"reasoning": {"effort": "none"}}
    assert "reasoning" not in kwargs
    assert "reasoning_effort" not in kwargs


def test_other_models_do_not_receive_particle_reasoning_parameter():
    """Unconfigured models never receive Particle-specific extra_body."""
    for model in ("openrouter/free", "google/gemma-4-31b-it:free"):
        response = _completion_response(content="ok", reasoning_tokens=0)
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = response
        _clear_settings_cache()
        with patch.object(LLMService, "_get_client", return_value=mock_client):
            with patch.dict(
                os.environ,
                {"OPENROUTER_API_KEY": TEST_KEY, "OPENROUTER_MODEL": model},
                clear=True,
            ):
                service = LLMService()
                assert service.generate_answer(SECRET_PROMPT) == "ok"

        kwargs = mock_client.chat.completions.create.call_args.kwargs
        assert kwargs["model"] == model
        assert "extra_body" not in kwargs
        assert "reasoning" not in kwargs
        assert "reasoning_effort" not in kwargs
