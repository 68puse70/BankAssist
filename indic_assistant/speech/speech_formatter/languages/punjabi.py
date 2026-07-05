from decimal import Decimal
from indic_assistant.speech.speech_formatter.languages import LanguageModule

UNDER_20 = [
    "ਸਿਫ਼ਰ", "ਇੱਕ", "ਦੋ", "ਤਿੰਨ", "ਚਾਰ", "ਪੰਜ", "ਛੇ", "ਸੱਤ", "ਅੱਠ", "ਨੌਂ",
    "ਦਸ", "ਗਿਆਰਾਂ", "ਬਾਰਾਂ", "ਤੇਰ੍ਹਾਂ", "ਚੌਦਾਂ", "ਪੰਦਰਾਂ", "ਸੋਲ੍ਹਾਂ", "ਸਤਾਰਾਂ",
    "ਅਠਾਰਾਂ", "ਉੱਨੀ",
]

TENS_PA = [
    "ਵੀਹ", "ਇੱਕੀ", "ਬਾਈ", "ਤੇਈ", "ਚੌਵੀ", "ਪੰਝੀ", "ਛੱਬੀ",
    "ਸਤਾਈ", "ਅਠਾਈ", "ਉਨੱਤੀ",
    "ਤੀਹ", "ਇਕੱਤੀ", "ਬੱਤੀ", "ਤੇਤੀ", "ਚੌਤੀ", "ਪੈਂਤੀ", "ਛੱਤੀ",
    "ਸੰਤੀ", "ਅਠੱਤੀ", "ਉਣਤਾਲ਼ੀ",
    "ਚਾਲ਼ੀ", "ਇਕਤਾਲ਼ੀ", "ਬਤਾਲ਼ੀ", "ਤਰਤਾਲ਼ੀ", "ਚੌਤਾਲ਼ੀ", "ਪੈਂਤਾਲ਼ੀ",
    "ਛਿਆਲ਼ੀ", "ਸੰਤਾਲ਼ੀ", "ਅਠਤਾਲ਼ੀ", "ਉਣੰਜਾ",
    "ਪੰਜਾਹ", "ਇਕਵੰਜਾ", "ਬਾਵੰਜਾ", "ਤਰਪੰਜਾ", "ਚੌਵੰਜਾ", "ਪੰਜਵੰਜਾ",
    "ਛਪੰਜਾ", "ਸਤਾਵੰਜਾ", "ਅਠਾਵੰਜਾ", "ਉਣਾਠ",
    "ਸੱਠ", "ਇਕਾਠ", "ਬਾਠ", "ਤਰੇਠ", "ਚੌਂਠ", "ਪੈਂਠ",
    "ਛਿਆਠ", "ਸਤਾਠ", "ਅਠਾਠ", "ਉਣੱਹਤਰ",
    "ਸੱਤਰ", "ਇਕ੍ਹੱਤਰ", "ਬਹੱਤਰ", "ਤਿਹੱਤਰ", "ਚੌਹੱਤਰ", "ਪੰਜੱਹਤਰ",
    "ਛਿਹੱਤਰ", "ਸਤੱਹਤਰ", "ਅਠੱਹਤਰ", "ਉਣਾਸੀ",
    "ਅੱਸੀ", "ਇਕਾਸੀ", "ਬਿਆਸੀ", "ਤਿਰਾਸੀ", "ਚੌਰਾਸੀ", "ਪੰਜਾਸੀ",
    "ਛਿਆਸੀ", "ਸਤਾਸੀ", "ਅਠਾਸੀ", "ਉਣਾਨਵੇ",
    "ਨੱਬੇ", "ਇਕਾਨਵੇ", "ਬਾਨਵੇ", "ਤਿਰਾਨਵੇ", "ਚੌਰਾਨਵੇ", "ਪੰਜਾਨਵੇ",
    "ਛਿਆਨਵੇ", "ਸਤਾਨਵੇ", "ਅਠਾਨਵੇ", "ਨਿੜਾਨਵੇ",
]

