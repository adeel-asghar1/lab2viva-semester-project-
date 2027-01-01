"""Tests for Lab2Viva Stage 4 Practice Tests."""

import json
import os
import tempfile
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import pytest

from lab2viva.config import QUIZ_MAX_TOKENS, QUIZ_REQUEST_TIMEOUT_SECONDS
from lab2viva.database import DB_PATH, get_connection, init_db
from lab2viva.services.llm_service import LLMOutputLimitError
from lab2viva.schemas import (
    QuizGenerationRequest,
    QuizQuestionDraft,
    QuizSubmission,
    SafeQuestion,
    QuizResult,
)
from lab2viva.services.quiz_service import (
    NoContentError,
    QuizError,
    QuizService,
)


@pytest.fixture
def tmp_db(tmp_path):
    """Provide a temporary SQLite database path."""
    db_path = tmp_path / "test.db"
    init_db(str(db_path))
    yield str(db_path)


@pytest.fixture
def quiz_service(tmp_db):
    """Provide a QuizService instance with a temp DB."""
    return QuizService(db_path=tmp_db)


# ---- Helpers ----

def _create_doc_with_chunks(db_path, num_chunks=3, filename="test.pdf"):
    """Create a document and chunks in SQLite, return document_id."""
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO documents
                (filename, original_name, file_type, content_hash,
                 storage_path, processing_status, char_count)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ("doc.txt", filename, "txt", "abc123", "/tmp/doc.txt", "processed", 100),
        )
        doc_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        for i in range(num_chunks):
            conn.execute(
                """
                INSERT INTO document_chunks
                    (document_id, chunk_index, content, page_number, source_location)
                VALUES (?, ?, ?, ?, ?)
                """,
                (doc_id, i, f"Chunk {i} content about academic topic {i}.", i + 1, f"page {i + 1}"),
            )
        conn.commit()
        return doc_id
    finally:
        conn.close()


# ---- QuizService initialization ----

def test_quiz_service_init(quiz_service):
    """QuizService initializes without error."""
    assert quiz_service is not None


# ---- Chunk retrieval ----

def test_get_chunks_for_scope_specific_doc(quiz_service, tmp_db):
    """Retrieve chunks for a specific document."""
    doc_id = _create_doc_with_chunks(tmp_db, num_chunks=3, filename="bio.pdf")
    chunks = quiz_service._get_chunks_for_scope(doc_id, None)
    assert len(chunks) == 3
    assert all(c["document_id"] == doc_id for c in chunks)


def test_get_chunks_for_scope_all_docs(quiz_service, tmp_db):
    """Retrieve chunks from all documents."""
    _create_doc_with_chunks(tmp_db, num_chunks=2, filename="doc1.pdf")
    _create_doc_with_chunks(tmp_db, num_chunks=2, filename="doc2.pdf")
    chunks = quiz_service._get_chunks_for_scope(None, None)
    assert len(chunks) == 4


# ---- Context selection ----

def test_select_context_chunks_empty(quiz_service):
    """Empty chunk list returns empty selection."""
    result = quiz_service.select_context_chunks([])
    assert result == []


def test_select_context_chunks_limits_count(quiz_service):
    """Context selection respects max_context_chunks."""
    quiz_service.max_context_chunks = 2
    chunks = []
    for i in range(5):
        chunks.append({
            "document_id": 1,
            "chunk_index": i,
            "content": f"Content {i} " * 10,
            "page_number": i + 1,
            "source_location": f"page {i + 1}",
            "filename": "test.pdf",
        })
    result = quiz_service.select_context_chunks(chunks)
    assert len(result) <= 2


# ---- Quiz generation (mocked LLM) ----

