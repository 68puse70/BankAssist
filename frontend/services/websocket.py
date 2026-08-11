"""SSE streaming client for real-time chat responses."""

import json
import time
from typing import Optional

import requests


class SSEClient:
    """Simple SSE client for consuming /api/v1/chat with stream=True.

    Usage:
        client = SSEClient("http://localhost:8000")
        for event in client.stream_chat(session_id, user_id, message):
            if event["type"] == "token":
                print(event["content"], end="")
            elif event["type"] == "done":
                print()
                print("Citations:", event.get("citations"))
    """

    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url.rstrip("/")

    def stream_chat(
        self,
        session_id: str,
        user_id: str,
        message: str,
        timeout: int = 180,
    ):
        url = f"{self.base_url}/api/v1/chat"
        payload = {
            "session_id": session_id,
            "user_id": user_id,
            "message": message,
            "stream": True,
        }

        with requests.post(
            url,
            json=payload,
            stream=True,
            timeout=timeout,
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
                        yield json.loads(data_str)
                    except json.JSONDecodeError:
                        continue

    @staticmethod
    def stream_to_buffer(
        base_url: str,
        session_id: str,
        user_id: str,
        message: str,
    ) -> tuple[str, Optional[list], Optional[float], Optional[str]]:
        """Stream a chat response into a complete buffer.

        Returns:
            (full_text, citations, confidence, confidence_label)
        """
        client = SSEClient(base_url)
        full_text = ""
        citations = None
        confidence = None
        confidence_label = None

        start = time.time()
        for event in client.stream_chat(session_id, user_id, message):
            event_type = event.get("type")
            if event_type == "token":
                full_text += event.get("content", "")
            elif event_type == "done":
                if event.get("answer"):
                    full_text = event.get("answer")
                citations = event.get("citations")
                confidence = event.get("confidence")
                confidence_label = event.get("confidence_label")

        return full_text, citations, confidence, confidence_label
