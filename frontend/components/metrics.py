import streamlit as st
import pandas as pd


def render_metric_cards(metrics: dict):
    if not metrics:
        return

    st.markdown("### 📊 Performance Metrics")

    cards = {
        "STT": metrics.get("stt_latency_ms", 0),
        "Translation": metrics.get("translation_latency_ms", 0),
        "Retrieval": metrics.get("retrieval_latency_ms", 0),
        "LLM": metrics.get("llm_latency_ms", 0),
        "TTS": metrics.get("tts_latency_ms", 0),
        "Total": metrics.get("total_latency_ms", 0),
    }

    cols = st.columns(len(cards))
    for idx, (label, value_ms) in enumerate(cards.items()):
        with cols[idx]:
            secs = value_ms / 1000 if value_ms else 0
            st.metric(
                label=label,
                value=f"{secs:.1f}s" if secs else "—",
                delta=None,
            )

    if metrics.get("total_latency_ms"):
        st.markdown("#### Latency Breakdown")
        stages = {
            "STT": metrics.get("stt_latency_ms", 0),
            "Translation": metrics.get("translation_latency_ms", 0),
            "Retrieval": metrics.get("retrieval_latency_ms", 0),
            "LLM": metrics.get("llm_latency_ms", 0),
            "TTS": metrics.get("tts_latency_ms", 0),
        }
        total = sum(stages.values()) or 1
        for label, ms in stages.items():
            if ms:
                pct = ms / total * 100
                color = _stage_color(label)
                st.markdown(
                    f"""
                    <div style="margin:0.25rem 0;">
                        <div style="display:flex;justify-content:space-between;font-size:0.8rem;">
                            <span>{label}</span>
                            <span>{ms/1000:.1f}s ({pct:.0f}%)</span>
                        </div>
                        <div class="latency-bar" style="width:100%;background:var(--border-light);">
                            <div class="latency-bar" style="width:{pct}%;background:{color};"></div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    rtf = metrics.get("rtf")
    if rtf is not None:
        st.metric("Real-Time Factor (RTF)", f"{rtf:.2f}x")


def _stage_color(stage: str) -> str:
    palette = {
        "STT": "#1565c0",
        "Translation": "#7b1fa2",
        "Retrieval": "#e65100",
        "LLM": "#2e7d32",
        "TTS": "#c62828",
    }
    return palette.get(stage, "#546e7a")


def render_analytics_charts(history: list):
    if not history:
        st.info("No conversation data yet. Start chatting to see analytics.")
        return

    records = []
    for i, entry in enumerate(history):
        m = entry.get("metrics", {})
        if m.get("total_latency_ms"):
            records.append(
                {
                    "Turn": i + 1,
                    "STT": m.get("stt_latency_ms", 0) / 1000,
                    "Translation": m.get("translation_latency_ms", 0) / 1000,
                    "Retrieval": m.get("retrieval_latency_ms", 0) / 1000,
                    "LLM": m.get("llm_latency_ms", 0) / 1000,
                    "TTS": m.get("tts_latency_ms", 0) / 1000,
                    "Total": m.get("total_latency_ms", 0) / 1000,
                    "RTF": m.get("rtf", 0),
                }
            )

    if not records:
        st.info("No latency data recorded yet.")
        return

    df = pd.DataFrame(records)

    st.markdown("#### Response Time Trend")
    st.line_chart(
        df.set_index("Turn")[["STT", "Translation", "Retrieval", "LLM", "TTS", "Total"]],
        use_container_width=True,
    )

    st.markdown("#### Real-Time Factor Trend")
    st.line_chart(
        df.set_index("Turn")["RTF"],
        use_container_width=True,
    )

    st.markdown("#### Summary Statistics")
    stats = df[["Total", "RTF"]].describe().round(2)
    st.dataframe(stats, use_container_width=True)
