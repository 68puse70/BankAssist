import os
import sys
import time
import tempfile
import sqlite3
import requests
import numpy as np
import pandas as pd
import soundfile as sf
import scipy.signal as signal
import scipy.io.wavfile as wavfile
import streamlit as st
import torch
from pathlib import Path

# Prevent OpenMP runtime conflicts which cause Access Violation (0xc0000005) in arrow.dll on Windows.
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["ARROW_IO_THREADS"] = "1"
os.environ["ARROW_ENABLE_THREAD_POOL"] = "0"

# Reconfigure stdout/stderr for Windows to prevent UnicodeEncodeError
if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Resolve packages
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from indic_assistant.utils.config import Config
from indic_assistant.utils.logger import logger

# Set defaults to match the RBI RAG scope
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
    "en": "English"
}

# ---------------------------------------------------------------------------
# Lazy Loaders (Cached for performance)
# ---------------------------------------------------------------------------
@st.cache_resource
def get_translator():
    from indic_assistant.translation.translator import Translator
    return Translator()

@st.cache_resource
def get_stt_engine():
    from indic_assistant.speech.stt import SpeechToText
    return SpeechToText()

@st.cache_resource
def get_tts_engine():
    from indic_assistant.tts.engine import TTSEngine
    return TTSEngine()

# ---------------------------------------------------------------------------
# Audio Utilities
# ---------------------------------------------------------------------------
def load_audio_for_stt(uploaded_file) -> np.ndarray:
    """Read uploaded audio and resample to 16000Hz float32 for Whisper."""
    data, samplerate = sf.read(uploaded_file)
    # Convert stereo to mono
    if len(data.shape) > 1:
        data = np.mean(data, axis=1)
    # Resample if not 16kHz
    if samplerate != 16000:
        num_samples = int(len(data) * 16000 / samplerate)
        data = signal.resample(data, num_samples)
    return data.astype(np.float32)

def synthesize_audio_to_file(tts_engine, text: str, speaker_desc: str, output_path: str, language: str = "hi") -> bool:
    """Run Parler-TTS and write audio array into a temporary WAV file."""
    audio_chunks = []
    def collect_callback(chunk):
        audio_chunks.append(chunk)
    
    tts_engine.generate_streaming(text, speaker_desc, collect_callback, language=language)
    
    if audio_chunks:
        full_audio = np.concatenate(audio_chunks)
        # ParlerTTS standard sample rate is 44100Hz
        wavfile.write(output_path, 44100, (full_audio * 32767).astype(np.int16))
        return True
    return False

# ---------------------------------------------------------------------------
# Database Utilities
# ---------------------------------------------------------------------------
def get_db_metrics():
    """Retrieve aggregate statistics from the SQLite assistant database."""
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
            
            return {
                "sessions": sessions,
                "turns": turns,
                "avg_latency": avg_latency,
                "refusals": refusals
            }
    except Exception:
        return {"sessions": 0, "turns": 0, "avg_latency": 0.0, "refusals": 0}

def get_recent_interactions():
    """Retrieve recent conversation logs from SQLite."""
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
    """Fetch RBI registered documents excluding UBI links."""
    db_path = Path("data/registry.db")
    if not db_path.exists():
        return []
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT doc_id, title, category, source_url, page_count, chunk_count FROM documents WHERE source_url NOT LIKE '%unionbankofindia%' ORDER BY category, title"
            )
            return cursor.fetchall()
    except Exception:
        return []

