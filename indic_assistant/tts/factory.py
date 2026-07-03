from indic_assistant.utils.logger import logger


def get_tts_engine():
    logger.info("Using local IndicParler TTS engine")
    from indic_assistant.tts.engine import TTSEngine
    return TTSEngine()
