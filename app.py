import os
import re
import sys
import time
import tempfile
import io
import sqlite3
import uuid
import queue
import numpy as np
import pandas as pd
import soundfile as sf
import scipy.signal as signal
import scipy.io.wavfile as wavfile
import streamlit as st
from pathlib import Path
from streamlit_webrtc import webrtc_streamer, WebRtcMode
from indic_assistant.speech.realtime_stt import RealtimeSTTProcessor
from indic_assistant.speech.vad import VADManager

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["ARROW_IO_THREADS"] = "1"
os.environ["ARROW_ENABLE_THREAD_POOL"] = "0"

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.config.settings import get_settings
from app.conversation.session_manager import SessionManager
from app.conversation.state import ConversationState
from app.retriever.pipeline import RetrievalResult

from indic_assistant.utils.config import Config
from indic_assistant.utils.logger import logger

Config.RAG_ENABLED = True

SUPPORTED_LANGUAGES = {
    "hi": "Hindi (हिन्दी)",
    "ta": "Tamil (தமிழ்)",
    "te": "Telugu (తెలుగు)",
    "kn": "Kannada (ಕನ್ನಡ)",
    "ml": "Malayalam (മലയാളം)",
    "mr": "Marathi (मराठी)",
    "gu": "Gujarati (ગુજરાતી)",
    "bn": "Bengali (বাংলা)",
    "pa": "Punjabi (ਪੰਜਾਬੀ)",
    "en": "English",
}

# ---------------------------------------------------------------------------
# Lazy Loaders
# ---------------------------------------------------------------------------
@st.cache_resource
def get_translator():
    from indic_assistant.translation.translator import Translator
    return Translator()

@st.cache_resource
def get_stt_engine():
    from indic_assistant.speech.stt import SpeechToText
    return SpeechToText()

@st.cache_resource(ttl=3600)
def get_tts_engine():
    from indic_assistant.tts.factory import get_tts_engine as _factory
    return _factory()

@st.cache_resource
def get_session_manager() -> SessionManager:
    return SessionManager()

# ---------------------------------------------------------------------------
# Audio helpers
# ---------------------------------------------------------------------------
def load_audio_for_stt(uploaded_file) -> np.ndarray:
    data, samplerate = sf.read(uploaded_file)
    if len(data.shape) > 1:
        data = np.mean(data, axis=1)
    if samplerate != 16000:
        num_samples = int(len(data) * 16000 / samplerate)
        data = signal.resample(data, num_samples)
    return data.astype(np.float32)

def wav_bytes_to_audio_array(wav_bytes: bytes) -> np.ndarray:
    """Convert WAV bytes to a 16kHz float32 mono array for STT."""
    data, sr = sf.read(io.BytesIO(wav_bytes))
    if data.ndim > 1:
        data = np.mean(data, axis=1)
    if sr != 16000:
        num_samples = int(len(data) * 16000 / sr)
        data = signal.resample(data, num_samples)
    return data.astype(np.float32)

def check_barge_in() -> bool:
    """Drain result_queue for barge_in messages. Returns True if user started speaking.
    Preserves other queue items like transcriptions."""
    barge_in_detected = False
    requeue = []
    try:
        while True:
            item = st.session_state.result_queue.get_nowait()
            if isinstance(item, dict) and item.get("type") == "barge_in":
                barge_in_detected = True
            else:
                requeue.append(item)
    except queue.Empty:
        pass
    
    for item in requeue:
        st.session_state.result_queue.put(item)
        
    if barge_in_detected:
        st.session_state.tts_version += 1
        return True
    return False

