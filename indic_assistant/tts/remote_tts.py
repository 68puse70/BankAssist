import io
import time
import requests
import numpy as np
import soundfile as sf
from indic_assistant.utils.config import Config
from indic_assistant.utils.logger import logger


class RemoteTTSEngine:
    """TTS engine that delegates synthesis to a remote HTTP server."""

    def __init__(self):
        self.base_url = Config.TTS_REMOTE_URL.rstrip("/")
        self.api_key = Config.TTS_API_KEY
        self.sampling_rate = 44100
        self._max_retries = 3
        self._retry_delay = 5

    def generate_streaming(self, text, speaker_desc, callback, **kwargs):
        language = kwargs.get("language", Config.TTS_LANGUAGE)

        payload = {
            "text": text,
            "speaker_desc": speaker_desc,
            "language": language,
        }
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["X-API-Key"] = self.api_key

        last_error = None
        for attempt in range(self._max_retries):
            try:
                logger.info(f"Remote TTS request: text_len={len(text)}, language={language}, attempt={attempt+1}")
                resp = requests.post(
                    f"{self.base_url}/tts",
                    json=payload,
                    headers=headers,
                    timeout=180,
                )
                if resp.status_code == 401:
                    raise PermissionError("Invalid TTS API key")
                if resp.status_code == 503:
                    logger.warning(f"TTS server not ready (attempt {attempt+1})")
                    time.sleep(self._retry_delay * (attempt + 1))
                    continue
                resp.raise_for_status()

                audio_data, sr = sf.read(io.BytesIO(resp.content), dtype="float32")
                if audio_data.ndim > 1:
                    audio_data = audio_data.flatten()

                logger.info(f"Remote TTS complete: {len(audio_data)/sr:.2f}s audio")
                callback(audio_data)
                return

            except requests.ConnectionError as e:
                last_error = e
                logger.warning(f"TTS server unreachable (attempt {attempt+1}): {e}")
                if attempt < self._max_retries - 1:
                    time.sleep(self._retry_delay * (attempt + 1))
            except requests.Timeout as e:
                last_error = e
                logger.warning(f"TTS request timed out (attempt {attempt+1})")
                if attempt < self._max_retries - 1:
                    time.sleep(self._retry_delay * (attempt + 1))
            except Exception as e:
                last_error = e
                logger.error(f"Remote TTS failed: {e}")
                raise

        raise ConnectionError(f"TTS server unreachable after {self._max_retries} retries") from last_error