DIGIT_MAP = {
    "0": "ਸਿਫ਼ਰ", "1": "ਇੱਕ", "2": "ਦੋ", "3": "ਤਿੰਨ",
    "4": "ਚਾਰ", "5": "ਪੰਜ", "6": "ਛੇ", "7": "ਸੱਤ",
    "8": "ਅੱਠ", "9": "ਨੌਂ",
}

ORDINALS = [
    "ਪਹਿਲਾ", "ਦੂਜਾ", "ਤੀਜਾ", "ਚੌਥਾ", "ਪੰਜਵਾਂ",
    "ਛੇਵਾਂ", "ਸੱਤਵਾਂ", "ਅੱਠਵਾਂ", "ਨੌਵਾਂ", "ਦਸਵਾਂ",
]

HEADING_TRANSITIONS = {
    "documents required": "ਹੁਣ ਜਾਣਦੇ ਹਾਂ ਕਿ ਕਿਹੜੇ ਦਸਤਾਵੇਜ਼ਾਂ ਦੀ ਲੋੜ ਹੋਵੇਗੀ।",
    "documents": "ਹੁਣ ਜਾਣਦੇ ਹਾਂ ਕਿ ਕਿਹੜੇ ਦਸਤਾਵੇਜ਼ਾਂ ਦੀ ਲੋੜ ਹੋਵੇਗੀ।",
    "eligibility": "ਯੋਗਤਾ ਦੇ ਮਾਪਦੰਡ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹਨ।",
    "eligibility criteria": "ਯੋਗਤਾ ਦੇ ਮਾਪਦੰਡ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹਨ।",
    "fees": "ਲਾਗੂ ਫੀਸਾਂ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹਨ।",
    "fee": "ਲਾਗੂ ਫੀਸ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹੈ।",
    "charges": "ਲਾਗੂ ਚਾਰਜ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹਨ।",
    "interest rate": "ਵਿਆਜ ਦਰ ਦੀ ਜਾਣਕਾਰੀ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹੈ।",
    "interest rates": "ਵਿਆਜ ਦਰਾਂ ਦੀ ਜਾਣਕਾਰੀ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹੈ।",
    "terms and conditions": "ਕਿਰਪਾ ਕਰਕੇ ਹੇਠ ਲਿਖੀਆਂ ਸ਼ਰਤਾਂ ਵੱਲ ਧਿਆਨ ਦਿਓ।",
    "important notes": "ਕੁਝ ਮਹੱਤਵਪੂਰਨ ਗੱਲਾਂ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹਨ।",
    "important": "ਕੁਝ ਮਹੱਤਵਪੂਰਨ ਜਾਣਕਾਰੀ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹੈ।",
    "steps": "ਕਿਰਪਾ ਕਰਕੇ ਇਹਨਾਂ ਕਦਮਾਂ ਦੀ ਪਾਲਣਾ ਕਰੋ।",
    "procedure": "ਪ੍ਰਕਿਰਿਆ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹੈ।",
    "process": "ਪ੍ਰਕਿਰਿਆ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹੈ।",
    "requirements": "ਲੋੜਾਂ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹਨ।",
    "faq": "ਅਕਸਰ ਪੁੱਛੇ ਜਾਂਦੇ ਸਵਾਲ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹਨ।",
    "faqs": "ਅਕਸਰ ਪੁੱਛੇ ਜਾਂਦੇ ਸਵਾਲ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹਨ।",
    "definition": "ਪਰਿਭਾਸ਼ਾ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹੈ।",
    "overview": "ਸੰਖੇਪ ਜਾਣਕਾਰੀ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹੈ।",
    "key features": "ਮੁੱਖ ਵਿਸ਼ੇਸ਼ਤਾਵਾਂ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹਨ।",
    "benefits": "ਲਾਭ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹਨ।",
    "how to apply": "ਅਰਜ਼ੀ ਦੇਣ ਦਾ ਤਰੀਕਾ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹੈ।",
    "application process": "ਅਰਜ਼ੀ ਪ੍ਰਕਿਰਿਆ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹੈ।",
    "contact information": "ਸੰਪਰਕ ਜਾਣਕਾਰੀ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹੈ।",
    "support": "ਸਹਾਇਤਾ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਉਪਲਬਧ ਹੈ।",
    "what you need": "ਤੁਹਾਨੂੰ ਇਹਨਾਂ ਚੀਜ਼ਾਂ ਦੀ ਲੋੜ ਹੋਵੇਗੀ।",
    "summary": "ਸਾਰਾਂਸ਼ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹੈ।",
    "conclusion": "ਸਿੱਟਾ ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹੈ।",
    "kyc is mandatory": "ਹੁਣ ਦੇਖਦੇ ਹਾਂ ਕਿ ਕੇਵਾਈਸੀ ਕਦੋਂ ਲਾਜ਼ਮੀ ਹੈ।",
    "kyc": "ਹੁਣ ਦੇਖਦੇ ਹਾਂ ਕਿ ਕੇਵਾਈਸੀ ਕਦੋਂ ਲਾਜ਼ਮੀ ਹੈ।",
}

