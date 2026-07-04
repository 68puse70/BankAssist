import streamlit as st


def render_retrieval_explorer(citations, confidence=None):
    if not citations:
        return

    st.markdown("### 🔎 Retrieval Explorer")

    for i, cite in enumerate(citations):
        with st.expander(
            f"📄 {cite.get('doc_title', 'Document')} — "
            f"Score: {cite.get('score', 'N/A')}",
            expanded=(i == 0),
        ):
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Source Number", cite.get("source_number", "?"))
            with col2:
                st.metric("Page", cite.get("page", "?"))
            with col3:
                st.metric("Section", cite.get("section", "—") or "—")

            if cite.get("doc_title"):
                st.caption(f"**Document:** {cite['doc_title']}")
            if cite.get("url"):
                st.caption(f"**URL:** {cite['url']}")
            if cite.get("snippet"):
                st.markdown("**Match:**")
                st.info(cite["snippet"])

    if confidence is not None:
        st.markdown("#### Confidence Assessment")
        conf_pct = min(max(confidence, 0), 1)
        st.progress(conf_pct, text=f"{conf_pct:.0%} confidence")
        if conf_pct < 0.3:
            st.warning("Low confidence — consider rephrasing your query.")
        elif conf_pct < 0.6:
            st.info("Medium confidence — verify the information.")
        else:
            st.success("High confidence response.")


def render_intermediate_results(results: dict):
    if not results:
        return

    st.markdown("### 📊 Intermediate Results")
    tabs = st.tabs(["STT", "Translation", "Retrieval", "LLM", "TTS"])

    with tabs[0]:
        stt = results.get("stt", {})
        if stt:
            st.markdown("#### Speech Recognition")
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Detected Language", stt.get("language", "—"))
            with col2:
                st.metric("Transcript Length", f"{len(stt.get('text', ''))} chars")
            with col3:
                lat = stt.get("latency_ms", 0)
                st.metric("STT Latency", f"{lat/1000:.1f}s" if lat else "—")
            if stt.get("text"):
                st.code(stt["text"], language="text")
        else:
            st.caption("No STT data available.")

    with tabs[1]:
        trans = results.get("translation", {})
        if trans:
            st.markdown("#### Translation")
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Source Language", trans.get("source_lang", "—"))
            with col2:
                lat = trans.get("latency_ms", 0)
                st.metric("Translation Latency", f"{lat/1000:.1f}s" if lat else "—")
            if trans.get("original_text"):
                st.markdown("**Original:**")
                st.code(trans["original_text"], language="text")
            if trans.get("translated_text"):
                st.markdown("**English Translation:**")
                st.code(trans["translated_text"], language="text")
        else:
            st.caption("No translation data available.")

    with tabs[2]:
        retrieval = results.get("retrieval", {})
        if retrieval:
            st.markdown("#### Retrieved Chunks")
            chunks = retrieval.get("chunks", [])
            for i, chunk in enumerate(chunks[:5]):
                with st.expander(
                    f"Chunk {i + 1} | Score: {chunk.get('score', 'N/A')}",
                    expanded=(i == 0),
                ):
                    st.caption(f"**Document:** {chunk.get('doc_title', 'Unknown')}")
                    st.caption(f"**Chunk ID:** {chunk.get('chunk_id', '—')}")
                    if chunk.get("text"):
                        st.markdown(chunk["text"][:500])
        else:
            st.caption("No retrieval data available.")

    with tabs[3]:
        llm_data = results.get("llm", {})
        if llm_data:
            st.markdown("#### LLM Generation")
            col1, col2 = st.columns(2)
            with col1:
                lat = llm_data.get("latency_ms", 0)
                st.metric("Response Latency", f"{lat/1000:.1f}s" if lat else "—")
            with col2:
                st.metric("Model", llm_data.get("model", "—"))
            if llm_data.get("response"):
                st.code(llm_data["response"], language="text")
        else:
            st.caption("No LLM data available.")

    with tabs[4]:
        tts = results.get("tts", {})
        if tts:
            st.markdown("#### Text-to-Speech")
            lat = tts.get("latency_ms", 0)
            st.metric("TTS Latency", f"{lat/1000:.1f}s" if lat else "—")
            if tts.get("audio"):
                st.audio(tts["audio"], format="audio/wav")
        else:
            st.caption("No TTS data available.")
