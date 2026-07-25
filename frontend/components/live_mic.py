"""
Live Microphone Component
==========================
Streamlit WebRTC component for real-time voice conversation.
"""

import queue
import threading
import time
import base64
import logging
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass

import numpy as np
import av
import streamlit as st
from streamlit_webrtc import WebRtcMode, webrtc_streamer, RTCConfiguration, AudioProcessorBase

from frontend.services.voice_api import VoiceAPIClient, create_voice_client

logger = logging.getLogger(__name__)

# RTC Configuration for WebRTC
RTC_CONFIGURATION = RTCConfiguration({
    "iceServers": [
        {"urls": ["stun:stun.l.google.com:19302"]},
        {"urls": ["stun:stun1.l.google.com:19302"]},
    ]
})

# Audio settings
TARGET_SAMPLE_RATE = 16000
FRAME_SIZE = 512  # 32ms at 16kHz
VAD_THRESHOLD = 0.3
MIN_SILENCE_MS = 800
MIN_SPEECH_MS = 250


@dataclass
class LiveMicState:
    """State for live microphone component."""
    connected: bool = False
    listening: bool = False
    speaking: bool = False
    last_transcription: str = ""
    last_response: str = ""
    error: str = ""


class AudioResampler:
    """Resample audio from 48kHz to 16kHz."""
    
    def __init__(self, in_rate: int = 48000, out_rate: int = 16000):
        self.in_rate = in_rate
        self.out_rate = out_rate
        self.resample_ratio = out_rate / in_rate
        self._buffer = np.array([], dtype=np.float32)
    
    def process(self, audio: np.ndarray) -> np.ndarray:
        """Resample audio chunk."""
        # Simple linear interpolation resampling
        if len(audio) == 0:
            return np.array([], dtype=np.float32)
        
        # Append to buffer
        self._buffer = np.concatenate([self._buffer, audio])
        
        # Calculate output length
        out_len = int(len(self._buffer) * self.resample_ratio)
        if out_len == 0:
            return np.array([], dtype=np.float32)
        
        # Resample
        in_indices = np.arange(len(self._buffer))
        out_indices = np.linspace(0, len(self._buffer) - 1, out_len)
        out_audio = np.interp(out_indices, in_indices, self._buffer).astype(np.float32)
        
        # Keep remainder for next call
        consumed = int(out_len / self.resample_ratio)
        self._buffer = self._buffer[consumed:]
        
        return out_audio


class SileroVADProcessor:
    """Simple energy-based VAD as fallback when Silero not available in browser."""
    
    def __init__(
        self,
        threshold: float = 0.01,
        min_silence_ms: int = 800,
        min_speech_ms: int = 250,
        sample_rate: int = 16000,
    ):
        self.threshold = threshold
        self.sample_rate = sample_rate
        self.frame_size = int(sample_rate * 0.032)  # 32ms frames
        
        self.min_silence_frames = int(min_silence_ms / 32)
        self.min_speech_frames = int(min_speech_ms / 32)
        
        self._speech_frames = 0
        self._silence_frames = 0
        self._in_speech = False
        self._buffer = []
    
    def process(self, frame: np.ndarray) -> tuple[str, Optional[np.ndarray]]:
        """
        Process audio frame.
        
        Returns:
            (state, segment) where state is one of: 'silence', 'speech_start', 'speech', 'speech_end'
            segment is the complete utterance when speech_end
        """
        # Calculate energy
        energy = np.mean(frame ** 2)
        is_speech = energy > self.threshold
        
        if is_speech:
            self._silence_frames = 0
            self._speech_frames += 1
            self._buffer.append(frame)
            
            if not self._in_speech and self._speech_frames >= self.min_speech_frames:
                self._in_speech = True
                return 'speech_start', None
            return 'speech', None
        else:
            self._speech_frames = 0
            
            if self._in_speech:
                self._buffer.append(frame)
                self._silence_frames += 1
                
                if self._silence_frames >= self.min_silence_frames:
                    segment = np.concatenate(self._buffer) if self._buffer else np.array([])
                    self._reset()
                    return 'speech_end', segment
                return 'speech', None
            
            return 'silence', None
    
    def _reset(self):
        self._in_speech = False
        self._speech_frames = 0
        self._silence_frames = 0
        self._buffer = []


