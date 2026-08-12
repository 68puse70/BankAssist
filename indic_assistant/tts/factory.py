from indic_assistant.utils.config import Config
from indic_assistant.utils.logger import logger


def get_tts_engine():
    """Return the appropriate TTS engine based on TTS_MODE config.

    Supported modes:
      - "omnivoice"     → OmniVoiceTTSEngine (cloud via HF Space, no local GPU)
      - "indic_parler"  → TTSEngine (local ai4bharat/indic-parler-tts)
    """
    if Config.TTS_MODE == "omnivoice":
        logger.info("Using OmniVoice TTS engine (cloud via HF Space)")
        from indic_assistant.tts.omnivoice_engine import OmniVoiceTTSEngine
        return OmniVoiceTTSEngine()
    else:
        logger.info("Using local IndicParler TTS engine")
        from indic_assistant.tts.engine import TTSEngine
        return TTSEngine()