ENDING_TEMPLATES = {
    "greeting": "ਅੱਜ ਮੈਂ ਤੁਹਾਡੀ ਕਿਹੜੀ ਬੈਂਕਿੰਗ ਲੋੜ ਵਿੱਚ ਮਦਦ ਕਰ ਸਕਦਾ ਹਾਂ?",
    "definition": "ਮੈਨੂੰ ਉਮੀਦ ਹੈ ਕਿ ਇਸ ਵਿਆਖਿਆ ਨਾਲ ਤੁਸੀਂ ਸਮਝ ਗਏ ਹੋਵੋਗੇ। ਕੋਈ ਹੋਰ ਸਵਾਲ ਹੈ?",
    "procedure": "ਕਿਰਪਾ ਕਰਕੇ ਇਹਨਾਂ ਕਦਮਾਂ ਦੀ ਧਿਆਨ ਨਾਲ ਪਾਲਣਾ ਕਰੋ। ਕੋਈ ਸ਼ੱਕ ਹੋਵੇ ਤਾਂ ਪੁੱਛ ਸਕਦੇ ਹੋ।",
    "requirements": "ਕਿਰਪਾ ਕਰਕੇ ਇਹ ਦਸਤਾਵੇਜ਼ ਤਿਆਰ ਰੱਖੋ। ਕਿਸੇ ਵਸਤੂ ਬਾਰੇ ਹੋਰ ਜਾਣਕਾਰੀ ਚਾਹੀਦੀ ਹੈ?",
    "eligibility": "ਤੁਸੀਂ ਇਹਨਾਂ ਮਾਪਦੰਡਾਂ ਦੀ ਜਾਂਚ ਕਰ ਸਕਦੇ ਹੋ। ਅਰਜ਼ੀ ਵਿੱਚ ਮਦਦ ਚਾਹੀਦੀ ਹੈ?",
    "comparison": "ਮੈਨੂੰ ਉਮੀਦ ਹੈ ਕਿ ਇਸ ਤੁਲਨਾ ਨਾਲ ਤੁਹਾਨੂੰ ਫੈਸਲਾ ਲੈਣ ਵਿੱਚ ਮਦਦ ਮਿਲੀ ਹੋਵੇਗੀ।",
    "warning": "ਕਿਰਪਾ ਕਰਕੇ ਆਪਣੀ ਸੁਰੱਖਿਆ ਲਈ ਇਹ ਧਿਆਨ ਵਿੱਚ ਰੱਖੋ। ਹੋਰ ਕਿਹੜੀ ਮਦਦ ਚਾਹੀਦੀ ਹੈ?",
    "troubleshooting": "ਇਹਨਾਂ ਕਦਮਾਂ ਨੂੰ ਅਜ਼ਮਾਓ ਅਤੇ ਸਮੱਸਿਆ ਰਹਿੰਦੀ ਹੈ ਤਾਂ ਦੱਸੋ।",
    "faq": "ਮੈਨੂੰ ਉਮੀਦ ਹੈ ਕਿ ਇਸ ਨਾਲ ਤੁਹਾਡਾ ਸਵਾਲ ਹੱਲ ਹੋ ਗਿਆ ਹੋਵੇਗਾ। ਹੋਰ ਜਾਣਕਾਰੀ ਚਾਹੀਦੀ ਹੈ ਤਾਂ ਪੁੱਛੋ।",
    "banking_info": "ਇਹ ਜਾਣਕਾਰੀ ਮੌਜੂਦਾ ਬੈਂਕ ਦਿਸ਼ਾ-ਨਿਰਦੇਸ਼ਾਂ 'ਤੇ ਅਧਾਰਤ ਹੈ। ਹੋਰ ਜਾਣਨਾ ਚਾਹੁੰਦੇ ਹੋ?",
    "closing": "ਸਾਡੇ ਨਾਲ ਬੈਂਕਿੰਗ ਕਰਨ ਲਈ ਧੰਨਵਾਦ। ਮੈਂ ਹੋਰ ਕਿਸੇ ਚੀਜ਼ ਵਿੱਚ ਮਦਦ ਕਰ ਸਕਦਾ ਹਾਂ?",
    "general": "ਇਸ ਵਿਸ਼ੇ 'ਤੇ ਕੋਈ ਹੋਰ ਸਵਾਲ ਹੈ ਜਿਸ ਵਿੱਚ ਮੈਂ ਮਦਦ ਕਰ ਸਕਦਾ ਹਾਂ?",
}

