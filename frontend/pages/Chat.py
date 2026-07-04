import os
import re
import io
import sys
import time
import queue
import tempfile
import uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import numpy as np
import soundfile as sf
import scipy.signal as signal
import scipy.io.wavfile as wavfile
import streamlit as st
from streamlit_webrtc import webrtc_streamer, WebRtcMode

st.set_page_config(
    page_title="Chat — BankAssist",
    page_icon="💬",
    layout="wide",
)

with open("frontend/assets/style.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

theme = st.session_state.get("theme", "light")
data_theme = st.markdown(f'<div data-theme="{theme}">', unsafe_allow_html=True)

from frontend.components.header import render_header
from frontend.components.sidebar import render_sidebar
from frontend.components.chat import render_chat_messages
from frontend.components.pipeline import render_pipeline
from frontend.components.retrieval import render_intermediate_results, render_retrieval_explorer
from frontend.components.metrics import render_metric_cards
from indic_assistant.speech.realtime_stt import RealtimeSTTProcessor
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

def wav_bytes_to_audio_array(wav_bytes: bytes) -> np.ndarray:
    data, sr = sf.read(io.BytesIO(wav_bytes))
    if data.ndim > 1:
        data = np.mean(data, axis=1)
    if sr != 16000:
        num_samples = int(len(data) * 16000 / sr)
        data = signal.resample(data, num_samples)
    return data.astype(np.float32)

def check_barge_in() -> bool:
    try:
        while True:
            item = st.session_state.result_queue.get_nowait()
            if isinstance(item, dict) and item.get("type") == "barge_in":
                st.session_state.tts_version += 1
                return True
    except queue.Empty:
        return False

def drain_result_queue(src_lang="hi"):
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
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

def synthesize_audio_to_file(tts_engine, text: str, speaker_desc: str, output_path: str) -> bool:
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
# Main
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

# --- State for mic/audio ---
if "result_queue" not in st.session_state:
    st.session_state.result_queue = queue.Queue()
if "audio_segments" not in st.session_state:
    st.session_state.audio_segments = []
if "mic_on" not in st.session_state:
    st.session_state.mic_on = False
if "auto_submit" not in st.session_state:
    st.session_state.auto_submit = True
if "webrtc_key_counter" not in st.session_state:
    st.session_state.webrtc_key_counter = 0
if "frame_count" not in st.session_state:
    st.session_state.frame_count = 0
if "stt_status" not in st.session_state:
    st.session_state.stt_status = "idle"
if "tts_version" not in st.session_state:
    st.session_state.tts_version = 0
if "pending_submit" not in st.session_state:
    st.session_state.pending_submit = None
if "retry_segment_id" not in st.session_state:
    st.session_state.retry_segment_id = None

# --- Input Mode ---
input_type = st.radio(
    "Choose Input Method",
    ["Text Input", "Voice File Upload", "Live Microphone"],
    horizontal=True,
)

query_submitted = False
user_input_text = ""
voice_audio_file = None
src_lang = st.session_state.language

# ============ TEXT INPUT ============
if input_type == "Text Input":
    user_input_text = st.text_input(
        f"Type your question in {SUPPORTED_LANGUAGES.get(src_lang, src_lang)} (or English)",
        placeholder="e.g. What is the housing loan limit?",
    )
    if st.button("Submit Question", use_container_width=True, type="primary"):
        if user_input_text.strip():
            query_submitted = True

# ============ VOICE FILE UPLOAD ============
elif input_type == "Voice File Upload":
    voice_audio_file = st.file_uploader("Upload an Audio file (.wav or .mp3)", type=["wav", "mp3"])
    if voice_audio_file is not None:
        st.audio(voice_audio_file, format="audio/wav")
        if st.button("Process Speech File", use_container_width=True, type="primary"):
            query_submitted = True

# ============ LIVE MICROPHONE ============
elif input_type == "Live Microphone":
    st.session_state.auto_submit = True

    if st.session_state.get("vad") is None:
        with st.spinner("Loading VAD model..."):
            from indic_assistant.speech.vad import VADManager
            st.session_state.vad = VADManager(threshold=0.3)

    col_mic, col_stat = st.columns([1, 3])
    with col_mic:
        if st.button(
            "⏹ Stop Mic" if st.session_state.mic_on else "🎤 Start Mic",
            use_container_width=True,
        ):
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

    if st.session_state.mic_on:
        webrtc_key = f"realtime-mic-{st.session_state.webrtc_key_counter}"
        ctx = webrtc_streamer(
            key=webrtc_key,
            mode=WebRtcMode.SENDONLY,
            audio_processor_factory=lambda: RealtimeSTTProcessor(
                vad=_vad, stt=_stt, language=_lang, result_queue=_queue,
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
        if st.session_state.audio_segments:
            segs = st.session_state.audio_segments
            for i, s in enumerate(segs):
                status = "✅ submitted" if s.get("submitted") else ("⏳ transcribing" if s["text"] is None else "📝 pending")
                st.write(f"  Seg {i}: {status} — text={'yes' if s['text'] else 'no'}, eng={'yes' if s.get('edited_text') else 'no'}")
        st.write(f"**VAD loaded:** {'✅' if st.session_state.get('vad') else '❌'}")
        st.write(f"**Mic state:** {'🔊 ON' if st.session_state.mic_on else '🔇 OFF'}")

    drain_result_queue(src_lang)

    # Retry STT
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
                            eng = get_translator().translate_to_english(new_text, src_lang)
                            seg["english_text"] = eng
                            seg["edited_text"] = eng
                    except Exception as e:
                        st.error(f"Retry STT failed: {e}")
                break
        drain_result_queue(src_lang)

    # Audio segments management
    if st.session_state.audio_segments:
        st.markdown(f"### Recorded Audio ({len(st.session_state.audio_segments)} segment(s))")
        for seg in st.session_state.audio_segments:
            if seg["submitted"]:
                with st.container():
                    st.audio(seg["audio_wav"], format="audio/wav")
                    orig = seg["text"] or "(no text)"
                    eng = seg.get("edited_text") or seg.get("english_text") or "(no translation)"
                    fb = seg.get("translation_fallback", False)
                    label = "⚠️ via MyMemory" if fb else "✅ via Google"
                    st.markdown(f"🎤 **Original:** {orig}")
                    st.markdown(f"🔠 **English:** {eng}")
                    st.markdown(f"{label} — ✅ Submitted")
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
                    st.markdown(f"🎤 **Original:** {seg['text']}")
                    eng_text = seg.get("english_text") or seg["text"]
                    edited = st.text_area(
                        "English Transcript",
                        value=seg.get("edited_text", eng_text),
                        key=f"seg_{seg['segment_id']}_text",
                        height=70,
                        label_visibility="collapsed",
                    )
                    seg["edited_text"] = edited
                    fb = seg.get("translation_fallback", False)
                    if fb:
                        st.caption("⚠️ Translation via MyMemory (Google was unavailable)")
                    else:
                        st.caption("✅ Translation via Google")
                    col_btn1, col_btn2, col_btn3 = st.columns([1, 1, 1])
                    with col_btn1:
                        if st.button("📨 Send", key=f"seg_{seg['segment_id']}_send", use_container_width=True):
                            st.session_state.pending_submit = edited
                            seg["submitted"] = True
                            st.rerun()
                    with col_btn2:
                        if st.button("🔄 Retry STT", key=f"seg_{seg['segment_id']}_retry", use_container_width=True):
                            st.session_state.retry_segment_id = seg["segment_id"]
                            st.rerun()
                    with col_btn3:
                        if st.button("🗑 Delete", key=f"seg_{seg['segment_id']}_del", use_container_width=True):
                            st.session_state.audio_segments.remove(seg)
                            st.rerun()

    # Show persistent RAG errors (survives st.rerun)
    if st.session_state.get("_last_rag_error"):
        st.error(f"⚠️ {st.session_state._last_rag_error}")

    # Plain-text transcription history (always visible)
    if st.session_state.audio_segments:
        lines = []
        for s in st.session_state.audio_segments:
            t = s["text"] or "(waiting for STT...)"
            e = s.get("edited_text") or s.get("english_text") or ""
            status = "✅" if s.get("submitted") else "⏳"
            lines.append(f"{status} {t}" + (f" → {e}" if e and e != t else ""))
        with st.expander("📝 Transcription History", expanded=True):
            st.code("\n".join(lines), language="text")

    if st.session_state.auto_submit and st.session_state.audio_segments:
        latest = st.session_state.audio_segments[-1]
        if not latest.get("retried") and not latest["submitted"] and latest.get("edited_text") and latest["edited_text"].strip():
            st.session_state.pending_submit = latest["edited_text"]
            latest["submitted"] = True
            st.info(f"🚀 Auto-submitting: \"{latest['edited_text'][:60]}{'...' if len(latest['edited_text']) > 60 else ''}\"")

    if st.session_state.pending_submit is not None:
        user_input_text = st.session_state.pending_submit
        st.session_state.pending_submit = None
        query_submitted = True

    # Poll the transcription queue every 1s while mic is on
    if input_type == "Live Microphone" and st.session_state.mic_on and not query_submitted:
        now = time.time()
        last = st.session_state.get("_last_mic_rerun", 0)
        if now - last >= 1.0:
            st.session_state._last_mic_rerun = now
            st.rerun()


# ===================================================================
# QUERY PROCESSING
# ===================================================================
if query_submitted:
    st.session_state.pipeline_status = {
        "audio": "completed", "stt": "running", "translation": "pending",
        "rag": "pending", "llm": "pending", "tts": "pending",
    }

    # Store user message
    st.session_state.messages.append({
        "role": "user",
        "content": user_input_text,
        "timestamp": time.strftime("%H:%M:%S"),
    })

    pipeline_ph = st.empty()
    with pipeline_ph:
        render_pipeline(st.session_state.pipeline_status)

    with st.spinner("Processing through the multilingual speech/RAG pipeline..."):
        t_start = time.time()
        translator = get_translator()
        raw_transcription = ""
        english_query = ""

        # 1. STT
        st.session_state.pipeline_status["stt"] = "running"
        with pipeline_ph:
            render_pipeline(st.session_state.pipeline_status)

        if input_type == "Voice File Upload" and voice_audio_file:
            try:
                stt_engine = get_stt_engine()
                audio_data = load_audio_for_stt(voice_audio_file)
                raw_transcription = stt_engine.transcribe(audio_data, src_lang)
                st.info(f"🎙️ **ASR Transcribed Text:** {raw_transcription}")
            except Exception as e:
                st.error(f"STT Transcription failed: {e}")
                query_submitted = False
        else:
            raw_transcription = user_input_text
            if input_type == "Live Microphone":
                st.info(f"🎙️ **Mic Input:** {raw_transcription}")

        if not query_submitted:
            st.stop()

        st.session_state.pipeline_status["stt"] = "completed"
        try:
            get_stt_engine().unload_model()
        except Exception:
            pass
        st.session_state.pipeline_status["translation"] = "running"
        with pipeline_ph:
            render_pipeline(st.session_state.pipeline_status)

        # 2. Translate to English
        if input_type == "Live Microphone":
            english_query = raw_transcription
        else:
            try:
                english_query = translator.translate_to_english(raw_transcription, src_lang)
                st.info(f"🔠 **English Translation:** {english_query}")
            except Exception as e:
                st.warning(f"Translation to English failed: {e}")
                english_query = raw_transcription

        st.session_state.pipeline_status["translation"] = "completed"
        st.session_state.pipeline_status["rag"] = "running"
        with pipeline_ph:
            render_pipeline(st.session_state.pipeline_status)

        # 3. RAG via API
        pipeline_aborted = check_barge_in()
        rag_response = ""
        confidence = 0.0
        confidence_label = "UNKNOWN"
        citations = []
        latency = 0.0
        translated_response = ""

        if not pipeline_aborted:
            st.info("⏳ Querying RAG system...")
            try:
                result = api.chat_sync(
                    session_id=st.session_state.session_id,
                    user_id=st.session_state.user_id,
                    message=english_query,
                )

                if "error" in result:
                    err = result['error']
                    st.error(f"RAG API error: {err}")
                    st.session_state._last_rag_error = f"RAG API error: {err}"
                    rag_response = "I'm sorry, I encountered an error."
                else:
                    st.session_state._last_rag_error = None
                    rag_response = result.get("answer", "")
                    confidence = result.get("confidence", 0)
                    confidence_label = result.get("confidence_label", "UNKNOWN")
                    citations = result.get("citations", [])
                    latency = result.get("latency_ms", 0)

            except Exception as e:
                st.error(f"RAG pipeline error: {e}")
                st.session_state._last_rag_error = f"RAG pipeline error: {e}"
                rag_response = "I'm sorry, I encountered an error."

        st.session_state.pipeline_status["rag"] = "completed"
        st.session_state.pipeline_status["llm"] = "completed"

        if not pipeline_aborted and rag_response:
            st.subheader("RAG Core Response (English)")
            st.write(rag_response)

            if citations:
                with st.expander("📚 Chunks Retrieved & Cited"):
                    for cite in citations:
                        st.markdown(
                            f"**{cite.get('doc_title', 'Document')}** "
                            f"(Page {cite.get('page_number', '?')} | Section: {cite.get('section_path', '—')})"
                        )
                        if cite.get("source_url"):
                            st.caption(f"URL: {cite['source_url']}")
                        if cite.get("snippet"):
                            st.caption(cite["snippet"][:300])

            st.metric(
                "Safety Grounding Confidence",
                f"{confidence:.2f}",
                delta=confidence_label,
                delta_color="normal" if confidence >= 0.4 else "inverse",
            )

            pipeline_aborted = check_barge_in()

            # 4. Translate back
            st.session_state.pipeline_status["translation"] = "running"
            with pipeline_ph:
                render_pipeline(st.session_state.pipeline_status)

            try:
                clean_rag_response = strip_markdown(rag_response)
                translated_response = translator.translate_from_english(clean_rag_response, src_lang)
                st.subheader(f"Response in {SUPPORTED_LANGUAGES.get(src_lang, src_lang)}")
                st.write(translated_response)
            except Exception as e:
                st.warning(f"Translation back failed: {e}")
                translated_response = rag_response

            st.session_state.pipeline_status["translation"] = "completed"
            pipeline_aborted = check_barge_in()

            # 5. TTS
            if not pipeline_aborted:
                st.session_state.pipeline_status["tts"] = "running"
                with pipeline_ph:
                    render_pipeline(st.session_state.pipeline_status)

                st.subheader("Voice Playback")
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

                        if not check_barge_in():
                            success = synthesize_audio_to_file(tts_engine, speech_text, speaker_desc, audio_out_path)
                            if success:
                                with open(audio_out_path, "rb") as f:
                                    audio_bytes = f.read()
                                st.audio(audio_bytes, format="audio/wav")
                                st.success("Voice response synthesized successfully!")
                            else:
                                st.error("Failed to synthesize speech.")
                    except Exception as e:
                        st.error(f"Speech synthesis error: {e}")

                st.session_state.pipeline_status["tts"] = "completed"

        if pipeline_aborted:
            st.info("🛑 Pipeline interrupted — new speech detected.")
            st.session_state.pipeline_status = {}
            st.rerun()

    st.session_state.pipeline_status = {}

    # Save turn
    elapsed_ms = (time.time() - t_start) * 1000
    assistant_msg = {
        "role": "assistant",
        "content": translated_response or rag_response,
        "timestamp": time.strftime("%H:%M:%S"),
        "extra": {
            "citations": citations,
            "confidence": confidence,
            "confidence_label": confidence_label,
            "latency_ms": elapsed_ms,
            "intermediate_results": {},
        },
    }
    st.session_state.messages.append(assistant_msg)
    st.session_state.conversation_history.append({
        "query": raw_transcription,
        "response": translated_response or rag_response,
        "metrics": {
            "total_latency_ms": elapsed_ms,
            "llm_latency_ms": elapsed_ms,
            "stt_latency_ms": 0,
            "translation_latency_ms": 0,
            "retrieval_latency_ms": 0,
            "tts_latency_ms": 0,
        },
        "citations": citations,
    })
    st.rerun()

# ===================================================================
# Display Chat Messages
# ===================================================================
render_chat_messages(st.session_state.messages)

if st.session_state.last_metrics:
    st.markdown("---")
    render_metric_cards(st.session_state.last_metrics)

if st.session_state.messages:
    last_msg = st.session_state.messages[-1]
    if last_msg.get("role") == "assistant":
        extra = last_msg.get("extra", {})
        if extra.get("citations"):
            with st.expander("🔎 Retrieval Explorer", expanded=False):
                render_retrieval_explorer(
                    extra["citations"],
                    confidence=extra.get("confidence"),
                )
        if extra.get("intermediate_results"):
            with st.expander("📊 Pipeline Details", expanded=False):
                render_intermediate_results(extra["intermediate_results"])

st.markdown("</div>", unsafe_allow_html=True)
