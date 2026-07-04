# BankAssist — System Architecture

## Overview

BankAssist is a **multilingual voice-enabled banking assistant** with two independently deployable subsystems:

| Subsystem | Stack | Purpose | Port |
|-----------|-------|---------|------|
| **Voice Assistant** (`indic_assistant/`) | Python CLI + Streamlit UI | Multilingual speech I/O pipeline | 8501 |
| **RAG Backend** (`app/`) | FastAPI + LangGraph + ChromaDB | Document retrieval + LLM generation | 8000 |

---

## High-Level Architecture

```mermaid
flowchart TB
    subgraph User["User"]
        MIC["🎤 Microphone"]
        UI["🖥️ Streamlit UI"]
    end

    subgraph VA["Voice Assistant (indic_assistant/)"]
        VAD["VADManager<br/>Silero VAD"]
        STT["SpeechToText<br/>IndicWhisper (Hindi / 14 langs)"]
        TRANS["Translator<br/>Google Translate"]
        TTS["TTSEngine<br/>IndicParler TTS"]
        AUDIO["AudioPlayer<br/>PyAudio Playback"]
    end

    subgraph RAG["RAG Backend (app/)"]
        API["FastAPI Gateway<br/>port 8000"]
        ING["Ingestion Pipeline<br/>PDF → Parse → Chunk → Embed"]
        RET["Retrieval Pipeline<br/>7-stage Hybrid RAG"]
        LLM["Qwen3-4B<br/>+ LoRA + 4-bit"]
        VAL["Validation<br/>Hallucination Guard<br/>Confidence Scorer"]
        MEM["Memory Manager<br/>Short-term + Long-term"]
    end

    subgraph Storage["Persistent Storage"]
        CHROMA["ChromaDB<br/>Vector Store"]
        SQLITE["SQLite<br/>Registry + Cache + Logs"]
        PDFS["PDF Cache<br/>bank_data/"]
    end

    MIC --> VAD
    VAD --> STT
    STT --> TRANS
    TRANS -->|English query| API
    API --> RET
    RET --> LLM
    LLM --> VAL
    VAL --> MEM
    MEM --> API
    API -->|English answer| TRANS
    TRANS -->|Hindi answer| TTS
    TTS --> AUDIO
    AUDIO --> UI

    ING --> CHROMA
    ING --> SQLITE
    RET --> CHROMA
    RET --> SQLITE

    UI -->|config| VA
    UI -->|chat| API
```

---

## Data Flow — Voice Assistant

```mermaid
sequenceDiagram
    participant User
    participant Mic as MicrophoneStream
    participant VAD as VADManager
    participant STT as SpeechToText
    participant TR as Translator
    participant RAG as RAG Backend
    participant TTS as TTS Engine
    participant SP as Speaker

    User->>Mic: speaks in Hindi
    Mic->>VAD: 16kHz PCM16 chunks
    Note over VAD: Silero VAD, frame=512, threshold=0.3
    VAD-->>VAD: accumulates speech
    Note over VAD: 0.8s silence → segment ready
    VAD->>STT: numpy array (16kHz float32 mono)
    Note over STT: IndicWhisper (parthiv11/indic_whisper_nodcil)
    STT-->>STT: ~58s CPU inference (num_beams=5)
    STT->>TR: Hindi text
    Note over TR: Google Translate
    TR->>RAG: English query
    RAG-->>TR: English answer
    TR->>TTS: Hindi answer
    Note over TTS: IndicParler TTS (ai4bharat/indic-parler-tts)
    TTS->>SP: streaming audio chunks
    SP->>User: plays response
```

---

## Component Breakdown

### 1. Voice Assistant (`indic_assistant/`)

| Component | File | Technology | Key Details |
|-----------|------|-----------|-------------|
| `MicrophoneStream` | `speech/microphone.py` | PyAudio | 16kHz, int16, callback → queue |
| `VADManager` | `speech/vad.py` | Silero VAD | frame=512, threshold=0.3, 0.8s silence timeout |
| `SpeechToText` | `speech/stt.py` | IndicWhisper (HuggingFace) | `parthiv11/indic_whisper_nodcil`, 14 Indian langs, CPU |
| `RealtimeSTTProcessor` | `speech/realtime_stt.py` | Custom | VAD + STT in daemon thread, barge-in detection |
| `Translator` | `translation/translator.py` | Google Translate | ISO 639-1 codes (hi, ta, te, kn, ml, mr, gu, bn, pa) |
| `TTSEngine` | `tts/engine.py` | IndicParler | `ai4bharat/indic-parler-tts`, GPU |
| `AudioPlayer` | `utils/audio.py` | PyAudio | Async playback queue, barge-in support |
| `LLMClient` | `llm/client.py` | Multi-provider | Gemini / OpenAI / Ollama / local Qwen3-1.7B |
| `DatabaseManager` | `storage/db.py` | SQLite | Sessions + interactions logging |
| `Config` | `utils/config.py` | Env vars (`python-dotenv`) | STT_DEVICE, TTS_DEVICE, RAG_API_URL, etc. |

### 2. RAG Backend (`app/`)

