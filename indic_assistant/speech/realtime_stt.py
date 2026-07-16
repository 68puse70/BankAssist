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