"""Lab2Viva central agent orchestrator (Stage 5).

Implements a small custom tool-using agent that:
- Receives natural-language student requests
- Selects tools via OpenAI-compatible function calling
- Executes allowlisted tools
- Returns tool results to the model for multi-step reasoning
- Produces a final grounded response
- Persists conversation history to SQLite
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from openai import APIConnectionError, APIError, APIStatusError, RateLimitError

from lab2viva.config import get_model_extra_body
from lab2viva.database import DB_PATH, get_connection, init_db
from lab2viva.services.llm_service import LLMError, LLMNotConfiguredError, LLMService
from lab2viva.agent.tools import ToolExecutor, ToolRegistry, ToolError, ToolNotFoundError

MAX_TOOL_EXECUTIONS = 3
MAX_MODEL_ROUNDS = 4
RECENT_MESSAGE_LIMIT = 12


class OrchestratorError(Exception):
    """Base exception for agent orchestrator errors."""


class AgentTurn:
    """Result of a single agent turn."""

    def __init__(
        self,
        response: str,
        activity: list[dict],
        conversation_id: str,
        tool_executions: int,
        model_rounds: int,
    ) -> None:
        self.response = response
        self.activity = activity
        self.conversation_id = conversation_id
        self.tool_executions = tool_executions
        self.model_rounds = model_rounds


class AgentOrchestrator:
    """Central tool-using agent orchestrator."""

    def __init__(
        self,
        db_path: Path | str = DB_PATH,
        conversation_id: Optional[str] = None,
    ) -> None:
        self.db_path = db_path
        self.conversation_id = conversation_id or self._new_conversation_id()
        self.llm = LLMService()
        self.registry = ToolRegistry(db_path=str(db_path))
        self.executor = ToolExecutor(registry=self.registry)

    # ------------------------------------------------------------------
    # Conversation ID management
    # ------------------------------------------------------------------
    @staticmethod
    def _new_conversation_id() -> str:
        return datetime.now(timezone.utc).strftime("conv_%Y%m%d_%H%M%S_%f")

    # ------------------------------------------------------------------
    # Memory: persist and retrieve chat messages
    # ------------------------------------------------------------------
    def save_message(self, role: str, content: str) -> None:
        init_db(self.db_path)
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO chat_messages
                    (conversation_id, role, content)
                VALUES (?, ?, ?)
                """,
                (self.conversation_id, role, content),
            )
            conn.commit()
        finally:
            conn.close()

    def get_recent_messages(self, limit: int = RECENT_MESSAGE_LIMIT) -> list[dict]:
        init_db(self.db_path)
        conn = get_connection(self.db_path)
        try:
            rows = conn.execute(
                """
                SELECT role, content, created_at
                FROM chat_messages
                WHERE conversation_id = ?
                ORDER BY created_at ASC
                """
                ,
                (self.conversation_id,),
            ).fetchall()
            messages = [dict(row) for row in rows]
            # Return only the most recent `limit` messages.
            return messages[-limit:] if limit else messages
        finally:
            conn.close()

    def clear_conversation(self) -> None:
        init_db(self.db_path)
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                "DELETE FROM chat_messages WHERE conversation_id = ?",
                (self.conversation_id,),
            )
            conn.commit()
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # System prompt
    # ------------------------------------------------------------------
    def _system_prompt(self) -> str:
        return """You are Lab2Viva, a central AI study assistant for university
students preparing for laboratory examinations, vivas, and academic tests.

You have access to seven tools. Use them to answer student requests:

1. search_documents - Search uploaded academic documents via RAG. Use for
   factual questions about uploaded material. Always cite sources.
2. extract_topics - Identify academic topics from uploaded documents.
3. create_study_plan - Generate a study schedule (needs exam_date, daily_hours).
4. generate_quiz - Create a document-grounded multiple-choice practice test.
5. grade_quiz - Grade submitted quiz answers.
6. get_progress - Retrieve student preparation progress statistics.
7. mark_task_complete - Mark a study session as completed.

GUIDELINES:
- Use search_documents before answering factual questions about documents.
- Cite sources using the citation identifiers returned by search_documents.
- For study plans: call extract_topics first, then create_study_plan.
- Never expose quiz correct answers before submission.
- Never invent tool results or document facts.
- Admit when information is unavailable.
- Ask for missing required information (exam date, daily hours) rather than guessing.
- Maximum 3 tool executions per request.

Respond naturally. When you use a tool, wait for its result before continuing.
"""

    # ------------------------------------------------------------------
    # Main turn execution
    # ------------------------------------------------------------------
    def run(self, user_message: str) -> AgentTurn:
        """Execute one agent turn for a student message."""
        if not self.llm.is_configured:
            raise LLMNotConfiguredError(
                "OpenRouter API key is not configured. "
                "Set OPENROUTER_API_KEY in .env to use the agent."
            )

        # Persist user message.
        self.save_message("user", user_message)

        # Build conversation context.
        recent = self.get_recent_messages(limit=RECENT_MESSAGE_LIMIT)
        messages: list[dict] = [{"role": "system", "content": self._system_prompt()}]
        for m in recent:
            role = m["role"]
            if role in ("user", "assistant"):
                messages.append({"role": role, "content": m["content"]})
        messages.append({"role": "user", "content": user_message})

        tool_executions = 0
        model_rounds = 0
        final_response = ""
        tool_results: list[dict] = []

        client = self.llm._get_client()

        try:
            while model_rounds < MAX_MODEL_ROUNDS:
                model_rounds += 1

                request_kwargs = {
                    "model": self.llm.model,
                    "messages": messages,
                    "tools": self.registry.openai_tools(),
                    "tool_choice": "auto",
                    "temperature": 0.2,
                    "max_tokens": 1000,
                    "parallel_tool_calls": False,
                }
                extra_body = get_model_extra_body(self.llm.model)
                if extra_body:
                    request_kwargs["extra_body"] = extra_body
                response = client.chat.completions.create(**request_kwargs)

                choice = response.choices[0]
                message = choice.message

                # Preserve assistant message (including tool_calls) for protocol validity.
                assistant_msg: dict = {"role": "assistant"}
                if message.content:
                    assistant_msg["content"] = message.content
                if getattr(message, "tool_calls", None):
                    assistant_msg["tool_calls"] = [
                        {
                            "id": tc.id,
                            "type": tc.type,
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in message.tool_calls
                    ]
                messages.append(assistant_msg)

                # If no tool calls, this is the final answer.
                if not getattr(message, "tool_calls", None):
                    final_response = (message.content or "").strip()
                    break

                # Execute tool calls (sequentially, respecting limits).
                tool_calls = message.tool_calls
                for tc in tool_calls:
                    if tool_executions >= MAX_TOOL_EXECUTIONS:
                        final_response = (
                            "I've reached the maximum number of tool executions "
                            "for this request. Here's what I found so far: "
                            + final_response
                        )
                        break

                    tool_name = tc.function.name
                    raw_args = tc.function.arguments or "{}"

                    try:
                        args = json.loads(raw_args)
                    except json.JSONDecodeError as exc:
                        tool_result = {
                            "success": False,
                            "error": f"Invalid JSON arguments: {exc}",
                        }
                        tool_executions += 1
                        self.executor._record(
                            tool_name, "failed", str(exc), error=str(exc)
                        )
                    else:
                        try:
                            tool_result = self.executor.execute(tool_name, args)
                            tool_executions += 1
                        except (ToolError, ToolNotFoundError) as exc:
                            tool_result = {"success": False, "error": str(exc)}
                            tool_executions += 1
                            self.executor._record(
                                tool_name, "failed", str(exc), error=str(exc)
                            )

                    tool_results.append(tool_result)

                    # Return result to model with matching tool_call_id.
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": json.dumps(tool_result),
                        }
                    )

                if tool_executions >= MAX_TOOL_EXECUTIONS:
                    # Force a final response without more tool calls.
                    continue

            if not final_response:
                final_response = (
                    "I wasn't able to complete your request within the allowed "
                    "number of steps. Please try again with a simpler request."
                )

        except RateLimitError as exc:
            raise OrchestratorError(
                "The LLM service is rate-limited. Please try again shortly."
            ) from exc
        except APIConnectionError as exc:
            raise OrchestratorError(
                "Unable to reach the LLM service. Check your network connection."
            ) from exc
        except APIStatusError as exc:
            if exc.status_code == 401:
                raise OrchestratorError("Invalid OpenRouter API key.") from exc
            if exc.status_code == 404:
                raise OrchestratorError(
                    "The configured model is not available."
                ) from exc
            raise OrchestratorError(
                f"LLM service error (HTTP {exc.status_code})."
            ) from exc
        except APIError as exc:
            raise OrchestratorError(f"LLM request failed: {exc}") from exc
        except LLMNotConfiguredError:
            raise
        except Exception as exc:
            raise OrchestratorError(f"Unexpected agent error: {type(exc).__name__}") from exc

        # Persist final assistant response.
        self.save_message("assistant", final_response)

        return AgentTurn(
            response=final_response,
            activity=self.executor.activity,
            conversation_id=self.conversation_id,
            tool_executions=tool_executions,
            model_rounds=model_rounds,
        )