@patch.object(QuizService, "_get_chunks_for_scope")
def test_generate_quiz_valid(mock_get_chunks, quiz_service, tmp_db):
    """Valid quiz generation with mocked LLM response."""
    doc_id = _create_doc_with_chunks(tmp_db, num_chunks=2, filename="bio.pdf")
    mock_get_chunks.return_value = [
        {
            "document_id": doc_id,
            "chunk_index": 0,
            "content": "Photosynthesis is the process by which plants convert light energy into chemical energy.",
            "page_number": 1,
            "source_location": "page 1",
            "filename": "bio.pdf",
        },
        {
            "document_id": doc_id,
            "chunk_index": 1,
            "content": "The mitochondria is the powerhouse of the cell, producing ATP.",
            "page_number": 2,
            "source_location": "page 2",
            "filename": "bio.pdf",
        },
    ]
    quiz_service.llm.api_key = "test-key"

    mock_response = json.dumps({
        "questions": [
            {
                "question_text": "What is photosynthesis?",
                "option_a": "Cell division",
                "option_b": "Light to chemical energy conversion",
                "option_c": "DNA replication",
                "option_d": "Protein synthesis",
                "correct_option": "B",
                "explanation": "Plants convert light to chemical energy.",
                "topic": "Biology",
                "source_identifiers": ["S1"],
            },
            {
                "question_text": "What does mitochondria produce?",
                "option_a": "Glucose",
                "option_b": "ATP",
                "option_c": "Oxygen",
                "option_d": "Water",
                "correct_option": "B",
                "explanation": "Mitochondria produces ATP.",
                "topic": "Biology",
                "source_identifiers": ["S2"],
            },
            {
                "question_text": "Which organelle produces ATP?",
                "option_a": "Nucleus",
                "option_b": "Mitochondria",
                "option_c": "Ribosome",
                "option_d": "Vacuole",
                "correct_option": "B",
                "explanation": "Mitochondria produces ATP.",
                "topic": "Biology",
                "source_identifiers": ["S2"],
            },
        ]
    })

    with patch.object(quiz_service.llm, "generate_answer", return_value=mock_response):
        request = QuizGenerationRequest(document_id=doc_id, topic=None, num_questions=3)
        result = quiz_service.generate_quiz(request)

    assert len(result.questions) == 3
    assert result.questions[0].question_text == "What is photosynthesis?"
    assert result.questions[0].correct_option == "B"
    assert "S1" in result.questions[0].source_identifiers


@patch.object(QuizService, "_get_chunks_for_scope")
def test_generate_quiz_uses_larger_output_budget(
    mock_get_chunks, quiz_service, tmp_db
):
    """Quiz generation requests the dedicated output budget and timeout."""
    doc_id = _create_doc_with_chunks(tmp_db, num_chunks=1, filename="bio.pdf")
    mock_get_chunks.return_value = [
        {
            "document_id": doc_id,
            "chunk_index": 0,
            "content": "Photosynthesis converts light energy into chemical energy.",
            "page_number": 1,
            "source_location": "page 1",
            "filename": "bio.pdf",
        },
    ]
    quiz_service.llm.api_key = "test-key"
    mock_response = json.dumps({
        "questions": [
            {
                "question_text": "What does photosynthesis convert?",
                "option_a": "Light to chemical energy",
                "option_b": "ATP to DNA",
                "option_c": "Water to oxygen only",
                "option_d": "Glucose to protein",
                "correct_option": "A",
                "explanation": "Plants convert light energy into chemical energy.",
                "topic": "Biology",
                "source_identifiers": ["S1"],
            }
        ]
    })

    with patch.object(
        quiz_service.llm, "generate_answer", return_value=mock_response
    ) as mock_generate:
        request = QuizGenerationRequest(
            document_id=doc_id, topic=None, num_questions=5
        )
        result = quiz_service.generate_quiz(request)

    assert len(result.questions) == 1
    mock_generate.assert_called_once()
    kwargs = mock_generate.call_args.kwargs
    assert QUIZ_MAX_TOKENS == 8192
    assert kwargs["max_tokens"] == QUIZ_MAX_TOKENS
    assert kwargs["timeout"] == QUIZ_REQUEST_TIMEOUT_SECONDS
    assert "reasoning_effort" not in kwargs


