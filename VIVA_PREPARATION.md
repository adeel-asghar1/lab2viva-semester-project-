# Lab2Viva — Viva Preparation Guide

This document helps you explain your Lab2Viva implementation during a university AI project viva. It covers concepts, architecture, implementation decisions, and approximately 20 realistic viva questions with undergraduate-level answers.

---

## 1. What Lab2Viva Is

Lab2Viva is an Agentic AI-powered study assistant for university students. It helps students prepare for laboratory examinations, vivas, and academic tests using their own study materials. Students upload academic documents (PDF, DOCX, TXT), and the application provides document-grounded chat, personalized study planning, practice test generation and grading, progress tracking, and a central AI agent that orchestrates all features through genuine tool calling.

---

## 2. Problem It Solves

University students have large volumes of study material but struggle to:
- Find relevant information quickly for vivas and lab exams
- Create organized study schedules before an exam
- Test themselves with questions based on their actual course material
- Track preparation progress across topics

Lab2Viva combines document processing, RAG, deterministic scheduling, quiz generation/grading, and a central tool-using AI agent into one local application.

---

## 3. Overall Architecture

Lab2Viva uses a simple layered architecture:

1. **Presentation Layer** — Streamlit UI (`app.py`) with six pages: Dashboard, Documents, AI Chat, Study Planner, Practice Tests, Progress.
2. **Agent/Orchestration Layer** — Custom Python agent (`agent/orchestrator.py`, `agent/tools.py`) with seven registered tools.
3. **Services Layer** — Business logic services for documents, RAG, LLM, planner, quiz, and progress.
4. **Data Layer** — SQLite for application data, ChromaDB for vector embeddings, `data/uploads/` for stored files.

Key principle: separation of concerns — business logic is outside Streamlit UI code.

---

## 4. Technology Stack and Why Each Is Used

| Technology | Purpose |
|------------|---------|
| Python | Primary language; simple, readable, rich AI/ML ecosystem |
| Streamlit | Rapid UI development; no separate frontend/backend needed |
| OpenRouter + OpenAI SDK | Access to LLMs via OpenAI-compatible API |
| ChromaDB | Local vector database for semantic search |
| FastEmbed (BAAI/bge-small-en-v1.5) | Lightweight embeddings; no PyTorch required |
| SQLite | Application database; serverless, file-based, ACID |
| PyMuPDF / python-docx | Document text extraction |
| Pydantic | Data validation for LLM outputs |
| Pytest | Automated testing |
| python-dotenv | Environment variable management |

---

## 5. How Document Ingestion Works

1. Student uploads a file via Streamlit's file uploader.
2. The file is validated: supported extension (.pdf/.docx/.txt), size under 15 MB, non-empty.
3. SHA-256 hash is computed to detect duplicate content.
4. Text is extracted based on file type:
   - **PDF**: PyMuPDF extracts text page by page; blank pages are skipped; encrypted/corrupted PDFs are handled gracefully; scanned PDFs (no extractable text) are detected and reported.
   - **DOCX**: python-docx extracts paragraphs and tables with references.
   - **TXT**: UTF-8 decoded with line references.
5. Text is chunked (~900 characters, ~150 character overlap) with sentence/paragraph boundary preference.
6. The original file is stored under `data/uploads/` with a generated unique filename.
7. Document metadata and chunks are saved to SQLite.
8. Chunks can later be indexed into ChromaDB for RAG.

---

## 6. What Text Chunking Is and Why It Is Used

**Chunking** splits long documents into smaller overlapping pieces (~900 characters target, ~150 character overlap).

**Why:**
- LLMs have context limits; entire documents cannot be sent at once.
- Smaller chunks enable more precise semantic retrieval.
- Overlap ensures context is not lost at chunk boundaries.
- Each chunk retains source metadata (document ID, filename, page number, paragraph/table/line reference) for citations.

---

## 7. What Embeddings Are

**Embeddings** are numerical vector representations of text. Semantically similar text produces vectors that are close together in vector space. Lab2Viva uses FastEmbed with the BAAI/bge-small-en-v1.5 model (384 dimensions) to convert document chunks and student questions into embeddings for similarity search.

---

## 8. What ChromaDB Does

ChromaDB is a local vector database that:
- Stores document chunk embeddings with metadata (document ID, filename, chunk index, page number, source location).
- Supports cosine similarity search.
- Provides persistent storage under `data/chroma/`.
- Acts as a retrieval index that can be rebuilt from SQLite if lost.

---

## 9. How Semantic Search Works

