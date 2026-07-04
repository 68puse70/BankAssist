import sys
import sqlite3
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="Analytics — BankAssist",
    page_icon="📈",
    layout="wide",
)

with open("frontend/assets/style.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

from frontend.components.header import render_header
from frontend.components.sidebar import render_sidebar as _rs
from frontend.components.metrics import render_analytics_charts
from frontend.services.api import get_api, init_session_state


def get_db_metrics():
    db_path = Path("data/assistant.db")
    if not db_path.exists():
        return {"sessions": 0, "turns": 0, "avg_latency": 0.0, "refusals": 0}
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM sessions")
            sessions = cursor.fetchone()[0] or 0
            cursor.execute("SELECT COUNT(*), AVG(latency_ms) FROM interactions")
            turn_row = cursor.fetchone()
            turns = turn_row[0] or 0
            avg_latency = turn_row[1] or 0.0
            cursor.execute("SELECT COUNT(*) FROM interactions WHERE confidence < 0.4 AND confidence IS NOT NULL")
            refusals = cursor.fetchone()[0] or 0
            return {"sessions": sessions, "turns": turns, "avg_latency": avg_latency, "refusals": refusals}
    except Exception:
        return {"sessions": 0, "turns": 0, "avg_latency": 0.0, "refusals": 0}


def get_recent_interactions():
    db_path = Path("data/assistant.db")
    if not db_path.exists():
        return []
    try:
        with sqlite3.connect(db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(
                "SELECT session_id, timestamp, original_text, english_translation, llm_response, translated_response, confidence, latency_ms FROM interactions ORDER BY timestamp DESC LIMIT 20"
            )
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    except Exception:
        return []


def run():
    init_session_state()
    render_header()
    _rs()

    st.markdown("## 📈 Performance Analytics")

    api = get_api()

    tab1, tab2, tab3, tab4 = st.tabs(["Dashboard", "Latency Breakdown", "Database Logs", "System Status"])

    with tab1:
        _render_dashboard()

    with tab2:
        _render_latency_breakdown()

    with tab3:
        _render_db_logs()

    with tab4:
        _render_system_status(api)


def _render_dashboard():
    history = st.session_state.get("conversation_history", [])

    st.markdown("### Conversation Performance")
    render_analytics_charts(history)

    if history:
        totals = pd.DataFrame(
            [
                {
                    "Turn": i + 1,
                    "Total Latency (s)": h.get("metrics", {}).get("total_latency_ms", 0) / 1000,
                    "RTF": h.get("metrics", {}).get("rtf", 0),
                }
                for i, h in enumerate(history)
            ]
        )

        if not totals.empty:
            st.markdown("#### Quick Stats")
            cols = st.columns(4)
            with cols[0]:
                avg_total = totals["Total Latency (s)"].mean()
                st.metric("Avg Response Time", f"{avg_total:.1f}s")
            with cols[1]:
                if "RTF" in totals.columns:
                    avg_rtf = totals["RTF"].mean()
                    st.metric("Avg RTF", f"{avg_rtf:.2f}x")
            with cols[2]:
                total_queries = len(history)
                st.metric("Total Queries", total_queries)
            with cols[3]:
                avg_citations = sum(
                    len(h.get("citations", [])) for h in history
                ) / max(len(history), 1)
                st.metric("Avg Sources/Query", f"{avg_citations:.1f}")
    else:
        st.info("No conversation data yet. Start chatting to see analytics.")


def _render_latency_breakdown():
    history = st.session_state.get("conversation_history", [])

    if not history:
        st.info("No data to display. Start a conversation first.")
        return

    records = []
    for i, h in enumerate(history):
        m = h.get("metrics", {})
        if m.get("total_latency_ms"):
            records.append(
                {
                    "Turn": i + 1,
                    "STT": m.get("stt_latency_ms", 0) / 1000,
                    "Translation": m.get("translation_latency_ms", 0) / 1000,
                    "Retrieval": m.get("retrieval_latency_ms", 0) / 1000,
                    "LLM": m.get("llm_latency_ms", 0) / 1000,
                    "TTS": m.get("tts_latency_ms", 0) / 1000,
                }
            )

    if not records:
        st.info("No latency data recorded yet.")
        return

    df = pd.DataFrame(records)
    latency_cols = ["STT", "Translation", "Retrieval", "LLM", "TTS"]

    st.markdown("#### Per-Stage Latency (seconds)")
    st.dataframe(df[["Turn"] + latency_cols], use_container_width=True)

    st.markdown("#### Average Latency by Stage")
    avg_latency = df[latency_cols].mean().reset_index()
    avg_latency.columns = ["Stage", "Avg Latency (s)"]
    st.bar_chart(avg_latency.set_index("Stage"), use_container_width=True)

    st.markdown("#### Stage Contribution")
    latest = df.iloc[-1] if not df.empty else None
    if latest is not None:
        stage_data = pd.DataFrame(
            {
                "Stage": latency_cols,
                "Latency (s)": [latest[col] for col in latency_cols],
            }
        )
        st.bar_chart(stage_data.set_index("Stage"), use_container_width=True)


def _render_db_logs():
    st.markdown("### Database Logs & Metrics")

    metrics = get_db_metrics()
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Sessions", metrics["sessions"])
    with col2:
        st.metric("Dialogue Turns", metrics["turns"])
    with col3:
        st.metric("Avg RAG Latency", f"{metrics['avg_latency']:.1f} ms")
    with col4:
        st.metric("Safety Refusals", metrics["refusals"])

    st.subheader("Recent Interaction Logs")
    logs = get_recent_interactions()
    if logs:
        df = pd.DataFrame(logs)
        df.columns = [
            "Session ID", "Timestamp", "User Text", "English Translation",
            "English Answer", "Translated Answer", "Confidence", "Latency (ms)",
        ]
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No logs currently recorded in assistant.db.")


def _render_system_status(api):
    st.markdown("### System Status")

    with st.spinner("Checking system health..."):
        health = api.health_check()
        status_data = api.system_status()

    st.markdown("#### Backend Health")
    health_status = health.get("status", "UNKNOWN")
    status_color = (
        "success" if health_status == "HEALTHY" else "warning" if health_status == "DEGRADED" else "error"
    )
    st.markdown(f"**Status:** :{status_color}[{health_status}]")

    components = health.get("components", {})
    if components:
        st.markdown("##### Components")
        comp_data = []
        for name, info in components.items():
            comp_data.append(
                {
                    "Component": name,
                    "Status": info.get("status", "?"),
                    "Latency (ms)": info.get("latency_ms", "—"),
                    "Message": info.get("message", ""),
                }
            )
        st.dataframe(pd.DataFrame(comp_data), use_container_width=True)

    st.markdown("#### System Info")
    if "error" not in status_data:
        sys_info = status_data.get("system", {})
        db_info = status_data.get("database", {})

        cols = st.columns(3)
        with cols[0]:
            st.metric("App", status_data.get("app_name", "—"))
        with cols[1]:
            st.metric("Version", status_data.get("version", "—"))
        with cols[2]:
            st.metric("Environment", status_data.get("environment", "—"))

        if sys_info:
            cols = st.columns(3)
            with cols[0]:
                st.metric("Active Sessions", sys_info.get("total_active_sessions", 0))
            with cols[1]:
                mem = sys_info.get("process_memory_rss_mb", 0)
                st.metric("Memory (RSS)", f"{mem:.0f} MB")
            with cols[2]:
                st.metric("CPU", f"{sys_info.get('cpu_percent', 0):.1f}%")

        if db_info:
            st.markdown("##### Database Stats")
            cols = st.columns(4)
            with cols[0]:
                st.metric("Documents", db_info.get("indexed_documents_count", 0))
            with cols[1]:
                st.metric("Main Chunks", db_info.get("main_chunks_count", 0))
            with cols[2]:
                st.metric("Parent Chunks", db_info.get("parent_chunks_count", 0))
            with cols[3]:
                st.metric("Vector Dim", db_info.get("vector_dimension", "—"))
    else:
        st.error(f"Could not fetch system status: {status_data.get('error')}")


if __name__ == "__main__":
    run()