@patch.object(QuizService, "_get_chunks_for_scope")
def test_generate_quiz_output_limit_message_reaches_quiz_error(
    mock_get_chunks, quiz_service, tmp_db
):
    """Output-limit failures surface a specific, user-safe QuizError."""
    doc_id = _create_doc_with_chunks(tmp_db, num_chunks=1, filename="bio.pdf")
    mock_get_chunks.return_value = [
        {
            "document_id": doc_id,
            "chunk_index": 0,
            "content": "Some content.",
            "page_number": 1,
            "source_location": "page 1",
            "filename": "bio.pdf",
        },
    ]
    quiz_service.llm.api_key = "test-key"
    with patch.object(
        quiz_service.llm,
        "generate_answer",
        side_effect=LLMOutputLimitError(
            "The AI model used its entire output budget on internal reasoning "
            "and returned no answer."
        ),
    ):
        request = QuizGenerationRequest(
            document_id=doc_id, topic=None, num_questions=5
        )
        with pytest.raises(QuizError) as exc_info:
            quiz_service.generate_quiz(request)

    assert "Question generation failed" in str(exc_info.value)
    assert "reasoning" in str(exc_info.value).lower()


@patch.object(QuizService, "_get_chunks_for_scope")
def test_generate_quiz_invalid_json(mock_get_chunks, quiz_service, tmp_db):
    """Invalid JSON from LLM raises QuizError."""
    _create_doc_with_chunks(tmp_db, num_chunks=2)
    mock_get_chunks.return_value = [
        {
            "document_id": 1,
            "chunk_index": 0,
            "content": "Some content.",
            "page_number": 1,
            "source_location": "page 1",
            "filename": "bio.pdf",
        },
    ]
    quiz_service.llm.api_key = "test-key"

    with patch.object(quiz_service.llm, "generate_answer", return_value="not valid json"):
        request = QuizGenerationRequest(document_id=None, topic=None, num_questions=3)
        with pytest.raises(QuizError):
            quiz_service.generate_quiz(request)


@patch.object(QuizService, "_get_chunks_for_scope")
def test_generate_quiz_invalid_priority_source(mock_get_chunks, quiz_service, tmp_db):
    """Invalid source identifiers are discarded."""
    doc_id = _create_doc_with_chunks(tmp_db, num_chunks=1, filename="bio.pdf")
    mock_get_chunks.return_value = [
        {
            "document_id": doc_id,
            "chunk_index": 0,
            "content": "Content about topic A.",
            "page_number": 1,
            "source_location": "page 1",
            "filename": "bio.pdf",
        },
    ]
    quiz_service.llm.api_key = "test-key"

    mock_response = json.dumps({
        "questions": [
            {
                "question_text": "Question about A?",
                "option_a": "Yes",
                "option_b": "No",
                "option_c": "Maybe",
                "option_d": "None",
                "correct_option": "A",
                "explanation": "Because A.",
                "topic": "General",
                "source_identifiers": ["S1", "C999"],
            },
            {
                "question_text": "Question about B?",
                "option_a": "Yes",
                "option_b": "No",
                "option_c": "Maybe",
                "option_d": "None",
                "correct_option": "B",
                "explanation": "Because B.",
                "topic": "General",
                "source_identifiers": ["S1"],
            },
            {
                "question_text": "Question about C?",
                "option_a": "Yes",
                "option_b": "No",
                "option_c": "Maybe",
                "option_d": "None",
                "correct_option": "C",
                "explanation": "Because C.",
                "topic": "General",
                "source_identifiers": ["S1"],
            },
        ]
    })

    with patch.object(quiz_service.llm, "generate_answer", return_value=mock_response):
        request = QuizGenerationRequest(document_id=doc_id, topic=None, num_questions=3)
        result = quiz_service.generate_quiz(request)

    assert len(result.questions) == 3
    assert result.questions[0].source_identifiers == ["S1"]


