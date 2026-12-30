# Lab2Viva — Project Architecture

Technical architecture document for the Lab2Viva agentic AI study assistant.

---

## 1. Component Architecture

Lab2Viva follows a simple, layered architecture with clear separation of concerns:

```mermaid
graph TD
    UI[Streamlit UI<br/>app.py] --> AGENT[Agent Orchestrator<br/>agent/orchestrator.py]
    UI --> DOC[Document Service<br/>document_service.py]
    UI --> RAG[RAG Service<br/>rag_service.py]
    UI --> PLAN[Planner Service<br/>planner_service.py]
    UI --> QUIZ[Quiz Service<br/>quiz_service.py]
    UI --> PROG[Progress Service<br/>progress_service.py]
    
    AGENT --> TOOLS[Tool Registry & Executor<br/>agent/tools.py]
    TOOLS --> RAG
    TOOLS --> PLAN
    TOOLS --> QUIZ
    TOOLS --> PROG
    
    RAG --> CHROMA[(ChromaDB<br/>data/chroma/)]
    DOC --> SQLITE[(SQLite<br/>data/lab2viva.db)]
    PLAN --> SQLITE
    QUIZ --> SQLITE
    PROG --> SQLITE
    
    LLM[LLM Service<br/>llm_service.py] --> OPENROUTER[(OpenRouter API)]
    AGENT -.-> LLM
    PLAN -.-> LLM
    QUIZ -.-> LLM
    
    UI -.-> LLM
```

**Layers:**
1. **UI Layer** — Streamlit application with 6 pages; all business logic is delegated to services.
2. **Agent/Orchestration Layer** — Custom tool-using agent that selects and executes tools via OpenAI-compatible function calling.
3. **Services Layer** — Reusable business logic modules (document processing, RAG, LLM, planner, quiz, progress).
4. **Data Layer** — SQLite (source of truth) and ChromaDB (vector retrieval index).

---

## 2. Page Structure

The Streamlit application has six navigation pages:

```mermaid
graph LR
    subgraph UI[Streamlit UI]
        DASH[Dashboard]
        DOCS[Documents]
        CHAT[AI Chat]
        PLAN[Study Planner]
        QUIZ[Practice Tests]
        PROG[Progress]
    end
    
    DOCS --> DOCSVC[Document Service]
    CHAT --> AGENT[Agent Orchestrator]
    PLAN --> PLANSVC[Planner Service]
    QUIZ --> QUIZSVC[Quiz Service]
    PROG --> PROGSVC[Progress Service]
    DASH --> PROGSVC
```

---

## 3. Data Flow

### 3.1 Document Upload and Processing Flow

```mermaid
sequenceDiagram
    participant S as Student
    participant UI as Streamlit UI
    participant DS as document_service
    participant SQL as SQLite
    participant FS as File System

    S->>UI: Upload PDF/DOCX/TXT
    UI->>DS: process_upload(data, filename)
    DS->>DS: Validate extension, size, hash
    DS->>DS: Extract text (PyMuPDF/python-docx)
    DS->>DS: Chunk text (~900 chars)
    DS->>FS: Store original file (unique name)
    DS->>SQL: Save document metadata + chunks
    DS-->>UI: Return processed result
    UI-->>S: Display success with chunk count
```

### 3.2 RAG Chat Flow

```mermaid
sequenceDiagram
    participant S as Student
    participant UI as Streamlit UI
    participant AG as Agent Orchestrator
    participant RS as rag_service
    participant CH as ChromaDB
    participant LL as LLM Service
    participant OR as OpenRouter API
    participant SQL as SQLite

    S->>UI: Ask question
    UI->>AG: run(message)
    AG->>AG: Build messages + tool schemas
    AG->>LL: generate_answer(tools=[search_documents])
    LL->>OR: Chat completion with tool_choice=auto
    OR-->>LL: Return tool_calls[search_documents]
    LL-->>AG: Return tool call
    AG->>RS: search_documents(query, top_k)
    RS->>CH: Query embeddings
    CH-->>RS: Return top-k chunks
    RS-->>AG: Return chunks + metadata
    AG->>LL: Return tool result
    LL->>OR: Chat completion with tool result
    OR-->>LL: Final answer
    LL-->>AG: Final response
    AG->>SQL: Save assistant message
    AG-->>UI: Return response + activity
    UI-->>S: Display answer + citations
```

### 3.3 Study Planner Flow

