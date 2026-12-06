import json
from contextvars import ContextVar
from urllib.request import Request, urlopen

from deep_translator import GoogleTranslator, MyMemoryTranslator
from indic_assistant.utils.config import Config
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

DEEPL_LANGUAGES = frozenset({"en", "hi", "ta", "te", "ml", "mr", "gu", "bn", "pa"})
_LAST_PROVIDER: ContextVar[str | None] = ContextVar("translation_provider", default=None)


class Translator:
    """Try DeepL, Google Translate, then MyMemory."""

    @staticmethod
    def last_provider() -> str | None:
        return _LAST_PROVIDER.get()

    @staticmethod
    def used_fallback() -> bool:
        return _LAST_PROVIDER.get() in {"MyMemory", "unavailable"}

    def _translate_deepl(self, text: str, source: str, target: str, key: str) -> str:
        host = "api-free.deepl.com" if key.endswith(":fx") else "api.deepl.com"
        payload = {
            "text": [text],
            "source_lang": source.upper(),
            "target_lang": "EN-GB" if target == "en" else target.upper(),
            "model_type": "prefer_quality_optimized",
        }
        request = Request(
            f"https://{host}/v2/translate",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"DeepL-Auth-Key {key}",
                "Content-Type": "application/json",
            },
        )
        with urlopen(request, timeout=5) as response:
            result = json.load(response)["translations"][0]["text"]
        if not isinstance(result, str) or not result.strip():
            raise ValueError("DeepL returned an empty translation")
        return result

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
        return self._translate(text, src_lang, "en")

    def translate_from_english(self, text: str, target_lang: str) -> str:
        return self._translate(text, "en", target_lang)

    def _translate(self, text: str, source: str, target: str) -> str:
        _LAST_PROVIDER.set(None)
        if source == target:
            return text
        if not text.strip():
            return ""

        key = Config.DEEPL_API_KEY.strip()
        if key and {source, target} <= DEEPL_LANGUAGES:
            try:
                result = self._translate_deepl(text, source, target, key)
                _LAST_PROVIDER.set("DeepL")
                return result
            except Exception as exc:
                logger.warning("DeepL failed (%s). Trying Google.", type(exc).__name__)

        try:
            result = self._translate_chunk_google(text, source, target)
            _LAST_PROVIDER.set("Google")
            return result
        except Exception as exc:
            logger.warning("Google failed (%s). Trying MyMemory.", type(exc).__name__)

        try:
            result = MyMemoryTranslator(
                source=MYMEMORY_LANG_MAP.get(source, "en-GB" if source == "en" else source),
                target=MYMEMORY_LANG_MAP.get(target, "en-GB" if target == "en" else target),
            ).translate(text[:1000])
            if not result or not result.strip():
                raise ValueError("MyMemory returned an empty translation")
            _LAST_PROVIDER.set("MyMemory")
            return result
        except Exception as exc:
            logger.warning("MyMemory failed (%s). Returning original text.", type(exc).__name__)
            _LAST_PROVIDER.set("unavailable")
            return text
