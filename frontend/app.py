import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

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

st.page_link(
    "pages/Chat.py",
    label="💬 Start Chatting — Type or speak your banking query. Get AI-powered answers with source citations in real-time.",
    help="Open the chat interface",
    use_container_width=True,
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
pages = [
    ("💬 Chat", "Chat", "Have a conversation"),
    ("📜 History", "History", "View past session summaries"),
    ("📈 Analytics", "Analytics", "View performance metrics"),
    ("📂 Documents", "Documents", "Browse indexed documents"),
    ("⚙️ Settings", "Settings", "Configure the app"),
]
nav_cols = st.columns(len(pages))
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
