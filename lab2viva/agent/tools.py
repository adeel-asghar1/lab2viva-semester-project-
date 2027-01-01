"""Lab2Viva agent tool registry (Stage 5).

Registers exactly seven application tools for the central AI agent.
Each tool wraps an existing service and is allowlisted for model
function calling.
"""

import json
from datetime import date
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field, ValidationError, field_validator

from lab2viva.database import DB_PATH
from lab2viva.services.document_service import get_chunks, list_documents
from lab2viva.services.progress_service import ProgressService
from lab2viva.services.quiz_service import (
    QuizError,
    QuizGenerationRequest,
    QuizService,
    QuizSubmission,
)
from lab2viva.services.rag_service import RAGService
from lab2viva.services.planner_service import (
    LLMNotConfiguredError,
    NoChunksError,
    PlannerError,
    PlannerService,
    TopicSchema,
)


class ToolError(Exception):
    """Raised when a tool call fails."""


class ToolNotFoundError(ToolError):
    """Raised when a requested tool is not in the registry."""


# ----------------------------------------------------------------------
# Tool argument schemas (Pydantic) for strict validation
# ----------------------------------------------------------------------


class SearchDocumentsArgs(BaseModel):
    query: str = Field(min_length=1, description="Search query text")
    top_k: int = Field(default=4, ge=1, le=10, description="Number of results")


class ExtractTopicsArgs(BaseModel):
    pass


class CreateStudyPlanArgs(BaseModel):
    exam_date: str = Field(description="ISO date string (YYYY-MM-DD)")
    daily_hours: float = Field(ge=0.5, le=12.0, description="Daily study hours")

    @field_validator("exam_date")
    @classmethod
    def _valid_date(cls, v: str) -> str:
        try:
            date.fromisoformat(v)
        except ValueError:
            raise ValueError("exam_date must be an ISO date string (YYYY-MM-DD)")
        return v


class GenerateQuizArgs(BaseModel):
    document_id: Optional[int] = Field(
        default=None, description="Document ID, or null for all documents"
    )
    topic: Optional[str] = Field(default=None, description="Optional topic filter")
    num_questions: int = Field(default=5, ge=3, le=10)


class GradeQuizArgs(BaseModel):
    quiz_id: int = Field(description="Quiz ID to grade")
    answers: list[dict] = Field(
        description="List of {question_id: int, selected_option: str}"
    )

    @field_validator("answers")
    @classmethod
    def _validate_answers(cls, v: list[dict]) -> list[dict]:
        for item in v:
            if "question_id" not in item:
                raise ValueError("Each answer must include question_id")
            if "selected_option" not in item:
                raise ValueError("Each answer must include selected_option")
            if item["selected_option"] not in {"A", "B", "C", "D"}:
                raise ValueError(
                    f"Invalid option '{item['selected_option']}' for question "
                    f"{item['question_id']}. Allowed: A, B, C, D."
                )
        return v


class GetProgressArgs(BaseModel):
    pass


class MarkTaskCompleteArgs(BaseModel):
    session_id: int = Field(description="Study session ID to mark complete")


# ----------------------------------------------------------------------
# Tool registry
# ----------------------------------------------------------------------


class ToolDef(BaseModel):
    name: str
    description: str
    parameters: dict
    arg_schema: type[BaseModel]