ABBREVIATIONS = {
    "ਕੇਵਾਈਸੀ": "ਨੋ ਯੋਰ ਕਸਟਮਰ ਭਾਵ ਕੇਵਾਈਸੀ",
    "ਏਟੀਐਮ": "ਆਟੋਮੇਟਿਡ ਟੈਲਰ ਮਸ਼ੀਨ ਭਾਵ ਏਟੀਐਮ",
    "ਆਰਬੀਆਈ": "ਭਾਰਤੀ ਰਿਜ਼ਰਵ ਬੈਂਕ",
    "ਪੈਨ": "ਪਰਮਾਨੈਂਟ ਅਕਾਊਂਟ ਨੰਬਰ ਭਾਵ ਪੈਨ",
    "ਯੂਪੀਆਈ": "ਯੂਨੀਫਾਈਡ ਪੇਮੈਂਟਸ ਇੰਟਰਫੇਸ ਭਾਵ ਯੂਪੀਆਈ",
    "ਆਈਐਫਐਸਸੀ": "ਇੰਡੀਅਨ ਫਾਈਨੈਂਸ਼ੀਅਲ ਸਿਸਟਮ ਕੋਡ ਭਾਵ ਆਈਐਫਐਸਸੀ",
    "ਐਨਈਐਫਟੀ": "ਨੈਸ਼ਨਲ ਇਲੈਕਟ੍ਰਾਨਿਕ ਫੰਡਸ ਟ੍ਰਾਂਸਫਰ ਭਾਵ ਐਨਈਐਫਟੀ",
    "ਆਰਟੀਜੀਐਸ": "ਰੀਅਲ ਟਾਈਮ ਗ੍ਰੌਸ ਸੈਟਲਮੈਂਟ ਭਾਵ ਆਰਟੀਜੀਐਸ",
    "ਈਐਮਆਈ": "ਇਕਵੇਟਿਡ ਮੰਥਲੀ ਇੰਸਟਾਲਮੈਂਟ ਭਾਵ ਈਐਮਆਈ",
    "ਓਟੀਪੀ": "ਵਨ ਟਾਈਮ ਪਾਸਵਰਡ ਭਾਵ ਓਟੀਪੀ",
    "ਐਫਡੀ": "ਫਿਕਸਡ ਡਿਪਾਜ਼ਿਟ ਭਾਵ ਐਫਡੀ",
    "ਆਰਡੀ": "ਰਿਕਰਿੰਗ ਡਿਪਾਜ਼ਿਟ ਭਾਵ ਆਰਡੀ",
    "ਜੀਐਸਟੀ": "ਗੁਡਸ ਐਂਡ ਸਰਵਿਸਿਜ਼ ਟੈਕਸ ਭਾਵ ਜੀਐਸਟੀ",
    "ਟੀਡੀਐਸ": "ਟੈਕਸ ਡਿਡਕਟਿਡ ਐਟ ਸੋਰਸ ਭਾਵ ਟੀਡੀਐਸ",
}