| Layer | Component | Technology | Purpose |
|-------|-----------|-----------|---------|
| **API** | FastAPI routes | FastAPI + SSE | `/chat`, `/upload`, `/reindex`, `/health`, `/session/{id}/close` |
| **Ingestion** | `ingestion/pipeline.py` | Async | Drive / URL → PDF → chunks → ChromaDB |
| **Parsing** | `parser/pdf_parser.py` | PyMuPDF + pdfplumber | Text + tables + metadata extraction |
| **Chunking** | `chunking/orchestrator.py` | Custom | Structure-boundary + parent-child + table chunking |
| **Embeddings** | `embeddings/bge_embedder.py` | BGE-M3 | 1024-dim, SQLite cache |
| **Vector DB** | `vectordb/chroma_store.py` | ChromaDB | CRUD + collection management |
| **Retrieval** | `retriever/pipeline.py` | Hybrid (7 stages) | Dense + BM25 → RRF → rerank → compress → expand |
| **Reranker** | `reranker/bge_reranker.py` | BAAI/bge-reranker-large | Cross-encoder reranking |
| **LLM** | `llm/qwen3_loader.py` | Qwen3-4B + LoRA + 4-bit | 2-stage: evidence extraction → answer generation |
| **Validation** | `llm/hallucination_guard.py` | Custom | Post-generation fact-checking |
| **Confidence** | `evaluation/confidence_scorer.py` | 3-axis weighted | Evidence coverage × citation quality × semantic similarity |
| **Memory** | `memory/manager.py` | Short-term + ChromaDB | Entity + topic tracking |
| **Graph** | `conversation/graph.py` | LangGraph | 8-node StateGraph orchestration |

### 3. RAG Retrieval Pipeline (7 Stages)

```mermaid
flowchart LR
    Q[User Query] --> RW[1. QueryRewriter<br/>Coreference Resolution]
    RW --> MQ[2. MultiQueryGenerator<br/>3 variants]
    MQ --> HR[3. HybridRetriever<br/>Dense + BM25 → RRF]
    HR --> MF[4. MetadataFilter<br/>Document type pre-filter]
    MF --> RR[5. BGEReranker<br/>Cross-encoder]
    RR --> CC[6. ContextualCompressor<br/>Deduplication]
    CC --> PE[7. ParentExpander<br/>Parent context]
    PE --> EV[Evidence Check]
```

---

## Configuration

### Environment Variables (`.env`)

| Variable | Default | Purpose |
|----------|---------|---------|
| `STT_MODEL` | `parthiv11/indic_whisper_nodcil` | Whisper model ID |
| `STT_DEVICE` | `cpu` | STT inference device |
| `TTS_DEVICE` | `cuda` | TTS inference device |
| `VAD_THRESHOLD` | `0.3` | Silence threshold |
| `HUGGINGFACE_TOKEN` | — | For gated models |
| `RAG_ENABLED` | `false` | Enable RAG integration |
| `RAG_INTEGRATION_MODE` | `api` | `api` or `python` |
| `RAG_API_URL` | `http://localhost:8000/api/v1` | FastAPI endpoint |

### RAG Settings (`config/config.yaml` + pydantic-settings)

Key knobs: embedding model, reranker model, LLM (local/remote), chunk sizes, retrieval top-K, confidence thresholds, rate limits, session TTL.

---

## Supported Languages

| Code | Language | STT | Translation |
|------|----------|-----|-------------|
| `hi` | Hindi | ✅ IndicWhisper | ✅ Google/MyMemory |
| `ta` | Tamil | ✅ IndicWhisper | ✅ |
| `te` | Telugu | ✅ IndicWhisper | ✅ |
| `kn` | Kannada | ✅ IndicWhisper | ✅ |
| `ml` | Malayalam | ✅ IndicWhisper | ✅ |
| `mr` | Marathi | ✅ IndicWhisper | ✅ |
| `gu` | Gujarati | ✅ IndicWhisper | ✅ |
| `bn` | Bengali | ✅ IndicWhisper | ✅ |
| `pa` | Punjabi | ✅ IndicWhisper | ✅ |
| `ur` | Urdu | ✅ IndicWhisper tokenizer | — |
| `as` | Assamese | ✅ IndicWhisper tokenizer | — |
| `ne` | Nepali | ✅ IndicWhisper tokenizer | — |
| `sd` | Sindhi | ✅ IndicWhisper tokenizer | — |
| `sa` | Sanskrit | ✅ IndicWhisper tokenizer | — |
| `en` | English | ⚠️ (not fine-tuned) | N/A |

---

## Entry Points

```bash
# RAG Backend (FastAPI)
uvicorn main:app --reload --port 8000

# Voice UI (Streamlit)
streamlit run app.py

# Voice CLI
python -m indic_assistant.main

# Benchmark
python benchmark_stt_translation.py --mic --language hi
python benchmark_stt_translation.py --dir test_audio --language ta
```

---

## Data Flow — Voice → RAG → Voice (Complete Turn)

```
User speaks (Hindi)
  → VAD captures segment (~1-5s)
  → IndicWhisper transcribes (Hindi text, ~58s CPU)
  → Google Translate → English
  → FastAPI /chat endpoint
    → LangGraph StateGraph (8 nodes)
      → QueryRewriter → MultiQuery → HybridRetrieval(7-stage)
      → EvidenceCheck → Generate(2-stage) → Validate
      → ConfidenceScorer → UpdateMemory
    → Returns English answer
  → Google Translate → Hindi
  → IndicParler TTS → audio chunks
  → PyAudio playback
  → SQLite log
```
