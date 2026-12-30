# Lab2Viva — University Demonstration Guide

This guide walks you through demonstrating Lab2Viva during a university project viva or presentation. It covers launching the app, preparing sample content, and a recommended sequence for showing each major feature.

---

## Prerequisites Before the Demo

1. **Activate the virtual environment:**
   ```powershell
   .venv\Scripts\Activate.ps1
   ```

2. **Launch the application:**
   ```powershell
   streamlit run app.py
   ```

3. **Open the local URL** shown in the terminal (typically `http://localhost:8501`).

4. **Configure the API key (optional for core demo):**
   - Copy `.env.example` to `.env` and add an OpenRouter API key if you want to demonstrate LLM-powered features (chat, planner, quizzes, agent).
   - The application starts and runs without an API key; LLM features will show a helpful message instead.

---

## Recommended Sample Documents

Prepare 2–3 short academic documents before the demo:

**Sample 1 — Lab Manual (PDF or TXT):**
- Title: "Laboratory Manual — Database Systems"
- Content: Practical 1: Creating tables in SQL. Practical 2: Database normalization (1NF, 2NF, 3NF). Practical 3: Writing complex queries with JOINs and GROUP BY.

**Sample 2 — Lecture Notes (TXT):**
- Title: "Operating Systems — Process Management"
- Content: Difference between process and thread. Process states: new, ready, running, waiting, terminated. CPU scheduling algorithms: FCFS, SJF, Round Robin.

**Sample 3 — Study Notes (DOCX):**
- Title: "Computer Networks — Chapter 2"
- Content: OSI model layers. TCP vs UDP. IP addressing and subnetting.

---

## Demonstration Order (Recommended: 15–20 minutes)

### Step 1: Dashboard (2 minutes)

**What to show:**
- The landing page with welcome message and overview metrics.
- With no documents yet, metrics show zeros and empty states guide the student to upload documents.

**What to say:**
"This is the student's landing page. It shows preparation overview metrics — uploaded documents, study sessions, quiz attempts, and average score — all pulled from the local SQLite database."

---

### Step 2: Document Upload (3 minutes)

**What to show:**
1. Navigate to **Documents** from the sidebar.
2. Upload one or more sample documents (PDF, DOCX, TXT).
3. Observe processing feedback: character count, chunk count.
4. View the document list with filename, type, processing status, indexing status, character count, and chunk count.
5. Expand a document to view extracted chunks with page/line references.
6. Demonstrate deletion with confirmation.

**What to say:**
"Students upload their own study materials. The system extracts text page-by-page or paragraph-by-paragraph, chunks it with source metadata, and persists everything to SQLite. Duplicate files are detected via SHA-256 hashing."

---

### Step 3: Indexing / RAG Setup (2 minutes)

**What to show:**
1. Click **Index / Sync All Documents** on the Documents page.
2. Observe indexing status change from "pending" to "indexed" and chunk count populate.

**What to say:**
"Before the chatbot can answer questions, documents must be indexed into the ChromaDB vector store. This creates embeddings using FastEmbed for semantic search. The index can be rebuilt from SQLite at any time."

---

### Step 4: AI Chatbot with RAG (4 minutes)

**What to show:**
1. Navigate to **AI Chat**.
2. Ask a document-grounded question, e.g.:
   - "What are the three normal forms in database normalization?"
   - "Explain the difference between a process and a thread."
   - "What happens in Practical 3?"
3. Observe the grounded answer with inline source citations.
4. Expand the **Sources** section to see actual filenames, page numbers, and source excerpts.
5. Ask a question not covered by uploaded documents (e.g., "What is quantum computing?") and observe the assistant admitting insufficient information.
6. Show the **Agent Activity** expander to reveal which tool was used (search_documents).
7. Click **Clear Conversation** to reset.

**What to say:**
"The chatbot uses RAG — it retrieves relevant chunks from ChromaDB, feeds them to the LLM, and generates answers grounded in actual document content. Every factual claim is cited with real source metadata, never invented references."

---

### Step 5: AI Study Planner (3 minutes)

