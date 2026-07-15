import os
import re
import sys
import time
import tempfile
import uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import numpy as np
import soundfile as sf
import scipy.signal as signal
import scipy.io.wavfile as wavfile
import streamlit as st


st.set_page_config(
    page_title="Chat — BankAssist",
    page_icon="💬",
    layout="wide",
)

with open("frontend/assets/style.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

theme = st.session_state.get("theme", "light")
st.markdown(f'<div data-theme="{theme}">', unsafe_allow_html=True)

from frontend.components.header import render_header
from frontend.components.sidebar import render_sidebar
from frontend.components.chat import render_chat_messages
from frontend.components.pipeline import render_pipeline
from frontend.components.retrieval import render_intermediate_results, render_retrieval_explorer
from frontend.components.metrics import render_metric_cards
from frontend.services.api import get_api, init_session_state

SUPPORTED_LANGUAGES = {
    "hi": "Hindi (हिन्दी)", "ta": "Tamil (தமிழ்)",
    "te": "Telugu (తెలుగు)", "kn": "Kannada (ಕನ್ನಡ)",
    "ml": "Malayalam (മലയാളം)", "mr": "Marathi (मराठी)",
    "gu": "Gujarati (ગુજરાતી)", "bn": "Bengali (বাংলা)",
    "pa": "Punjabi (ਪੰਜਾਬੀ)", "en": "English",
}

SPEAKER_DESCRIPTIONS = {
    "Rohit": "Rohit speaks Hindi at a moderate pace with a clear Indian accent and monotone tone. The recording is very high quality with no background noise.",
    "Madhur": "Madhur is a male speaker with a low-pitched, calm voice who speaks Hindi at a normal pace with a clear Indian accent. The recording is very high quality with no background noise.",
    "Aditi": "Aditi speaks Hindi at a normal pace in a calm, moderate-pitched voice with a clear Indian accent. The recording is very high quality with no background noise.",
    "Karan": "Karan speaks Hindi with a clear Indian accent in an engaging, high-pitched voice at a slightly faster pace than normal. The recording is very high quality with no background noise.",
    "Sushma": "Sushma speaks Hindi with a clear Indian accent in a soft, warm voice at a slightly faster pace than normal. The recording is very high quality with no background noise.",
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
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

def synthesize_audio_to_file(tts_engine, text: str, speaker_desc: str, output_path: str) -> tuple[bool, bytes | None]:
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
        with open(output_path, "rb") as f:
            audio_bytes = f.read()
        return True, audio_bytes
    return False, None


# ---------------------------------------------------------------------------
# Initialize
# ---------------------------------------------------------------------------
init_session_state()
render_header()
render_sidebar()

st.markdown("## 💬 Interactive Assistant")
st.markdown(
    "Your inputs will be transcribed, translated, searched against banking policies, "
    "verified by hallucination guards, and spoken back."
)

api = get_api()
src_lang = st.session_state.language

# Additional state for TTS version tracking
if "tts_version" not in st.session_state:
    st.session_state.tts_version = 0

# ===================================================================
# Display Chat History
# ===================================================================
render_chat_messages(st.session_state.messages)

# Show latest audio response if available
if st.session_state.messages:
    last_msg = st.session_state.messages[-1]
    if last_msg.get("role") == "assistant":
        extra = last_msg.get("extra", {})
        audio_data = last_msg.get("audio")
        if audio_data:
            st.markdown("---")
            st.subheader("🔊 Voice Response")
            col1, col2 = st.columns([3, 1])
            with col1:
                st.audio(audio_data, format="audio/wav")
            with col2:
                st.download_button(
                    "💾 Download Audio",
                    data=audio_data,
                    file_name="response.wav",
                    mime="audio/wav",
                    use_container_width=True,
                    key="dl_audio",
                )
        if extra.get("citations"):
            with st.expander("🔎 Retrieval Explorer", expanded=False):
                render_retrieval_explorer(
                    extra["citations"],
                    confidence=extra.get("confidence"),
                )

if st.session_state.last_metrics:
    st.markdown("---")
    render_metric_cards(st.session_state.last_metrics)

# ===================================================================
# Input Area
# ===================================================================
st.divider()

input_type = st.radio(
    "Choose Input Method",
    ["Text Input", "Voice File Upload", "Live Microphone 🎙️"],
    horizontal=True,
)

query_submitted = False
user_input_text = ""
voice_audio_file = None

# ============ TEXT INPUT ============
if input_type == "Text Input":
    chat_val = st.chat_input(
        f"Type your question in {SUPPORTED_LANGUAGES.get(src_lang, src_lang)} (or English)"
    )
    if chat_val:
        user_input_text = chat_val
        query_submitted = True

# ============ VOICE FILE UPLOAD ============
elif input_type == "Voice File Upload":
    voice_audio_file = st.file_uploader("Upload an Audio file (.wav or .mp3)", type=["wav", "mp3"])
    if voice_audio_file is not None:
        st.audio(voice_audio_file, format="audio/wav")
        if st.button("Process Speech File", use_container_width=True, type="primary"):
            query_submitted = True

# ============ LIVE MICROPHONE ============
elif input_type == "Live Microphone 🎙️":
    st.info("🎙️ Click 'Start Listening' below to begin real-time voice conversation")
    st.caption("The assistant will respond with voice. You can interrupt by speaking during playback (barge-in).")
    
    # Import and render live microphone component
    from frontend.components.live_mic import render_live_microphone
    
    # Get API base URL
    api = get_api()
    api_base_url = st.session_state.get("api_base_url", api.base_url)
    
    render_live_microphone(
        api_base_url=api_base_url,
        session_id=st.session_state.session_id,
        user_id=st.session_state.user_id,
        language=st.session_state.language,
        speaker=st.session_state.get("speaker", "Rohit"),
    )
    
    # Don't submit query - live mic handles its own loop
    query_submitted = False


# ===================================================================
# QUERY PROCESSING
# ===================================================================
if query_submitted:
    pipeline_status = {
        "audio": "completed", "stt": "running", "translation": "pending",
        "rag": "pending", "llm": "pending", "tts": "pending",
    }

    # Store user message immediately
    st.session_state.messages.append({
        "role": "user",
        "content": user_input_text if input_type != "Voice File Upload" else "🎤 (Audio File)",
        "timestamp": time.strftime("%H:%M:%S"),
    })

    pipeline_ph = st.empty()
    with pipeline_ph:
        render_pipeline(pipeline_status)

    with st.spinner("Processing through the multilingual speech/RAG pipeline..."):
        t_start = time.time()
        translator = get_translator()
        raw_transcription = ""
        english_query = ""

        # 1. STT (only for voice file upload)
        pipeline_status["stt"] = "running"
        with pipeline_ph:
            render_pipeline(pipeline_status)

        if input_type == "Voice File Upload" and voice_audio_file:
            try:
                stt_engine = get_stt_engine()
                audio_data = load_audio_for_stt(voice_audio_file)
                raw_transcription = stt_engine.transcribe(audio_data, src_lang)
                st.info(f"🎙️ **ASR Transcribed Text:** {raw_transcription}")
            except Exception as e:
                st.error(f"STT Transcription failed: {e}")
                # Remove the user message we just added since processing failed
                st.session_state.messages.pop()
                st.stop()
        else:
            raw_transcription = user_input_text

        pipeline_status["stt"] = "completed"

        # Unload STT model to free memory
        try:
            get_stt_engine().unload_model()
        except Exception:
            pass

        # 2. Translate to English
        pipeline_status["translation"] = "running"
        with pipeline_ph:
            render_pipeline(pipeline_status)

        try:
            english_query = translator.translate_to_english(raw_transcription, src_lang)
            if english_query != raw_transcription:
                st.info(f"🔠 **English Translation:** {english_query}")
        except Exception as e:
            st.warning(f"Translation to English failed: {e}")
            english_query = raw_transcription

        pipeline_status["translation"] = "completed"

        # Update user message with actual transcription (for voice uploads)
        if input_type == "Voice File Upload" and raw_transcription:
            st.session_state.messages[-1]["content"] = f"🎤 {raw_transcription}"
            if english_query and english_query != raw_transcription:
                st.session_state.messages[-1]["content"] += f"\n\n🔤 {english_query}"

        # 3. RAG via API
        pipeline_status["rag"] = "running"
        with pipeline_ph:
            render_pipeline(pipeline_status)

        rag_response = ""
        confidence = 0.0
        confidence_label = "UNKNOWN"
        citations = []
        latency = 0.0
        translated_response = ""
        tts_success = False
        audio_bytes = None

        try:
            result = api.chat_sync(
                session_id=st.session_state.session_id,
                user_id=st.session_state.user_id,
                message=english_query,
            )

            if "error" in result:
                st.error(f"RAG API error: {result['error']}")
                rag_response = "I'm sorry, I encountered an error connecting to the banking database."
            else:
                rag_response = result.get("answer", "")
                confidence = result.get("confidence", 0)
                confidence_label = result.get("confidence_label", "UNKNOWN")
                citations = result.get("citations", [])
                latency = result.get("latency_ms", 0)

        except Exception as e:
            st.error(f"RAG pipeline error: {e}")
            rag_response = "I'm sorry, I encountered an error."

        pipeline_status["rag"] = "completed"
        pipeline_status["llm"] = "completed"

        # 4. Translate response back to user's language
        try:
            clean_rag_response = strip_markdown(rag_response)
            if src_lang != "en":
                translated_response = translator.translate_from_english(clean_rag_response, src_lang)
            else:
                translated_response = rag_response
        except Exception as e:
            st.warning(f"Translation back failed: {e}")
            translated_response = rag_response

        # 5. TTS
        pipeline_status["tts"] = "running"
        with pipeline_ph:
            render_pipeline(pipeline_status)

        with st.spinner("Synthesizing speech response..."):
            try:
                tts_engine = get_tts_engine()
                if getattr(tts_engine, "on_cpu", False):
                    st.warning("TTS running on CPU — each chunk may take 30s+")
                speaker_name = st.session_state.get("speaker", "Rohit")
                speaker_desc = SPEAKER_DESCRIPTIONS.get(speaker_name, SPEAKER_DESCRIPTIONS["Rohit"])

                from indic_assistant.speech.speech_formatter import format_for_tts
                speech_text = format_for_tts(translated_response, language=src_lang)

                temp_dir = tempfile.gettempdir()
                audio_out_path = os.path.join(temp_dir, f"response_{st.session_state.session_id}.wav")

                tts_success, audio_bytes = synthesize_audio_to_file(tts_engine, speech_text, speaker_desc, audio_out_path)
                if tts_success:
                    st.success("Voice response synthesized successfully!")
                else:
                    st.error("Failed to synthesize speech.")
            except Exception as e:
                st.error(f"Speech synthesis error: {e}")

        pipeline_status["tts"] = "completed"

    # Clear the pipeline display
    pipeline_ph.empty()

    # Save assistant message to history
    elapsed_ms = (time.time() - t_start) * 1000
    assistant_msg = {
        "role": "assistant",
        "content": translated_response or rag_response,
        "audio": audio_bytes if tts_success else None,
        "timestamp": time.strftime("%H:%M:%S"),
        "extra": {
            "citations": citations,
            "confidence": confidence,
            "confidence_label": confidence_label,
            "latency_ms": elapsed_ms,
        },
    }
    st.session_state.messages.append(assistant_msg)
    st.session_state.conversation_history.append({
        "query": raw_transcription,
        "response": translated_response or rag_response,
        "metrics": {
            "total_latency_ms": elapsed_ms,
        },
        "citations": citations,
    })

    # Rerun to display the updated chat history cleanly
    st.rerun()


st.markdown("</div>", unsafe_allow_html=True)
