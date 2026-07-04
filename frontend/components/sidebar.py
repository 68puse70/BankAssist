import streamlit as st
from frontend.services.api import get_api, generate_session_id

LANGUAGES = {
    "en": "English",
    "hi": "Hindi",
    "mr": "Marathi",
    "bn": "Bengali",
    "ta": "Tamil",
    "te": "Telugu",
    "gu": "Gujarati",
    "kn": "Kannada",
    "ml": "Malayalam",
    "pa": "Punjabi",
    "or": "Odia",
    "ur": "Urdu",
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

        st.markdown("### 🎨 Theme")
        theme = st.radio(
            "Theme",
            options=["Light", "Dark"],
            index=0 if st.session_state.theme == "light" else 1,
            horizontal=True,
            key="theme_radio",
            label_visibility="collapsed",
        )
        new_theme = theme.lower()
        if new_theme != st.session_state.theme:
            st.session_state.theme = new_theme
            st.rerun()

        st.markdown("### 🔊 Voice")
        voice_options = {
            "default": "Default Female",
            "male": "Default Male",
        }
        st.selectbox(
            "TTS Voice",
            options=list(voice_options.keys()),
            format_func=lambda x: voice_options[x],
            key="voice_selector",
            label_visibility="collapsed",
        )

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
                    st.success("Session closed and summarized!")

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
