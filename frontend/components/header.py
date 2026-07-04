import time
import streamlit as st
from frontend.services.api import get_api


def render_header():
    api = get_api()

    now = time.time()
    if (
        st.session_state.health_cache is None
        or now - st.session_state.health_cache_time > 30
    ):
        st.session_state.health_cache = api.health_check()
        st.session_state.health_cache_time = now

    health = st.session_state.health_cache
    status = health.get("status", "UNHEALTHY")
    components = health.get("components", {})

    status_lower = status.lower()
    dot_class = {
        "healthy": "healthy",
        "degraded": "degraded",
        "unhealthy": "unhealthy",
    }.get(status_lower, "unhealthy")

    status_labels = {
        "healthy": "All Systems Operational",
        "degraded": "Degraded Performance",
        "unhealthy": "Service Disruption",
    }
    status_label = status_labels.get(status_lower, "Unknown")

    st.markdown(
        f"""
        <div class="bank-header">
            <div class="brand">
                <span class="logo-icon">🏦</span>
                <div class="title-group">
                    <h1>BankAssist</h1>
                    <p class="subtitle">Multilingual AI Banking Voice Assistant</p>
                </div>
            </div>
            <div class="status-badge">
                <span class="status-dot {dot_class}"></span>
                <span>{status_label}</span>
                <span style="opacity:0.6;font-size:0.7rem;margin-left:0.5rem;">
                    {len([c for c in components.values() if c.get("status") == "OK"])}/
                    {len(components)} OK
                </span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
