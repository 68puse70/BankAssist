from deep_translator import GoogleTranslator, MyMemoryTranslator
from indic_assistant.utils.logger import logger

MYMEMORY_LANG_MAP = {
    "hi": "hi-IN",
    "ta": "ta-IN",
    "te": "te-IN",
    "kn": "kn-IN",
    "ml": "ml-IN",
    "mr": "mr-IN",
    "gu": "gu-IN",
    "bn": "bn-IN",
    "pa": "pa-IN",
}

_USED_FALLBACK: dict[str, bool] = {}


class Translator:
    """Handles text translation: Google Translate first, MyMemory fallback.

    Google produces higher quality translations (preserves KYC, NEFT, etc.).
    MyMemory is used when Google is temporarily blocked.
    """

    def __init__(self):
        _USED_FALLBACK.clear()

    @staticmethod
    def used_fallback() -> bool:
        return _USED_FALLBACK.get("last", False)

    def translate_to_english(self, text: str, src_lang: str) -> str:
        if src_lang == "en":
            return text
        if not text.strip():
            return ""

        try:
            result = GoogleTranslator(source=src_lang, target="en").translate(text)
            _USED_FALLBACK["last"] = False
            logger.info("Google -> en: '%s'", result)
            return result
        except Exception as e:
            logger.warning("Google blocked (%s); trying MyMemory...", e)

        mapped = MYMEMORY_LANG_MAP.get(src_lang, src_lang)
        try:
            result = MyMemoryTranslator(source=mapped, target="en-GB").translate(text)
            _USED_FALLBACK["last"] = True
            logger.info("MyMemory -> en: '%s'", result)
            return result
        except Exception as e2:
            logger.warning("MyMemory also failed (%s); returning original.", e2)
            _USED_FALLBACK["last"] = True
            return text

    def translate_from_english(self, text: str, target_lang: str) -> str:
        if target_lang == "en":
            return text
        if not text.strip():
            return ""

        try:
            result = GoogleTranslator(source="en", target=target_lang).translate(text)
            _USED_FALLBACK["last"] = False
            logger.info("Google -> '%s': '%s'", target_lang, result)
            return result
        except Exception as e:
            logger.warning("Google blocked (%s); trying MyMemory...", e)

        mapped = MYMEMORY_LANG_MAP.get(target_lang, target_lang)
        try:
            result = MyMemoryTranslator(source="en-GB", target=mapped).translate(text)
            _USED_FALLBACK["last"] = True
            logger.info("MyMemory -> '%s': '%s'", target_lang, result)
            return result
        except Exception as e2:
            logger.warning("MyMemory also failed (%s); returning original.", e2)
            _USED_FALLBACK["last"] = True
            return text