def drain_result_queue(src_lang="hi"):
    """Drain all items from result_queue and update session state accordingly."""
    try:
        while True:
            item = st.session_state.result_queue.get_nowait()
            if isinstance(item, dict):
                tp = item.get("type")
                if tp == "audio_pending":
                    st.session_state.audio_segments.append({
                        "segment_id": item["segment_id"],
                        "audio_wav": item["audio_wav"],
                        "text": None,
                        "english_text": None,
                        "edited_text": None,
                        "submitted": False,
                    })
                elif tp == "transcription":
                    for seg in st.session_state.audio_segments:
                        if seg["segment_id"] == item["segment_id"]:
                            seg["text"] = item["text"]
                            eng = get_translator().translate_to_english(item["text"], src_lang)
                            seg["english_text"] = eng
                            seg["edited_text"] = eng
                            seg["translation_fallback"] = get_translator().used_fallback()
                            break
                elif tp == "barge_in":
                    st.session_state.tts_version += 1
                elif tp == "heartbeat":
                    st.session_state.frame_count = item["frames"]
                elif tp == "stt_status":
                    st.session_state.stt_status = item["status"]
    except queue.Empty:
        pass

def strip_markdown(text: str) -> str:
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'__(.+?)__', r'\1', text)
    text = re.sub(r'(?<!\*)\*(?!\*)(.+?)\*(?!\*)', r'\1', text)
    text = re.sub(r'(?<!_)_(?!_)(.+?)_(?!_)', r'\1', text)
    text = re.sub(r'~~(.+?)~~', r'\1', text)
    text = re.sub(r'`(.+?)`', r'\1', text)
    text = re.sub(r'```[\s\S]*?```', '', text)
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    text = re.sub(r'!\[([^\]]*)\]\([^)]+\)', r'\1', text)
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^>\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^[-*+]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^\d+\.\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^---+$', '', text, flags=re.MULTILINE)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

def synthesize_audio_to_file(tts_engine, text: str, speaker_desc: str, output_path: str, language: str = "hi") -> bool:
    audio_chunks = []
    def collect_callback(chunk):
        audio_chunks.append(chunk)
    tts_engine.generate_streaming(text, speaker_desc, collect_callback)
    if audio_chunks:
        full_audio = np.concatenate(audio_chunks)
        if np.issubdtype(full_audio.dtype, np.floating):
            max_val = np.max(np.abs(full_audio))
            if max_val > 0:
                full_audio = (full_audio / max_val) * 32767
        wavfile.write(output_path, tts_engine.sampling_rate, full_audio.astype(np.int16))
        return True
    return False

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
def get_db_metrics():
    db_path = Path("data/assistant.db")
    if not db_path.exists():
        return {"sessions": 0, "turns": 0, "avg_latency": 0.0, "refusals": 0}
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM sessions")
            sessions = cursor.fetchone()[0] or 0
            cursor.execute("SELECT COUNT(*), AVG(latency_ms) FROM interactions")
            turn_row = cursor.fetchone()
            turns = turn_row[0] or 0
            avg_latency = turn_row[1] or 0.0
            cursor.execute("SELECT COUNT(*) FROM interactions WHERE confidence < 0.4 AND confidence IS NOT NULL")
            refusals = cursor.fetchone()[0] or 0
            return {"sessions": sessions, "turns": turns, "avg_latency": avg_latency, "refusals": refusals}
    except Exception:
        return {"sessions": 0, "turns": 0, "avg_latency": 0.0, "refusals": 0}

def get_recent_interactions():
    db_path = Path("data/assistant.db")
    if not db_path.exists():
        return []
    try:
        with sqlite3.connect(db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(
                "SELECT session_id, timestamp, original_text, english_translation, llm_response, translated_response, confidence, latency_ms FROM interactions ORDER BY timestamp DESC LIMIT 20"
            )
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    except Exception:
        return []

def get_rbi_registry_documents():
    db_path = Path("data/registry.db")
    if not db_path.exists():
        return []
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT doc_id, title, category, source_url, page_count, chunk_count FROM documents ORDER BY category, title"
            )
            return cursor.fetchall()
    except Exception:
        return []

