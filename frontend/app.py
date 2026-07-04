import streamlit as st

st.set_page_config(
    page_title="BankAssist — Multilingual AI Voice Assistant",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

with open("frontend/assets/style.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

theme = st.session_state.get("theme", "light")
st.markdown(f'<div data-theme="{theme}">', unsafe_allow_html=True)

from frontend.components.header import render_header
from frontend.components.sidebar import render_sidebar
from frontend.services.api import init_session_state, get_api

init_session_state()
render_header()
render_sidebar()

st.markdown("## 🏦 Welcome to BankAssist")

st.markdown(
    """
    <div class="card" style="text-align:center;padding:3rem 2rem;">
        <span style="font-size:3rem;">🏦</span>
        <h2 style="margin:1rem 0 0.5rem;">Multilingual AI Banking Voice Assistant</h2>
        <p style="color:var(--text-secondary);max-width:600px;margin:0 auto 1.5rem;">
            Voice-powered banking assistant supporting 10+ Indian languages.
            Ask about KYC, account services, loans, and more.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

col1, col2 = st.columns(2)
with col1:
    st.markdown(
        """
        <div class="card" style="cursor:pointer;">
            <div class="card-header">
                <h3 class="card-title">💬 Start Chatting</h3>
            </div>
            <p style="color:var(--text-secondary);font-size:0.9rem;">
                Type or speak your banking query. Get AI-powered answers 
                with source citations in real-time.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col2:
    st.markdown(
        """
        <div class="card">
            <div class="card-header">
                <h3 class="card-title">⚡ Quick Actions</h3>
            </div>
            <p style="color:var(--text-secondary);font-size:0.9rem;">
                Navigate to <strong>Chat</strong> for conversations,
                <strong>Analytics</strong> for performance metrics, or
                <strong>Benchmark</strong> to test the pipeline.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

api = get_api()
health = st.session_state.health_cache or api.health_check()
components = health.get("components", {})

st.markdown("### System Overview")
comp_cols = st.columns(len(components) if components else 1)
for idx, (name, info) in enumerate(components.items()):
    with comp_cols[idx]:
        status = info.get("status", "?")
        icon = "✅" if status == "OK" else "❌"
        st.metric(
            label=name,
            value=f"{icon} {status}",
            delta=info.get("message", ""),
        )

st.markdown("### Navigation")
nav_cols = st.columns(4)
pages = [
    ("💬 Chat", "Chat", "Have a conversation"),
    ("📈 Analytics", "Analytics", "View performance metrics"),
    ("🧪 Benchmark", "Benchmark", "Test and measure"),
    ("⚙️ Settings", "Settings", "Configure the app"),
]
for idx, (icon_name, page, desc) in enumerate(pages):
    with nav_cols[idx]:
        st.page_link(
            f"pages/{page}.py",
            label=f"{icon_name}",
            help=desc,
            use_container_width=True,
        )

st.markdown("</div>", unsafe_allow_html=True)

st.caption("BankAssist v1.0 — Hackathon Project")
