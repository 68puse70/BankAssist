import time
from datetime import datetime

import streamlit as st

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
from frontend.components.audio import render_audio_input, save_uploaded_audio, cleanup_audio
from frontend.components.metrics import render_metric_cards
from frontend.services.api import get_api, init_session_state

init_session_state()
render_header()
render_sidebar()

st.markdown("## 💬 Conversation")

api = get_api()

render_chat_messages(st.session_state.messages)

with st.container():
    audio_file, audio_bytes = render_audio_input()
    text_input = st.chat_input("Type your banking query here...")

    col1, col2 = st.columns([1, 5])
    with col1:
        submit = st.button("🚀 Send", type="primary", use_container_width=True)

    if submit or (audio_file and st.session_state.get("process_audio")):
        if text_input:
            _handle_message(api, text_input)
        elif audio_file:
            st.info("Audio processing: sending file path to backend...")
            _handle_message(api, f"[Audio upload: {audio_file.name}]")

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


def _handle_message(api, message):
    st.session_state.pipeline_status = {
        "audio": "completed",
        "stt": "completed",
        "translation": "completed",
        "rag": "running",
        "llm": "pending",
        "tts": "pending",
    }

    st.session_state.messages.append({
        "role": "user",
        "content": message,
        "timestamp": datetime.now().strftime("%H:%M:%S"),
    })

    pipeline_ph = st.empty()
    with pipeline_ph:
        render_pipeline(st.session_state.pipeline_status)

    with st.spinner(""):
        st.session_state.pipeline_status["rag"] = "completed"
        st.session_state.pipeline_status["llm"] = "running"
        with pipeline_ph:
            render_pipeline(st.session_state.pipeline_status)

        start = time.time()
        result = api.chat_sync(
            session_id=st.session_state.session_id,
            user_id=st.session_state.user_id,
            message=message,
        )
        elapsed_ms = (time.time() - start) * 1000

    if "error" in result:
        st.session_state.pipeline_status["llm"] = "failed"
        with pipeline_ph:
            render_pipeline(st.session_state.pipeline_status)
        assistant_msg = {
            "role": "assistant",
            "content": f"⚠️ **Error:** {result['error']}",
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "extra": {},
        }
    else:
        st.session_state.pipeline_status["llm"] = "completed"
        st.session_state.pipeline_status["tts"] = "completed"
        with pipeline_ph:
            render_pipeline(st.session_state.pipeline_status)

        st.session_state.last_metrics = {
            "total_latency_ms": elapsed_ms,
            "llm_latency_ms": elapsed_ms,
            "stt_latency_ms": 0,
            "translation_latency_ms": 0,
            "retrieval_latency_ms": 0,
            "tts_latency_ms": 0,
        }

        confidence = result.get("confidence", 0)
        assistant_msg = {
            "role": "assistant",
            "content": result.get("answer", ""),
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "extra": {
                "citations": result.get("citations", []),
                "confidence": confidence,
                "confidence_label": result.get(
                    "confidence_label",
                    "High" if confidence > 0.7 else "Medium" if confidence > 0.4 else "Low",
                ),
                "latency_ms": elapsed_ms,
                "intermediate_results": {},
            },
        }

        st.session_state.conversation_history.append({
            "query": message,
            "response": result.get("answer", ""),
            "metrics": dict(st.session_state.last_metrics),
            "citations": result.get("citations", []),
        })

    st.session_state.messages.append(assistant_msg)
    st.session_state.pipeline_status = {}
    st.rerun()
