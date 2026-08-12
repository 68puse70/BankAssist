"""
Voice API Client
=================
WebSocket client for real-time voice conversation with backend.
"""

import json
import base64
import threading
import queue
import time
import logging
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass
from urllib.parse import urljoin

import websocket

logger = logging.getLogger(__name__)


@dataclass
class VoiceConfig:
    """Configuration for voice chat session."""
    session_id: str
    user_id: str
    language: str = "hi"
    speaker: str = "Rohit"


class VoiceAPIClient:
    """
    WebSocket client for voice chat API.
    
    Handles:
    - Connection management
    - Audio segment sending
    - Message receiving (transcriptions, responses, TTS audio)
    - Thread-safe message queues
    """
    
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")
        self.ws_url = self.base_url.replace("http", "ws") + "/api/v1/voice/chat"
        
        self._ws: Optional[websocket.WebSocket] = None
        self._connected = False
        self._recv_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        
        # Message queues
        self._incoming = queue.Queue()
        self._outgoing = queue.Queue()
        
        # Callbacks
        self.on_message: Optional[Callable[[Dict], None]] = None
        self.on_transcription: Optional[Callable[[str], None]] = None
        self.on_response: Optional[Callable[[str], None]] = None
        self.on_tts_chunk: Optional[Callable[[bytes], None]] = None
        self.on_error: Optional[Callable[[str], None]] = None
        self.on_connected: Optional[Callable[[], None]] = None
        self.on_disconnected: Optional[Callable[[], None]] = None
        
        # Config
        self._config: Optional[VoiceConfig] = None
    
    def connect(
        self,
        session_id: str,
        user_id: str,
        language: str = "hi",
        speaker: str = "Rohit",
    ) -> bool:
        """
        Connect to voice chat WebSocket.
        
        Returns:
            True if connection successful
        """
        if self._connected:
            logger.warning("Already connected")
            return True
        
        self._config = VoiceConfig(session_id, user_id, language, speaker)
        self._stop_event.clear()
        
        # Build WebSocket URL with query params
        ws_url = (
            f"{self.ws_url}"
            f"?session_id={session_id}"
            f"&user_id={user_id}"
            f"&language={language}"
            f"&speaker={speaker}"
        )
        
        logger.info(f"Connecting to {ws_url}")
        
        try:
            self._ws = websocket.create_connection(ws_url, timeout=None)
            self._connected = True
            
            # Send initial config
            self._ws.send(json.dumps({
                "type": "config",
                "session_id": session_id,
                "user_id": user_id,
                "language": language,
                "speaker": speaker,
            }))
            
            # Start receiver thread
            self._recv_thread = threading.Thread(target=self._receiver_loop, daemon=True)
            self._recv_thread.start()
            
            if self.on_connected:
                self.on_connected()
            
            logger.info("Voice WebSocket connected")
            return True
            
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            self._connected = False
            if self.on_error:
                self.on_error(str(e))
            return False
    
    def _receiver_loop(self):
        """Background thread to receive WebSocket messages."""
        while self._connected and not self._stop_event.is_set():
            try:
                if self._ws:
                    msg = self._ws.recv()
                    if msg:
                        data = json.loads(msg)
                        self._incoming.put(data)
                        
                        # Call callback
                        if self.on_message:
                            try:
                                self.on_message(data)
                            except Exception as e:
                                logger.error(f"Message callback error: {e}")
            except websocket.WebSocketConnectionClosedException:
                logger.info("WebSocket connection closed")
                break
            except Exception as e:
                if self._connected:
                    logger.error(f"Receiver error: {e}")
                break
        
        self._connected = False
        if self.on_disconnected:
            self.on_disconnected()
    
    def send(self, message: Dict):
        """Send JSON message (non-blocking, queued)."""
        self._outgoing.put(message)
    
    def send_audio(self, audio_base64: str):
        """Send audio segment to backend."""
        self.send({
            "type": "audio",
            "audio": audio_base64,
        })
    
    def send_text(self, text: str):
        """Send text message."""
        self.send({
            "type": "text",
            "text": text,
        })
    
    def send_barge_in(self):
        """Send barge-in signal."""
        self.send({"type": "barge_in"})
    
    def send_speaker_change(self, speaker: str):
        """Change TTS speaker."""
        self.send({"type": "speaker_change", "speaker": speaker})
    
    def receive(self, timeout: Optional[float] = None) -> Optional[Dict]:
        """
        Receive next message (blocking).
        
        Args:
            timeout: Seconds to wait, None for blocking
            
        Returns:
            Message dict or None if timeout
        """
        try:
            return self._incoming.get(timeout=timeout)
        except queue.Empty:
            return None
    
    def disconnect(self):
        """Disconnect from WebSocket."""
        if not self._connected:
            return
        
        logger.info("Disconnecting voice client")
        self._connected = False
        self._stop_event.set()
        
        if self._ws:
            try:
                self._ws.close()
            except Exception:
                pass
            self._ws = None
        
        if self._recv_thread:
            self._recv_thread.join(timeout=1.0)
            self._recv_thread = None
        
        # Clear queues
        while not self._incoming.empty():
            try:
                self._incoming.get_nowait()
            except queue.Empty:
                break
    
    @property
    def is_connected(self) -> bool:
        return self._connected
    
    def process_outgoing(self):
        """Process outgoing message queue (call periodically)."""
        while not self._outgoing.empty():
            try:
                msg = self._outgoing.get_nowait()
                if self._ws and self._connected:
                    self._ws.send(json.dumps(msg))
            except queue.Empty:
                break
            except Exception as e:
                logger.error(f"Send error: {e}")
                break


def create_voice_client(base_url: str) -> VoiceAPIClient:
    """Factory function to create voice client."""
    return VoiceAPIClient(base_url)