# ---------------------------------------------------------------------------
# Streamlit UI
# ---------------------------------------------------------------------------
def main():
    st.set_page_config(
        page_title="RBI BankAssist — Multilingual Voice & RAG Dashboard",
        page_icon="🏦",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.markdown(
        """
        <style>
        .stApp { background-color: #0F172A; color: #F1F5F9; }
        h1, h2, h3 { color: #F8FAFC !important; font-weight: 700 !important; }
        .metric-card {
            background: rgba(30, 41, 59, 0.7);
            padding: 1.25rem;
            border-radius: 12px;
            border: 1px solid rgba(255, 255, 255, 0.08);
            text-align: center;
            margin-bottom: 1rem;
        }
        .metric-value { font-size: 1.8rem; font-weight: 800; color: #38BDF8; }
        .metric-label { font-size: 0.8rem; color: #94A3B8; text-transform: uppercase; letter-spacing: 0.05em; }
        .source-card {
            background: rgba(15, 23, 42, 0.6);
            padding: 1rem;
            border-radius: 8px;
            border-left: 4px solid #38BDF8;
            margin-bottom: 0.75rem;
            border-top: 1px solid rgba(255, 255, 255, 0.05);
            border-right: 1px solid rgba(255, 255, 255, 0.05);
            border-bottom: 1px solid rgba(255, 255, 255, 0.05);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.title("🏦 RBI BankAssist")
    st.subheader("Multilingual Conversational RAG & Speech Dashboard")
    st.write(
        "All data and answers are strictly restricted to Reserve Bank of India (RBI) regulations and policies."
    )

    # State
    if "session_id" not in st.session_state:
        st.session_state.session_id = f"sess_{uuid.uuid4().hex[:8]}"
    if "user_id" not in st.session_state:
        st.session_state.user_id = "voice_customer_101"
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    if "mic_on" not in st.session_state:
        st.session_state.mic_on = False
    if "auto_submit" not in st.session_state:
        st.session_state.auto_submit = True
    if "transcriptions" not in st.session_state:
        st.session_state.transcriptions = []
    if "audio_segments" not in st.session_state:
        st.session_state.audio_segments = []
    if "result_queue" not in st.session_state:
        st.session_state.result_queue = queue.Queue()
    if "vad" not in st.session_state:
        st.session_state.vad = None
    if "pending_submit" not in st.session_state:
        st.session_state.pending_submit = None
    if "webrtc_key_counter" not in st.session_state:
        st.session_state.webrtc_key_counter = 0
    if "frame_count" not in st.session_state:
        st.session_state.frame_count = 0
    if "stt_status" not in st.session_state:
        st.session_state.stt_status = "idle"
    if "tts_version" not in st.session_state:
        st.session_state.tts_version = 0
    if "retry_segment_id" not in st.session_state:
        st.session_state.retry_segment_id = None
    # Shared mutable list used as a global segment ID counter.
    # Stored in session state so it survives Streamlit reruns.
    # Passed into RealtimeSTTProcessor so IDs are unique even when
    # the processor is recreated (e.g. after mic toggle or rerun).
    if "segment_id_counter" not in st.session_state:
        st.session_state.segment_id_counter = [0]
    # Shared RAG resources
    session_mgr = get_session_manager()

    # ---------------------------------------------------------------------------
    # Sidebar
    # ---------------------------------------------------------------------------
    with st.sidebar:
        st.image("https://img.icons8.com/color/120/000000/museum.png", width=70)
        st.title("Settings")

        st.subheader("Language Settings")
        src_lang = st.selectbox(
            "Speech/Input Language",
            options=list(SUPPORTED_LANGUAGES.keys()),
            format_func=lambda x: f"{SUPPORTED_LANGUAGES[x]} ({x})",
            index=0,
        )

        st.subheader("TTS Backend")
        st.info("IndicParler-TTS (local GPU)")

        st.subheader("TTS Voice Configuration")
        speaker_name = st.selectbox(
            "Voice Speaker",
            options=["Rohit", "Madhur", "Aditi", "Karan", "Sushma"],
            index=0,
        )

        st.markdown("---")
        st.subheader("Active Session")
        st.text_input("Session ID", value=st.session_state.session_id, disabled=True)

        if st.button("🔄 New Session", use_container_width=True):
            st.session_state.session_id = f"sess_{uuid.uuid4().hex[:8]}"
            st.session_state.chat_history.clear()
            st.session_state.transcriptions = []
            st.session_state.audio_segments = []
            st.session_state.result_queue = queue.Queue()
            st.session_state.pending_submit = None
            st.session_state.mic_on = False
            st.session_state.frame_count = 0
            st.session_state.stt_status = "idle"
            st.session_state.webrtc_key_counter += 1
            st.session_state.tts_version += 1
            st.session_state.retry_segment_id = None
            st.session_state.segment_id_counter = [0]  # reset global ID counter
            st.rerun()

    # ---------------------------------------------------------------------------
    # Tabs
    # ---------------------------------------------------------------------------
    tab_chat, tab_analytics, tab_documents = st.tabs([
        "💬 Interactive Assistant",
        "📊 Logs & Analytics",
        "📂 RBI Document Registry",
    ])

    # ---------------------------------------------------------------------------
    # Tab 1: Chat
    # ---------------------------------------------------------------------------
    with tab_chat:
        st.header("Ask RBI Policy Questions")
        st.write("Your inputs will be transcribed, translated, searched against RBI circulars, verified by hallucination guards, and spoken back.")

        # Render chat history FIRST
        for turn in st.session_state.chat_history:
            with st.chat_message("user"):
                st.write(turn["query"])
                if turn["query"] != turn["eng_query"] and turn["eng_query"]:
                    st.caption(f"English: {turn['eng_query']}")
            
            with st.chat_message("assistant"):
                st.write(turn["answer"])
                if turn.get("latency"):
                    st.caption(f"Confidence: {turn.get('confidence', 0):.2f} | Latency: {turn.get('latency', 0):.1f}ms")

        st.divider()

        # Input controls
        col_input_1, col_input_2 = st.columns([1, 1])
        with col_input_1:
            input_type = st.radio("Choose Input Method", ["Text Input", "Voice File Upload", "Live Microphone"], horizontal=True)
        with col_input_2:
            if input_type == "Live Microphone":
                auto_submit = st.checkbox(
                    "Auto-process each utterance",
                    value=st.session_state.auto_submit,
                    help="When checked, each transcribed utterance automatically runs through the full pipeline.",
                )
                st.session_state.auto_submit = auto_submit

        query_submitted = False
        user_input_text = ""
        voice_audio_file = None

        if input_type == "Text Input":
            chat_val = st.chat_input(f"Type your question in {SUPPORTED_LANGUAGES[src_lang]} (or English)")
            if chat_val:
                user_input_text = chat_val
                query_submitted = True
        elif input_type == "Voice File Upload":
            voice_audio_file = st.file_uploader("Upload an Audio file (.wav or .mp3)", type=["wav", "mp3"])
            if voice_audio_file is not None:
                st.audio(voice_audio_file, format="audio/wav")
                if st.button("Process Speech File", use_container_width=True):
                    query_submitted = True
        elif input_type == "Live Microphone":
            if st.session_state.vad is None:
                with st.spinner("Loading VAD model..."):
                    st.session_state.vad = VADManager(threshold=0.3)
            if st.session_state.result_queue is None:
                st.session_state.result_queue = queue.Queue()

            col_mic, col_stat = st.columns([1, 3])
            with col_mic:
                if st.button("⏹ Stop Mic" if st.session_state.mic_on else "🎤 Start Mic", use_container_width=True):
                    st.session_state.mic_on = not st.session_state.mic_on
                    st.session_state.webrtc_key_counter += 1
                    st.rerun()

            with col_stat:
                if st.session_state.mic_on:
                    st.success("🔊 Microphone is **ON** — click the ▶ play button below, then speak.")
                else:
                    st.info("🔇 Microphone is **OFF** — click Start Mic to begin.")

            _vad = st.session_state.vad
            _stt = get_stt_engine()
            _lang = src_lang
            _queue = st.session_state.result_queue

            ctx = None
            if st.session_state.mic_on:
                webrtc_key = f"realtime-mic-{st.session_state.webrtc_key_counter}"
                _counter = st.session_state.segment_id_counter
                ctx = webrtc_streamer(
                    key=webrtc_key,
                    mode=WebRtcMode.SENDONLY,
                    audio_processor_factory=lambda: RealtimeSTTProcessor(
                        vad=_vad, stt=_stt, language=_lang, result_queue=_queue,
                        segment_id_counter=_counter,
                    ),
                    media_stream_constraints={"video": False, "audio": True},
                    async_processing=True,
                )

                if ctx and ctx.state:
                    if ctx.state.playing:
                        st.success("🔊 WebRTC connected — audio stream active")
                    elif ctx.state.signalling:
                        st.info("⏳ WebRTC connecting...")
                    else:
                        st.warning("🔇 Click the ▶ play button in the frame above to start the mic.")

            with st.expander("🔧 Diagnostics", expanded=False):
                st.write(f"**Audio frames received:** {st.session_state.frame_count}")
                st.write(f"**STT status:** {'⏳ Processing...' if st.session_state.stt_status == 'processing' else '✅ Idle'}")
                st.write(f"**Audio segments collected:** {len(st.session_state.audio_segments)}")
                st.write(f"**VAD loaded:** {'✅' if st.session_state.vad else '❌'}")
                st.write(f"**Mic state:** {'🔊 ON' if st.session_state.mic_on else '🔇 OFF'}")

            drain_result_queue(src_lang)

            # Remove ALL submitted segments immediately — they have already been
            # appended to chat_history so there is no reason to keep them in
            # audio_segments.  Leaving them around caused new segments from a
            # recycled processor (which resets _segment_counter) to collide
            # with the old IDs and have their transcription text silently
            # written into the already-submitted (wrong) segment dict.
            st.session_state.audio_segments = [
                s for s in st.session_state.audio_segments if not s["submitted"]
            ]

            if st.session_state.retry_segment_id is not None:
                seg_id = st.session_state.retry_segment_id
                st.session_state.retry_segment_id = None
                for seg in st.session_state.audio_segments:
                    if seg["segment_id"] == seg_id:
                        seg["retried"] = True
                        with st.spinner("🔄 Re-transcribing..."):
                            try:
                                stt = get_stt_engine()
                                audio_16k = wav_bytes_to_audio_array(seg["audio_wav"])
                                new_text = stt.transcribe(audio_16k, src_lang)
                                if new_text.strip():
                                    seg["text"] = new_text
                                    try:
                                        eng = get_translator().translate_to_english(new_text, src_lang)
                                        seg["english_text"] = eng
                                        seg["edited_text"] = eng
                                    except Exception:
                                        seg["english_text"] = new_text
                                        seg["edited_text"] = new_text
                            except Exception as e:
                                st.error(f"Retry STT failed: {e}")
                        break
                drain_result_queue(src_lang)

            if st.session_state.audio_segments:
                for seg in st.session_state.audio_segments:
                    if seg["submitted"]:
                        continue
                    with st.container():
                        st.audio(seg["audio_wav"], format="audio/wav")
                        if seg["text"] is None:
                            col_spinner, col_discard = st.columns([3, 1])
                            with col_spinner:
                                st.info("⏳ Transcribing...")
                            with col_discard:
                                if st.button("🗑 Discard", key=f"seg_{seg['segment_id']}_discard"):
                                    st.session_state.audio_segments.remove(seg)
                                    st.rerun()
                        else:
                            st.caption("🎤 Original Transcription (Editable)")
                            original_edited = st.text_area(
                                "Original Transcription",
                                value=seg.get("text", ""),
                                key=f"seg_{seg['segment_id']}_orig",
                                height=70,
                                label_visibility="collapsed",
                            )
                            seg["text"] = original_edited
                            
                            st.caption("🔠 English Translation (Editable)")
                            eng_text = seg.get("english_text") or seg["text"]
                            edited = st.text_area(
                                "English Transcript",
                                value=seg.get("edited_text", eng_text),
                                key=f"seg_{seg['segment_id']}_text",
                                height=70,
                                label_visibility="collapsed",
                            )
                            seg["edited_text"] = edited
                            
                            col_btn1, col_btn2, col_btn3, col_btn4 = st.columns([1, 1, 1, 1])
                            with col_btn1:
                                if st.button("📨 Send", key=f"seg_{seg['segment_id']}_send", use_container_width=True):
                                    st.session_state.pending_submit = edited
                                    seg["submitted"] = True
                                    st.rerun()
                            with col_btn2:
                                if st.button("🔤 Re-translate", key=f"seg_{seg['segment_id']}_retrans", use_container_width=True):
                                    with st.spinner("Translating..."):
                                        try:
                                            eng = get_translator().translate_to_english(original_edited, src_lang)
                                            seg["english_text"] = eng
                                            seg["edited_text"] = eng
                                        except Exception as e:
                                            st.error(f"Translation failed: {e}")
                                    st.rerun()
                            with col_btn3:
                                if st.button("🔄 Retry STT", key=f"seg_{seg['segment_id']}_retry", use_container_width=True):
                                    st.session_state.retry_segment_id = seg["segment_id"]
                                    st.rerun()
                            with col_btn4:
                                if st.button("🗑 Delete", key=f"seg_{seg['segment_id']}_del", use_container_width=True):
                                    st.session_state.audio_segments.remove(seg)
                                    st.rerun()

            if st.session_state.auto_submit and st.session_state.audio_segments:
                # Scan ALL segments — not just the last one.  If the STT worker
                # produces a new (empty) segment before the previous one finishes
                # transcribing, the previous segment is no longer [-1] and would
                # be silently skipped by the old [-1] check.
                for _seg in st.session_state.audio_segments:
                    if (
                        not _seg.get("retried")
                        and not _seg["submitted"]
                        and _seg.get("edited_text")
                        and _seg["edited_text"].strip()
                    ):
                        st.session_state.pending_submit = _seg["edited_text"]
                        _seg["submitted"] = True
                        break  # process one utterance per render cycle

            if st.session_state.pending_submit is not None:
                user_input_text = st.session_state.pending_submit
                st.session_state.pending_submit = None
                query_submitted = True

            # ── Polling: keep the app alive while mic is on ──
            # Without this, Streamlit finishes rendering and never checks
            # the queue again until the user clicks something.  This
            # short sleep + rerun acts as a heartbeat so new
            # transcriptions are picked up automatically.
            if st.session_state.mic_on and not query_submitted:
                has_pending_transcription = any(
                    not seg["submitted"] and seg["text"] is None
                    for seg in st.session_state.audio_segments
                )
                has_queued_events = not st.session_state.result_queue.empty()
                if has_pending_transcription or has_queued_events:
                    # Segment waiting for STT result – poll quickly
                    time.sleep(0.8)
                    st.rerun()
                elif st.session_state.auto_submit:
                    # Mic is live with auto-submit – poll leisurely
                    # so we catch the next utterance without user
                    # having to click anything.
                    time.sleep(2)
                    st.rerun()

        if query_submitted:
            with st.chat_message("user"):
                st.write(user_input_text if input_type != "Voice File Upload" else "🎤 (Audio File)")

            with st.chat_message("assistant"):
                with st.spinner("Processing through the multilingual speech/RAG pipeline..."):
                    t_start = time.time()
                    translator = get_translator()
                    raw_transcription = ""
                    english_query = ""

                    # 1. Transcribe (STT loads only on voice input)
                    if input_type == "Voice File Upload" and voice_audio_file:
                        try:
                            stt_engine = get_stt_engine()
                            audio_data = load_audio_for_stt(voice_audio_file)
                            raw_transcription = stt_engine.transcribe(audio_data, src_lang)
                            st.info(f"🎙️ **ASR Transcribed Text:** {raw_transcription}")
                        except Exception as e:
                            st.error(f"STT Transcription failed: {e}")
                            st.stop()
                    else:
                        raw_transcription = user_input_text
                        if input_type == "Live Microphone":
                            pass # Already shown above

                    # 2. Translate to English
                    if input_type == "Live Microphone":
                        english_query = raw_transcription
                    else:
                        try:
                            english_query = translator.translate_to_english(raw_transcription, src_lang)
                            if english_query != raw_transcription:
                                st.info(f"🔠 **English Translation:** {english_query}")
                        except Exception as e:
                            st.warning(f"Translation to English failed: {e}")
                            english_query = raw_transcription

                    # NOTE: We deliberately do NOT call check_barge_in() here.
                    # A barge_in event from the user speaking Q2 while Q1's TTS
                    # was playing was previously sitting in the queue and would
                    # immediately abort the Q2 RAG run.  The only valid place to
                    # check for barge-in is right before (and during) TTS
                    # synthesis — not before RAG.
                    pipeline_aborted = False
                    rag_response = ""
                    confidence = 0.0
                    confidence_label = "UNKNOWN"
                    citations = []
                    latency = 0.0
                    translated_response = ""
                    ret_result = None

                    if not pipeline_aborted:
                        try:
                            state: ConversationState = session_mgr.process_message(
                                session_id=st.session_state.session_id,
                                user_id=st.session_state.user_id,
                                message=english_query,
                            )
                            rag_response = state.get("final_answer", "")
                            conf_res = state.get("confidence_result")
                            if conf_res:
                                confidence = conf_res.overall_confidence
                                confidence_label = conf_res.confidence_label
                            citations = state.get("citations", [])
                            ret_result = state.get("retrieval_result") or RetrievalResult()
                            latency = ret_result.latency_ms
                        except Exception as e:
                            st.error(f"RAG pipeline error: {e}")
                            rag_response = "I'm sorry, I encountered an error connecting to the RBI database."

                    if not pipeline_aborted:
                        translated_response = ""
                        try:
                            clean_rag_response = strip_markdown(rag_response)
                            if src_lang != "en":
                                translated_response = translator.translate_from_english(clean_rag_response, src_lang)
                            else:
                                translated_response = rag_response
                        except Exception as e:
                            st.warning(f"Translation back failed: {e}")
                            translated_response = rag_response

                        st.write(translated_response)
                        if src_lang != "en":
                            with st.expander("Show English Response"):
                                st.write(rag_response)

                        if citations:
                            with st.expander("📚 Chunks Retrieved & Cited (Strictly RBI Documents)"):
                                for cite in citations:
                                    chunk_text = ""
                                    if ret_result:
                                        for chunk, s in zip(ret_result.chunks, ret_result.scores):
                                            if chunk.chunk_id == cite.chunk_id:
                                                chunk_text = chunk.text
                                                break
                                    st.markdown(
                                        f"<div class='source-card'>"
                                        f"<strong>{cite.doc_title}</strong> (Page {cite.page_number} | Section: {cite.section_path})<br/>"
                                        f"<span style='color:#38BDF8;'>URL: <a href='{cite.source_url}' target='_blank'>{cite.source_url}</a></span><br/>"
                                        f"<p style='margin-top:0.5rem; font-style:italic; font-size:0.9rem;'>{chunk_text[:300]}...</p>"
                                        f"</div>",
                                        unsafe_allow_html=True,
                                    )

                        pipeline_aborted = check_barge_in()

                    if not pipeline_aborted:
                        with st.spinner("Synthesizing speech response..."):
                            try:
                                tts_engine = get_tts_engine()
                                temp_dir = tempfile.gettempdir()
                                audio_out_path = os.path.join(temp_dir, f"rbi_response_{st.session_state.session_id}.wav")

                                SPEAKER_DESCRIPTIONS = {
                                    "Rohit": "Rohit speaks Hindi at a moderate pace with a clear Indian accent and monotone tone. The recording is very high quality with no background noise.",
                                    "Madhur": "Madhur is a male speaker with a low-pitched, calm voice who speaks Hindi at a normal pace with a clear Indian accent. The recording is very high quality with no background noise.",
                                    "Aditi": "Aditi speaks Hindi at a normal pace in a calm, moderate-pitched voice with a clear Indian accent. The recording is very high quality with no background noise.",
                                    "Karan": "Karan speaks Hindi with a clear Indian accent in an engaging, high-pitched voice at a slightly faster pace than normal. The recording is very high quality with no background noise.",
                                    "Sushma": "Sushma speaks Hindi with a clear Indian accent in a soft, warm voice at a slightly faster pace than normal. The recording is very close with no background noise.",
                                }
                                speaker_desc = SPEAKER_DESCRIPTIONS.get(speaker_name, SPEAKER_DESCRIPTIONS["Rohit"])

                                from indic_assistant.speech.speech_formatter import format_for_tts
                                speech_text = format_for_tts(translated_response, language=src_lang)

                                if not check_barge_in():
                                    success = synthesize_audio_to_file(
                                        tts_engine, speech_text, speaker_desc, audio_out_path, language=src_lang
                                    )
                                    if success:
                                        with open(audio_out_path, "rb") as f:
                                            audio_bytes = f.read()
                                        st.audio(audio_bytes, format="audio/wav")
                                    else:
                                        st.error("Failed to synthesize speech.")
                            except Exception as e:
                                st.error(f"Speech synthesis error: {e}")

                    if pipeline_aborted:
                        st.info("🛑 Pipeline interrupted — new speech detected. Processing new input...")

                    # Save turn
                    st.session_state.chat_history.append({
                        "query": raw_transcription,
                        "eng_query": english_query,
                        "answer": translated_response,
                        "confidence": confidence,
                        "latency": latency,
                    })

                    # Reset VAD state so residual speech frames from Q2
                    # (captured while Q1's TTS was playing) don't bleed into Q3.
                    if st.session_state.vad is not None:
                        st.session_state.vad.reset()

                    st.rerun()

    # ---------------------------------------------------------------------------
    # Tab 2: Analytics
    # ---------------------------------------------------------------------------
    with tab_analytics:
        st.header("Dialogue logs & Analytics Database")

        metrics = get_db_metrics()
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.markdown(
                f"<div class='metric-card'><div class='metric-value'>{metrics['sessions']}</div>"
                f"<div class='metric-label'>Total Sessions</div></div>",
                unsafe_allow_html=True,
            )
        with col2:
            st.markdown(
                f"<div class='metric-card'><div class='metric-value'>{metrics['turns']}</div>"
                f"<div class='metric-label'>Dialogue Turns</div></div>",
                unsafe_allow_html=True,
            )
        with col3:
            st.markdown(
                f"<div class='metric-card'><div class='metric-value'>{metrics['avg_latency']:.1f} ms</div>"
                f"<div class='metric-label'>Avg RAG Latency</div></div>",
                unsafe_allow_html=True,
            )
        with col4:
            st.markdown(
                f"<div class='metric-card'><div class='metric-value'>{metrics['refusals']}</div>"
                f"<div class='metric-label'>Safety Refusals</div></div>",
                unsafe_allow_html=True,
            )

        st.subheader("Recent Interaction Logs")
        logs = get_recent_interactions()
        if logs:
            df = pd.DataFrame(logs)
            df.columns = [
                "Session ID", "Timestamp", "User Text", "English Translation",
                "English Answer", "Translated Answer", "Confidence", "Latency (ms)",
            ]
            st.dataframe(df, use_container_width=True)
        else:
            st.info("No logs currently recorded in assistant.db.")

    # ---------------------------------------------------------------------------
    # Tab 3: Document Registry
    # ---------------------------------------------------------------------------
    with tab_documents:
        st.header("RBI Policy Document Index Explorer")
        st.write(
            "Documents parsed, chunked, and vectorized in the RAG registry."
        )

        docs = get_rbi_registry_documents()
        if docs:
            df_docs = pd.DataFrame(docs, columns=[
                "Document ID", "Title", "Category", "Official URL", "Page Count", "Vector Chunks",
            ])
            st.dataframe(df_docs, use_container_width=True)
        else:
            st.info("No documents currently indexed in registry.db.")

if __name__ == "__main__":
    main()
