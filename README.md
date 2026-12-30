# Lab2Viva

Agentic AI-powered study assistant for university students preparing for laboratory examinations, vivas, and academic tests.

---

## 1. Project Introduction

Lab2Viva helps university students prepare for laboratory examinations, vivas, and academic tests using their own study materials. Students upload academic documents (PDF, DOCX, TXT), and the application provides:

- A document-grounded AI chatbot with source citations
- An AI study planner that generates personalized schedules
- AI-generated multiple-choice practice tests with automatic grading
- Progress tracking for study sessions and quiz performance
- A central AI agent that orchestrates all of the above through genuine tool calling

The distinguishing feature is the **central AI agent**: it understands natural-language student requests, decides which tools to use, executes them, observes the results, and generates responses based on actual tool outputs — not a conventional chatbot with an AI label.

---

## 2. Problem Statement

University students often have large volumes of study material (lab manuals, lecture notes, textbooks) but struggle to:

- Find relevant information quickly when preparing for vivas and lab exams
- Create organized study schedules leading up to an exam
- Test their knowledge with practice questions based on their actual course material
- Track their preparation progress across multiple topics

Lab2Viva addresses these problems by combining document processing, retrieval-augmented generation (RAG), deterministic scheduling, quiz generation/grading, and a central tool-using AI agent into a single local application.

---

## 3. Project Objectives

1. Build an AI agent capable of understanding student goals and deciding which actions to take.
2. Integrate an LLM (via OpenRouter) for document-grounded answer generation.
3. Provide at least three functional tools (the agent has seven).
4. Demonstrate multi-step agentic workflows (e.g., extract topics → create study plan).
5. Implement knowledge retrieval / RAG over uploaded academic documents.
6. Provide persistent memory via SQLite.
7. Use Python as the primary programming language.
8. Provide a usable Streamlit user interface.

---

## 4. Main Features

| Feature | Description |
|---------|-------------|
| **Document Management** | Upload PDF, DOCX, and TXT files (max 15 MB each). Text extraction, chunking, duplicate detection via SHA-256, and persistent storage. |
| **AI Document Chatbot** | Ask questions about uploaded documents. RAG-based retrieval with source citations (filename, page, paragraph/table/line references). Admits when information is not found. |
| **AI Study Planner** | Provide exam date and daily study hours. LLM extracts topics from your documents; Python builds a deterministic schedule respecting daily time limits. Mark sessions as completed. |
| **Practice Tests** | Generate multiple-choice questions from your documents. Take tests, get automatically calculated scores, review explanations and sources. Save previous attempts. |
| **Progress Tracking** | Track completed study sessions, quiz attempts and scores, identify weak topics, and view overall learning progress. |
| **Central AI Agent** | Natural-language interface that selects and executes tools (search_documents, extract_topics, create_study_plan, generate_quiz, grade_quiz, get_progress, mark_task_complete) with genuine multi-step orchestration. |

---

## 5. Technology Stack

| Component | Technology |
|-----------|------------|
| Programming language | Python 3.14 |
| Frontend | Streamlit |
| LLM provider | OpenRouter |
| LLM integration | OpenAI Python SDK |
| Vector database | ChromaDB |
| Embeddings | FastEmbed (BAAI/bge-small-en-v1.5) |
| Application database | SQLite |
| PDF processing | PyMuPDF |
| DOCX processing | python-docx |
| Validation | Pydantic |
| Testing | Pytest |
| Environment configuration | python-dotenv |

---

## 6. System Architecture

Lab2Viva follows a simple, layered architecture with clear separation of concerns:

```
┌─────────────────────────────────────┐
│         Streamlit UI (app.py)       │
│  Dashboard · Documents · AI Chat ·  │
│  Study Planner · Practice Tests ·   │
│         Progress                    │
└─────────────────────────────────────┘
┌─────────────────────────────────────┐
│     Agent / Orchestration Layer     │
│  agent/orchestrator.py · agent/     │
│  tools.py (7 registered tools)      │
└─────────────────────────────────────┘
┌─────────────────────────────────────┐
│          Services Layer             │
│  document_service · rag_service ·   │
│  llm_service · planner_service ·    │
│  quiz_service · progress_service    │
└─────────────────────────────────────┘
┌─────────────────────────────────────┐
│          Data Layer                 │
│  SQLite (app data) · ChromaDB       │
│  (vector index) · data/uploads/     │
└─────────────────────────────────────┘
```