```mermaid
sequenceDiagram
    participant S as Student
    participant UI as Streamlit UI
    participant PS as planner_service
    participant LL as LLM Service
    participant OR as OpenRouter API
    participant SQL as SQLite

    S->>UI: Enter exam date + daily hours
    UI->>PS: generate_schedule(exam_date, hours, topics)
    PS->>PS: extract_topics(chunks) via LLM
    LL->>OR: Generate topics
    OR-->>LL: Topics JSON
    LL-->>PS: Validated topics
    PS->>PS: Python scheduling algorithm
    PS->>SQL: Save plan + sessions
    PS-->>UI: Return schedule summary
    UI-->>S: Display timetable
```

### 3.4 Quiz Generation and Grading Flow

```mermaid
sequenceDiagram
    participant S as Student
    participant UI as Streamlit UI
    participant QS as quiz_service
    participant LL as LLM Service
    participant OR as OpenRouter API
    participant SQL as SQLite

    S->>UI: Generate test (document, topic, count)
    UI->>QS: generate_quiz(request)
    QS->>QS: Retrieve chunks from SQLite
    QS->>LL: Generate MCQs (4 options, correct answer)
    LL->>OR: Chat completion
    OR-->>LL: Questions JSON
    LL-->>QS: Validated questions
    QS->>SQL: Save quiz + questions
    QS-->>UI: Return safe questions (no answers)
    
    S->>UI: Select answers + Submit
    UI->>QS: submit_attempt(attempt_id, answers)
    QS->>SQL: Retrieve correct answers
    QS->>QS: Deterministic grading (Python)
    QS->>SQL: Save attempt + answers
    QS-->>UI: Return score + explanations
    UI-->>S: Display results
```

### 3.5 Agent Orchestration Flow

```mermaid
sequenceDiagram
    participant S as Student
    participant UI as Streamlit UI
    participant AO as Agent Orchestrator
    participant LL as LLM Service
    participant OR as OpenRouter API
    participant TE as Tool Executor
    participant SQL as SQLite

    S->>UI: Natural language request
    UI->>AO: run(message)
    
    loop Up to 4 model rounds
        AO->>LL: messages + tools (tool_choice=auto)
        LL->>OR: Chat completion
        OR-->>LL: Response (text or tool_calls)
        LL-->>AO: Response
        
        alt Tool calls returned
            AO->>AO: Validate tool names + args
            loop For each tool call
                AO->>TE: execute(tool_name, args)
                TE->>SQL or CHROMA: Execute service operation
                CHROMA or SQL-->>TE: Result
                TE-->>AO: Tool result
                AO->>LL: Return tool result via tool_call_id
            end
        else Final text response
            AO->>SQL: Save assistant message
            AO-->>UI: Return response
        end
    end
    
    UI-->>S: Display response + Agent Activity
```

---

## 4. Database Schema

### 4.1 SQLite Tables

```mermaid
erDiagram
    DOCUMENTS ||--o{ CHAT_MESSAGES : contains
    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : contains
    DOCUMENTS ||--o{ QUIZZES : generates
    STUDY_PLANS ||--o{ STUDY_SESSIONS : contains
    QUIZZES ||--o{ QUIZ_QUESTIONS : has
    QUIZ_QUESTIONS ||--o{ QUIZ_ANSWERS : answered_by
    QUIZ_ATTEMPTS ||--o{ QUIZ_ANSWERS : contains
    
    DOCUMENTS {
        int id PK
        string filename
        string original_name
        string file_type
        string content_hash
        string storage_path
        string processing_status
        string indexing_status
        int char_count
        int indexed_chunks
        datetime uploaded_at
        datetime indexed_at
    }
    
    DOCUMENT_CHUNKS {
        int id PK
        int document_id FK
        int chunk_index
        string content
        int page_number
        string source_location
        datetime created_at
    }
    
    CHAT_MESSAGES {
        int id PK
        int document_id FK
        string conversation_id
        string role
        string content
        datetime created_at
    }
    
    STUDY_PLANS {
        int id PK
        date exam_date
        float daily_hours
        int daily_minutes
        string status
        datetime created_at
    }
    
    STUDY_SESSIONS {
        int id PK
        int study_plan_id FK
        string topic
        string description
        date scheduled_date
        int duration_minutes
        string priority
        string source_references
        boolean completed
        datetime completed_at
    }
    
    QUIZZES {
        int id PK
        string title
        int document_id FK
        string topic
        string status
        datetime generated_at
    }
    
    QUIZ_QUESTIONS {
        int id PK
        int quiz_id FK
        string question_text
        string option_a
        string option_b
        string option_c
        string option_d
        string correct_option
        string explanation
        string topic
        string source_references
    }
    
    QUIZ_ATTEMPTS {
        int id PK
        int quiz_id FK
        float score
        int total_questions
        datetime attempted_at
    }
    
    QUIZ_ANSWERS {
        int id PK
        int attempt_id FK
        int question_id FK
        string selected_option
        boolean is_correct
    }
```