**What to show:**
1. Navigate to **Study Planner**.
2. Select an exam date (e.g., 7 days from now) and daily study hours (e.g., 2 hours).
3. Click **Generate Study Plan**.
4. Observe topic extraction results and the generated timetable grouped by date.
5. View sessions with topic, priority, duration, and source references.
6. Mark a session as completed and watch the completion percentage update.
7. Show **Previous Plans** to demonstrate historical plan preservation.

**What to say:**
"The LLM extracts topics from uploaded documents, but Python builds the actual timetable — enforcing daily time limits, excluding the exam date, and splitting long topics across days. The schedule is saved to SQLite and persists across application restarts."

---

### Step 6: Practice Tests (4 minutes)

**What to show:**
1. Navigate to **Practice Tests**.
2. Select a document (or all documents), optionally enter a topic (e.g., "Chapter 2"), and choose the number of questions (default 5).
3. Click **Generate Test**.
4. Observe the generated questions with four answer options A–D (correct answers hidden).
5. Select answers and click **Submit Test**.
6. Review results: total questions, correct/incorrect count, percentage score, and per-question review with correct answers, explanations, and source references.
7. View **Previous Attempts** to see saved quiz history.

**What to say:**
"Practice tests are generated from actual uploaded document content — not generic questions. Correct answers are hidden until after submission. Grading is deterministic Python code comparing selections against stored answer keys."

---

### Step 7: Central AI Agent (4 minutes)

**What to show:**
1. Navigate to **AI Chat** (the agent lives here).
2. Demonstrate a multi-step request, e.g.:
   - "My viva is in 7 days and I can study 2 hours daily. Make my schedule."
   - The agent should call `extract_topics` then `create_study_plan`.
3. Show the **Agent Activity** expander revealing each tool executed and its status.
4. Try a document question: "Explain practical 3." — observe `search_documents` being called.
5. Try a progress question: "What topics am I weak in?" — observe `get_progress`.
6. Try marking a session complete: "Mark session 1 as completed." — observe `mark_task_complete`.

**What to say:**
"This is the central agent — it understands natural language, selects tools from a registered allowlist, executes them, observes results, and generates responses based on actual tool outputs. It's genuine tool calling, not keyword matching."

---

### Step 8: Progress Dashboard (2 minutes)

**What to show:**
1. Navigate to **Progress**.
2. View study progress: total/completed/remaining sessions and completion percentage.
3. View quiz performance: attempts, average score, best score.
4. View quiz score history chart (line chart of scores over time).
5. View topic-wise performance and weak topics.
6. View pending study sessions.

**What to say:**
"The Progress page shows real statistics from SQLite — session completion, quiz averages, score history, topic-wise accuracy, and weak topic identification based on actual quiz answer data."

---

## Expected Results Summary

| Feature | Expected Demo Result |
|---------|---------------------|
| Dashboard | Shows metrics from actual SQLite records; empty states when no data |
| Document upload | File processed, chunks extracted, metadata displayed |
| Indexing | Status changes to "indexed", chunk count populates |
| AI Chat | Grounded answer with real source citations; admits when info is missing |
| Study Planner | Timetable generated within daily limits; sessions markable as complete |
| Practice Tests | MCQs from documents; answers hidden until submit; score and explanations shown |
| Central Agent | Tool calls visible in Agent Activity; multi-step workflows work |
| Progress | Real statistics, score history chart, weak topics identified |

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Streamlit won't start | Ensure virtual environment is activated and dependencies installed |
| LLM features show "API key not configured" | Add OPENROUTER_API_KEY to `.env` |
| No chunks found in chat | Index documents first on the Documents page |
| Application errors | Check terminal output; all errors are displayed in the UI |
| ChromaDB index missing | Re-index all documents from the Documents page |

---

## Files to Reference During Demo

- `app.py` — Main application entry point
- `lab2viva/agent/orchestrator.py` — Central agent logic
- `lab2viva/agent/tools.py` — Seven registered tools
- `lab2viva/services/` — All business logic services
- `data/uploads/` — Stored uploaded files
- `data/chroma/` — Vector database storage