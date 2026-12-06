# BankAssist — Multilingual AI Banking Voice Assistant

A full-stack conversational RAG system for Indian banking queries. Supports **10 Indian languages** with voice input, ASR, translation, retrieval-augmented generation, hallucination guarding, and TTS output.

## Architecture

```
frontend/                  ← Streamlit UI (multipage)
  ├── pages/Chat.py        — Voice/text input, full pipeline, live mic
  ├── pages/Analytics.py   — Performance metrics & database logs
  ├── pages/Documents.py   — RBI document registry browser & upload
  ├── pages/History.py     — Past session summaries
  └── pages/Settings.py    — App configuration

app/                       ← FastAPI backend
  ├── api/routes/          — REST endpoints (chat, upload, reindex, session, health)
  ├── retrieval/           — Hybrid retriever (BM25 + vector), query rewriter
  ├── llm/                 — Qwen3-4B (local) / RemoteLLM (OpenRouter), hallucination guard
  ├── embeddings/          — BGE-M3 embedding model
  ├── reranker/            — BGE reranker
  ├── conversation/        — Session manager, conversation graph
  ├── memory/              — Short-term, long-term (ChromaDB), entity & topic tracking
  ├── parser/              — PDF parsing & table extraction
  └── chunking/            — Document chunking strategies

indic_assistant/           ← Standalone Indic AI modules
  ├── speech/              — STT (IndicWhisper), VAD, speech formatter (10 languages)
  ├── translation/         — IndicTrans2 (Google/MyMemory fallback)
  └── tts/                 — IndicParler-TTS engine
```

## Features

- **10 languages**: Hindi, Tamil, Telugu, Kannada, Malayalam, Marathi, Gujarati, Bengali, Punjabi, English
- **3 input modes**: Text Input, Voice File Upload, Live Microphone (WebRTC + VAD)
- **RAG pipeline**: Query rewrite → hybrid retrieval → rerank → evidence extraction → answer generation → hallucination guard
- **Speech formatter**: Deterministic language-aware formatting for natural TTS output (numbers, ordinals, currency, dates, abbreviations, URLs)
- **Session management**: Active session tracking with TTL cleanup, auto-summarization on close, long-term memory (ChromaDB)
- **Citations**: Retrieved chunks displayed with page numbers, sections, source URLs, and snippets

## Setup

### Prerequisites

- Python 3.12+
- CUDA-capable GPU recommended (tested on RTX 3050 6GB)
- [uv](https://docs.astral.sh/uv/) (fast Python package manager)

### 1. Clone & environment

```powershell
git clone <repo-url> BankAssist
cd BankAssist
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
uv pip install -r requirements_rag.txt
```

### 3. Configuration

Copy the example config and edit as needed:

```powershell
copy config\config.yaml config\config.yaml.local
```

Key settings in `config/config.yaml`:
- `models.llm.mode`: `"local"` (Qwen3-4B on GPU) or `"remote"` (OpenRouter API)
- `models.llm.remote.api_key`: Your OpenRouter API key (if using remote mode)
- `retrieval.query_rewrite.enabled`: `true` for pronoun resolution

### 4. Run the backend

```powershell
uvicorn main:app --reload --port 8000
```

The API will be available at `http://localhost:8000/docs`.

### 5. Run the frontend (separate terminal)

```powershell
streamlit run frontend/app.py
```

Open the URL shown in the terminal (default `http://localhost:8501`).

### 6. Index your banking documents

The RBI corpus and generated indexes are stored locally. On a fresh checkout,
upload your own PDFs through the Documents page to enable document-grounded
answers. For URL-based ingestion, create the local `bank_data/links.json`
with a `documents` array. Each entry can specify `url`, `title`, and
`category`. Run reindexing from the app after adding the links.

## Usage

1. Select your language in the sidebar.
2. Choose an input mode:
   - **Text Input**: Type your query in your language or English.
   - **Voice File Upload**: Upload a WAV/MP3 file.
   - **Live Microphone**: Click Start Mic → play button in the WebRTC frame → speak.
3. The pipeline transcribes, translates to English, queries the RAG, translates the answer back, and speaks it.
4. Citations and confidence scores are shown below the response.

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/chat` | Chat query (sync or stream) |
| POST | `/api/v1/upload` | Upload a PDF document |
| POST | `/api/v1/reindex` | Reindex documents |
| POST | `/api/v1/session/{id}/close` | Close & summarize session |
| GET | `/api/v1/sessions/{user_id}` | Past session summaries |
| GET | `/api/v1/health` | Health check |

## Project Structure

```
BankAssist/
├── app/                    # FastAPI backend
├── frontend/               # Streamlit UI
├── indic_assistant/        # ML modules (STT, TTS, translation, speech formatter)
├── config/
│   └── config.yaml         # Application configuration
├── data/                   # Runtime data (gitignored)
│   ├── chromadb/           # Vector database (rebuilt on ingestion)
│   └── *.db                # SQLite databases (rebuilt on ingestion)
├── main.py                 # Backend entry point
└── frontend/app.py         # Frontend entry point
```

## Tech Stack

- **Backend**: FastAPI, ChromaDB, Qwen3-4B, BGE-M3, BGE-reranker
- **Frontend**: Streamlit, WebRTC (streamlit-webrtc), VAD (silero)
- **ML**: IndicWhisper (STT), IndicTrans2 (translation), IndicParler-TTS, FlagEmbedding
- **LLM**: Qwen3-4B (local 4-bit quantized) or OpenRouter API (remote)