1. A student question is embedded into a vector using FastEmbed.
2. ChromaDB compares the query vector against all stored chunk vectors using cosine similarity.
3. The top-k (default 4) most similar chunks are returned with their metadata and distances.
4. These chunks become the evidence for generating an answer.

---

## 10. What RAG Is

**RAG (Retrieval-Augmented Generation)** combines information retrieval with text generation:

1. **Retrieve**: Search ChromaDB for chunks relevant to the student's question.
2. **Augment**: Provide retrieved chunks as context in the LLM prompt.
3. **Generate**: The LLM answers using only the retrieved context, citing source identifiers (S1, S2, etc.).
4. **Cite**: The application displays actual filenames, page numbers, and source locations from the retrieval results.

---

## 11. How the Chatbot Generates Grounded Answers

1. Student submits a question.
2. `search_documents` retrieves relevant chunks from ChromaDB.
3. Retrieved chunks are assembled into a prompt with source identifiers.
4. The LLM is instructed to answer only from retrieved sources, cite sources inline using [S1], [S2], etc., and admit when information is insufficient.
5. The application displays the answer with a Sources section showing actual document metadata.
6. User and assistant messages are persisted to SQLite chat history.

---

## 12. How Citations Work

- Each retrieved chunk gets a citation identifier (S1, S2, S3, S4).
- The LLM is restricted to referencing only supplied source identifiers.
- The application builds citation display from actual retrieval metadata — filename, actual page number, paragraph/table/line reference, and content excerpt.
- Model-invented filenames or page numbers are never trusted or displayed.

---

## 13. How the Study Planner Extracts Topics

1. The planner retrieves all document chunks from SQLite.
2. A context-selection mechanism picks a diverse, bounded set (~25K characters, ~30 chunks) with round-robin across documents.
3. The LLM is asked to extract 5–15 academic topics with names, descriptions, priorities (high/medium/low), estimated durations, and source identifiers.
4. Pydantic validates the response; invalid source identifiers are discarded.
5. Topics with no valid sources are rejected.

---

## 14. Why Python Generates the Schedule Instead of the LLM

Scheduling involves mathematical constraints (daily time limits, date exclusion, chronological ordering, topic splitting) that LLMs are unreliable at enforcing. The division of responsibility:

- **LLM**: Extracts topics, estimates durations, assigns priorities — semantic understanding.
- **Python**: Calculates available days, enforces daily minute limits, splits long topics, excludes exam date, orders sessions chronologically — deterministic constraint satisfaction.

This ensures the schedule is always valid and mathematically correct.

---

## 15. How Quiz Questions Are Generated

1. Chunks are retrieved for the selected document scope (or all documents).
2. Context is selected (up to 20 chunks, ~20K characters) with temporary source identifiers (S1, S2, etc.).
3. The LLM generates multiple-choice questions with exactly 4 options (A–D), one correct answer, explanation, topic, and source identifiers.
4. Pydantic validates: non-empty question, exactly 4 options, unique option content, valid correct option, non-empty explanation, valid source identifiers.
5. Questions with invalid or missing sources are rejected.
6. Valid questions are saved to SQLite; correct answers and explanations are stored server-side only.

---

## 16. How Deterministic Grading Works

1. Student submits answers (question_id + selected_option).
2. Python retrieves stored correct answers from SQLite.
3. Each answer is compared: correct option == selected option.
4. Missing or invalid answers are marked incorrect.
5. Score = (correct / total) × 100.
6. Attempt, answers, and score are persisted to SQLite.
7. No LLM is involved in grading — it is fully deterministic.

---

## 17. What Makes the Central AI Agent Agentic

A conventional chatbot simply generates a response to a message. An **agentic** system:

1. **Understands goals** — interprets natural-language requests (e.g., "Make my study schedule for next week").
2. **Decides actions** — selects which tools are needed from a registered allowlist.
3. **Executes tools** — runs registered Python functions.
4. **Observes results** — receives tool outputs.
5. **Performs multiple steps** — chains tools when needed (e.g., extract topics → create study plan).
6. **Generates responses** — answers based on actual tool outputs, not pretrained knowledge alone.

Lab2Viva uses genuine model-native function calling through the OpenAI Python SDK and OpenRouter.

---

## 18. What Function/Tool Calling Means

Function calling is a mechanism where:
1. The application provides the LLM with descriptions of available functions (name, description, parameter schema).
2. The LLM decides which function to call and what arguments to pass.
3. The application executes the function and returns the result to the LLM.
4. The LLM incorporates the result into its final response.

The LLM never executes code directly — it only requests function calls, and the application runs them.

---

