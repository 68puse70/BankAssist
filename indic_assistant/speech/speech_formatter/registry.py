from indic_assistant.speech.speech_formatter.languages import LanguageModule


class LanguageRegistry:
    _modules: dict[str, LanguageModule] = {}

    @classmethod
    def register(cls, *modules: LanguageModule) -> None:
        for m in modules:
            cls._modules[m.lang_code] = m

    @classmethod
    def get(cls, code: str) -> LanguageModule:
        code = code.lower()
        if code not in cls._modules:
            msg = (
                f"Unsupported language: '{code}'. "
                f"Supported: {', '.join(cls._modules)}"
            )
            raise ValueError(msg)
        return cls._modules[code]

    @classmethod
    def is_supported(cls, code: str) -> bool:
        return code.lower() in cls._modules

    @classmethod
    def supported_languages(cls) -> list[str]:
        return list(cls._modules.keys())

    @classmethod
    def clear(cls) -> None:
        cls._modules.clear()