@patch.object(QuizService, "_get_chunks_for_scope")
def test_generate_quiz_empty_questions(mock_get_chunks, quiz_service, tmp_db):
    """Empty question list raises QuizError."""
    _create_doc_with_chunks(tmp_db, num_chunks=2)
    mock_get_chunks.return_value = [
        {
            "document_id": 1,
            "chunk_index": 0,
            "content": "Content.",
            "page_number": 1,
            "source_location": "page 1",
            "filename": "bio.pdf",
        },
    ]
    quiz_service.llm.api_key = "test-key"

    mock_response = json.dumps({"questions": []})

    with patch.object(quiz_service.llm, "generate_answer", return_value=mock_response):
        request = QuizGenerationRequest(document_id=None, topic=None, num_questions=3)
        with pytest.raises(QuizError):
            quiz_service.generate_quiz(request)


@patch.object(QuizService, "_get_chunks_for_scope")
def test_generate_quiz_no_api_key(mock_get_chunks, quiz_service, tmp_db):
    """Missing API key raises LLMNotConfiguredError."""
    _create_doc_with_chunks(tmp_db, num_chunks=2)
    mock_get_chunks.return_value = [
        {
            "document_id": 1,
            "chunk_index": 0,
            "content": "Content.",
            "page_number": 1,
            "source_location": "page 1",
            "filename": "bio.pdf",
        },
    ]
    quiz_service.llm.api_key = ""

    with pytest.raises(Exception):
        request = QuizGenerationRequest(document_id=None, topic=None, num_questions=3)
        quiz_service.generate_quiz(request)


def test_generate_quiz_no_chunks(quiz_service, tmp_db):
    """No chunks available raises NoContentError."""
    quiz_service.llm.api_key = "test-key"
    with pytest.raises(NoContentError):
        request = QuizGenerationRequest(document_id=None, topic=None, num_questions=3)
        quiz_service.generate_quiz(request)


# ---- Database persistence ----

def test_save_and_retrieve_quiz(quiz_service, tmp_db):
    """Quiz creation and retrieval."""
    today = date.today()
    questions = [
        QuizQuestionDraft(
            question_text="What is 2+2?",
            option_a="3",
            option_b="4",
            option_c="5",
            option_d="6",
            correct_option="B",
            explanation="Basic arithmetic.",
            topic="Math",
            source_identifiers=["S1"],
        )
    ]
    quiz_id = quiz_service.save_quiz(
        title="Math Quiz",
        document_id=None,
        topic="Math",
        num_questions=1,
        questions=questions,
    )
    assert quiz_id is not None

    qrec = quiz_service.get_quiz(quiz_id)
    assert qrec is not None
    assert qrec["title"] == "Math Quiz"
    assert qrec["topic"] == "Math"


def test_get_quizzes_newest_first(quiz_service, tmp_db):
    """Quizzes retrieved newest first."""
    questions = [
        QuizQuestionDraft(
            question_text="Q1?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="A",
            explanation="E1",
            topic="T",
            source_identifiers=["S1"],
        )
    ]
    q1 = quiz_service.save_quiz("Quiz 1", None, "T", 1, questions)
    q2 = quiz_service.save_quiz("Quiz 2", None, "T", 1, questions)

    quizzes = quiz_service.get_quizzes()
    assert len(quizzes) == 2
    assert quizzes[0]["id"] == q2


def test_historical_quiz_preservation(quiz_service, tmp_db):
    """Creating a new quiz doesn't delete old ones."""
    questions = [
        QuizQuestionDraft(
            question_text="Q1?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="A",
            explanation="E1",
            topic="T",
            source_identifiers=["S1"],
        )
    ]
    q1 = quiz_service.save_quiz("Quiz 1", None, "T", 1, questions)
    q2 = quiz_service.save_quiz("Quiz 2", None, "T", 1, questions)

    quizzes = quiz_service.get_quizzes()
    assert len(quizzes) == 2


