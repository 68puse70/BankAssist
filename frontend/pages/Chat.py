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
<<<<<<< HEAD
st.markdown(f'<style>:root {{ color-scheme: {theme}; }}</style>', unsafe_allow_html=True)
=======
st.markdown(f'<div data-theme="{theme}">', unsafe_allow_html=True)
>>>>>>> 71be130d9d38a40a284fea945bf22cc6dff3507c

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

<<<<<<< HEAD
def wav_bytes_to_audio_array(wav_bytes: bytes) -> np.ndarray:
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
                    st.session_state.latest_transcription = item["text"]
                    st.session_state.all_transcriptions.append({
                        "time": time.strftime("%H:%M:%S"),
                        "segment_id": item["segment_id"],
                        "text": item["text"],
                    })
                    st.session_state.drain_counter += 1
                    print(f"[DRAIN] transcription seg={item['segment_id']} text='{item['text'][:60]}'")
                    for seg in st.session_state.audio_segments:
                        if seg["segment_id"] == item["segment_id"]:
                            seg["text"] = item["text"]
                            try:
                                eng = get_translator().translate_to_english(item["text"], src_lang)
                                seg["translation_fallback"] = get_translator().used_fallback()
                            except Exception:
                                eng = item["text"]
                                seg["translation_fallback"] = True
                            seg["english_text"] = eng
                            seg["edited_text"] = eng
                            break
                elif tp == "barge_in":
                    st.session_state.tts_version += 1
                elif tp == "heartbeat":
                    st.session_state.frame_count = item["frames"]
                elif tp == "stt_status":
                    st.session_state.stt_status = item["status"]
    except queue.Empty:
        pass

=======
>>>>>>> 71be130d9d38a40a284fea945bf22cc6dff3507c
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
<<<<<<< HEAD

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
if "latest_transcription" not in st.session_state:
    st.session_state.latest_transcription = None
if "all_transcriptions" not in st.session_state:
    st.session_state.all_transcriptions = []
if "drain_counter" not in st.session_state:
    st.session_state.drain_counter = 0
