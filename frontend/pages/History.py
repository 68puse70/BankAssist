import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st
from frontend.services.api import get_api

st.set_page_config(
    page_title="Session History — BankAssist",
    page_icon="📜",
    layout="wide",
)

api = get_api()
user_id = st.session_state.user_id

st.markdown("## 📜 Session History")

if st.button("🔄 Refresh", type="secondary"):
    st.cache_data.clear()
    st.rerun()

with st.spinner("Loading session history..."):
    result = api.get_session_history(user_id)

if "error" in result:
    st.error(result["error"])
else:
    sessions = result.get("sessions", [])
    total = result.get("total", 0)

    if not sessions:
        st.info("No past sessions found. Close a session to generate a summary.")
    else:
        st.caption(f"Showing {total} past session(s)")

        for s in sessions:
            session_id = s.get("session_id", "")
            timestamp = s.get("timestamp", "")
            summary = s.get("summary", "")

            date_str = timestamp.split("T")[0] if timestamp else "Unknown date"
            time_str = timestamp.split("T")[1][:8] if "T" in timestamp else ""

            label = f"📄 Session `{session_id[:8]}...` — {date_str} {time_str}"
            with st.expander(label, expanded=False):
                st.markdown(summary)
