"""LLM service for Lab2Viva — OpenRouter integration via OpenAI SDK."""

import json
import logging
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from typing import Any

from openai import OpenAI
from openai import APIError, APIConnectionError, APIStatusError, RateLimitError

from lab2viva.config import (
    get_model_extra_body,
    get_settings,
    DEFAULT_TEMPERATURE,
    DEFAULT_MAX_TOKENS,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LLMResponseDiagnostics:
    """Safe, content-free metadata about an OpenRouter response.

    Never includes prompts, document content, generated answers, or secrets.
    """

    requested_model: str | None = None
    model: str | None = None
    provider: str | None = None
    generation_id: str | None = None
    request_id: str | None = None
    finish_reason: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    reasoning_tokens: int | None = None
    max_tokens: int | None = None
    content_state: str = "unknown"
    http_status: int | None = None
    provider_error_code: str | None = None
    provider_error_type: str | None = None
    provider_name: str | None = None
    reasoning_exhausted: bool = False

    def as_log_dict(self) -> dict[str, Any]:
        return {
            key: value
            for key, value in asdict(self).items()
            if value is not None
        }


class LLMError(Exception):
    """Base exception for LLM service errors."""

    def __init__(
        self,
        message: str,
        *,
        diagnostics: LLMResponseDiagnostics | None = None,
    ) -> None:
        super().__init__(message)
        self.diagnostics = diagnostics


class LLMNotConfiguredError(LLMError):
    """Raised when no OpenRouter API key is configured."""


class LLMResponseError(LLMError):
    """Raised when the LLM returns an empty or unusable response."""


class LLMOutputLimitError(LLMResponseError):
    """Raised when the output token budget was exhausted before usable text."""


class LLMEmptyResponseError(LLMResponseError):
    """Raised when the provider returned no content without hitting the limit."""


class LLMUnavailableError(LLMError):
    """Raised when the provider is temporarily unavailable."""


class LLMRateLimitError(LLMError):
    """Raised when the provider rate-limits or exhausts the free quota."""


def _get_field(obj: Any, name: str) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def _safe_text(value: Any, limit: int = 128) -> str | None:
    if isinstance(value, str):
        text = value.strip()
        if text:
            return text[:limit]
    return None


def _safe_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    return None


def _safe_token(value: Any, limit: int = 64) -> str | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return str(value)
    return _safe_text(value, limit)


def _header_value(container: Any, name: str) -> str | None:
    if container is None:
        return None
    headers = getattr(container, "headers", None)
    if headers is None or not hasattr(headers, "get"):
        return None
    for header_name in (name, name.lower(), name.upper()):
        value = _safe_text(headers.get(header_name), 128)
        if value:
            return value
    return None


def _response_extra(response: Any, name: str) -> Any:
    value = getattr(response, name, None)
    if value is not None:
        return value
    extra = getattr(response, "model_extra", None)
    if isinstance(extra, Mapping):
        return extra.get(name)
    return None


def _error_fields(error: Any) -> dict[str, str | None]:
    """Extract only safe error identifiers/provider names (never raw bodies)."""
    fields: dict[str, str | None] = {
        "provider_error_code": None,
        "provider_error_type": None,
        "provider_name": None,
    }
    if error is None:
        return fields

    if isinstance(error, Mapping):
        body: Any = error
        fields["provider_error_code"] = _safe_token(body.get("code"))
        fields["provider_error_type"] = _safe_token(body.get("type"))
        metadata = body.get("metadata")
        if isinstance(metadata, Mapping):
            fields["provider_name"] = _safe_text(metadata.get("provider_name"), 80)
            if fields["provider_error_code"] is None:
                fields["provider_error_code"] = _safe_token(
                    metadata.get("provider_code")
                )
        return fields

    fields["provider_error_code"] = _safe_token(getattr(error, "code", None))
    fields["provider_error_type"] = _safe_token(getattr(error, "type", None))
    body = getattr(error, "body", None)
    if isinstance(body, Mapping):
        if fields["provider_error_code"] is None:
            fields["provider_error_code"] = _safe_token(body.get("code"))
        if fields["provider_error_type"] is None:
            fields["provider_error_type"] = _safe_token(body.get("type"))
        metadata = body.get("metadata")
        if isinstance(metadata, Mapping):
            fields["provider_name"] = _safe_text(metadata.get("provider_name"), 80)
            if fields["provider_error_code"] is None:
                fields["provider_error_code"] = _safe_token(
                    metadata.get("provider_code")
                )
    return fields


def _error_diagnostics(
    exc: BaseException,
    *,
    requested_model: str,
    max_tokens: int,
) -> LLMResponseDiagnostics:
    fields = _error_fields(exc)
    response = getattr(exc, "response", None)
    status = _safe_int(getattr(exc, "status_code", None))
    if status is None:
        status = _safe_int(getattr(response, "status_code", None))
    request_id = _safe_text(getattr(exc, "request_id", None), 128)
    if request_id is None:
        request_id = _header_value(response, "x-request-id")
    generation_id = _header_value(response, "x-generation-id")
    return LLMResponseDiagnostics(
        requested_model=requested_model,
        generation_id=generation_id,
        request_id=request_id,
        max_tokens=max_tokens,
        http_status=status,
        provider_error_code=fields["provider_error_code"],
        provider_error_type=fields["provider_error_type"],
        provider_name=fields["provider_name"],
    )


def _build_response_diagnostics(
    response: Any,
    *,
    requested_model: str,
    max_tokens: int,
) -> tuple[LLMResponseDiagnostics, str | None, Any]:
    """Build safe metadata and return (diagnostics, content, error_object)."""
    choices = getattr(response, "choices", None)
    choice = None
    if isinstance(choices, (list, tuple)) and choices:
        choice = choices[0]

    usage = getattr(response, "usage", None)
    details = _get_field(usage, "completion_tokens_details")
    reasoning_tokens = _safe_int(_get_field(details, "reasoning_tokens"))
    if reasoning_tokens is None:
        reasoning_tokens = _safe_int(_get_field(usage, "reasoning_tokens"))

    content: str | None = None
    if choice is None:
        content_state = "no_choices"
    else:
        message = _get_field(choice, "message")
        if message is None:
            content_state = "no_message"
        else:
            raw_content = _get_field(message, "content")
            if raw_content is None:
                content_state = "none"
            elif isinstance(raw_content, str):
                content = raw_content
                if raw_content == "":
                    content_state = "empty"
                elif raw_content.strip() == "":
                    content_state = "whitespace_only"
                else:
                    content_state = "present"
            else:
                content_state = "non_text"

    error_obj = _response_extra(response, "error")
    if not isinstance(error_obj, Mapping) or not error_obj:
        error_obj = None
    if error_obj is None and choice is not None:
        choice_error = _get_field(choice, "error")
        if isinstance(choice_error, Mapping) and choice_error:
            error_obj = choice_error

    generation_id = _safe_text(getattr(response, "id", None), 128)
    if generation_id is None:
        generation_id = _header_value(
            getattr(response, "_raw_response", None), "x-generation-id"
        )
    request_id = _safe_text(getattr(response, "_request_id", None), 128)
    if request_id is None:
        request_id = _header_value(
            getattr(response, "_raw_response", None), "x-request-id"
        )

    provider = _safe_text(_response_extra(response, "provider"), 80)
    if provider is None:
        provider = _safe_text(
            _get_field(_response_extra(response, "metadata"), "provider"), 80
        )

    fields = _error_fields(error_obj) if error_obj is not None else {}

    diagnostics = LLMResponseDiagnostics(
        requested_model=requested_model,
        model=_safe_text(getattr(response, "model", None), 128),
        provider=provider,
        generation_id=generation_id,
        request_id=request_id,
        finish_reason=_safe_text(_get_field(choice, "finish_reason"), 64),
        prompt_tokens=_safe_int(_get_field(usage, "prompt_tokens")),
        completion_tokens=_safe_int(_get_field(usage, "completion_tokens")),
        reasoning_tokens=reasoning_tokens,
        max_tokens=max_tokens,
        content_state=content_state,
        http_status=200,
        provider_error_code=fields.get("provider_error_code"),
        provider_error_type=fields.get("provider_error_type"),
        provider_name=fields.get("provider_name"),
    )
    return diagnostics, content, error_obj


def _is_reasoning_exhausted(diagnostics: LLMResponseDiagnostics) -> bool:
    """Return True when reasoning tokens consumed nearly all of the output budget."""
    if diagnostics.finish_reason != "length":
        return False
    reasoning = diagnostics.reasoning_tokens
    if reasoning is None or reasoning <= 0:
        return False
    completion = diagnostics.completion_tokens
    if completion is not None and completion > 0:
        return reasoning >= completion * 0.9
    if diagnostics.max_tokens is not None and diagnostics.max_tokens > 0:
        return reasoning >= diagnostics.max_tokens * 0.9
    return diagnostics.content_state != "present"


def _output_limit_message(
    diagnostics: LLMResponseDiagnostics, content_state: str
) -> str:
    if diagnostics.reasoning_exhausted:
        return (
            "The AI model used its entire output budget on internal reasoning "
            "and returned no answer. Please try again, or switch to a different "
            "free model."
        )
    if content_state == "present":
        return (
            "The AI response reached the output token limit before it finished. "
            "Please try again, or switch to a different free model."
        )
    return (
        "The AI model reached its output token limit before producing an answer. "
        "Please try again, or switch to a different free model."
    )


def _empty_response_message(diagnostics: LLMResponseDiagnostics) -> str:
    if diagnostics.finish_reason == "error":
        return (
            "The AI provider returned an error instead of a response. "
            "Please try again shortly."
        )
    return (
        "The AI model returned an empty response without hitting the output "
        "limit. This is usually a temporary provider issue — please try again."
    )


def _log_diagnostics(
    level: int, event: str, diagnostics: LLMResponseDiagnostics
) -> None:
    payload = diagnostics.as_log_dict()
    payload["event"] = event
    logger.log(level, "llm_diagnostics %s", json.dumps(payload, sort_keys=True))


class LLMService:
    """OpenRouter-backed LLM client for grounded answer generation."""

    def __init__(self) -> None:
        settings = get_settings()
        self.api_key = settings["openrouter_api_key"]
        self.base_url = settings["openrouter_base_url"]
        self.model = settings["openrouter_model"]
        self.temperature = DEFAULT_TEMPERATURE
        self.max_tokens = DEFAULT_MAX_TOKENS
        self._client: OpenAI | None = None

    @property
    def is_configured(self) -> bool:
        """Return True if an API key is available."""
        return bool(self.api_key)

    def _get_client(self) -> OpenAI:
        """Lazily create and cache the OpenAI client."""
        if self._client is None:
            if not self.api_key:
                raise LLMNotConfiguredError(
                    "OpenRouter API key is not configured. Set OPENROUTER_API_KEY in .env."
                )
            self._client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=60.0,
                max_retries=0,
            )
        return self._client

    def generate_answer(
        self,
        prompt: str,
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout: float | None = None,
    ) -> str:
        """Generate a completion from the LLM.

        Returns the response text or raises an LLMError subclass with
        content-free diagnostics attached.
        """
        if not self.is_configured:
            raise LLMNotConfiguredError(
                "OpenRouter API key is not configured. "
                "Chat answers require a valid OPENROUTER_API_KEY."
            )

        effective_max_tokens = (
            max_tokens if max_tokens is not None else self.max_tokens
        )
        effective_temperature = (
            temperature if temperature is not None else self.temperature
        )

        client = self._get_client()
        try:
            request_kwargs: dict[str, Any] = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": effective_temperature,
                "max_tokens": effective_max_tokens,
            }
            if timeout is not None:
                request_kwargs["timeout"] = timeout
            extra_body = get_model_extra_body(self.model)
            if extra_body:
                request_kwargs["extra_body"] = extra_body
            response = client.chat.completions.create(**request_kwargs)
        except RateLimitError as exc:
            diagnostics = _error_diagnostics(
                exc, requested_model=self.model, max_tokens=effective_max_tokens
            )
            _log_diagnostics(logging.WARNING, "llm_rate_limited", diagnostics)
            raise LLMRateLimitError(
                "The AI service is rate-limited (HTTP 429). Please wait and try "
                "again; free models have daily request limits.",
                diagnostics=diagnostics,
            ) from exc
        except APIConnectionError as exc:
            diagnostics = _error_diagnostics(
                exc, requested_model=self.model, max_tokens=effective_max_tokens
            )
            _log_diagnostics(logging.WARNING, "llm_connection_error", diagnostics)
            raise LLMUnavailableError(
                "Unable to reach the AI service. Check your network connection, "
                "then try again.",
                diagnostics=diagnostics,
            ) from exc
        except APIStatusError as exc:
            status = _safe_int(getattr(exc, "status_code", None))
            diagnostics = _error_diagnostics(
                exc, requested_model=self.model, max_tokens=effective_max_tokens
            )
            if status == 401:
                _log_diagnostics(logging.WARNING, "llm_unauthorized", diagnostics)
                raise LLMError(
                    "Invalid OpenRouter API key.", diagnostics=diagnostics
                ) from exc
            if status == 404:
                _log_diagnostics(
                    logging.WARNING, "llm_model_unavailable", diagnostics
                )
                raise LLMError(
                    "The configured LLM model is not available.",
                    diagnostics=diagnostics,
                ) from exc
            if status is not None and status >= 500:
                _log_diagnostics(
                    logging.WARNING, "llm_provider_unavailable", diagnostics
                )
                raise LLMUnavailableError(
                    f"The AI provider is temporarily unavailable (HTTP {status}). "
                    "Please try again shortly.",
                    diagnostics=diagnostics,
                ) from exc
            _log_diagnostics(logging.WARNING, "llm_api_error", diagnostics)
            if status == 402:
                raise LLMError(
                    "The AI service rejected the request (HTTP 402). Check your "
                    "OpenRouter credits or free-model quota.",
                    diagnostics=diagnostics,
                ) from exc
            status_text = str(status) if status is not None else "unknown"
            raise LLMError(
                f"AI service error (HTTP {status_text}).",
                diagnostics=diagnostics,
            ) from exc
        except APIError as exc:
            diagnostics = _error_diagnostics(
                exc, requested_model=self.model, max_tokens=effective_max_tokens
            )
            _log_diagnostics(logging.WARNING, "llm_api_error", diagnostics)
            raise LLMError(
                f"AI request failed ({type(exc).__name__}).",
                diagnostics=diagnostics,
            ) from exc
        except Exception as exc:
            diagnostics = LLMResponseDiagnostics(
                requested_model=self.model,
                max_tokens=effective_max_tokens,
                provider_error_type=type(exc).__name__,
            )
            _log_diagnostics(logging.ERROR, "llm_unexpected_error", diagnostics)
            raise LLMError(
                f"Unexpected AI error ({type(exc).__name__}).",
                diagnostics=diagnostics,
            ) from exc

        diagnostics, content, error_obj = _build_response_diagnostics(
            response,
            requested_model=self.model,
            max_tokens=effective_max_tokens,
        )

        if diagnostics.content_state == "no_choices":
            _log_diagnostics(logging.WARNING, "llm_no_choices", diagnostics)
            raise LLMResponseError(
                "The LLM returned no response choices.", diagnostics=diagnostics
            )

        if error_obj is not None:
            fields = _error_fields(error_obj)
            diagnostics = replace(diagnostics, **fields)
            _log_diagnostics(logging.WARNING, "llm_response_error", diagnostics)
            if diagnostics.provider_error_code == "429":
                raise LLMRateLimitError(
                    "The AI service is rate-limited (HTTP 429). Please wait and "
                    "try again; free models have daily request limits.",
                    diagnostics=diagnostics,
                )
            raise LLMUnavailableError(
                "The AI provider returned an error instead of a response. "
                "Please try again shortly.",
                diagnostics=diagnostics,
            )

        if diagnostics.finish_reason == "error":
            _log_diagnostics(logging.WARNING, "llm_provider_error", diagnostics)
            raise LLMUnavailableError(
                "The AI provider reported an error while generating the response. "
                "Please try again shortly.",
                diagnostics=diagnostics,
            )

        if diagnostics.finish_reason == "length":
            reasoning_exhausted = _is_reasoning_exhausted(diagnostics)
            diagnostics = replace(
                diagnostics, reasoning_exhausted=reasoning_exhausted
            )
            event = (
                "llm_reasoning_budget_exhausted"
                if reasoning_exhausted
                else "llm_output_limit"
            )
            _log_diagnostics(logging.WARNING, event, diagnostics)
            raise LLMOutputLimitError(
                _output_limit_message(diagnostics, diagnostics.content_state),
                diagnostics=diagnostics,
            )

        if diagnostics.content_state != "present":
            _log_diagnostics(logging.WARNING, "llm_empty_response", diagnostics)
            if diagnostics.content_state in ("none", "empty", "whitespace_only"):
                raise LLMEmptyResponseError(
                    _empty_response_message(diagnostics),
                    diagnostics=diagnostics,
                )
            raise LLMResponseError(
                "The AI model returned an unusable response.",
                diagnostics=diagnostics,
            )

        _log_diagnostics(logging.INFO, "llm_response", diagnostics)
        return content.strip() if content is not None else ""