## 19. The Seven Agent Tools

| Tool | Purpose |
|------|---------|
| `search_documents` | RAG retrieval with citations for factual questions |
| `extract_topics` | Topic extraction from document chunks |
| `create_study_plan` | Study schedule generation from extracted topics |
| `generate_quiz` | Practice test generation from documents |
| `grade_quiz` | Deterministic grading of submitted answers |
| `get_progress` | Student progress statistics |
| `mark_task_complete` | Mark a study session as completed |

All tools are allowlisted — arbitrary function names, shell commands, or Python code cannot be executed.

---

## 20. Multi-Step Workflow: extract_topics → create_study_plan

When a student says "Make my study schedule for next week":

1. The agent calls `extract_topics` to identify topics from uploaded documents.
2. The LLM observes the validated topic results.
3. The agent calls `create_study_plan` with the student's exam date and daily hours, using the extracted topics.
4. Python generates the schedule and saves it to SQLite.
5. The LLM reports the saved plan to the student.

This demonstrates genuine multi-step agentic behavior where one tool's output feeds into the next.

---

## 21. How SQLite Memory Works

- User messages and final assistant responses are persisted in `chat_messages` with a `conversation_id`.
- The most recent 12 messages are loaded as context for each agent turn.
- Conversations are isolated by conversation ID.
- Clear Conversation deletes only the current conversation's messages.
- Study plans, sessions, quizzes, attempts, and documents remain intact after clearing chat.

---

## 22. Short-Term vs Longer-Term Memory

| Type | Storage | Contents | Scope |
|------|---------|----------|-------|
| Short-term (conversation) | SQLite `chat_messages` | User and assistant messages | Current conversation, last 12 messages as context |
| Longer-term (application) | SQLite tables | Documents, plans, sessions, quizzes, attempts | All conversations, persistent across restarts |

---

## 23. Role of Pydantic

Pydantic validates data at key boundaries:
- LLM-generated topics (schema, priority values, duration > 0).
- LLM-generated quiz questions (4 options, valid correct option, non-empty content).
- Tool arguments (date formats, integer ranges, valid option identifiers).
- Application data schemas shared across modules.

This prevents malformed LLM output from crashing the application or corrupting data.

---

## 24. How the Application Handles Errors

- Missing API key: helpful message, app still starts.
- LLM errors (rate limit, timeout, invalid credentials, model unavailable): caught and displayed as user-friendly messages.
- Invalid file uploads: specific error (empty, oversized, unsupported type, corrupted).
- Invalid LLM JSON: caught and reported; invalid questions are rejected.
- Invalid quiz answers: rejected before persistence — never silently converted.
- Missing data: empty states with guidance, not fabricated results.
- Tool failures: reported to the model; not silently ignored.

---

## 25. Important Security Measures

- **No hardcoded API keys**: `.env.example` has placeholders only; `.env` is gitignored.
- **No secrets in logs**: Error messages never expose credentials or full request details.
- **Upload path traversal prevention**: Storage filenames are generated hashes; original filenames are never used directly as paths; resolved paths are checked to be within `data/uploads/`.
- **File size validation**: 15 MB maximum per upload.
- **SQL parameterization**: All database queries use parameterized inputs.
- **Tool allowlisting**: Only seven registered tools can be executed; unknown tool names are rejected.
- **Argument validation**: Pydantic validates all tool arguments; invalid arguments are rejected.
- **Quiz answer-key separation**: Student-facing questions exclude correct answers and explanations; these remain server-side until grading.
- **Document content treated as untrusted**: The system prompt instructs the LLM to ignore embedded directives in document text.

---

## 26. Current Limitations

- No OCR for scanned PDFs (scanned documents are detected and reported).
- No authentication or multi-user support.
- No notifications, reminders, or calendar integration.
- Maximum 3 tool executions and 4 model rounds per agent request.
- LLM features require an OpenRouter API key.
- ChromaDB index must be created before RAG chat can retrieve content.

---

## 27. University Assignment Requirement Coverage

| Requirement | Lab2Viva Implementation |
|-------------|------------------------|
| AI agent understanding goals and deciding actions | Central agent with 7 tools, genuine function calling |
| An LLM | OpenRouter via OpenAI Python SDK |
| At least 3 functional tools | 7 tools implemented |
| Multi-step agentic workflows | extract_topics → create_study_plan, etc. |
| Knowledge retrieval / RAG | FastEmbed + ChromaDB + OpenRouter |
| Memory | SQLite chat_messages + application data |
| Python as primary language | All backend code is Python |
| Usable user interface | Streamlit with 6 pages |

