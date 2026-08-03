import streamlit as st
from frontend.services.api import get_api, generate_session_id

LANGUAGES = {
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

SPEAKERS = ["Rohit", "Madhur", "Aditi", "Karan", "Sushma"]
SPEAKER_DESCRIPTIONS = {
    "Rohit": "Rohit speaks Hindi at a moderate pace with a clear Indian accent and monotone tone.",
    "Madhur": "Madhur is a male speaker with a low-pitched, calm voice who speaks Hindi at a normal pace with a clear Indian accent.",
    "Aditi": "Aditi speaks Hindi at a normal pace in a calm, moderate-pitched voice with a clear Indian accent.",
    "Karan": "Karan speaks Hindi with a clear Indian accent in an engaging, high-pitched voice at a slightly faster pace than normal.",
    "Sushma": "Sushma speaks Hindi with a clear Indian accent in a soft, warm voice at a slightly faster pace than normal.",
}


def render_sidebar():
    with st.sidebar:
        st.markdown("## ⚙️ Settings")

        st.markdown("### 🔗 Backend")
        api_url = st.text_input(
            "API URL",
            value=st.session_state.api_base_url,
            key="api_url_input",
            label_visibility="collapsed",
            placeholder="http://localhost:8000",
        )
        if api_url != st.session_state.api_base_url:
            st.session_state.api_base_url = api_url.rstrip("/")
            st.cache_data.clear()
            st.rerun()

        st.markdown("### 🌐 Language")
        lang = st.selectbox(
            "Language",
            options=list(LANGUAGES.keys()),
            format_func=lambda x: f"{LANGUAGES[x]} ({x})",
            index=list(LANGUAGES.keys()).index(st.session_state.language),
            key="lang_selector",
            label_visibility="collapsed",
        )
        if lang != st.session_state.language:
            st.session_state.language = lang
            st.rerun()

        st.markdown("### 🔊 Voice Settings")
        enable_tts = st.checkbox(
            "Enable Voice Output (TTS)",
            value=st.session_state.get("enable_tts", True),
            key="enable_tts_checkbox",
            help="Uncheck to run fast RAG text responses without waiting for audio generation.",
        )
        if enable_tts != st.session_state.get("enable_tts", True):
            st.session_state.enable_tts = enable_tts
            st.rerun()

        speaker = st.selectbox(
            "TTS Speaker",
            options=SPEAKERS,
            index=SPEAKERS.index(st.session_state.get("speaker", "Rohit")),
            key="speaker_selector",
            label_visibility="collapsed",
            disabled=not enable_tts,
        )
        if speaker != st.session_state.get("speaker", "Rohit"):
            st.session_state.speaker = speaker
            st.rerun()
        st.caption(SPEAKER_DESCRIPTIONS.get(speaker, ""))

        st.divider()
        st.markdown("### 💬 Session")
        st.caption(f"Session: `{st.session_state.session_id[:8]}...`")
        st.caption(f"User: `{st.session_state.user_id[:12]}...`")

        col1, col2 = st.columns(2)
        with col1:
            if st.button(
                "🔄 New Session",
                use_container_width=True,
                type="secondary",
            ):
                st.session_state.session_id = generate_session_id()
                st.session_state.messages = []
                st.session_state.last_metrics = {}
                st.rerun()

        with col2:
            if st.button(
                "🗑️ Clear Chat",
                use_container_width=True,
                type="secondary",
            ):
                st.session_state.messages = []
                st.session_state.last_metrics = {}
                st.rerun()

        if st.session_state.messages:
            api = get_api()
            if st.button(
                "📋 Close & Summarize Session",
                use_container_width=True,
                type="secondary",
            ):
                with st.spinner("Summarizing session..."):
                    result = api.close_session(st.session_state.session_id)
                if "error" in result:
                    st.error(result["error"])
                else:
                    st.session_state.last_summary = result.get("summary", "")
                    st.session_state.last_quality_score = result.get("quality_score")
                    st.session_state.last_quality_label = result.get("quality_label")
                    st.success("Session closed and summarized!")

            if st.session_state.get("last_summary"):
                with st.expander("📄 Last Session Summary", expanded=False):
                    # Show quality badge if available
                    q_score = st.session_state.get("last_quality_score")
                    q_label = st.session_state.get("last_quality_label")
                    if q_score is not None and q_label is not None:
                        label_colors = {
                            "EXCELLENT": "🟢",
                            "GOOD": "🔵",
                            "FAIR": "🟡",
                            "POOR": "🔴",
                        }
                        emoji = label_colors.get(q_label, "⚪")
                        st.caption(
                            f"{emoji} **Summary Quality**: {q_label} ({q_score:.1%})"
                        )
                    st.markdown(st.session_state.last_summary)

        st.divider()
        st.markdown(
            """
        <div style="text-align:center;color:var(--text-muted);font-size:0.7rem;padding:1rem 0;">
            BankAssist v1.0<br>
            Made for Hackathon
        </div>
        """,
            unsafe_allow_html=True,
        )