**Key design decisions:**
- No LangChain, LangGraph, CrewAI, Docker, or microservices.
- A small custom agent orchestrator implemented in pure Python (~300 lines).
- SQLite is the source of truth for all application data; ChromaDB is a retrieval index that can be rebuilt from SQLite.
- No authentication — this is a local single-student university project.
- Secrets are never hardcoded; `.env` is gitignored.

---

## 7. Folder Structure

```
Lab2Viva/
├── app.py                      # Streamlit application entry point
├── requirements.txt            # Python dependencies
├── README.md                   # This file
├── DEMO_GUIDE.md               # University demonstration guide
├── VIVA_PREPARATION.md         # Viva preparation questions & answers
├── PROJECT_ARCHITECTURE.md     # Technical architecture document
├── .env.example                # Environment variable template
├── .gitignore                  # Git ignore rules
│
├── lab2viva/
│   ├── __init__.py
│   ├── config.py               # Application configuration from env vars
│   ├── database.py             # SQLite database access & schema
│   ├── schemas.py              # Pydantic data validation schemas
│   │
│   ├── services/
│   │   ├── document_service.py # Upload, extraction, chunking, storage
│   │   ├── rag_service.py      # ChromaDB indexing & semantic retrieval
│   │   ├── llm_service.py      # OpenRouter LLM client
│   │   ├── planner_service.py  # Topic extraction & study scheduling
│   │   ├── quiz_service.py     # Quiz generation, grading, persistence
│   │   └── progress_service.py # Progress statistics & weak topics
│   │
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── orchestrator.py     # Central agent tool-calling loop
│   │   └── tools.py            # 7 registered agent tools
│   │
│   └── ui/
│       ├── __init__.py
│       └── components.py       # Shared Streamlit UI components
│
├── data/                       # Application data (excluded from Git)
│   ├── uploads/                # Uploaded original files
│   └── chroma/                 # ChromaDB vector storage
│
└── tests/
    ├── __init__.py
    ├── test_stage0.py          # Foundation tests
    ├── test_documents.py       # Document processing tests
    ├── test_llm_service.py     # LLM service tests
    ├── test_planner.py         # Study planner tests
    ├── test_quiz.py            # Practice test tests
    ├── test_rag.py             # RAG service tests
    ├── test_stage6.py          # Dashboard & progress tests
    └── test_tools.py           # Agent tool tests
```

---

## 8. Installation Instructions

### Prerequisites

- Python 3.10 or later (tested on Python 3.14)
- An OpenRouter API key (for LLM-powered features)

### Step 1: Create a Virtual Environment

Open PowerShell in the project folder:

```powershell
python -m venv .venv
```

### Step 2: Activate the Virtual Environment

```powershell
.venv\Scripts\Activate.ps1
```

### Step 3: Install Dependencies

```powershell
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Copy the example environment file:

```powershell
copy .env.example .env
```

Edit `.env` and add your OpenRouter API key:

```
OPENROUTER_API_KEY=your_openrouter_api_key_here
OPENROUTER_MODEL=nvidia/nemotron-3.5-super-vl:free
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
```

The application starts without an API key; the key is only required for LLM-powered features (chat, planner, quizzes, agent).

### Step 5: Run the Application

```powershell
streamlit run app.py
```

Open the URL shown in the terminal (typically `http://localhost:8501`).

---

## 9. How to Execute Tests

```powershell
.venv\Scripts\python.exe -m pytest tests/ -v
```

Run all tests from the project root with the virtual environment activated.

---

## 10. How RAG Works in Lab2Viva

1. **Document ingestion**: Uploaded PDF/DOCX/TXT files are extracted page-by-page or paragraph-by-paragraph.
2. **Chunking**: Extracted text is split into overlapping chunks (~900 characters, ~150 character overlap) with source metadata (page number, paragraph/table/line reference).
3. **Vector indexing**: Chunks are embedded using FastEmbed (BAAI/bge-small-en-v1.5) and stored in ChromaDB under `data/chroma/`.
4. **Semantic search**: Student questions are embedded and compared against stored chunks using cosine similarity.
5. **Grounded answers**: The top-4 retrieved chunks are provided to the LLM, which generates an answer citing source identifiers (S1, S2, etc.).
6. **Citations**: The application displays actual filenames, page numbers, and source locations — never model-invented references.

---

## 11. How the AI Study Planner Works

