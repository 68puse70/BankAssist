from indic_assistant.utils.config import Config
from indic_assistant.utils.logger import logger


def get_tts_engine():
    mode = Config.TTS_MODE

    if mode == "remote":
        logger.info("Using remote TTS engine")
        from indic_assistant.tts.remote_tts import RemoteTTSEngine
        return RemoteTTSEngine()

    logger.info("Using local IndicParler TTS engine")
    from indic_assistant.tts.engine import TTSEngine
    return TTSEngine()
