import streamlit as st

STAGES = [
    {"key": "audio", "icon": "🎤", "label": "Audio Capture"},
    {"key": "stt", "icon": "📝", "label": "Speech-to-Text"},
    {"key": "translation", "icon": "🌐", "label": "Translation"},
    {"key": "rag", "icon": "🔍", "label": "Conversational RAG"},
    {"key": "llm", "icon": "🧠", "label": "LLM Response"},
    {"key": "tts", "icon": "🔊", "label": "Text-to-Speech"},
]

STATUS_ICONS = {
    "pending": "⏳",
    "running": "🔄",
    "completed": "✅",
    "failed": "❌",
}


def render_pipeline(pipeline_status: dict):
    st.markdown("### 🔄 Processing Pipeline")

    st.markdown('<div class="pipeline-container">', unsafe_allow_html=True)

    for i, stage in enumerate(STAGES):
        key = stage["key"]
        status = pipeline_status.get(key, "pending")
        icon = STATUS_ICONS.get(status, "⏳")
        cls = ""
        if status == "running":
            cls = "active"
        elif status == "completed":
            cls = "completed"
        elif status == "failed":
            cls = "failed"

        status_labels = {
            "pending": "Waiting...",
            "running": "Running...",
            "completed": "Completed",
            "failed": "Failed",
        }
        status_text = status_labels.get(status, "Waiting...")

        st.markdown(
            f"""
            <div class="pipeline-stage {cls}">
                <span class="stage-icon">{stage["icon"]}</span>
                <span class="stage-name">{stage["label"]}</span>
                <span class="stage-status">{icon} {status_text}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if i < len(STAGES) - 1:
            st.markdown(
                '<div class="pipeline-connector"></div>',
                unsafe_allow_html=True,
            )

    st.markdown("</div>", unsafe_allow_html=True)


def animate_pipeline(results: dict):
    pipeline_status = {}

    for stage in STAGES:
        key = stage["key"]
        if key in results:
            if results[key].get("error"):
                pipeline_status[key] = "failed"
            else:
                pipeline_status[key] = "completed"
        else:
            pipeline_status[key] = "completed" if results.get("llm") else "pending"

    render_pipeline(pipeline_status)