PROTECTED_TERMS = [
    "ਭਾਰਤੀ ਰਿਜ਼ਰਵ ਬੈਂਕ", "ਆਰਬੀਆਈ",
    "ਯੂਨੀਅਨ ਬੈਂਕ ਆਫ ਇੰਡੀਆ", "ਭਾਰਤੀ ਸਟੇਟ ਬੈਂਕ",
    "ਆਮਦਨ ਕਰ ਐਕਟ", "ਕੰਪਨੀ ਐਕਟ", "ਬੈਂਕਿੰਗ ਰੈਗੂਲੇਸ਼ਨ ਐਕਟ",
    "ਆਧਾਰ", "ਪੈਨ", "ਜੀਐਸਟੀ", "ਟੀਡੀਐਸ",
]


class PunjabiModule(LanguageModule):
    lang_code = "pa"
    display_name = "Punjabi"

    def render_cardinal(self, value: int) -> str:
        return _int_to_words_pa(value)

    def render_ordinal(self, position: int) -> str:
        if 1 <= position <= len(ORDINALS):
            return ORDINALS[position - 1]
        return f"{position}ਵਾਂ"

    def render_currency(self, amount: Decimal) -> str:
        whole = int(amount)
        fraction = int(round((amount - whole) * 100))
        whole_words = _int_to_words_pa(whole)
        if fraction > 0:
            return f"{whole_words} ਰੁਪਏ ਅਤੇ {fraction} ਪੈਸੇ"
        return f"{whole_words} ਰੁਪਏ"

    def render_percent(self, value: str) -> str:
        if "." in value:
            parts = value.split(".")
            whole = _int_to_words_pa(int(parts[0]))
            return f"{whole} ਦਸ਼ਮਲਵ {self.digitize(parts[1])} ਪ੍ਰਤੀਸ਼ਤ"
        return f"{_int_to_words_pa(int(value))} ਪ੍ਰਤੀਸ਼ਤ"

    def render_decimal(self, whole: int, fraction_digits: str) -> str:
        return f"{_int_to_words_pa(whole)} ਦਸ਼ਮਲਵ {self.digitize(fraction_digits)}"

    def digitize(self, digit_char: str) -> str:
        return DIGIT_MAP.get(digit_char, digit_char)

    def heading_transitions(self) -> dict[str, str]:
        return dict(HEADING_TRANSITIONS)

    def generic_heading(self, heading: str) -> str:
        return f"ਹੁਣ ਗੱਲ ਕਰਦੇ ਹਾਂ {heading} ਬਾਰੇ।"

    def format_spoken_list(
        self, items: list[str], intro: str | None = None
    ) -> list[str]:
        if not items:
            return []
        result = []
        if intro:
            result.append(f"{intro.rstrip(':')} ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ ਹਨ।")
        for i, item in enumerate(items):
            item = item.rstrip(".,;:")
            ordinal = self.render_ordinal(i + 1)
            result.append(f"{ordinal}, {item}।")
        return result

    def rewrite_rules(self) -> list[tuple[int, str, str, str]]:
        return PUNJABI_REWRITE_RULES

    def ending_templates(self) -> dict[str, str]:
        return dict(ENDING_TEMPLATES)

    def abbreviation_map(self) -> dict[str, str]:
        return dict(ABBREVIATIONS)

    def protected_terms(self) -> list[str]:
        return list(PROTECTED_TERMS)

    def sentence_ending(self) -> str:
        return "।"


