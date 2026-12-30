"""Tests for Lab2Viva Stage 2 LLM service."""

import os
from unittest.mock import MagicMock, patch

import httpx
import pytest
from openai import APIStatusError, RateLimitError

from lab2viva.config import get_settings
from lab2viva.services.llm_service import (
    LLMError,
    LLMNotConfiguredError,
    LLMResponseError,
    LLMService,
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
