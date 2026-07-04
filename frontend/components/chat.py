import json
import streamlit as st


def render_chat_messages(messages):
    for idx, msg in enumerate(messages):
        role = msg.get("role", "user")
        content = msg.get("content", "")
        timestamp = msg.get("timestamp", "")

        with st.chat_message(role):
            st.markdown(content)

            meta_cols = st.columns([1, 4])
            with meta_cols[0]:
                st.caption(timestamp)

            with meta_cols[1]:
                if role == "assistant":
                    extra = msg.get("extra", {})
                    details = []

                    conf = extra.get("confidence_label")
                    if conf:
                        label = conf.lower()
                        cls = "high" if label == "high" else "medium" if label == "medium" else "low"
                        details.append(
                            f'<span class="confidence-badge {cls}">🎯 {conf}</span>'
                        )

                    latency = extra.get("latency_ms", 0)
                    if latency:
                        secs = latency / 1000
                        details.append(
                            f'<span style="font-size:0.7rem;color:var(--text-muted);">⏱ {secs:.1f}s</span>'
                        )

                    if details:
                        st.markdown(
                            "&nbsp;&nbsp;" + " ".join(details),
                            unsafe_allow_html=True,
                        )

                    citations = extra.get("citations", [])
                    if citations:
                        with st.expander(f"📎 Sources ({len(citations)})", expanded=False):
                            for cite in citations:
                                st.markdown(
                                    f"""
                                    <span class="source-chip">
                                    📄 {cite.get('doc_title', 'Unknown')}
                                    <span class="score">p.{cite.get('page', '?')}</span>
                                    </span>
                                    """,
                                    unsafe_allow_html=True,
                                )
                                if cite.get("snippet"):
                                    st.caption(cite["snippet"][:200])

                if role == "user":
                    audio_meta = msg.get("audio_meta", {})
                    if audio_meta:
                        with st.expander("🎤 Audio Details", expanded=False):
                            if "stt_text" in audio_meta:
                                st.caption(f"STT: _{audio_meta['stt_text']}_")
                            if "detected_lang" in audio_meta:
                                st.caption(f"Language: {audio_meta['detected_lang']}")
                            if "stt_latency" in audio_meta:
                                st.caption(f"STT Latency: {audio_meta['stt_latency']:.1f}s")
                            if "translation_latency" in audio_meta:
                                st.caption(f"Translation Latency: {audio_meta['translation_latency']:.1f}s")


def render_final_response_card(msg):
    content = msg.get("content", "")
    extra = msg.get("extra", {})
    audio_data = msg.get("audio", None)

    st.markdown(
        f"""
        <div class="response-card">
            <div class="response-text">{content}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if audio_data:
        col1, col2 = st.columns([3, 1])
        with col1:
            st.audio(audio_data, format="audio/wav")
        with col2:
            st.download_button(
                "💾 Download Audio",
                data=audio_data,
                file_name="response.wav",
                mime="audio/wav",
                use_container_width=True,
            )

    actions = st.columns([1, 1, 1, 3])
    with actions[0]:
        st.button(
            "📋 Copy",
            key=f"copy_{st.session_state.messages.index(msg)}",
            use_container_width=True,
            type="secondary",
        )
    with actions[1]:
        st.download_button(
            "💾 Transcript",
            data=content,
            file_name="response.txt",
            mime="text/plain",
            key=f"dl_transcript_{st.session_state.messages.index(msg)}",
            use_container_width=True,
            type="secondary",
        )
    with actions[2]:
        citations = extra.get("citations", [])
        st.download_button(
            "📎 Citations",
            data=json.dumps(citations, indent=2),
            file_name="citations.json",
            mime="application/json",
            key=f"dl_citations_{st.session_state.messages.index(msg)}",
            use_container_width=True,
            type="secondary",
        )

    expanders = st.columns(2)
    with expanders[0]:
        latency = extra.get("latency_ms", 0)
        if latency:
            st.caption(f"⏱ Response time: {latency/1000:.1f}s")

    with expanders[1]:
        conf = extra.get("confidence_label", "")
        if conf:
            st.caption(f"🎯 Confidence: {conf}")