class ToolRegistry:
    """Allowlisted registry of the seven Lab2Viva agent tools."""

    def __init__(self, db_path: Path | str = DB_PATH) -> None:
        self.db_path = db_path
        self._tools: dict[str, ToolDef] = {}
        self._register_all()

    def _register_all(self) -> None:
        self.register(
            name="search_documents",
            description=(
                "Search uploaded academic documents using the RAG retrieval "
                "system. Use this for factual academic questions about "
                "uploaded study material. Returns relevant passages with "
                "filenames, page references, and source locations."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query text",
                    },
                    "top_k": {
                        "type": "integer",
                        "default": 4,
                        "minimum": 1,
                        "maximum": 10,
                        "description": "Number of results to return",
                    },
                },
                "required": ["query"],
                "additionalProperties": False,
            },
            arg_schema=SearchDocumentsArgs,
        )
        self.register(
            name="extract_topics",
            description=(
                "Identify academic topics from uploaded document chunks. "
                "Returns validated topics with priorities, estimated study "
                "durations, and source references. Must be called before "
                "create_study_plan if topics have not yet been extracted "
                "in this request."
            ),
            parameters={
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
            arg_schema=ExtractTopicsArgs,
        )
        self.register(
            name="create_study_plan",
            description=(
                "Generate and persist a study schedule from extracted "
                "topics. Requires exam_date and daily_hours. Uses topics "
                "extracted earlier in this request when available."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "exam_date": {
                        "type": "string",
                        "description": "ISO date string (YYYY-MM-DD)",
                    },
                    "daily_hours": {
                        "type": "number",
                        "minimum": 0.5,
                        "maximum": 12.0,
                        "description": "Hours available for study each day",
                    },
                },
                "required": ["exam_date", "daily_hours"],
                "additionalProperties": False,
            },
            arg_schema=CreateStudyPlanArgs,
        )
        self.register(
            name="generate_quiz",
            description=(
                "Generate a document-grounded multiple-choice practice "
                "test. Optionally filter by document_id and/or topic. "
                "Returns question text and options only (no answer keys). "
                "The saved quiz can be reviewed via the Practice Tests page."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "document_id": {
                        "type": ["integer", "null"],
                        "description": "Document ID, or null for all documents",
                    },
                    "topic": {
                        "type": ["string", "null"],
                        "description": "Optional topic/chapter filter",
                    },
                    "num_questions": {
                        "type": "integer",
                        "default": 5,
                        "minimum": 3,
                        "maximum": 10,
                        "description": "Number of questions",
                    },
                },
                "required": [],
                "additionalProperties": False,
            },
            arg_schema=GenerateQuizArgs,
        )
        self.register(
            name="grade_quiz",
            description=(
                "Grade a student's submitted answers for a quiz. Requires "
                "quiz_id and an answers list of {question_id, selected_option}. "
                "Returns the score, percentage, correct answers, and "
                "explanations. Only call this when the student has provided "
                "their answers."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "quiz_id": {
                        "type": "integer",
                        "description": "Quiz ID to grade",
                    },
                    "answers": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "question_id": {"type": "integer"},
                                "selected_option": {
                                    "type": "string",
                                    "enum": ["A", "B", "C", "D"],
                                },
                            },
                            "required": ["question_id", "selected_option"],
                            "additionalProperties": False,
                        },
                        "description": "Student's answers",
                    },
                },
                "required": ["quiz_id", "answers"],
                "additionalProperties": False,
            },
            arg_schema=GradeQuizArgs,
        )
        self.register(
            name="get_progress",
            description=(
                "Retrieve the student's real preparation progress: document "
                "count, study session statistics, quiz averages, weak topics, "
                "and pending sessions. No arguments required."
            ),
            parameters={
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
            arg_schema=GetProgressArgs,
        )
        self.register(
            name="mark_task_complete",
            description=(
                "Mark a saved study session as completed. Requires session_id. "
                "Only call this when the student explicitly requests completion "
                "of a specific session."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "session_id": {
                        "type": "integer",
                        "description": "Study session ID to mark complete",
                    },
                },
                "required": ["session_id"],
                "additionalProperties": False,
            },
            arg_schema=MarkTaskCompleteArgs,
        )

    def register(
        self,
        name: str,
        description: str,
        parameters: dict,
        arg_schema: type[BaseModel],
    ) -> None:
        self._tools[name] = ToolDef(
            name=name,
            description=description,
            parameters=parameters,
            arg_schema=arg_schema,
        )

    def get(self, name: str) -> ToolDef:
        if name not in self._tools:
            raise ToolNotFoundError(f"Unknown tool: {name}")
        return self._tools[name]

    def list_tools(self) -> list[ToolDef]:
        return list(self._tools.values())

    def openai_tools(self) -> list[dict]:
        """Return tool definitions in OpenAI function-calling format."""
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                },
            }
            for t in self._tools.values()
        ]