# ---- Safe questions (no answer keys) ----

def test_safe_questions_no_answer_keys(quiz_service, tmp_db):
    """Safe question retrieval excludes correct_option and explanation."""
    questions = [
        QuizQuestionDraft(
            question_text="What is 2+2?",
            option_a="3",
            option_b="4",
            option_c="5",
            option_d="6",
            correct_option="B",
            explanation="Basic arithmetic.",
            topic="Math",
            source_identifiers=["S1"],
        )
    ]
    quiz_id = quiz_service.save_quiz("Math Quiz", None, "Math", 1, questions)
    safe = quiz_service.get_safe_questions(quiz_id)

    assert len(safe) == 1
    sq = safe[0]
    assert sq.question_text == "What is 2+2?"
    assert sq.option_a == "3"
    assert sq.option_b == "4"
    # Safe questions must NOT expose correct answer
    assert not hasattr(sq, "correct_option")
    assert not hasattr(sq, "explanation")


def test_answer_keys_available_server_side(quiz_service, tmp_db):
    """Answer keys are available internally for grading."""
    questions = [
        QuizQuestionDraft(
            question_text="What is 2+2?",
            option_a="3",
            option_b="4",
            option_c="5",
            option_d="6",
            correct_option="B",
            explanation="Basic arithmetic.",
            topic="Math",
            source_identifiers=["S1"],
        )
    ]
    quiz_id = quiz_service.save_quiz("Math Quiz", None, "Math", 1, questions)
    keys = quiz_service.get_answer_keys(quiz_id)

    assert len(keys) == 1
    assert keys[0].question_id == 1
    assert keys[0].correct_option == "B"
    assert keys[0].explanation == "Basic arithmetic."


# ---- Grading ----

def test_grading_all_correct(quiz_service, tmp_db):
    """All answers correct yields 100%."""
    questions = [
        QuizQuestionDraft(
            question_text=f"Q{i}?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="A",
            explanation=f"E{i}",
            topic="T",
            source_identifiers=["S1"],
        )
        for i in range(3)
    ]
    quiz_id = quiz_service.save_quiz("Quiz", None, "T", 3, questions)
    attempt_id = quiz_service.create_attempt(quiz_id)

    answers = {1: "A", 2: "A", 3: "A"}
    submission = QuizSubmission(attempt_id=attempt_id, answers=answers)
    result = quiz_service.submit_attempt(attempt_id, submission)

    assert result.correct_answers == 3
    assert result.incorrect_answers == 0
    assert result.score_percentage == 100.0


def test_grading_all_incorrect(quiz_service, tmp_db):
    """All answers incorrect yields 0%."""
    questions = [
        QuizQuestionDraft(
            question_text=f"Q{i}?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="A",
            explanation=f"E{i}",
            topic="T",
            source_identifiers=["S1"],
        )
        for i in range(3)
    ]
    quiz_id = quiz_service.save_quiz("Quiz", None, "T", 3, questions)
    attempt_id = quiz_service.create_attempt(quiz_id)

    answers = {1: "B", 2: "B", 3: "B"}
    submission = QuizSubmission(attempt_id=attempt_id, answers=answers)
    result = quiz_service.submit_attempt(attempt_id, submission)

    assert result.correct_answers == 0
    assert result.incorrect_answers == 3
    assert result.score_percentage == 0.0


def test_grading_mixed(quiz_service, tmp_db):
    """Mixed answers yield accurate percentage."""
    questions = [
        QuizQuestionDraft(
            question_text=f"Q{i}?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="A",
            explanation=f"E{i}",
            topic="T",
            source_identifiers=["S1"],
        )
        for i in range(4)
    ]
    quiz_id = quiz_service.save_quiz("Quiz", None, "T", 4, questions)
    attempt_id = quiz_service.create_attempt(quiz_id)

    answers = {1: "A", 2: "B", 3: "A", 4: "C"}
    submission = QuizSubmission(attempt_id=attempt_id, answers=answers)
    result = quiz_service.submit_attempt(attempt_id, submission)

    assert result.correct_answers == 2
    assert result.incorrect_answers == 2
    assert result.score_percentage == 50.0