class LiveMicAudioProcessor(AudioProcessorBase):
    """
    WebRTC AudioProcessor for live microphone capture.
    
    Runs in browser context via streamlit-webrtc.
    Captures 48kHz stereo, resamples to 16kHz mono, runs VAD,
    sends speech segments to backend via WebSocket.
    """
    
    def __init__(
        self,
        voice_client: VoiceAPIClient,
        on_transcription: Optional[Callable[[str], None]] = None,
        on_response: Optional[Callable[[str], None]] = None,
        on_tts_audio: Optional[Callable[[bytes], None]] = None,
        on_state_change: Optional[Callable[[Dict], None]] = None,
    ):
        self.voice_client = voice_client
        self.on_transcription = on_transcription
        self.on_response = on_response
        self.on_tts_audio = on_tts_audio
        self.on_state_change = on_state_change
        
        # Audio processing
        self.resampler = AudioResampler(48000, 16000)
        self.vad = SileroVADProcessor(
            threshold=0.005,
            min_silence_ms=800,
            min_speech_ms=250,
            sample_rate=16000,
        )
        
        # State
        self._tts_playing = False
        self._frame_buffer = []
        self._frames_since_send = 0
        
        # Background thread for receiving messages
        self._recv_thread = None
        self._recv_stop = threading.Event()
        self._message_queue = queue.Queue()
        
        # Start receiver
        self._start_receiver()
    
    def _start_receiver(self):
        """Start background thread to receive WebSocket messages."""
        def receiver():
            while not self._recv_stop.is_set():
                try:
                    msg = self.voice_client.receive(timeout=0.1)
                    if msg:
                        self._message_queue.put(msg)
                except Exception as e:
                    logger.debug(f"Receiver error: {e}")
                    time.sleep(0.1)
        
        self._recv_thread = threading.Thread(target=receiver, daemon=True)
        self._recv_thread.start()
    
    def _process_messages(self):
        """Process queued messages from backend."""
        while not self._message_queue.empty():
            try:
                msg = self._message_queue.get_nowait()
                self._handle_message(msg)
            except queue.Empty:
                break
    
    def _handle_message(self, msg: Dict):
        """Handle incoming message from backend."""
        msg_type = msg.get("type")
        
        if msg_type == "transcription":
            text = msg.get("text", "")
            if self.on_transcription:
                self.on_transcription(text)
        
        elif msg_type == "response":
            text = msg.get("text", "")
            if self.on_response:
                self.on_response(text)
        
        elif msg_type == "tts_chunk":
            audio_b64 = msg.get("audio", "")
            if audio_b64 and self.on_tts_audio:
                audio_bytes = base64.b64decode(audio_b64)
                self.on_tts_audio(audio_bytes)
        
        elif msg_type == "tts_end":
            self._tts_playing = False
        
        elif msg_type == "error":
            logger.error(f"Backend error: {msg.get('message')}")
    
    def recv(self, frame: av.AudioFrame) -> av.AudioFrame:
        """Process incoming audio frame from browser."""
        # Process any backend messages
        self._process_messages()
        
        # Convert to numpy (48kHz stereo -> mono float32)
        audio = frame.to_ndarray(format="flt")
        if audio.ndim > 1:
            audio = np.mean(audio, axis=0)  # Stereo to mono
        
        # Resample to 16kHz
        audio_16k = self.resampler.process(audio)
        
        # Process through VAD in small frames
        frame_size = 512
        for i in range(0, len(audio_16k), frame_size):
            chunk = audio_16k[i:i+frame_size]
            if len(chunk) == frame_size:
                state, segment = self.vad.process(chunk)
                
                if state == 'speech_end' and segment is not None and len(segment) > 0:
                    # Send segment to backend
                    self._send_audio_segment(segment)
        
        # Return frame for local monitoring (pass-through)
        return frame
    
    def _send_audio_segment(self, segment: np.ndarray):
        """Encode and send audio segment to backend."""
        if len(segment) == 0:
            return
        
        # Convert to int16 PCM
        segment_int16 = (segment * 32767).astype(np.int16)
        audio_bytes = segment_int16.tobytes()
        audio_b64 = base64.b64encode(audio_bytes).decode('utf-8')
        
        # Send via WebSocket
        self.voice_client.send_audio(audio_b64)
        
        # Notify state change
        if self.on_state_change:
            self.on_state_change({"type": "sent_segment", "duration": len(segment) / 16000})
    
    def set_tts_playing(self, playing: bool):
        """Called when TTS starts/stops playing."""
        self._tts_playing = playing
        
        if not playing:
            # TTS finished, VAD can now detect barge-in
            pass
    
    def on_tts_audio_chunk(self, audio_bytes: bytes):
        """Called when TTS audio chunk received - play it."""
        # This would be handled by the frontend component
        pass
    
    def cleanup(self):
        """Clean up resources."""
        self._recv_stop.set()
        if self._recv_thread:
            self._recv_thread.join(timeout=1.0)


