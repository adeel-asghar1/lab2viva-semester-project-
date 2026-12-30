"""Pydantic schemas shared across Lab2Viva."""

from pydantic import BaseModel, Field


class DocumentSchema(BaseModel):
    filename: str
    original_name: str
    file_type: str


class ChatMessageSchema(BaseModel):
    document_id: int | None = None
    role: str = Field(pattern=r"^(user|assistant)$")
    content: str


class StudyPlanSchema(BaseModel):
    exam_date: str
    daily_hours: float = Field(gt=0)


class StudySessionSchema(BaseModel):
    study_plan_id: int
    topic: str
    scheduled_date: str
    completed: bool = False


class QuizSchema(BaseModel):
    title: str
    document_id: int


class QuizQuestionSchema(BaseModel):
    quiz_id: int
    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_option: str = Field(pattern=r"^[ABCD]$")
    explanation: str | None = None


class QuizAttemptSchema(BaseModel):
    quiz_id: int
    score: float
    total_questions: int


class QuizAnswerSchema(BaseModel):
    attempt_id: int
    question_id: int
    selected_option: str = Field(pattern=r"^[ABCD]$")
    is_correct: bool


# --- Quiz (Stage 4) Schemas ---


class QuizQuestionDraft(BaseModel):
    """A single LLM-generated question before validation/persistence."""

    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_option: str = Field(pattern=r"^[ABCD]$")
    explanation: str
    topic: str
    source_identifiers: list[str] = []


class QuizGenerationResult(BaseModel):
    """Validated result of quiz question generation."""

    questions: list[QuizQuestionDraft]


class QuizGenerationRequest(BaseModel):
    """Request to generate a quiz."""

    document_id: int | None = None
    topic: str | None = None
    num_questions: int = Field(default=5, ge=3, le=10)


class SafeQuestion(BaseModel):
    """Student-facing question data (no answer keys)."""

    id: int
    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    topic: str | None = None


class AnswerKey(BaseModel):
    """Internal answer key (server-side only)."""

    question_id: int
    correct_option: str
    explanation: str | None = None
    source_references: str | None = None


class QuizSubmission(BaseModel):
    """Student's submitted answers."""

    attempt_id: int
    answers: dict[int, str]  # question_id -> selected_option


class QuizResult(BaseModel):
    """Graded quiz result."""

    attempt_id: int
    quiz_id: int
    total_questions: int
    correct_answers: int
    incorrect_answers: int
    score_percentage: float
    question_results: list[dict]


class DocumentChunkSchema(BaseModel):
    chunk_index: int
    content: str
    page_number: int | None = None
    source_location: str


class DocumentUploadSchema(BaseModel):
    original_name: str
    file_type: str
    content_hash: str
    storage_path: str
    char_count: int
    status: str
    chunk_count: int


# --- Planner Schemas ---


class TopicSchema(BaseModel):
    name: str
    description: str
    priority: str = Field(pattern=r"^(high|medium|low)$")
    estimated_duration_minutes: int = Field(gt=0)
    source_identifiers: list[str] = []


class TopicExtractionResult(BaseModel):
    topics: list[TopicSchema]


class StudySessionSchema(BaseModel):
    study_plan_id: int
    topic: str
    description: str | None = None
    scheduled_date: str
    duration_minutes: int = Field(gt=0)
    priority: str = Field(pattern=r"^(high|medium|low)$")
    source_references: str | None = None
    completed: bool = False


class StudyPlanSchema(BaseModel):
    exam_date: str
    daily_hours: float = Field(gt=0)
