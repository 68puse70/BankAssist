import os
import tempfile
from pathlib import Path

import streamlit as st


def render_audio_input():
    st.markdown("### 🎤 Voice Input")

    input_mode = st.radio(
        "Input Mode",
        options=["Record Audio", "Upload Audio"],
        horizontal=True,
        key="audio_input_mode",
        label_visibility="collapsed",
    )

    audio_file = None
    audio_bytes = None

    if input_mode == "Record Audio":
        audio_bytes = _render_recorder()
    elif input_mode == "Upload Audio":
        audio_file = _render_uploader()

    return audio_file, audio_bytes


def _render_recorder():
    st.info(
        "💡 Use the browser's built-in microphone. "
        "Click Start to begin recording, then Stop to finish."
    )

    if "is_recording" not in st.session_state:
        st.session_state.is_recording = False

    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        if not st.session_state.is_recording:
            if st.button("🔴 Start Recording", use_container_width=True, type="primary"):
                st.session_state.is_recording = True
                st.rerun()
        else:
            if st.button("⏹️ Stop Recording", use_container_width=True, type="primary"):
                st.session_state.is_recording = False
                st.rerun()

    if st.session_state.is_recording:
        st.markdown(
            """
            <div style="display:flex;align-items:center;gap:0.5rem;padding:0.5rem;">
                <span style="color:#c62828;font-size:1.2rem;">●</span>
                <span style="animation:pulse 1.5s infinite;">Recording...</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.caption(
        "Streamlit's built-in audio recording is limited. "
        "For production, use streamlit-audiorec or a custom component."
    )
    return None


def _render_uploader():
    uploaded = st.file_uploader(
        "Upload an audio file",
        type=["wav", "mp3", "flac", "ogg", "m4a"],
        label_visibility="collapsed",
        key="audio_uploader",
    )

    if uploaded is not None:
        file_size_mb = len(uploaded.getvalue()) / (1024 * 1024)

        st.markdown(
            f"""
            <div class="upload-zone has-file" style="padding:1rem;">
                <b>📂 {uploaded.name}</b><br>
                <span style="font-size:0.8rem;color:var(--text-muted);">
                    {file_size_mb:.1f} MB |
                    {uploaded.type or "Unknown format"}
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.audio(uploaded, format=uploaded.type)

        return uploaded

    return None


def save_uploaded_audio(uploaded_file) -> str:
    """Save uploaded audio to a temp file and return the path."""
    suffix = Path(uploaded_file.name).suffix or ".wav"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(uploaded_file.getvalue())
        return tmp.name


def cleanup_audio(path: str):
    try:
        if path and os.path.exists(path):
            os.unlink(path)
    except Exception:
        pass