def render_live_microphone(
    api_base_url: str,
    session_id: str,
    user_id: str,
    language: str = "hi",
    speaker: str = "Rohit",
    on_transcription: Optional[Callable[[str], None]] = None,
    on_response: Optional[Callable[[str], None]] = None,
) -> Optional[LiveMicState]:
    """
    Render live microphone component.
    
    Args:
        api_base_url: Backend API base URL
        session_id: Conversation session ID
        user_id: User ID
        language: Language code
        speaker: TTS speaker name
        on_transcription: Callback when user speech transcribed
        on_response: Callback when assistant responds
        
    Returns:
        LiveMicState object with current state
    """
    st.markdown("### 🎙️ Live Microphone")
    
    # Initialize state
    if "live_mic_state" not in st.session_state:
        st.session_state.live_mic_state = LiveMicState()
    
    state = st.session_state.live_mic_state
    
    # Create voice client
    if "voice_client" not in st.session_state:
        st.session_state.voice_client = create_voice_client(api_base_url)
    
    voice_client = st.session_state.voice_client
    
    # Connection controls
    col1, col2, col3 = st.columns([1, 1, 2])
    
    with col1:
        if not state.connected:
            if st.button("🔌 Connect", type="primary", use_container_width=True):
                if voice_client.connect(session_id, user_id, language, speaker):
                    state.connected = True
                    state.error = ""
                    st.rerun()
                else:
                    state.error = "Failed to connect to voice service"
                    st.rerun()
        else:
            if st.button("🔌 Disconnect", use_container_width=True):
                voice_client.disconnect()
                state.connected = False
                state.listening = False
                st.rerun()
    
    with col2:
        if state.connected and not state.listening:
            if st.button("🎤 Start Listening", use_container_width=True):
                state.listening = True
                state.error = ""
                st.rerun()
        elif state.connected and state.listening:
            if st.button("⏹️ Stop Listening", use_container_width=True):
                state.listening = False
                st.rerun()
    
    with col3:
        if state.error:
            st.error(state.error)
        elif state.connected:
            status = "🔴 Listening..." if state.listening else "⚪ Connected"
            st.info(status)
    
    # WebRTC streamer (only when connected and listening)
    if state.connected and state.listening:
        # Callbacks for audio processor
        def on_transcription_callback(text: str):
            state.last_transcription = text
            if on_transcription:
                on_transcription(text)
        
        def on_response_callback(text: str):
            state.last_response = text
            if on_response:
                on_response(text)
        
        def on_tts_audio_callback(audio_bytes: bytes):
            # Store in session state for playback
            if "tts_audio_chunks" not in st.session_state:
                st.session_state.tts_audio_chunks = []
            st.session_state.tts_audio_chunks.append(audio_bytes)
        
        def on_state_change_callback(msg):
            logger.debug(f"State change: {msg}")
        
        # Create audio processor factory
        def processor_factory():
            return LiveMicAudioProcessor(
                voice_client=voice_client,
                on_transcription=on_transcription_callback,
                on_response=on_response_callback,
                on_tts_audio=on_tts_audio_callback,
                on_state_change=on_state_change_callback,
            )
        
        # WebRTC streamer
        webrtc_ctx = webrtc_streamer(
            key="live-mic",
            mode=WebRtcMode.SENDONLY,
            rtc_configuration=RTC_CONFIGURATION,
            audio_processor_factory=processor_factory,
            media_stream_constraints={"audio": True, "video": False},
            async_processing=True,
        )
        
        # Playback TTS audio chunks
        if "tts_audio_chunks" in st.session_state and st.session_state.tts_audio_chunks:
            # Concatenate and play
            all_audio = b"".join(st.session_state.tts_audio_chunks)
            st.audio(all_audio, format="audio/wav")
            st.session_state.tts_audio_chunks = []  # Clear after playing
        
        # Display transcriptions
        if state.last_transcription:
            st.markdown(f"**You:** {state.last_transcription}")
        if state.last_response:
            st.markdown(f"**Assistant:** {state.last_response}")
    
    return state