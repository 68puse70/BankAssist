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

    def _translate_chunk_google(self, text: str, source: str, target: str) -> str:
        """Translate text with chunking for large payloads (>1500 chars)."""
        if len(text) <= 1500:
            return GoogleTranslator(source=source, target=target).translate(text) or text

        # Split into paragraph / sentence chunks under 1500 chars
        paragraphs = text.split("\n")
        translated_parts = []
        current_chunk = []
        current_len = 0

        for p in paragraphs:
            if current_len + len(p) > 1200 and current_chunk:
                chunk_str = "\n".join(current_chunk)
                translated_parts.append(GoogleTranslator(source=source, target=target).translate(chunk_str) or chunk_str)
                current_chunk = [p]
                current_len = len(p)
            else:
                current_chunk.append(p)
                current_len += len(p) + 1

        if current_chunk:
            chunk_str = "\n".join(current_chunk)
            translated_parts.append(GoogleTranslator(source=source, target=target).translate(chunk_str) or chunk_str)

        return "\n".join(translated_parts)

    def translate_to_english(self, text: str, src_lang: str) -> str:
        if src_lang == "en":
            return text
        if not text.strip():
            return ""

        try:
            result = self._translate_chunk_google(text, source=src_lang, target="en")
            _USED_FALLBACK["last"] = False
            logger.info("Google -> en (%d chars): '%s...'", len(text), result[:60])
            return result
        except Exception as e:
            logger.warning("Google blocked (%s); trying MyMemory...", e)

        mapped = MYMEMORY_LANG_MAP.get(src_lang, src_lang)
        try:
            result = MyMemoryTranslator(source=mapped, target="en-GB").translate(text[:1000])
            _USED_FALLBACK["last"] = True
            logger.info("MyMemory -> en: '%s'", result[:60])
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
            result = self._translate_chunk_google(text, source="en", target=target_lang)
            _USED_FALLBACK["last"] = False
            logger.info("Google -> '%s' (%d chars): '%s...'", target_lang, len(text), result[:60])
            return result
        except Exception as e:
            logger.warning("Google blocked (%s); trying MyMemory...", e)

        mapped = MYMEMORY_LANG_MAP.get(target_lang, target_lang)
        try:
            result = MyMemoryTranslator(source="en-GB", target=mapped).translate(text[:1000])
            _USED_FALLBACK["last"] = True
            logger.info("MyMemory -> '%s': '%s'", target_lang, result[:60])
            return result
        except Exception as e2:
            logger.warning("MyMemory also failed (%s); returning original.", e2)
            _USED_FALLBACK["last"] = True
            return text
