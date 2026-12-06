import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st

st.set_page_config(
    page_title="Settings — BankAssist",
    page_icon="⚙️",
    layout="wide",
)

with open("frontend/assets/style.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

from frontend.components.header import render_header
from frontend.components.sidebar import render_sidebar as _rs
from frontend.services.api import get_api, init_session_state


def run():
    init_session_state()
    render_header()
    _rs()

    st.markdown("## ⚙️ Settings")

    tab1, tab2, tab3 = st.tabs(
        ["General", "Backend", "Audio"]
    )

    with tab1:
        _render_general_settings()
    with tab2:
        _render_backend_settings()
    with tab3:
        _render_audio_settings()


def _render_general_settings():
    st.markdown("### General Configuration")

    theme = st.selectbox(
        "Theme",
        options=["Light", "Dark"],
        index=0 if st.session_state.theme == "light" else 1,
        help="Switch between light and dark mode.",
    )
    if theme.lower() != st.session_state.theme:
        st.session_state.theme = theme.lower()
        st.rerun()

    language = st.selectbox(
        "Default Language",
        options=["en", "hi", "mr", "bn", "ta", "te", "gu", "kn", "ml"],
        format_func=lambda x: {
            "en": "English",
            "hi": "Hindi",
            "mr": "Marathi",
            "bn": "Bengali",
            "ta": "Tamil",
            "te": "Telugu",
            "gu": "Gujarati",
            "kn": "Kannada",
            "ml": "Malayalam",
        }.get(x, x),
        index=["en", "hi", "mr", "bn", "ta", "te", "gu", "kn", "ml"].index(
            st.session_state.language
        ),
        help="Select the input language for speech recognition.",
    )
    if language != st.session_state.language:
        st.session_state.language = language
        st.rerun()

    st.divider()

    st.markdown("### Session Management")
    st.caption(f"**Session ID:** `{st.session_state.session_id}`")
    st.caption(f"**User ID:** `{st.session_state.user_id}`")

    if st.button("🔄 Generate New Session", use_container_width=True, type="secondary"):
        from frontend.services.api import generate_session_id

        st.session_state.session_id = generate_session_id()
        st.rerun()

    if st.button("🗑️ Clear All Data", type="secondary", use_container_width=True):
        keys = ["messages", "conversation_history", "last_metrics",
                "pipeline_status"]
        for k in keys:
            if k in st.session_state:
                del st.session_state[k]
        st.session_state.messages = []
        st.session_state.conversation_history = []
        st.rerun()


def _render_backend_settings():
    st.markdown("### Backend Connection")

    current_url = st.session_state.get("api_base_url", "http://localhost:8000")

    new_url = st.text_input(
        "API Base URL",
        value=current_url,
        help="The URL where the FastAPI backend is running.",
    )

    test_btn = st.button("🔌 Test Connection", use_container_width=True)
    if test_btn:
        api = get_api()
        saved_url = api.base_url
        api.base_url = new_url.rstrip("/")
        health = api.health_check()
        api.base_url = saved_url

        if health.get("status") == "UNHEALTHY" and "error" in health:
            st.error(f"Connection failed: {health['error']}")
        else:
            st.success(f"Connected! Backend status: {health.get('status', 'UNKNOWN')}")
            st.json(health)

    if new_url != current_url:
        if st.button("💾 Save URL", type="primary", use_container_width=True):
            st.session_state.api_base_url = new_url.rstrip("/")
            st.cache_data.clear()
            st.success("URL saved!")
            st.rerun()

    st.divider()

    st.markdown("### Backend Actions")

    api = get_api()

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 Trigger Reindex", use_container_width=True, type="secondary"):
            with st.spinner("Triggering reindex..."):
                result = api.trigger_reindex(background=True)
            if "error" in result:
                st.error(result["error"])
            else:
                st.success(f"Reindex {result.get('status', 'triggered')}!")
                st.json(result)

    with col2:
        if st.button("🔍 Check Health", use_container_width=True, type="secondary"):
            with st.spinner("Checking health..."):
                health = api.health_check()
            st.json(health)

    st.divider()

    st.markdown("### API Endpoints Reference")
    endpoints = [
        ("GET", "/api/v1/health", "System health check"),
        ("POST", "/api/v1/chat", "Send a chat message"),
        ("POST", "/api/v1/upload", "Upload a PDF document"),
        ("POST", "/api/v1/reindex", "Reindex all documents"),
        ("GET", "/api/v1/status", "System status"),
        ("POST", "/api/v1/session/{id}/close", "Close a session"),
    ]
    for method, path, desc in endpoints:
        st.caption(f"**{method}** `{path}` — {desc}")


def _render_audio_settings():
    st.markdown("### Audio Configuration")

    st.selectbox(
        "Input Device",
        options=["Default Microphone", "System Default"],
        index=0,
        help="Select the audio input device.",
    )

    st.slider(
        "Recording Sensitivity",
        min_value=0.0,
        max_value=1.0,
        value=0.5,
        step=0.1,
        help="Adjust microphone sensitivity.",
    )

    st.selectbox(
        "Sample Rate",
        options=[8000, 16000, 44100, 48000],
        index=1,
        format_func=lambda x: f"{x} Hz",
        help="Audio sample rate for recording.",
    )

    st.divider()
    st.markdown("### Upload Settings")
    st.multiselect(
        "Accepted Audio Formats",
        options=["wav", "mp3", "flac", "ogg", "m4a"],
        default=["wav", "mp3", "flac"],
        help="Select which audio formats to accept for upload.",
    )

    st.number_input(
        "Max Upload Size (MB)",
        min_value=1,
        max_value=100,
        value=25,
        help="Maximum file size for audio uploads.",
    )


def _render_about():
    st.markdown("### About BankAssist")

    st.markdown(
        """
        **BankAssist** is a multilingual AI-powered banking voice assistant.

        Built with:
        - 🎤 **Speech-to-Text**: Whisper / Faster-Whisper
        - 🌐 **Translation**: DeepL when configured, then Google Translate and MyMemory
        - 🔍 **RAG**: ChromaDB + BGE-M3 Embeddings + Hybrid Retrieval
        - 🧠 **LLM**: Qwen3-4B (local) or OpenRouter (remote)
        - 🔊 **Text-to-Speech**: Coqui TTS / OpenTTS
        - 🖥️ **Frontend**: Streamlit
        - ⚡ **Backend**: FastAPI

        ---
        **Version:** 1.0.0
        **Target:** Indian Banking Services
        **Made for:** Hackathon
        """
    )

    st.markdown("#### Current Configuration")

    config_info = {
        "Theme": st.session_state.theme,
        "Language": st.session_state.language,
        "Session ID": st.session_state.session_id[:16] + "...",
        "User ID": st.session_state.user_id[:16] + "...",
        "API URL": st.session_state.api_base_url,
        "Messages": len(st.session_state.messages),
        "Conversation Turns": len(st.session_state.conversation_history),
    }

    for label, value in config_info.items():
        st.caption(f"**{label}:** `{value}`")


if __name__ == "__main__":
    run()