def test_grading_missing_answers(quiz_service, tmp_db):
    """Missing answers are marked incorrect."""
    questions = [
        QuizQuestionDraft(
            question_text="Q1?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="A",
            explanation="E1",
            topic="T",
            source_identifiers=["S1"],
        )
    ]
    quiz_id = quiz_service.save_quiz("Quiz", None, "T", 1, questions)
    attempt_id = quiz_service.create_attempt(quiz_id)

    # No answers submitted
    submission = QuizSubmission(attempt_id=attempt_id, answers={})
    result = quiz_service.submit_attempt(attempt_id, submission)

    assert result.correct_answers == 0
    assert result.score_percentage == 0.0


def test_grading_invalid_option(quiz_service, tmp_db):
    """Invalid option identifiers are rejected without substitution."""
    questions = [
        QuizQuestionDraft(
            question_text="Q1?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="A",
            explanation="E1",
            topic="T",
            source_identifiers=["S1"],
        )
    ]
    quiz_id = quiz_service.save_quiz("Quiz", None, "T", 1, questions)
    attempt_id = quiz_service.create_attempt(quiz_id)

    submission = QuizSubmission(attempt_id=attempt_id, answers={1: "Z"})
    with pytest.raises(QuizError):
        quiz_service.submit_attempt(attempt_id, submission)

    # Verify no corrupted answer was persisted (attempt exists but no answers)
    answers = quiz_service.get_attempt_result(attempt_id)
    assert answers is not None
    assert len(answers.question_results) == 0


def test_grading_question_from_other_quiz(quiz_service, tmp_db):
    """Question from another quiz raises QuizError."""
    questions1 = [
        QuizQuestionDraft(
            question_text="Q1?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="A",
            explanation="E1",
            topic="T",
            source_identifiers=["S1"],
        )
    ]
    questions2 = [
        QuizQuestionDraft(
            question_text="Q2?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="A",
            explanation="E2",
            topic="T",
            source_identifiers=["S1"],
        )
    ]
    quiz_id_1 = quiz_service.save_quiz("Quiz 1", None, "T", 1, questions1)
    quiz_id_2 = quiz_service.save_quiz("Quiz 2", None, "T", 1, questions2)

    attempt_id = quiz_service.create_attempt(quiz_id_1)
    # Try to submit answer for quiz 2's question on quiz 1's attempt
    submission = QuizSubmission(attempt_id=attempt_id, answers={2: "A"})
    with pytest.raises(QuizError):
        quiz_service.submit_attempt(attempt_id, submission)


def test_grading_invalid_attempt(quiz_service, tmp_db):
    """Invalid attempt ID raises QuizError."""
    submission = QuizSubmission(attempt_id=99999, answers={})
    with pytest.raises(QuizError):
        quiz_service.submit_attempt(99999, submission)


# ---- Attempt persistence ----

def test_attempt_creation_and_retrieval(quiz_service, tmp_db):
    """Attempt creation and retrieval."""
    questions = [
        QuizQuestionDraft(
            question_text="Q1?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="A",
            explanation="E1",
            topic="T",
            source_identifiers=["S1"],
        )
    ]
    quiz_id = quiz_service.save_quiz("Quiz", None, "T", 1, questions)
    attempt_id = quiz_service.create_attempt(quiz_id)
    assert attempt_id is not None

    attempts = quiz_service.get_attempts(quiz_id)
    assert len(attempts) == 1
    assert attempts[0]["id"] == attempt_id


