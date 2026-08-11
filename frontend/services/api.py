import json
import time
import uuid
from typing import Optional

import requests
import streamlit as st


class BankAssistAPI:
    """Client for the BankAssist RAG backend FastAPI."""

    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "BankAssist-Frontend/1.0",
            "Accept": "application/json",
        })

    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def health_check(self) -> dict:
        try:
            r = self.session.get(self._url("/api/v1/health"), timeout=10)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            return {
                "status": "UNHEALTHY",
                "status_code": "OFFLINE",
                "error": str(e),
                "components": {},
            }

    def system_status(self) -> dict:
        try:
            r = self.session.get(self._url("/api/v1/status"), timeout=10)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            return {"error": str(e)}

    def chat_sync(
        self, session_id: str, user_id: str, message: str
    ) -> dict:
        payload = {
            "session_id": session_id,
            "user_id": user_id,
            "message": message,
            "stream": False,
        }
        try:
            r = self.session.post(
                self._url("/api/v1/chat"),
                json=payload,
                timeout=300,
            )
            if not r.ok:
                try:
                    detail = r.json().get("detail", r.text)
                except Exception:
                    detail = r.text
                return {"error": f"API request failed ({r.status_code}): {detail[:500]}"}
            return r.json()
        except requests.RequestException as e:
            return {"error": f"API request failed: {e}"}

    def chat_stream(
        self, session_id: str, user_id: str, message: str
    ):
        payload = {
            "session_id": session_id,
            "user_id": user_id,
            "message": message,
            "stream": True,
        }
        try:
            with self.session.post(
                self._url("/api/v1/chat"),
                json=payload,
                stream=True,
                timeout=300,
            ) as r:
                r.raise_for_status()
                buffer = ""
                for chunk in r.iter_content(chunk_size=None, decode_unicode=True):
                    if not chunk:
                        continue
                    buffer += chunk
                    while "\n" in buffer:
                        line, buffer = buffer.split("\n", 1)
                        line = line.strip()
                        if not line:
                            continue
                        if line.startswith("data: "):
                            data_str = line[6:]
                        elif line.startswith("data:"):
                            data_str = line[5:]
                        else:
                            continue
                        if data_str.strip() == "[DONE]":
                            return
                        try:
                            data = json.loads(data_str)
                            yield data
                        except json.JSONDecodeError:
                            continue
        except requests.RequestException as e:
            yield {"type": "error", "content": str(e)}

    def upload_document(
        self,
        file_path: str,
        category: str,
        doc_title: Optional[str] = None,
    ) -> dict:
        try:
            with open(file_path, "rb") as f:
                files = {"file": (file_path, f, "application/pdf")}
                data = {"category": category}
                if doc_title:
                    data["doc_title"] = doc_title
                r = self.session.post(
                    self._url("/api/v1/upload"),
                    files=files,
                    data=data,
                    timeout=300,
                )
                r.raise_for_status()
                return r.json()
        except requests.RequestException as e:
            return {"error": f"Upload failed: {e}"}

    def trigger_reindex(
        self,
        category: Optional[str] = None,
        force: bool = False,
        background: bool = True,
    ) -> dict:
        payload = {
            "force": force,
            "background": background,
        }
        if category:
            payload["category"] = category
        try:
            r = self.session.post(
                self._url("/api/v1/reindex"),
                json=payload,
                timeout=30,
            )
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            return {"error": f"Reindex failed: {e}"}

    def close_session(self, session_id: str) -> dict:
        try:
            r = self.session.post(
                self._url(f"/api/v1/session/{session_id}/close"),
                timeout=120,
            )
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            return {"error": f"Close session failed: {e}"}

    def transcribe_audio(self, audio_bytes: bytes, language: str = "hi") -> dict:
        """Upload audio file bytes to FastAPI backend for STT transcription."""
        try:
            files = {"file": ("speech.wav", audio_bytes, "audio/wav")}
            params = {"language": language}
            r = self.session.post(
                self._url("/api/v1/voice/transcribe"),
                files=files,
                params=params,
                timeout=120,
            )
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            return {"error": f"Transcribe failed: {e}", "text": ""}

    def translate_text(self, text: str, src_lang: str = "hi", tgt_lang: str = "en") -> dict:
        """Send text to FastAPI backend for translation."""
        payload = {"text": text, "src_lang": src_lang, "tgt_lang": tgt_lang}
        try:
            r = self.session.post(
                self._url("/api/v1/voice/translate"),
                json=payload,
                timeout=60,
            )
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            return {"error": f"Translate failed: {e}", "translated_text": text}

    def synthesize_tts(self, text: str, language: str = "hi", speaker: str = "Rohit") -> dict:
        """Request synthesized TTS audio from FastAPI backend."""
        payload = {"text": text, "language": language, "speaker": speaker}
        try:
            r = self.session.post(
                self._url("/api/v1/voice/tts"),
                json=payload,
                timeout=None,
            )
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            return {"error": f"TTS synthesis failed: {e}", "audio_b64": ""}


def get_api() -> BankAssistAPI:
    if "api_client" not in st.session_state:
        st.session_state.api_client = BankAssistAPI()
    base_url = st.session_state.get("api_base_url", "http://localhost:8000")
    st.session_state.api_client.base_url = base_url.rstrip("/")
    return st.session_state.api_client


def generate_session_id() -> str:
    return str(uuid.uuid4())


def init_session_state():
    if "session_id" not in st.session_state:
        st.session_state.session_id = generate_session_id()
    if "user_id" not in st.session_state:
        st.session_state.user_id = f"user_{uuid.uuid4().hex[:8]}"
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "api_base_url" not in st.session_state:
        st.session_state.api_base_url = "http://localhost:8000"
    if "theme" not in st.session_state:
        st.session_state.theme = "light"
    if "language" not in st.session_state:
        st.session_state.language = "hi"
    if "pipeline_status" not in st.session_state:
        st.session_state.pipeline_status = {}
    if "last_metrics" not in st.session_state:
        st.session_state.last_metrics = {}
    if "conversation_history" not in st.session_state:
        st.session_state.conversation_history = []
    if "health_cache" not in st.session_state:
        st.session_state.health_cache = None
    if "health_cache_time" not in st.session_state:
        st.session_state.health_cache_time = 0
    if "speaker" not in st.session_state:
        st.session_state.speaker = "Rohit"
    if "enable_tts" not in st.session_state:
        st.session_state.enable_tts = True