# ----------------------------------------------------------------------
# Tool implementations
# ----------------------------------------------------------------------


class ToolExecutor:
    """Executes registered tools against Lab2Viva services."""

    def __init__(self, registry: ToolRegistry) -> None:
        self.registry = registry
        self.db_path = registry.db_path
        self._rag = RAGService(db_path=str(self.db_path))
        self._planner = PlannerService(db_path=str(self.db_path))
        self._quiz = QuizService(db_path=str(self.db_path))
        self._progress = ProgressService(db_path=str(self.db_path))

        # Per-turn execution context shared across tools in one request.
        self.extracted_topics: Optional[list[TopicSchema]] = None
        self.citation_counter: int = 0
        self.source_map: dict[str, dict] = {}
        self.activity: list[dict] = []

    # ------------------------------------------------------------------
    # Activity recording
    # ------------------------------------------------------------------
    def _record(
        self,
        tool_name: str,
        status: str,
        summary: str,
        error: Optional[str] = None,
    ) -> None:
        self.activity.append(
            {
                "tool": tool_name,
                "status": status,
                "summary": summary,
                "error": error,
            }
        )

    # ------------------------------------------------------------------
    # Tool implementations
    # ------------------------------------------------------------------
    def search_documents(self, args: dict) -> dict:
        validated = SearchDocumentsArgs.model_validate(args)
        try:
            results = self._rag.search_documents(
                validated.query, top_k=validated.top_k
            )
        except Exception as exc:
            self._record(
                "search_documents", "failed", str(exc), error=str(exc)
            )
            raise ToolError(f"search_documents failed: {exc}") from exc

        if not results:
            self._record(
                "search_documents",
                "success",
                "No relevant passages found.",
            )
            return {
                "success": True,
                "results": [],
                "message": "No relevant passages found.",
            }

        # Assign stable citation identifiers for this turn.
        formatted = []
        for r in results:
            self.citation_counter += 1
            cite_id = f"R{self.citation_counter}"
            self.source_map[cite_id] = {
                "filename": r.get("filename", "unknown document"),
                "page_number": r.get("page_number"),
                "source_location": r.get("source_location", ""),
                "chunk_index": r.get("chunk_index"),
                "content": r.get("content", ""),
            }
            formatted.append(
                {
                    "citation_id": cite_id,
                    "filename": r.get("filename", "unknown document"),
                    "page_number": r.get("page_number"),
                    "source_location": r.get("source_location", ""),
                    "content": r.get("content", ""),
                    "distance": r.get("distance"),
                }
            )

        self._record(
            "search_documents",
            "success",
            f"Retrieved {len(formatted)} relevant passage(s).",
        )
        return {
            "success": True,
            "results": formatted,
            "count": len(formatted),
        }

    def extract_topics(self, args: dict) -> dict:
        ExtractTopicsArgs.model_validate(args)
        try:
            chunks = self._planner._get_all_chunks()
        except Exception as exc:
            self._record(
                "extract_topics", "failed", str(exc), error=str(exc)
            )
            raise ToolError(f"extract_topics failed: {exc}") from exc

        if not chunks:
            self._record(
                "extract_topics", "failed", "No document chunks available."
            )
            raise ToolError(
                "No extracted document content available. "
                "Upload and process documents first."
            )

        try:
            topics = self._planner.extract_topics(chunks)
        except LLMNotConfiguredError as exc:
            self._record(
                "extract_topics", "failed", "LLM not configured.", error=str(exc)
            )
            raise ToolError(str(exc)) from exc
        except PlannerError as exc:
            self._record(
                "extract_topics", "failed", str(exc), error=str(exc)
            )
            raise ToolError(str(exc)) from exc

        self.extracted_topics = topics
        topic_summaries = [
            {
                "name": t.name,
                "priority": t.priority,
                "estimated_duration_minutes": t.estimated_duration_minutes,
                "source_identifiers": t.source_identifiers,
            }
            for t in topics
        ]

        self._record(
            "extract_topics",
            "success",
            f"Extracted {len(topics)} topic(s).",
        )
        return {
            "success": True,
            "topics": topic_summaries,
            "count": len(topics),
        }

    def create_study_plan(self, args: dict) -> dict:
        validated = CreateStudyPlanArgs.model_validate(args)
        exam_date = date.fromisoformat(validated.exam_date)
        daily_hours = validated.daily_hours

        # Use topics extracted earlier in this request if available.
        topics = self.extracted_topics
        if not topics:
            # Controlled fallback: extract topics now.
            try:
                chunks = self._planner._get_all_chunks()
                if not chunks:
                    self._record(
                        "create_study_plan",
                        "failed",
                        "No document chunks available.",
                    )
                    raise ToolError(
                        "No document content available. Upload documents first."
                    )
                topics = self._planner.extract_topics(chunks)
                self.extracted_topics = topics
            except (LLMNotConfiguredError, PlannerError) as exc:
                self._record(
                    "create_study_plan",
                    "failed",
                    str(exc),
                    error=str(exc),
                )
                raise ToolError(str(exc)) from exc

        try:
            schedule = self._planner.generate_schedule(
                exam_date, daily_hours, topics
            )
        except PlannerError as exc:
            self._record(
                "create_study_plan", "failed", str(exc), error=str(exc)
            )
            raise ToolError(str(exc)) from exc

        try:
            plan_id = self._planner.save_plan(
                exam_date, daily_hours, schedule["sessions"]
            )
        except Exception as exc:
            self._record(
                "create_study_plan", "failed", str(exc), error=str(exc)
            )
            raise ToolError(f"Failed to persist plan: {exc}") from exc

        topic_names = [t.name for t in topics]
        self._record(
            "create_study_plan",
            "success",
            f"Plan {plan_id}: {schedule['session_count']} session(s) across "
            f"{schedule['available_days']} day(s), {len(topic_names)} topic(s).",
        )
        return {
            "success": True,
            "plan_id": plan_id,
            "exam_date": schedule["exam_date"],
            "daily_hours": schedule["daily_hours"],
            "available_days": schedule["available_days"],
            "session_count": schedule["session_count"],
            "scheduled_minutes": schedule["scheduled_minutes"],
            "topics": topic_names,
            "unscheduled_topics": schedule["unscheduled_topics"],
            "sessions": schedule["sessions"],
        }

    def generate_quiz(self, args: dict) -> dict:
        validated = GenerateQuizArgs.model_validate(args)
        request = QuizGenerationRequest(
            document_id=validated.document_id,
            topic=validated.topic,
            num_questions=validated.num_questions,
        )
        try:
            result = self._quiz.generate_quiz(request)
        except LLMNotConfiguredError as exc:
            self._record(
                "generate_quiz", "failed", "LLM not configured.", error=str(exc)
            )
            raise ToolError(str(exc)) from exc
        except QuizError as exc:
            self._record(
                "generate_quiz", "failed", str(exc), error=str(exc)
            )
            raise ToolError(str(exc)) from exc

        # Save the quiz (without exposing answer keys to the student).
        quiz_id = self._quiz.save_quiz(
            title=(
                f"{validated.topic or 'Practice Test'} - "
                f"{len(result.questions)} Questions"
            ),
            document_id=validated.document_id,
            topic=validated.topic,
            num_questions=len(result.questions),
            questions=result.questions,
        )

        # Safe student-facing questions (no correct options/explanations).
        safe = self._quiz.get_safe_questions(quiz_id)
        safe_questions = [
            {
                "id": q.id,
                "question_text": q.question_text,
                "option_a": q.option_a,
                "option_b": q.option_b,
                "option_c": q.option_c,
                "option_d": q.option_d,
                "topic": q.topic,
            }
            for q in safe
        ]

        self._record(
            "generate_quiz",
            "success",
            f"Quiz {quiz_id}: {len(safe_questions)} question(s).",
        )
        return {
            "success": True,
            "quiz_id": quiz_id,
            "question_count": len(safe_questions),
            "questions": safe_questions,
        }

    def grade_quiz(self, args: dict) -> dict:
        validated = GradeQuizArgs.model_validate(args)
        answers = {a["question_id"]: a["selected_option"] for a in validated.answers}

        submission = QuizSubmission(
            attempt_id=0,  # placeholder; create_attempt generates real ID
            answers=answers,
        )
        try:
            attempt_id = self._quiz.create_attempt(validated.quiz_id)
            submission.attempt_id = attempt_id
            result = self._quiz.submit_attempt(attempt_id, submission)
        except QuizError as exc:
            self._record(
                "grade_quiz", "failed", str(exc), error=str(exc)
            )
            raise ToolError(str(exc)) from exc

        question_results = [
            {
                "question_id": qr["question_id"],
                "selected_option": qr["selected_option"],
                "correct_option": qr["correct_option"],
                "is_correct": qr["is_correct"],
                "explanation": qr["explanation"],
                "source_references": qr["source_references"],
            }
            for qr in result.question_results
        ]

        self._record(
            "grade_quiz",
            "success",
            f"Scored {result.correct_answers}/{result.total_questions} "
            f"({result.score_percentage}%).",
        )
        return {
            "success": True,
            "attempt_id": result.attempt_id,
            "quiz_id": result.quiz_id,
            "total_questions": result.total_questions,
            "correct_answers": result.correct_answers,
            "incorrect_answers": result.incorrect_answers,
            "score_percentage": result.score_percentage,
            "question_results": question_results,
        }

    def get_progress(self, args: dict) -> dict:
        GetProgressArgs.model_validate(args)
        try:
            summary = self._progress.get_progress_summary()
        except Exception as exc:
            self._record(
                "get_progress", "failed", str(exc), error=str(exc)
            )
            raise ToolError(f"get_progress failed: {exc}") from exc

        self._record(
            "get_progress",
            "success",
            f"{summary['document_count']} document(s), "
            f"{summary['session_stats']['total_sessions']} session(s), "
            f"{summary['quiz_stats']['attempt_count']} quiz attempt(s).",
        )
        return {
            "success": True,
            "progress": summary,
        }

    def mark_task_complete(self, args: dict) -> dict:
        validated = MarkTaskCompleteArgs.model_validate(args)
        try:
            success = self._planner.mark_session_completed(validated.session_id)
        except Exception as exc:
            self._record(
                "mark_task_complete",
                "failed",
                str(exc),
                error=str(exc),
            )
            raise ToolError(f"mark_task_complete failed: {exc}") from exc

        if not success:
            self._record(
                "mark_task_complete",
                "failed",
                f"Session {validated.session_id} not found or already complete.",
            )
            raise ToolError(
                f"Session {validated.session_id} not found or already complete."
            )

        self._record(
            "mark_task_complete",
            "success",
            f"Session {validated.session_id} marked complete.",
        )
        return {
            "success": True,
            "session_id": validated.session_id,
        }

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------
    def execute(self, tool_name: str, args: dict) -> dict:
        tool_def = self.registry.get(tool_name)
        # Validate arguments strictly.
        tool_def.arg_schema.model_validate(args)

        method_map = {
            "search_documents": self.search_documents,
            "extract_topics": self.extract_topics,
            "create_study_plan": self.create_study_plan,
            "generate_quiz": self.generate_quiz,
            "grade_quiz": self.grade_quiz,
            "get_progress": self.get_progress,
            "mark_task_complete": self.mark_task_complete,
        }
        method = method_map[tool_name]
        return method(args)