def test_multiple_attempts_same_quiz(quiz_service, tmp_db):
    """Multiple attempts on same quiz are preserved."""
    questions = [
        QuizQuestionDraft(
            question_text="Q1?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="A",
            explanation="E1",
            topic="T",
            source_identifiers=["S1"],
        )
    ]
    quiz_id = quiz_service.save_quiz("Quiz", None, "T", 1, questions)

    a1 = quiz_service.create_attempt(quiz_id)
    a2 = quiz_service.create_attempt(quiz_id)

    attempts = quiz_service.get_attempts(quiz_id)
    assert len(attempts) == 2
    attempt_ids = {a["id"] for a in attempts}
    assert a1 in attempt_ids
    assert a2 in attempt_ids


def test_get_attempt_result(quiz_service, tmp_db):
    """Retrieve a completed attempt with question-wise results."""
    questions = [
        QuizQuestionDraft(
            question_text="Q1?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="B",
            explanation="E1",
            topic="T",
            source_identifiers=["S1"],
        )
    ]
    quiz_id = quiz_service.save_quiz("Quiz", None, "T", 1, questions)
    attempt_id = quiz_service.create_attempt(quiz_id)

    submission = QuizSubmission(attempt_id=attempt_id, answers={1: "B"})
    result = quiz_service.submit_attempt(attempt_id, submission)

    retrieved = quiz_service.get_attempt_result(attempt_id)
    assert retrieved is not None
    assert retrieved.attempt_id == attempt_id
    assert retrieved.score_percentage == 100.0
    assert len(retrieved.question_results) == 1
    assert retrieved.question_results[0]["is_correct"] is True


def test_get_attempt_result_invalid(quiz_service, tmp_db):
    """Invalid attempt ID returns None."""
    result = quiz_service.get_attempt_result(99999)
    assert result is None


# ---- QuizQuestionDraft validation ----

def test_quiz_question_draft_valid():
    """Valid QuizQuestionDraft passes validation."""
    q = QuizQuestionDraft(
        question_text="What is 2+2?",
        option_a="3",
        option_b="4",
        option_c="5",
        option_d="6",
        correct_option="B",
        explanation="Basic arithmetic.",
        topic="Math",
        source_identifiers=["S1"],
    )
    assert q.correct_option == "B"


def test_quiz_question_draft_invalid_correct_option():
    """Invalid correct option is rejected."""
    with pytest.raises(Exception):
        QuizQuestionDraft(
            question_text="Q?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="Z",
            explanation="E",
            topic="T",
        )


# ---- QuizGenerationRequest validation ----

def test_quiz_generation_request_valid():
    """Valid QuizGenerationRequest passes."""
    req = QuizGenerationRequest(document_id=None, topic="Math", num_questions=5)
    assert req.num_questions == 5


def test_quiz_generation_request_num_questions_bounds():
    """Question count bounds are enforced."""
    with pytest.raises(Exception):
        QuizGenerationRequest(document_id=None, topic=None, num_questions=2)
    with pytest.raises(Exception):
        QuizGenerationRequest(document_id=None, topic=None, num_questions=11)


# ---- Delete quiz ----

def test_delete_quiz(quiz_service, tmp_db):
    """Deleting a quiz removes it and related data."""
    questions = [
        QuizQuestionDraft(
            question_text="Q1?",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="A",
            explanation="E1",
            topic="T",
            source_identifiers=["S1"],
        )
    ]
    quiz_id = quiz_service.save_quiz("Quiz", None, "T", 1, questions)
    attempt_id = quiz_service.create_attempt(quiz_id)
    submission = QuizSubmission(attempt_id=attempt_id, answers={1: "A"})
    quiz_service.submit_attempt(attempt_id, submission)

    assert quiz_service.get_quiz(quiz_id) is not None
    assert len(quiz_service.get_attempts(quiz_id)) == 1

    result = quiz_service.delete_quiz(quiz_id)
    assert result is True
    assert quiz_service.get_quiz(quiz_id) is None
    assert len(quiz_service.get_attempts(quiz_id)) == 0


def test_delete_nonexistent_quiz(quiz_service, tmp_db):
    """Deleting nonexistent quiz returns False."""
    assert quiz_service.delete_quiz(99999) is False