if "segment_id_counter" not in st.session_state:
    st.session_state.segment_id_counter = [0]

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
        if st.session_state.audio_segments:
            segs = st.session_state.audio_segments
            for i, s in enumerate(segs):
                status = "✅ submitted" if s.get("submitted") else ("⏳ transcribing" if s["text"] is None else "📝 pending")
                st.write(f"  Seg {i}: {status} — text={'yes' if s['text'] else 'no'}, eng={'yes' if s.get('edited_text') else 'no'}")
        st.write(f"**VAD loaded:** {'✅' if st.session_state.get('vad') else '❌'}")
        st.write(f"**Mic state:** {'🔊 ON' if st.session_state.mic_on else '🔇 OFF'}")
        st.write(f"**Drain counter:** {st.session_state.drain_counter}")
        st.write(f"**Audio events in queue:** {st.session_state.result_queue.qsize() if st.session_state.result_queue else 0}")

    drain_result_queue(src_lang)

    # Remove ALL submitted segments immediately — they have already been
    # appended to chat history so there is no reason to keep them in
    # audio_segments.  Leaving them around caused new segments from a
    # recycled processor (which resets _segment_counter) to collide
    # with the old IDs and have their transcription text silently
    # written into the already-submitted (wrong) segment dict.
    st.session_state.audio_segments = [
        s for s in st.session_state.audio_segments if not s["submitted"]
    ]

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

    # ------------------------------------------------------------------
    # LATEST TRANSCRIPTION — always visible, independent of segment UI
    # ------------------------------------------------------------------
    if st.session_state.get("latest_transcription"):
        st.markdown(
            f"<div style='padding:10px 15px; background:#f0f8ff; border-left:4px solid #1976d2; "
            f"border-radius:4px; margin:10px 0;'>"
            f"🎤 <strong>Latest Transcription:</strong> "
            f"<span style='font-size:1.1em;'>{st.session_state.latest_transcription}</span>"
            f"</div>",
            unsafe_allow_html=True,
        )

    # Audio segments management
    if st.session_state.audio_segments:
        st.markdown(f"### Recorded Audio ({len(st.session_state.audio_segments)} segment(s))")
        for seg in st.session_state.audio_segments:
            with st.container():
                st.audio(seg["audio_wav"], format="audio/wav")
                text = seg.get("text") or ""
                eng = seg.get("edited_text") or seg.get("english_text") or ""
                submitted = seg.get("submitted", False)

                if submitted:
                    st.markdown(f"🎤 **Original:** {text}" if text else "🎤 *waiting for transcription...*")
                    st.markdown(f"🔠 **English:** {eng}" if eng else "")
                    fb = seg.get("translation_fallback", False)
                    label = "⚠️ via MyMemory" if fb else "✅ via Google"
                    st.markdown(f"{label} — ✅ Submitted")
                else:
                    if not text:
                        col_spinner, col_discard = st.columns([3, 1])
                        with col_spinner:
                            st.info("⏳ Transcribing...")
                        with col_discard:
                            if st.button("🗑 Discard", key=f"seg_{seg['segment_id']}_discard"):
                                st.session_state.audio_segments.remove(seg)
                                st.rerun()
                    else:
                        st.markdown(f"🎤 **Original:** {text}")
                        edited = st.text_area(
                            "English Transcript",
                            value=eng or text,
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
                st.info(f"🚀 Auto-submitting: \"{_seg['edited_text'][:60]}{'...' if len(_seg['edited_text']) > 60 else ''}\"")
                break  # process one utterance per render cycle

    if st.session_state.pending_submit is not None:
        user_input_text = st.session_state.pending_submit
        st.session_state.pending_submit = None
        query_submitted = True
        st.session_state._pending_english = user_input_text


# ===================================================================
# QUERY PROCESSING
# ===================================================================
if query_submitted:
    st.session_state._pipeline_running = True
    st.session_state._pipeline_completed_at = 0.0
    st.session_state.pipeline_status = {
        "audio": "completed", "stt": "running", "translation": "pending",
        "rag": "pending", "llm": "pending", "tts": "pending",
    }

    # Store user message
    original = st.session_state.get("latest_transcription", "")
    display_content = user_input_text
    if original and original != user_input_text:
        display_content = f"🗣 {original}\n\n🔤 {user_input_text}"
    st.session_state.messages.append({
        "role": "user",
        "content": display_content,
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
            st.session_state._pipeline_running = False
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
        drain_result_queue(src_lang)
        pipeline_aborted = check_barge_in()
        rag_response = ""
        confidence = 0.0
        confidence_label = "UNKNOWN"
        citations = []
        latency = 0.0
        translated_response = ""
        tts_success = False
        audio_bytes = None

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
                        page_str = f"Page {cite['page_number']}" if cite.get("page_number") else ""
                        section_str = f"Section: {cite['section_path']}" if cite.get("section_path") else ""
                        parts = [p for p in [page_str, section_str] if p]
                        meta = f" ({', '.join(parts)})" if parts else ""
                        st.markdown(
                            f"**{cite.get('doc_title', 'Document')}**{meta}"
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

            drain_result_queue(src_lang)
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
            drain_result_queue(src_lang)
            pipeline_aborted = check_barge_in()

            # 5. TTS
            enable_tts = st.session_state.get("enable_tts", True)
            if not pipeline_aborted and enable_tts:
                st.session_state.pipeline_status["tts"] = "running"
                with pipeline_ph:
                    render_pipeline(st.session_state.pipeline_status)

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

                        drain_result_queue(src_lang)
                        if not check_barge_in():
                            tts_success, audio_bytes = synthesize_audio_to_file(tts_engine, speech_text, speaker_desc, audio_out_path)
                            if tts_success:
                                st.success("Voice response synthesized successfully!")
                            else:
                                st.error("Failed to synthesize speech.")
                    except Exception as e:
                        st.error(f"Speech synthesis error: {e}")

                st.session_state.pipeline_status["tts"] = "completed"
            elif not pipeline_aborted and not enable_tts:
                st.session_state.pipeline_status["tts"] = "skipped"

        if pipeline_aborted:
            st.info("🛑 Pipeline interrupted — new speech detected.")
            st.session_state.pipeline_status = {}
            st.session_state._pipeline_running = False
            st.rerun()

    st.session_state.pipeline_status = {}

    # Save turn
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
    st.session_state._pipeline_completed_at = time.time()
    st.session_state._pipeline_running = False

# ===================================================================
# Display Chat Messages
=======
src_lang = st.session_state.language

# Additional state for TTS version tracking
if "tts_version" not in st.session_state:
    st.session_state.tts_version = 0

# ===================================================================
# Display Chat History
>>>>>>> 71be130d9d38a40a284fea945bf22cc6dff3507c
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


<<<<<<< HEAD
# Theme wrapper removed — the old open/close div approach caused invalid DOM
# and ghost text overlap when printing to PDF.

# Poll the transcription queue every 1s while mic is on.
# Placed at the bottom so the full page (header, messages, audio) is
# rendered before the sleep blocks the script.
# After a pipeline completes, actively wait out the 6s cooldown so the
# user has time to hear the TTS without interruption, then resume polling.
if input_type == "Live Microphone" and st.session_state.mic_on:
    pipeline_running = st.session_state.get("_pipeline_running", False)
    if not pipeline_running:
        last_done = st.session_state.get("_pipeline_completed_at", 0.0)
        if last_done > 0:
            wait = last_done + 6.0 - time.time()
            if wait > 0:
                time.sleep(wait)
            st.session_state._pipeline_completed_at = 0.0
        time.sleep(1.0)
        st.rerun()
=======
st.markdown("</div>", unsafe_allow_html=True)
>>>>>>> 71be130d9d38a40a284fea945bf22cc6dff3507c