PUNJABI_REWRITE_RULES: list[tuple[int, str, str, str]] = [
    (10, r"ਇੱਕ ਅਜਿਹੀ ਪ੍ਰਕਿਰਿਆ ਹੈ ਜਿਸਦੇ ਰਾਹੀਂ", "ਇਹ ਪ੍ਰਕਿਰਿਆ ਹੈ ਜੋ", "document→conversational process"),
    (10, r"ਦੇ ਅਨੁਸਾਰ", "ਦੇ ਮੁਤਾਬਕ", "formal→simple"),
    (10, r"ਦੁਆਰਾ ਪ੍ਰਦਾਨ", "ਦਿੱਤੀ ਗਈ", "formal→simple"),
    (10, r"ਪ੍ਰਾਪਤ ਕਰਨਾ ਜ਼ਰੂਰੀ ਹੈ", "ਲੈਣਾ ਜ਼ਰੂਰੀ ਹੈ", "formal→simple"),
    (10, r"ਕਰਨਾ ਜ਼ਰੂਰੀ ਹੈ", "ਕਰਨਾ ਜ਼ਰੂਰੀ ਹੈ", "formal→simple"),
    (10, r"ਲੋੜ ਹੁੰਦੀ ਹੈ", "ਜ਼ਰੂਰਤ ਹੁੰਦੀ ਹੈ", "formal→simple"),
    (10, r"ਹੇਠ ਲਿਖੇ ਅਨੁਸਾਰ", "ਇਸ ਤਰ੍ਹਾਂ", "formal→simple"),
    (10, r"ਰੈਗੂਲੇਟਡ ਸੰਸਥਾ", "ਬੈਂਕ", "technical→customer-friendly"),
    (10, r"ਪਾਲਣਾ", "ਪਾਲਣ", "formal→simple"),
    (10, r"ਯਕੀਨੀ ਬਣਾਉਣਾ", "ਪੱਕਾ ਕਰਨਾ", "formal→simple"),
    (10, r"ਸੰਦਰਭ ਵਿੱਚ", "ਬਾਰੇ", "formal→simple"),
    (10, r"ਅਧਿਕਾਰਤ", "ਅਧਿਕਾਰ ਪ੍ਰਾਪਤ", "formal→simple"),
]


def _int_to_words_pa(n: int) -> str:
    if n == 0:
        return "ਸਿਫ਼ਰ"

    def _under_100(num: int) -> str:
        if num < 20:
            return UNDER_20[num]
        return TENS_PA[num - 20]

    parts = []
    if n >= 10_000_000:
        crore = n // 10_000_000
        parts.append(f"{_under_100(crore)} ਕਰੋੜ")
        n %= 10_000_000
    if n >= 100_000:
        lakh = n // 100_000
        parts.append(f"{_under_100(lakh)} ਲੱਖ")
        n %= 100_000
    if n >= 1_000:
        thousand = n // 1_000
        parts.append(f"{_under_100(thousand)} ਹਜ਼ਾਰ")
        n %= 1_000
    if n >= 100:
        parts.append(f"{_under_100(n // 100)} ਸੌ")
        n %= 100
    if n > 0:
        parts.append(_under_100(n))
    return " ".join(parts)