# ---------------------------------------------------------------------------
# Streamlit Dashboard UI
# ---------------------------------------------------------------------------
def main():
    st.set_page_config(
        page_title="RBI BankAssist — Multilingual Voice & RAG Dashboard",
        page_icon="🏦",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # Sleek CSS styling for premium look
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #0F172A;
            color: #F1F5F9;
        }
        h1, h2, h3 {
            color: #F8FAFC !important;
            font-weight: 700 !important;
        }
        .metric-card {
            background: rgba(30, 41, 59, 0.7);
            padding: 1.25rem;
            border-radius: 12px;
            border: 1px solid rgba(255, 255, 255, 0.08);
            text-align: center;
            margin-bottom: 1rem;
        }
        .metric-value {
            font-size: 1.8rem;
            font-weight: 800;
            color: #38BDF8;
        }
        .metric-label {
            font-size: 0.8rem;
            color: #94A3B8;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }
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
        unsafe_allow_html=True
    )

    st.title("🏦 RBI BankAssist")
    st.subheader("Multilingual Conversational RAG & Speech Dashboard")
    st.write(
        "A premium diagnostics and interactive portal query-answering system. "
        "All data and answers are strictly restricted to Reserve Bank of India (RBI) regulations and policies."
    )

    # State variables
    if "session_id" not in st.session_state:
        import uuid
        st.session_state.session_id = f"sess_{uuid.uuid4().hex[:8]}"
    if "user_id" not in st.session_state:
        st.session_state.user_id = "voice_customer_101"
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # ---------------------------------------------------------------------------
    # Sidebar Configurations
    # ---------------------------------------------------------------------------
    with st.sidebar:
        st.image(
            "https://img.icons8.com/color/120/000000/museum.png",
            width=70
        )
        st.title("Settings")
        
        st.subheader("Language Settings")
        src_lang = st.selectbox(
            "Speech/Input Language",
            options=list(SUPPORTED_LANGUAGES.keys()),
            format_func=lambda x: f"{SUPPORTED_LANGUAGES[x]} ({x})",
            index=0 # Default Hindi
        )
        
        st.subheader("TTS Voice Configuration")
        speaker_name = st.selectbox(
            "Voice Speaker",
            options=["Rohit", "Madhur", "Aditi", "Karan", "Sushma"],
            index=0
        )
        
        st.subheader("RAG Connection Settings")
        rag_api_url = st.text_input("RAG API Endpoint", value="http://localhost:8000/api/v1")
        
        # Verify connection
        is_healthy = False
        try:
            health_response = requests.get(f"{rag_api_url}/health", timeout=3)
            if health_response.status_code == 200:
                is_healthy = True
        except Exception:
            pass

        if is_healthy:
            st.success("🟢 RAG API: Connected")
        else:
            st.error("🔴 RAG API: Disconnected")
            st.caption("Please start the backend server in your terminal: `venv_py312\\Scripts\\python.exe main.py` or check ports.")
            
        st.markdown("---")
        st.subheader("Active Session")
        st.text_input("Session ID", value=st.session_state.session_id, disabled=True)
        
        # End Session summary trigger
        if st.button("🏁 End Session & Save Summary", use_container_width=True):
            if is_healthy:
                with st.spinner("Generating exit summary..."):
                    try:
                        close_res = requests.post(f"{rag_api_url}/session/{st.session_state.session_id}/close", timeout=90)
                        if close_res.status_code == 200:
                            summary_text = close_res.json().get("summary", "No summary generated.")
                            st.success("Session closed successfully!")
                            st.info(summary_text)
                            
                            # Rotate session
                            import uuid
                            st.session_state.session_id = f"sess_{uuid.uuid4().hex[:8]}"
                            st.session_state.chat_history.clear()
                            st.rerun()
                        else:
                            st.error(f"Failed to close session: {close_res.text}")
                    except Exception as e:
                        st.error(f"API Connection error during close: {e}")
            else:
                st.warning("FastAPI Server disconnected. Summary cannot be compiled via API.")

    # ---------------------------------------------------------------------------
    # Main Tabs
    # ---------------------------------------------------------------------------
    tab_chat, tab_analytics, tab_documents = st.tabs([
        "💬 Interactive Assistant",
        "📊 Logs & Analytics",
        "📂 RBI Document Registry"
    ])

    # ---------------------------------------------------------------------------
    # Tab 1: Interactive Assistant
    # ---------------------------------------------------------------------------
    with tab_chat:
        st.header("Ask RBI Policy Questions")
        st.write(
            "Select an input method below. Your voice inputs will be transcribed, translated, "
            "searched against RBI circulars, verified by hallucination guards, and spoken back."
        )

        input_type = st.radio("Choose Input Method", ["Text Input", "Voice File Upload"], horizontal=True)
        query_submitted = False
        user_input_text = ""
        voice_audio_file = None

        if input_type == "Text Input":
            user_input_text = st.text_input(
                f"Type your question in {SUPPORTED_LANGUAGES[src_lang]} (or English)",
                placeholder=f"e.g. What is the housing loan limit for Cooperative Banks?"
            )
            if st.button("Submit Question", use_container_width=True):
                if user_input_text.strip():
                    query_submitted = True

        else:
            voice_audio_file = st.file_uploader("Upload an Audio file (.wav or .mp3)", type=["wav", "mp3"])
            if voice_audio_file is not None:
                st.audio(voice_audio_file, format="audio/wav")
                if st.button("Process Speech File", use_container_width=True):
                    query_submitted = True

        if query_submitted:
            with st.spinner("Processing through the multilingual speech/RAG pipeline..."):
                t_start = time.time()
                
                # Setup models
                translator = get_translator()
                stt_engine = get_stt_engine()
                tts_engine = get_tts_engine()

                raw_transcription = ""
                english_query = ""
                
                # 1. Transcribe (if audio)
                if input_type == "Voice File Upload" and voice_audio_file:
                    try:
                        audio_data = load_audio_for_stt(voice_audio_file)
                        raw_transcription = stt_engine.transcribe(audio_data, src_lang)
                        st.info(f"🎙️ **ASR Transcribed Text:** {raw_transcription}")
                    except Exception as e:
                        st.error(f"STT Transcription failed: {e}")
                        return
                else:
                    raw_transcription = user_input_text

                # 2. Translate to English
                try:
                    english_query = translator.translate_to_english(raw_transcription, src_lang)
                    st.info(f"🔠 **English Translation:** {english_query}")
                except Exception as e:
                    st.warning(f"Translation to English failed: {e}")
                    english_query = raw_transcription

                # 3. Query RAG API (hitting the server)
                rag_response = ""
                confidence = 0.0
                confidence_label = "UNKNOWN"
                citations = []
                latency = 0.0
                
                if is_healthy:
                    try:
                        payload = {
                            "session_id": st.session_state.session_id,
                            "user_id": st.session_state.user_id,
                            "message": english_query,
                            "stream": False
                        }
                        response = requests.post(f"{rag_api_url}/chat", json=payload, timeout=180)
                        if response.status_code == 200:
                            data = response.json()
                            rag_response = data.get("answer", "")
                            confidence = data.get("confidence", 0.0)
                            confidence_label = data.get("confidence_label", "UNKNOWN")
                            citations = data.get("citations", [])
                            latency = data.get("latency_ms", 0.0)
                        else:
                            st.error(f"RAG API Error: {response.text}")
                            rag_response = "I'm sorry, I encountered an error connecting to the RBI database."
                    except Exception as e:
                        st.error(f"Failed to query RAG API: {e}")
                        rag_response = "I'm sorry, I was unable to reach the banking service."
                else:
                    st.warning("⚠️ RAG API Server is not running. Falling back to local offline mock LLM client.")
                    # Mock response for offline test
                    rag_response = "The RAG pipeline is offline. Please make sure the FastAPI server is running on port 8000."
                    confidence = 0.0

                st.subheader("Step 3: RAG Core Response (English)")
                st.write(rag_response)

                # Show citations
                if citations:
                    with st.expander("📚 Chunks Retrieved & Cited (Strictly RBI Documents)"):
                        for idx, src in enumerate(citations, 1):
                            st.markdown(
                                f"<div class='source-card'>"
                                f"<strong>[{idx}] {src['doc_title']}</strong> (Page {src['page']} | Section: {src['section']})<br/>"
                                f"<span style='color:#38BDF8;'>Document Link: <a href='{src['url']}' target='_blank'>{src['url']}</a></span>"
                                f"</div>",
                                unsafe_allow_html=True,
                            )

                # Show safety confidence score
                st.metric(
                    "Safety Grounding Confidence",
                    f"{confidence:.2f}",
                    delta=confidence_label,
                    delta_color="normal" if confidence >= 0.4 else "inverse"
                )

                # 4. Translate Response back to selected language
                translated_response = ""
                try:
                    translated_response = translator.translate_from_english(rag_response, src_lang)
                    st.subheader(f"Step 4: Response in {SUPPORTED_LANGUAGES[src_lang]}")
                    st.write(translated_response)
                except Exception as e:
                    st.warning(f"Translation back failed: {e}")
                    translated_response = rag_response

                # 5. Synthesize voice audio
                st.subheader("Step 5: Voice Playback")
                with st.spinner("Synthesizing speech response..."):
                    try:
                        temp_dir = tempfile.gettempdir()
                        audio_out_path = os.path.join(temp_dir, f"rbi_response_{st.session_state.session_id}.wav")
                        
                        SPEAKER_DESCRIPTIONS = {
                            "Rohit": "A male speaker speaks at a moderate pace with a clear, monotone tone. The recording is very high quality with no background noise.",
                            "Madhur": "A male speaker with a low-pitched, calm voice speaks naturally. The recording is very high quality with no background noise.",
                            "Aditi": "A female speaker speaks naturally in a calm, moderate-pitched voice. The recording is very high quality with no background noise.",
                            "Karan": "Karan's high-pitched, engaging voice is captured in a clear, close-sounding recording. His slightly slower delivery conveys a positive tone.",
                            "Sushma": "A female speaker with a soft, warm voice speaks at a slow pace. The recording is very close with no background noise."
                        }
                        speaker_desc = SPEAKER_DESCRIPTIONS.get(speaker_name, SPEAKER_DESCRIPTIONS["Rohit"])
                        
                        success = synthesize_audio_to_file(tts_engine, translated_response, speaker_desc, audio_out_path, language=src_lang)
                        if success:
                            with open(audio_out_path, "rb") as f:
                                audio_bytes = f.read()
                            st.audio(audio_bytes, format="audio/wav")
                            st.success("Voice response synthesized successfully!")
                        else:
                            st.error("Failed to synthesize speech.")
                    except Exception as e:
                        st.error(f"Speech synthesis error: {e}")

                # Save turn to local Streamlit session state chat history
                st.session_state.chat_history.append({
                    "query": raw_transcription,
                    "eng_query": english_query,
                    "answer": translated_response,
                    "confidence": confidence,
                    "latency": latency
                })

    # ---------------------------------------------------------------------------
    # Tab 2: Logs & Analytics
    # ---------------------------------------------------------------------------
    with tab_analytics:
        st.header("Dialogue logs & Analytics Database")
        
        # Get metrics
        metrics = get_db_metrics()
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.markdown(
                f"<div class='metric-card'>"
                f"<div class='metric-value'>{metrics['sessions']}</div>"
                f"<div class='metric-label'>Total Sessions</div>"
                f"</div>",
                unsafe_allow_html=True
            )
        with col2:
            st.markdown(
                f"<div class='metric-card'>"
                f"<div class='metric-value'>{metrics['turns']}</div>"
                f"<div class='metric-label'>Dialogue Turns</div>"
                f"</div>",
                unsafe_allow_html=True
            )
        with col3:
            st.markdown(
                f"<div class='metric-card'>"
                f"<div class='metric-value'>{metrics['avg_latency']:.1f} ms</div>"
                f"<div class='metric-label'>Avg RAG Latency</div>"
                f"</div>",
                unsafe_allow_html=True
            )
        with col4:
            st.markdown(
                f"<div class='metric-card'>"
                f"<div class='metric-value'>{metrics['refusals']}</div>"
                f"<div class='metric-label'>Safety Refusals</div>"
                f"</div>",
                unsafe_allow_html=True
            )

        # Recent conversation logs list
        st.subheader("Incremental Interaction Database Logs")
        logs = get_recent_interactions()
        if logs:
            df = pd.DataFrame(logs)
            df.columns = [
                "Session ID", "Timestamp", "User Text", "English Translation",
                "English Answer", "Translated Answer", "Confidence", "Latency (ms)"
            ]
            st.dataframe(df, use_container_width=True)
        else:
            st.info("No logs currently recorded in assistant.db.")

    # ---------------------------------------------------------------------------
    # Tab 3: RBI Document Registry
    # ---------------------------------------------------------------------------
    with tab_documents:
        st.header("RBI Policy Document Index Explorer")
        st.write(
            "Explore the document policies currently parsed, chunked, and vectorized "
            "in the RAG registry. (Note: Union Bank of India documents are strictly excluded from searches)."
        )
        
        docs = get_rbi_registry_documents()
        if docs:
            df_docs = pd.DataFrame(docs, columns=[
                "Document ID", "Title", "Category", "Official URL", "Page Count", "Vector Chunks"
            ])
            st.dataframe(df_docs, use_container_width=True)
        else:
            st.info("No documents currently indexed in registry.db.")

if __name__ == '__main__':
    main()
