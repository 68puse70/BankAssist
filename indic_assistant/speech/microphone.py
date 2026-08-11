"""
Microphone Audio Stream Capture
================================
PyAudio callback-based 16kHz mono capture for real-time VAD/STT.
"""

import queue
import threading
from typing import Optional

import numpy as np
try:
    import pyaudio
except ImportError:
    pyaudio = None

from indic_assistant.utils.config import Config
from indic_assistant.utils.logger import logger


class MicrophoneStream:
    """
    Thread-safe microphone capture at 16kHz mono.
    
    Uses PyAudio callback to push frames into a queue.
    Consumer reads frames via read_frame() (blocking).
    """
    
    def __init__(
        self,
        sample_rate: int = 16000,
        frame_size: int = 512,
        channels: int = 1,
        device_index: Optional[int] = None,
        queue_maxsize: int = 100,
    ):
        self.sample_rate = sample_rate
        self.frame_size = frame_size
        self.channels = channels
        self.device_index = device_index
        
        self._queue: queue.Queue[bytes] = queue.Queue(maxsize=queue_maxsize)
        self._stream: Optional[pyaudio.Stream] = None
        self._audio: Optional[pyaudio.PyAudio] = None
        self._running = False
        self._lock = threading.Lock()
    
    def start(self) -> None:
        """Start microphone capture."""
        with self._lock:
            if self._running:
                logger.warning("MicrophoneStream already running")
                return
            if pyaudio is None:
                raise RuntimeError("PyAudio package is not installed.")
            
            self._audio = pyaudio.PyAudio()
            
            # Validate device
            if self.device_index is not None:
                self._validate_device()
            
            try:
                self._stream = self._audio.open(
                    format=pyaudio.paInt16,
                    channels=self.channels,
                    rate=self.sample_rate,
                    input=True,
                    input_device_index=self.device_index,
                    frames_per_buffer=self.frame_size,
                    stream_callback=self._callback,
                )
                self._running = True
                self._stream.start_stream()
                logger.info(f"MicrophoneStream started: {self.sample_rate}Hz, "
                           f"frame_size={self.frame_size}, device={self.device_index}")
            except Exception as e:
                logger.error(f"Failed to start microphone: {e}")
                self._cleanup()
                raise
    
    def _validate_device(self) -> None:
        """Validate the selected input device supports our format."""
        info = self._audio.get_device_info_by_index(self.device_index)
        if info['maxInputChannels'] < self.channels:
            raise ValueError(f"Device {self.device_index} doesn't support {self.channels} input channels")
        logger.info(f"Using input device: {info['name']} (index={self.device_index})")
    
    def _callback(
        self,
        in_data: bytes,
        frame_count: int,
        time_info: dict,
        status: int
    ) -> tuple[None, int]:
        """PyAudio callback - runs on audio thread."""
        if status:
            logger.debug(f"PyAudio callback status: {status}")
        
        if self._running:
            try:
                self._queue.put_nowait(in_data)
            except queue.Full:
                # Drop oldest frame if queue full
                try:
                    self._queue.get_nowait()
                    self._queue.put_nowait(in_data)
                except queue.Empty:
                    pass
        
        return (None, pyaudio.paContinue)
    
    def read_frame(self, timeout: Optional[float] = None) -> np.ndarray:
        """
        Read one frame from the microphone.
        
        Args:
            timeout: Seconds to wait for frame. None = block indefinitely.
            
        Returns:
            float32 array of shape (frame_size,) normalized to [-1, 1]
            
        Raises:
            queue.Empty: If timeout expires
            RuntimeError: If stream not running
        """
        if not self._running:
            raise RuntimeError("MicrophoneStream not running")
        
        try:
            data = self._queue.get(timeout=timeout)
        except queue.Empty:
            raise
        
        # Convert int16 bytes to float32 [-1, 1]
        frame = np.frombuffer(data, dtype=np.int16).astype(np.float32)
        frame = frame / 32768.0
        
        # Ensure correct shape
        if frame.shape != (self.frame_size,):
            logger.warning(f"Frame size mismatch: expected {self.frame_size}, got {frame.shape[0]}")
            # Pad or truncate
            if frame.shape[0] < self.frame_size:
                frame = np.pad(frame, (0, self.frame_size - frame.shape[0]))
            else:
                frame = frame[:self.frame_size]
        
        return frame
    
    def read_frames(self, num_frames: int, timeout: Optional[float] = None) -> np.ndarray:
        """Read multiple frames concatenated."""
        frames = []
        for _ in range(num_frames):
            frames.append(self.read_frame(timeout))
        return np.concatenate(frames)
    
    def stop(self) -> None:
        """Stop microphone capture."""
        with self._lock:
            if not self._running:
                return
            
            self._running = False
            self._cleanup()
            logger.info("MicrophoneStream stopped")
    
    def _cleanup(self) -> None:
        """Clean up PyAudio resources."""
        if self._stream:
            try:
                self._stream.stop_stream()
                self._stream.close()
            except Exception as e:
                logger.error(f"Error closing stream: {e}")
            self._stream = None
        
        if self._audio:
            try:
                self._audio.terminate()
            except Exception as e:
                logger.error(f"Error terminating PyAudio: {e}")
            self._audio = None
        
        # Clear queue
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
    
    def __enter__(self):
        self.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
    
    @property
    def is_running(self) -> bool:
        return self._running
    
    @staticmethod
    def list_devices() -> list[dict]:
        """List available audio input devices."""
        if pyaudio is None:
            return []
        audio = pyaudio.PyAudio()
        devices = []
        for i in range(audio.get_device_count()):
            info = audio.get_device_info_by_index(i)
            if info['maxInputChannels'] > 0:
                devices.append({
                    'index': i,
                    'name': info['name'],
                    'channels': info['maxInputChannels'],
                    'sample_rate': int(info['defaultSampleRate']),
                })
        audio.terminate()
        return devices


def find_default_input_device() -> Optional[int]:
    """Find system default input device index."""
    if pyaudio is None:
        return None
    audio = pyaudio.PyAudio()
    try:
        info = audio.get_default_input_device_info()
        return info['index']
    except Exception:
        return None
    finally:
        audio.terminate()