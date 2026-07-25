import io
import queue
import threading
import av
import numpy as np
import scipy.io.wavfile as wavfile
from streamlit_webrtc import AudioProcessorBase
from indic_assistant.utils.logger import logger


class RealtimeSTTProcessor(AudioProcessorBase):
    """Processes WebRTC audio frames with VAD and STT in a background thread.

    Designed to be used as ``audio_processor_factory`` in ``webrtc_streamer()``.
    ``vad``, ``stt``, and ``language`` are injected; transcribed texts are
    pushed onto ``result_queue`` for the Streamlit main thread to consume.

    STT runs in a separate daemon thread to avoid blocking the WebRTC
    processing loop (IndicWhisper can take 30-60s on CPU).
    """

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
        try:
            self._frame_count += 1

            if self._frame_count == 1:
                logger.info(
                    "First frame: rate=%s, format=%s, layout=%s, samples=%s, dtype=%s",
                    frame.sample_rate,
                    frame.format,
                    frame.layout.name if frame.layout else "?",
                    frame.samples,
                    frame.to_ndarray().dtype,
                )

            if self._frame_count % 100 == 1:
                logger.info("Processed %d frames so far", self._frame_count)
                self.result_queue.put_nowait({
                    "type": "heartbeat",
                    "frames": self._frame_count,
                })

            out_frames = self._resampler.resample(frame)
            if not out_frames:
                return

            for out_frame in out_frames:
                audio = out_frame.to_ndarray()
                if audio.ndim > 1:
                    audio = audio.flatten()

                audio_bytes = audio.tobytes()
                speech_segment = self.vad.process_chunk(audio_bytes)

                if self.vad.is_speaking and not self._was_speaking:
                    self.result_queue.put_nowait({"type": "barge_in"})
                    logger.info("Barge-in: user started speaking")
                self._was_speaking = self.vad.is_speaking

                if speech_segment is not None:
                    logger.info(
                        "VAD triggered! Queuing %d samples for STT",
                        len(speech_segment),
                    )
                    self._stt_queue.put_nowait(speech_segment)
        except Exception as e:
            logger.error("RealtimeSTTProcessor error: %s", e, exc_info=True)

    def on_ended(self):
        logger.info("on_ended called (total frames: %d)", self._frame_count)
        try:
            remaining = self._resampler.resample(None)
            if not remaining:
                return
            all_chunks = b"".join(f.to_ndarray().flatten().tobytes() for f in remaining)
            if all_chunks:
                speech_segment = self.vad.process_chunk(all_chunks)
                if speech_segment is not None:
                    self._stt_queue.put_nowait(speech_segment)
        except Exception as e:
            logger.error("on_ended error: %s", e)