### 4.2 ChromaDB Collection

**Collection name:** `lab2viva_documents`

**Distance metric:** Cosine similarity (`hnsw:space: cosine`)

**Vector metadata:**
- `document_id` (string)
- `chunk_index` (int)
- `page_number` (int, -1 if not applicable)
- `source_location` (string)

**Vector document:** The original extracted chunk text.

**Vector ID:** `chunk_{chunk_id}` (deterministic, derived from SQLite chunk ID).

---

## 5. Key Workflows

### 5.1 RAG Workflow

1. Student asks a question in AI Chat.
2. Agent calls `search_documents` tool.
3. RAG service embeds the question using FastEmbed.
4. ChromaDB returns top-k similar chunks with metadata.
5. Agent returns results to the LLM.
6. LLM generates a grounded answer with source citations.
7. Application displays citations from actual metadata.

### 5.2 Study Planner Workflow

1. Student provides exam date and daily hours.
2. Agent calls `extract_topics` (LLM analyzes document chunks).
3. Agent calls `create_study_plan` (Python builds deterministic schedule).
4. Plan and sessions are saved to SQLite.
5. Student views timetable and marks sessions complete.

### 5.3 Quiz Workflow

1. Student selects document scope, topic, and question count.
2. LLM generates validated MCQs from document chunks.
3. Quiz and questions saved to SQLite (answers hidden from student).
4. Student takes test and submits answers.
5. Python grades deterministically; results saved.
6. Student reviews correct answers and explanations.

### 5.4 Agent Orchestration Workflow

1. Student sends natural-language request.
2. Agent sends messages + tool schemas to LLM.
3. LLM returns `tool_calls` (or final text).
4. Agent validates tool names and arguments.
5. Agent executes tools sequentially (max 3 executions).
6. Tool results returned to LLM via `tool_call_id`.
7. LLM generates final response based on tool outputs.
8. Response saved to chat history.

---

## 6. Agent Tool Registry

| # | Tool | Service | Purpose |
|---|------|---------|---------|
| 1 | `search_documents` | rag_service | RAG retrieval with citations |
| 2 | `extract_topics` | planner_service | Topic extraction from documents |
| 3 | `create_study_plan` | planner_service | Study schedule generation |
| 4 | `generate_quiz` | quiz_service | Practice test generation |
| 5 | `grade_quiz` | quiz_service | Deterministic quiz grading |
| 6 | `get_progress` | progress_service | Progress statistics |
| 7 | `mark_task_complete` | planner_service | Mark session complete |

All tools are allowlisted. Unknown tool names, malformed JSON, and invalid arguments are rejected.

---

## 7. Design Decisions

| Decision | Rationale |
|----------|-----------|
| No LangChain/LangGraph/CrewAI | Custom agent is simpler and more explainable for a university viva |
| SQLite as source of truth | Serverless, no separate service, ACID transactions |
| ChromaDB as retrieval index only | Can be rebuilt from SQLite; separates concerns |
| FastEmbed (bge-small-en-v1.5) | Lightweight, no PyTorch, suitable for local deployment |
| Python for scheduling (not LLM) | Guarantees mathematical constraint satisfaction |
| Pydantic validation | Prevents malformed LLM output from crashing the app |
| Tool allowlisting | Prevents arbitrary function execution |
| No authentication | Local single-student project |

---

## 8. File Locations

| File | Purpose |
|------|---------|
| `app.py` | Streamlit application entry point |
| `lab2viva/config.py` | Configuration from environment variables |
| `lab2viva/database.py` | SQLite connection, schema, migrations |
| `lab2viva/schemas.py` | Pydantic validation schemas |
| `lab2viva/services/document_service.py` | Upload, extraction, chunking, storage |
| `lab2viva/services/rag_service.py` | ChromaDB indexing and retrieval |
| `lab2viva/services/llm_service.py` | OpenRouter LLM client |
| `lab2viva/services/planner_service.py` | Topic extraction and scheduling |
| `lab2viva/services/quiz_service.py` | Quiz generation, grading, persistence |
| `lab2viva/services/progress_service.py` | Progress statistics |
| `lab2viva/agent/orchestrator.py` | Central agent loop |
| `lab2viva/agent/tools.py` | Tool registry and executor |
| `lab2viva/ui/components.py` | Shared UI components |
| `data/uploads/` | Stored uploaded files |
| `data/chroma/` | ChromaDB vector storage |