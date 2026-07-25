"""
Real-time Speech-to-Text Processor
===================================
Orchestrates MicrophoneStream -> VADManager -> SpeechToText in a daemon thread.
Provides callbacks for utterance completion and barge-in detection.
"""

import threading
import queue
import time
from typing import Callable, Optional
import numpy as np

from indic_assistant.speech.stt import SpeechToText
from indic_assistant.speech.microphone import MicrophoneStream
from indic_assistant.speech.vad import VADManager, VADState
from indic_assistant.utils.logger import logger


class RealtimeSTTProcessor:
    """
<<<<<<< HEAD

    def __init__(self, vad, stt, language: str, result_queue: queue.Queue,
                 segment_id_counter: list = None):
        self.vad = vad
        self.stt = stt
        self.language = language
        self.result_queue = result_queue
        # Use a shared mutable counter from session state so that segment IDs
        # are globally unique even when the processor is recreated by webrtc_streamer.
        # Falls back to a local counter if none is provided.
        self._shared_counter = segment_id_counter if segment_id_counter is not None else [0]
        self._resampler = av.AudioResampler(
            format="s16",
            layout="mono",
            rate=16000,
        )
        self._stt_queue = queue.Queue()
        self._frame_count = 0
        self._was_speaking = False
        self._stt_thread = threading.Thread(target=self._stt_worker, daemon=True)
        self._stt_thread.start()
        logger.info("RealtimeSTTProcessor initialized (shared_counter starts at %d)", self._shared_counter[0])

    def recv(self, frame: av.AudioFrame) -> av.AudioFrame:
        self._process_frame(frame)
        return frame

    async def recv_queued(self, frames: list[av.AudioFrame]) -> list[av.AudioFrame]:
        for frame in frames:
            self._process_frame(frame)
        return frames

    def _segment_to_wav_bytes(self, audio: np.ndarray) -> bytes:
        """Convert a float32 16kHz audio array to WAV bytes."""
        audio_int16 = (audio * 32767).astype(np.int16)
        buf = io.BytesIO()
        wavfile.write(buf, 16000, audio_int16)
        return buf.getvalue()

    def _stt_worker(self):
        """Background thread: converts audio -> WAV, pushes preview, then transcribes."""
        while True:
            speech_segment = self._stt_queue.get()
            if speech_segment is None:
                break
            try:
                # Read and increment the shared global counter so IDs are unique
                # across processor re-creations (processor restarts on mic toggle).
                segment_id = self._shared_counter[0]
                self._shared_counter[0] += 1

                wav_bytes = self._segment_to_wav_bytes(speech_segment)

                logger.info(
                    "STT worker: segment %d, %d samples, %d WAV bytes",
                    segment_id,
                    len(speech_segment),
                    len(wav_bytes),
                )
                self.result_queue.put_nowait({
                    "type": "audio_pending",
                    "segment_id": segment_id,
                    "audio_wav": wav_bytes,
                })

                self.result_queue.put_nowait({
                    "type": "stt_status",
                    "status": "processing",
                })
                text = self.stt.transcribe(speech_segment, self.language)
                if text.strip():
                    logger.info("STT result for segment %d: %s", segment_id, text)
                    self.result_queue.put_nowait({
                        "type": "transcription",
                        "segment_id": segment_id,
                        "text": text,
                    })
                else:
                    logger.info("STT returned empty text for segment %d", segment_id)
                self.result_queue.put_nowait({
                    "type": "stt_status",
                    "status": "idle",
                })
            except Exception as e:
                logger.error("STT worker error: %s", e, exc_info=True)


    def _process_frame(self, frame: av.AudioFrame) -> None:
=======
    Daemon thread that continuously:
    1. Reads frames from MicrophoneStream
    2. Processes through VADManager
    3. On SPEECH_END: runs STT on accumulated segment
    4. Calls on_utterance callback with transcribed text
    5. On SPEECH_START during TTS playback: calls on_barge_in callback
    """
    
    def __init__(
        self,
        stt_engine: SpeechToText,
        vad_manager: VADManager,
        microphone_stream: MicrophoneStream,
        language: str,
        on_utterance: Callable[[str], None],
        on_barge_in: Optional[Callable[[], None]] = None,
    ):
        self.stt = stt_engine
        self.vad = vad_manager
        self.mic = microphone_stream
        self.language = language
        self.on_utterance = on_utterance
        self.on_barge_in = on_barge_in
        
        # Thread control
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._stop_event = threading.Event()
        
        # State
        self._tts_playing = False
        
        # Stats
        self._utterance_count = 0
        self._barge_in_count = 0
    
    def start(self) -> None:
        """Start the processing thread."""
        if self._running:
            logger.warning("RealtimeSTTProcessor already running")
            return
        
        self.mic.start()
        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="RealtimeSTT")
        self._thread.start()
        logger.info("RealtimeSTTProcessor started")
    
    def stop(self, timeout: float = 2.0) -> None:
        """Stop the processing thread."""
        if not self._running:
            return
        
        self._running = False
        self._stop_event.set()
        self.mic.stop()
        
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)
        
        logger.info(f"RealtimeSTTProcessor stopped (utterances: {self._utterance_count}, barge-ins: {self._barge_in_count})")
    
    def set_tts_playing(self, playing: bool) -> None:
        """Called by VoiceConversationLoop when TTS starts/stops."""
        self._tts_playing = playing
    
    def _run(self) -> None:
        """Main processing loop."""
        logger.debug("STT processing loop started")
        
        while self._running and not self._stop_event.is_set():
            try:
                # Read audio frame (blocking)
                frame = self.mic.read_frame()
                
                # Process through VAD
                state, segment = self.vad.process(frame)
                
                # Handle VAD states
                if state == VADState.SPEECH_END and segment is not None:
                    # Complete utterance - transcribe
                    logger.debug(f"Speech ended, segment length: {len(segment)/16000:.2f}s")
                    self._transcribe_segment(segment)
                
                elif state == VADState.SPEECH_START and self._tts_playing:
                    # Barge-in detected!
                    logger.info("Barge-in detected during TTS playback")
                    self._barge_in_count += 1
                    if self.on_barge_in:
                        try:
                            self.on_barge_in()
                        except Exception as e:
                            logger.error(f"Barge-in callback error: {e}")
                
                elif state == VADState.SILENCE and self._tts_playing:
                    # Could add voice activity monitoring during TTS here
                    pass
                    
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Error in STT processing loop: {e}")
                time.sleep(0.1)  # Brief pause on error
    
    def _transcribe_segment(self, segment: np.ndarray) -> None:
        """Transcribe audio segment and call callback."""
        if len(segment) == 0:
            return
        
        # Ensure segment meets minimum duration
        duration = len(segment) / 16000
        if duration < 0.2:  # Less than 200ms - likely noise
            logger.debug(f"Segment too short ({duration:.2f}s), skipping")
            return
        
>>>>>>> 71be130d9d38a40a284fea945bf22cc6dff3507c
        try:
            logger.info(f"Transcribing {duration:.2f}s of audio...")
            start = time.time()
            
            # Run STT (blocking, CPU-intensive)
            text = self.stt.transcribe(segment, self.language)
            
            elapsed = time.time() - start
            logger.info(f"STT completed in {elapsed:.2f}s: '{text}'")
            
            if text and text.strip():
                self._utterance_count += 1
                # Callback with transcribed text
                self.on_utterance(text.strip())
            else:
                logger.debug("Empty transcription")
                
        except Exception as e:
            logger.error(f"STT transcription failed: {e}")
    
    @property
    def is_running(self) -> bool:
        return self._running and self._thread and self._thread.is_alive()
    
    @property
    def utterance_count(self) -> int:
        return self._utterance_count
    
    @property
    def barge_in_count(self) -> int:
        return self._barge_in_count