"""LLM service for Lab2Viva — OpenRouter integration via OpenAI SDK."""

from openai import OpenAI
from openai import APIError, APIConnectionError, APIStatusError, RateLimitError

from lab2viva.config import get_settings, DEFAULT_TEMPERATURE, DEFAULT_MAX_TOKENS


class LLMError(Exception):
    """Base exception for LLM service errors."""


class LLMNotConfiguredError(LLMError):
    """Raised when no OpenRouter API key is configured."""


class LLMResponseError(LLMError):
    """Raised when the LLM returns an empty or unusable response."""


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
                max_retries=2,
            )
        return self._client

    def generate_answer(
        self,
        prompt: str,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """Generate a completion from the LLM.

        Returns the response text or raises an LLMError subclass.
        """
        if not self.is_configured:
            raise LLMNotConfiguredError(
                "OpenRouter API key is not configured. "
                "Chat answers require a valid OPENROUTER_API_KEY."
            )

        client = self._get_client()
        try:
            response = client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature if temperature is not None else self.temperature,
                max_tokens=max_tokens if max_tokens is not None else self.max_tokens,
            )
        except RateLimitError as exc:
            raise LLMError("The LLM service is rate-limited. Please try again shortly.") from exc
        except APIConnectionError as exc:
            raise LLMError("Unable to reach the LLM service. Check your network connection.") from exc
        except APIStatusError as exc:
            if exc.status_code == 401:
                raise LLMError("Invalid OpenRouter API key.") from exc
            if exc.status_code == 404:
                raise LLMError("The configured LLM model is not available.") from exc
            raise LLMError(f"LLM service error (HTTP {exc.status_code}).") from exc
        except APIError as exc:
            raise LLMError(f"LLM request failed: {exc}") from exc
        except Exception as exc:
            raise LLMError(f"Unexpected LLM error: {type(exc).__name__}") from exc

        if not response or not response.choices:
            raise LLMResponseError("The LLM returned no response choices.")

        message = response.choices[0].message
        if not message or not message.content:
            raise LLMResponseError("The LLM returned an empty response.")

        return message.content.strip()
