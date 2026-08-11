"""
Silero VAD Manager
===================
Voice Activity Detection using Silero VAD (snakers4/silero-vad).
Runs on CPU, processes 512-sample frames at 16kHz (32ms frames).
"""

import torch
import numpy as np
import logging
from enum import Enum
from typing import Optional, Tuple, Union
from dataclasses import dataclass

from indic_assistant.utils.logger import logger
from indic_assistant.utils.config import Config


class VADState(Enum):
    """VAD processing states."""
    SILENCE = "silence"
    SPEECH_START = "speech_start"
    SPEECH = "speech"
    SPEECH_END = "speech_end"


@dataclass
class VADConfig:
    """VAD configuration parameters."""
    threshold: float = 0.3
    min_silence_ms: int = 800
    min_speech_ms: int = 250
    frame_size: int = 512
    sample_rate: int = 16000
    
    @classmethod
    def from_env(cls) -> "VADConfig":
        return cls(
            threshold=Config.VAD_THRESHOLD,
            min_silence_ms=Config.VAD_MIN_SILENCE_MS,
            min_speech_ms=Config.VAD_MIN_SPEECH_MS,
        )


class VADManager:
    """
    Silero VAD wrapper for real-time voice activity detection.
    
    Processes 512-sample frames (32ms at 16kHz) and maintains
    a state machine to detect speech segments with configurable
    minimum speech/silence durations.
    """
    
    def __init__(
        self,
        config: Optional[VADConfig] = None,
        threshold: Optional[float] = None,
        min_silence_ms: Optional[int] = None,
        min_speech_ms: Optional[int] = None,
        frame_size: Optional[int] = None,
        sample_rate: Optional[int] = None,
    ):
        base_config = config or VADConfig.from_env()
        self.config = VADConfig(
            threshold=threshold if threshold is not None else base_config.threshold,
            min_silence_ms=min_silence_ms if min_silence_ms is not None else base_config.min_silence_ms,
            min_speech_ms=min_speech_ms if min_speech_ms is not None else base_config.min_speech_ms,
            frame_size=frame_size if frame_size is not None else base_config.frame_size,
            sample_rate=sample_rate if sample_rate is not None else base_config.sample_rate,
        )
        self._model = None
        self._init_model()
        
        # State machine
        self._in_speech = False
        self._speech_frame_count = 0
        self._silence_frame_count = 0
        self._speech_frames_required = self.config.min_speech_ms // 32  # 32ms per frame
        self._silence_frames_required = self.config.min_silence_ms // 32
        
        # Audio buffer for segment accumulation
        self._buffer: list[np.ndarray] = []
        self._chunk_remainder: np.ndarray = np.array([], dtype=np.float32)
        
        logger.info(
            f"VADManager initialized: threshold={self.config.threshold}, "
            f"min_speech={self.config.min_speech_ms}ms, min_silence={self.config.min_silence_ms}ms"
        )

    def process_chunk(self, chunk: Union[bytes, np.ndarray]) -> Optional[np.ndarray]:
        """
        Process an arbitrary audio chunk (bytes or numpy array).
        Buffers samples into 512-sample frames, passes them through VAD,
        and returns completed speech segment array if speech ended.
        """
        if isinstance(chunk, bytes):
            samples = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32768.0
        elif isinstance(chunk, np.ndarray):
            if chunk.dtype == np.int16:
                samples = chunk.astype(np.float32) / 32768.0
            else:
                samples = chunk.astype(np.float32)
        else:
            raise TypeError(f"Expected bytes or np.ndarray, got {type(chunk)}")

        if len(samples) == 0:
            return None

        if len(self._chunk_remainder) > 0:
            samples = np.concatenate([self._chunk_remainder, samples])

        completed_segment: Optional[np.ndarray] = None
        frame_size = self.config.frame_size

        while len(samples) >= frame_size:
            frame = samples[:frame_size]
            samples = samples[frame_size:]

            state, segment = self.process(frame)
            if segment is not None:
                completed_segment = segment

        self._chunk_remainder = samples
        return completed_segment
    
    def _init_model(self) -> None:
        """Load Silero VAD model from torch hub."""
        try:
            logger.info("Loading Silero VAD model...")
            self._model, _ = torch.hub.load(
                repo_or_dir='snakers4/silero-vad',
                model='silero_vad',
                force_reload=False,
                trust_repo=True,
            )
            self._model.eval()
            logger.info("Silero VAD model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load Silero VAD model: {e}")
            raise
    
    def process(self, frame: np.ndarray) -> Tuple[VADState, Optional[np.ndarray]]:
        """
        Process a single audio frame through VAD.
        
        Args:
            frame: float32 array of shape (512,) normalized to [-1, 1]
            
        Returns:
            Tuple of (VADState, segment_if_complete)
            segment_if_complete is the accumulated speech segment when SPEECH_END detected
        """
        if frame.shape != (self.config.frame_size,):
            raise ValueError(f"Expected frame shape ({self.config.frame_size},), got {frame.shape}")
        
        if frame.dtype != np.float32:
            frame = frame.astype(np.float32)
        
        # Run VAD inference
        speech_prob = self._infer(frame)
        is_speech = speech_prob > self.config.threshold
        
        # State machine
        if is_speech:
            self._silence_frame_count = 0
            self._speech_frame_count += 1
            self._buffer.append(frame.copy())
            
            if not self._in_speech and self._speech_frame_count >= self._speech_frames_required:
                self._in_speech = True
                logger.debug(f"Speech started after {self._speech_frame_count} frames")
                return VADState.SPEECH_START, None
            
            return VADState.SPEECH, None
            
        else:
            self._speech_frame_count = 0
            
            if self._in_speech:
                # Still in speech, add trailing silence
                self._buffer.append(frame.copy())
                self._silence_frame_count += 1
                
                if self._silence_frame_count >= self._silence_frames_required:
                    # Speech ended
                    segment = np.concatenate(self._buffer) if self._buffer else np.array([], dtype=np.float32)
                    self._reset()
                    logger.debug(f"Speech ended, segment duration: {len(segment)/16000:.2f}s")
                    return VADState.SPEECH_END, segment
                
                return VADState.SPEECH, None
            
            return VADState.SILENCE, None
    
    def _infer(self, frame: np.ndarray) -> float:
        """Run VAD inference on a single frame."""
        with torch.no_grad():
            tensor = torch.from_numpy(frame).unsqueeze(0)  # Add batch dim
            prob = self._model(tensor, self.config.sample_rate).item()
        return prob
    
    def _reset(self) -> None:
        """Reset state for next utterance."""
        self._in_speech = False
        self._speech_frame_count = 0
        self._silence_frame_count = 0
        self._buffer = []
        self._chunk_remainder = np.array([], dtype=np.float32)
    
    def reset(self) -> None:
        """Public reset method."""
        self.force_reset()
    
    def get_buffered_audio(self) -> np.ndarray:
        """Get currently buffered audio (if any)."""
        if self._buffer:
            return np.concatenate(self._buffer)
        return np.array([], dtype=np.float32)
    
    def force_reset(self) -> None:
        """Force reset state (e.g., on barge-in)."""
        self._reset()
        logger.debug("VAD state force reset")
    
    @property
    def is_in_speech(self) -> bool:
        return self._in_speech

    @property
    def is_speaking(self) -> bool:
        """Alias for is_in_speech for RealtimeSTTProcessor compatibility."""
        return self._in_speech
    
    @property
    def current_buffer_duration(self) -> float:
        """Current buffered audio duration in seconds."""
        total_samples = sum(len(f) for f in self._buffer)
        return total_samples / self.config.sample_rate