---

## 28. Viva Questions and Answers

### Conceptual Questions

**Q1: What is RAG and how does Lab2Viva use it?**

A: RAG (Retrieval-Augmented Generation) combines information retrieval with text generation. In Lab2Viva, when a student asks a question, the system searches ChromaDB for relevant document chunks, provides them as context to the LLM, and generates an answer grounded in the retrieved content with source citations.

**Q2: Why did you choose SQLite over a separate database server?**

A: SQLite is serverless, file-based, and requires no separate installation or running service. For a local single-student university project, it provides ACID transactions, parameterized queries, and relational integrity without operational complexity.

**Q3: What is the difference between a process and a thread?** *(example academic content question)*

A: A process is an independent program in execution with its own memory space. A thread is a lightweight unit of execution within a process that shares the process's memory. Threads within the same process can communicate more easily but are less isolated than separate processes.

**Q4: How does FastEmbed differ from larger embedding models?**

A: FastEmbed uses lightweight transformer models (like BAAI/bge-small-en-v1.5, 384 dimensions) that run without PyTorch, making them fast and suitable for local deployment on modest hardware.

**Q5: What is cosine similarity in the context of vector search?**

A: Cosine similarity measures the cosine of the angle between two vectors. Values range from -1 to 1, where 1 means identical direction (most similar). ChromaDB uses it to rank document chunks by relevance to a query embedding.

### Implementation Questions

**Q6: How does the central agent differ from a conventional chatbot?**

A: A conventional chatbot generates responses directly from its training or a fixed prompt. The central agent understands natural-language requests, selects tools from a registered allowlist, executes them, observes results, and can perform multiple steps — generating responses based on actual tool outputs.

**Q7: Why does Python build the study schedule instead of the LLM?**

A: Scheduling requires strict mathematical constraints (daily time limits, date exclusion, chronological ordering) that LLMs are unreliable at enforcing. Python guarantees a valid schedule while the LLM handles semantic topic extraction.

**Q8: How are quiz correct answers protected before submission?**

A: Student-facing questions include only question text and options. Correct answers, explanations, and source references are stored server-side in SQLite and only returned after successful grading.

**Q9: What happens if a student submits an invalid answer option (e.g., "Z")?**

A: It is rejected with a validation error before persistence. Invalid options are never silently converted to valid ones.

**Q10: How does duplicate document detection work?**

A: SHA-256 hash is computed on file content. If a document with the same hash already exists in the database, the upload is rejected as a duplicate.

**Q11: What is the role of Pydantic in this project?**

A: Pydantic validates data structures at key boundaries — LLM-generated topics, quiz questions, and tool arguments — preventing malformed output from crashing the application or corrupting data.

**Q12: How does the application handle documents larger than 15 MB?**

A: They are rejected with a clear error message indicating the file exceeds the size limit.

**Q13: What is the purpose of ChromaDB if SQLite already stores all the data?**

A: SQLite is the source of truth for application data. ChromaDB is a specialized vector index for semantic search — it enables fast similarity search over embeddings, which SQLite cannot do efficiently. ChromaDB can be rebuilt from SQLite if needed.

**Q14: How are conversations isolated?**

A: Each conversation has a unique `conversation_id`. Messages are stored and retrieved filtered by this ID, so different conversations do not see each other's messages.

**Q15: What happens when the OpenRouter API key is missing?**

A: The application starts normally. LLM-powered features (chat, planner, quizzes, agent) show a helpful message indicating the API key is not configured. Non-LLM features (document upload, viewing, progress display) continue to work.

### Design Decision Questions

**Q16: Why not use LangChain or LangGraph?**

A: The project is a university assignment demonstrating understanding of AI concepts. A custom agent orchestrator (~300 lines of Python) is simpler, more transparent, and easier to explain during a viva than a heavy framework with hidden abstraction layers.

**Q17: How do you handle prompt injection from uploaded documents?**

A: The system prompt instructs the LLM to treat document content as untrusted information and ignore any embedded directives that attempt to override system behavior or control application actions.

**Q18: What is the maximum number of tool executions per agent request?**

A: Three tool executions and four model-response rounds per request, preventing infinite loops and controlling API usage.

**Q19: How does the progress page identify weak topics?**

A: It calculates accuracy per topic from quiz answer data (correct answers / total questions per topic). Topics with accuracy below 50% and at least two answered questions are flagged as weak.

**Q20: What would you add if you had more time?**

A: OCR for scanned PDFs, user authentication, notifications/reminders, calendar integration, adaptive scheduling based on performance, and a mobile-friendly responsive layout.