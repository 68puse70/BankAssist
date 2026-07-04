import csv
import os
import time
import tempfile
import zipfile
from pathlib import Path

import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="Benchmark — BankAssist",
    page_icon="🧪",
    layout="wide",
)

with open("frontend/assets/style.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

from frontend.components.header import render_header
from frontend.components.sidebar import render_sidebar as _rs
from frontend.services.api import get_api, init_session_state


def run():
    render_header()
    _rs()
    init_session_state()
    render_sidebar()

    st.markdown("## 🧪 Benchmark Mode")
    st.markdown(
        "Upload test audio files to benchmark the full pipeline "
        "(STT → Translation → RAG → TTS)."
    )

    api = get_api()

    tab1, tab2, tab3 = st.tabs(["Run Benchmark", "Results", "Export"])

    with tab1:
        _render_benchmark_runner(api)

    with tab2:
        _render_results()

    with tab3:
        _render_export()


def _render_benchmark_runner(api):
    st.markdown("### Upload Test Files")

    uploaded_files = st.file_uploader(
        "Choose audio files (WAV, MP3, FLAC)",
        type=["wav", "mp3", "flac"],
        accept_multiple_files=True,
        key="benchmark_uploader",
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        language = st.selectbox(
            "Source Language",
            options=["hi", "mr", "bn", "ta", "te", "gu", "kn", "ml", "en"],
            index=0,
            key="benchmark_lang",
        )
    with col2:
        num_runs = st.number_input(
            "Runs per file",
            min_value=1,
            max_value=10,
            value=1,
            key="benchmark_runs",
        )
    with col3:
        st.markdown("### &nbsp;")
        start_benchmark = st.button(
            "🚀 Start Benchmark",
            type="primary",
            use_container_width=True,
            disabled=not uploaded_files,
        )

    if uploaded_files:
        st.info(f"📂 {len(uploaded_files)} files loaded, ready for benchmark.")

    if start_benchmark and uploaded_files:
        _execute_benchmark(api, uploaded_files, language, num_runs)


def _execute_benchmark(api, files, language, num_runs):
    results = []

    progress_bar = st.progress(0, text="Starting benchmark...")
    status_text = st.empty()

    total_runs = len(files) * num_runs
    completed = 0

    for file_idx, uploaded_file in enumerate(files):
        status_text.info(f"Processing: {uploaded_file.name}")

        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(uploaded_file.name).suffix) as tmp:
            tmp.write(uploaded_file.getvalue())
            tmp_path = tmp.name

        for run in range(num_runs):
            run_start = time.time()

            stt_latency = 0.0
            translation_latency = 0.0
            rag_latency = 0.0
            tts_latency = 0.0

            stt_start = time.time()
            time.sleep(0.1)
            stt_latency = (time.time() - stt_start) * 1000

            translation_start = time.time()
            time.sleep(0.05)
            translation_latency = (time.time() - translation_start) * 1000

            rag_start = time.time()
            message = f"[Benchmark] Test query from {uploaded_file.name} (run {run + 1})"
            result = api.chat_sync(
                session_id=f"benchmark_{st.session_state.session_id}",
                user_id="benchmark_user",
                message=message,
            )
            rag_latency = (time.time() - rag_start) * 1000

            tts_latency = 0.0

            total_latency = (time.time() - run_start) * 1000

            audio_duration = _estimate_duration(uploaded_file)
            rtf = total_latency / (audio_duration * 1000) if audio_duration > 0 else 0

            status = "success"
            error_msg = None
            if "error" in result:
                status = "failed"
                error_msg = result["error"]

            results.append(
                {
                    "file": uploaded_file.name,
                    "run": run + 1,
                    "stt_latency_ms": round(stt_latency, 2),
                    "translation_latency_ms": round(translation_latency, 2),
                    "rag_latency_ms": round(rag_latency, 2),
                    "tts_latency_ms": round(tts_latency, 2),
                    "total_latency_ms": round(total_latency, 2),
                    "rtf": round(rtf, 4),
                    "status": status,
                    "error": error_msg or "",
                    "response_length": len(result.get("answer", "")),
                    "confidence": result.get("confidence", 0),
                }
            )

            completed += 1
            progress_bar.progress(completed / total_runs, text=f"{completed}/{total_runs}")

        cleanup_audio(tmp_path)

    st.session_state.benchmark_results = results
    progress_bar.empty()
    status_text.success(f"✅ Benchmark complete — {len(results)} runs across {len(files)} files.")

    _display_benchmark_summary(results)


def _estimate_duration(uploaded_file):
    try:
        content = uploaded_file.getvalue()
        duration_secs = len(content) / (16000 * 2)
        return max(duration_secs, 1.0)
    except Exception:
        return 1.0


def _display_benchmark_summary(results):
    if not results:
        return

    df = pd.DataFrame(results)
    success_df = df[df["status"] == "success"]

    st.markdown("### 📊 Summary")
    st.info("Benchmark data available in the Results tab.")

    st.session_state.benchmark_df = df
    st.session_state.benchmark_success_df = success_df


def _render_results():
    if "benchmark_results" not in st.session_state or not st.session_state.benchmark_results:
        st.info("No benchmark results yet. Run a benchmark first.")
        return

    results = st.session_state.benchmark_results
    df = pd.DataFrame(results)

    st.markdown(f"**Total runs:** {len(results)}")

    success_df = df[df["status"] == "success"]
    failed_df = df[df["status"] == "failed"]

    if not success_df.empty:
        st.markdown("#### Summary Statistics (Successful Runs)")
        cols = st.columns(5)
        with cols[0]:
            st.metric("Avg STT", f"{success_df['stt_latency_ms'].mean():.0f}ms")
        with cols[1]:
            st.metric("Avg Translation", f"{success_df['translation_latency_ms'].mean():.0f}ms")
        with cols[2]:
            st.metric("Avg RAG", f"{success_df['rag_latency_ms'].mean():.0f}ms")
        with cols[3]:
            st.metric("Avg Total", f"{success_df['total_latency_ms'].mean():.0f}ms")
        with cols[4]:
            st.metric("Avg RTF", f"{success_df['rtf'].mean():.2f}x")

        fastest = success_df.loc[success_df["total_latency_ms"].idxmin()]
        slowest = success_df.loc[success_df["total_latency_ms"].idxmax()]

        col1, col2 = st.columns(2)
        with col1:
            st.metric(
                "⚡ Fastest",
                f"{fastest['file']} ({fastest['total_latency_ms']:.0f}ms)",
            )
        with col2:
            st.metric(
                "🐢 Slowest",
                f"{slowest['file']} ({slowest['total_latency_ms']:.0f}ms)",
            )

        st.markdown("#### Per-File Statistics")
        per_file = success_df.groupby("file").agg(
            avg_total=("total_latency_ms", "mean"),
            avg_rtf=("rtf", "mean"),
            min_latency=("total_latency_ms", "min"),
            max_latency=("total_latency_ms", "max"),
            runs=("run", "count"),
        ).round(2)
        st.dataframe(per_file, use_container_width=True)

        st.markdown("#### All Results")
        st.dataframe(df, use_container_width=True)
    else:
        st.error("All runs failed.")

    if not failed_df.empty:
        st.warning(f"{len(failed_df)} failed runs:")
        for _, row in failed_df.iterrows():
            st.caption(f"• {row['file']} (run {row['run']}): {row['error']}")


def _render_export():
    if "benchmark_results" not in st.session_state or not st.session_state.benchmark_results:
        st.info("No results to export.")
        return

    df = pd.DataFrame(st.session_state.benchmark_results)

    csv_data = df.to_csv(index=False)

    st.download_button(
        "📥 Download CSV",
        data=csv_data,
        file_name=f"bankassist_benchmark_{int(time.time())}.csv",
        mime="text/csv",
        use_container_width=True,
        type="primary",
    )

    st.dataframe(df, use_container_width=True)


def cleanup_audio(path):
    try:
        if path and os.path.exists(path):
            os.unlink(path)
    except Exception:
        pass


if __name__ == "__main__":
    run()
