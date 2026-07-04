import sys
import sqlite3
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="Documents — BankAssist",
    page_icon="📂",
    layout="wide",
)

with open("frontend/assets/style.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

from frontend.components.header import render_header
from frontend.components.sidebar import render_sidebar as _rs
from frontend.services.api import get_api, init_session_state


def get_documents():
    db_path = Path("data/registry.db")
    if not db_path.exists():
        return []
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT doc_id, title, category, source_url, page_count, chunk_count "
                "FROM documents WHERE source_url NOT LIKE '%unionbankofindia%' "
                "ORDER BY category, title"
            )
            return cursor.fetchall()
    except Exception:
        return []


def run():
    init_session_state()
    render_header()
    _rs()

    st.markdown("## 📂 Document Registry")
    st.markdown("Documents parsed, chunked, and vectorized in the RAG registry.")

    api = get_api()

    tab1, tab2 = st.tabs(["Indexed Documents", "Upload & Reindex"])

    with tab1:
        docs = get_documents()
        if docs:
            df = pd.DataFrame(docs, columns=[
                "Document ID", "Title", "Category",
                "Official URL", "Page Count", "Vector Chunks",
            ])
            st.dataframe(df, use_container_width=True)

            st.markdown(f"**Total documents:** {len(docs)}")
        else:
            st.info("No documents currently indexed in registry.db.")

    with tab2:
        st.markdown("### Upload New Document")
        uploaded = st.file_uploader(
            "Choose a PDF file",
            type=["pdf"],
            key="doc_uploader",
        )

        col1, col2 = st.columns(2)
        with col1:
            category = st.selectbox(
                "Category",
                options=["circular", "guideline", "policy", "regulation", "manual", "other"],
            )
        with col2:
            doc_title = st.text_input("Document Title (optional)", placeholder="Leave blank for filename")

        if uploaded and st.button("📤 Upload & Index", type="primary", use_container_width=True):
            with st.spinner("Uploading and indexing document..."):
                temp_path = f"/tmp/{uploaded.name}"
                with open(temp_path, "wb") as f:
                    f.write(uploaded.getvalue())

                result = api.upload_document(
                    file_path=temp_path,
                    category=category,
                    doc_title=doc_title or None,
                )

                if "error" in result:
                    st.error(result["error"])
                else:
                    st.success(f"Document uploaded! {result.get('message', '')}")
                    st.json(result)

        st.divider()
        st.markdown("### Reindex All Documents")
        if st.button("🔄 Trigger Reindex", type="secondary", use_container_width=True):
            with st.spinner("Triggering reindex..."):
                result = api.trigger_reindex(background=True)
            if "error" in result:
                st.error(result["error"])
            else:
                st.success(f"Reindex {result.get('status', 'triggered')}!")
                st.json(result)


if __name__ == "__main__":
    run()