1. **Topic extraction**: The LLM analyzes uploaded document chunks and identifies 5–15 academic topics with priorities (high/medium/low), estimated durations, and source references.
2. **Deterministic scheduling**: Python (not the LLM) calculates available study days (today through the day before the exam), converts daily hours to minutes, and distributes topics across days without exceeding daily time limits.
3. **Long-topic splitting**: Topics longer than the daily limit are split into multiple sessions across days.
4. **Persistence**: Plans and sessions are saved to SQLite. Students can mark sessions as completed and view completion percentage.
5. **Historical plans**: Previous plans are preserved; students can switch between them.

---

## 12. How Practice Tests Work

1. **Question generation**: The LLM generates multiple-choice questions (4 options A–D, one correct answer, explanation, topic, source identifiers) from document chunks.
2. **Pydantic validation**: All generated questions are validated for correct structure, valid options, unique content, and valid source identifiers.
3. **Answer-key separation**: Student-facing questions exclude correct answers and explanations. These remain server-side only.
4. **Grading**: Deterministic Python grading compares student selections against stored correct answers. Score = (correct / total) × 100.
5. **Persistence**: Quizzes, questions, attempts, and individual answers are all saved to SQLite. Students can review previous attempts.

---

## 13. How Agent Tool Calling Works

The central agent uses genuine model-native function calling through the OpenAI Python SDK and OpenRouter:

1. **Tool registration**: Seven tools are registered with JSON schemas and descriptions.
2. **Model request**: The agent sends the student's message plus the tool definitions to the LLM with `tool_choice="auto"`.
3. **Tool selection**: The model returns `tool_calls` specifying which function to call and with what arguments.
4. **Validation & execution**: Arguments are validated with Pydantic, the tool is checked against the allowlist, and the registered Python function executes.
5. **Result return**: Tool results are returned to the model using matching `tool_call_id` values.
6. **Multi-step**: The model can request additional tools based on results (up to 3 tool executions, 4 model rounds per request).
7. **Final response**: The model generates a response based on actual tool outputs.

**The seven agent tools:**
1. `search_documents` — RAG retrieval with citations
2. `extract_topics` — Topic extraction from documents
3. `create_study_plan` — Study schedule generation
4. `generate_quiz` — Practice test generation
5. `grade_quiz` — Quiz answer grading
6. `get_progress` — Student progress statistics
7. `mark_task_complete` — Mark study session complete

---

## 14. How Memory Works

**Short-term conversation memory:**
- User messages and final assistant responses are persisted in the SQLite `chat_messages` table.
- Messages are associated with a `conversation_id`.
- The most recent 12 messages are loaded as context for each agent turn.
- Different conversations are isolated by conversation ID.
- Clear Conversation deletes only the current conversation's messages.

**Longer-term application memory:**
- Study plans, completed sessions, quiz attempts, uploaded documents, and topic performance persist in SQLite.
- The `get_progress` agent tool makes this information available to the agent.

---

## 15. SQLite and ChromaDB Roles

| Database | Role |
|----------|------|
| **SQLite** (`data/lab2viva.db`) | Source of truth for all application data: documents, chunks, chat messages, study plans, sessions, quizzes, questions, attempts, answers. |
| **ChromaDB** (`data/chroma/`) | Vector index for semantic search. Stores chunk embeddings with metadata. Can be rebuilt from SQLite if lost or damaged. |

---

## 16. Current Limitations

- No OCR for scanned PDFs (scanned documents are detected and reported).
- No authentication or multi-user support (single-student local application).
- No notifications, reminders, or calendar integration.
- The agent has a maximum of 3 tool executions and 4 model rounds per request.
- LLM-powered features require an OpenRouter API key.
- ChromaDB vector index must be created/indexed before RAG chat can retrieve content.

---

## 17. University Assignment Requirements

This project satisfies all stated university assignment requirements:

| Requirement | Implementation |
|-------------|---------------|
| AI agent capable of understanding goals and deciding actions | Central agent with 7 registered tools, genuine function calling |
| An LLM | OpenRouter via OpenAI Python SDK |
| At least three functional tools | Seven tools implemented |
| Multi-step agentic workflows | extract_topics → create_study_plan, search_documents → answer, etc. |
| Knowledge retrieval / RAG | FastEmbed + ChromaDB + OpenRouter with source citations |
| Memory | SQLite chat_messages table + application data persistence |
| Python as primary language | All backend code is Python |
| Usable user interface | Streamlit application with 6 pages |

---

## 18. License

This is a university academic project. No license specified.

---

## 19. Acknowledgments

Built with Streamlit, OpenRouter, FastEmbed, ChromaDB, PyMuPDF, python-docx, Pydantic, and Pytest.