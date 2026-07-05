from decimal import Decimal
from indic_assistant.speech.speech_formatter.languages import LanguageModule

UNDER_20 = [
    "ಸೊನ್ನೆ", "ಒಂದು", "ಎರಡು", "ಮೂರು", "ನಾಲ್ಕು", "ಐದು", "ಆರು",
    "ಏಳು", "ಎಂಟು", "ಒಂಬತ್ತು", "ಹತ್ತು", "ಹನ್ನೊಂದು", "ಹನ್ನೆರಡು",
    "ಹದಿಮೂರು", "ಹದಿನಾಲ್ಕು", "ಹದಿನೈದು", "ಹದಿನಾರು", "ಹದಿನೇಳು",
    "ಹದಿನೆಂಟು", "ಹತ್ತೊಂಬತ್ತು",
]

TENS_KN = [
    "ಇಪ್ಪತ್ತು", "ಇಪ್ಪತ್ತೊಂದು", "ಇಪ್ಪತ್ತೆರಡು", "ಇಪ್ಪತ್ತಮೂರು", "ಇಪ್ಪತ್ತನಾಲ್ಕು",
    "ಇಪ್ಪತ್ತೈದು", "ಇಪ್ಪತ್ತಾರು", "ಇಪ್ಪತ್ತೇಳು", "ಇಪ್ಪತ್ತೆಂಟು", "ಇಪ್ಪತ್ತೊಂಬತ್ತು",
    "ಮೂವತ್ತು", "ಮೂವತ್ತೊಂದು", "ಮೂವತ್ತೆರಡು", "ಮೂವತ್ತಮೂರು", "ಮೂವತ್ತನಾಲ್ಕು",
    "ಮೂವತ್ತೈದು", "ಮೂವತ್ತಾರು", "ಮೂವತ್ತೇಳು", "ಮೂವತ್ತೆಂಟು", "ಮೂವತ್ತೊಂಬತ್ತು",
    "ನಲವತ್ತು", "ನಲವತ್ತೊಂದು", "ನಲವತ್ತೆರಡು", "ನಲವತ್ತಮೂರು", "ನಲವತ್ತನಾಲ್ಕು",
    "ನಲವತ್ತೈದು", "ನಲವತ್ತಾರು", "ನಲವತ್ತೇಳು", "ನಲವತ್ತೆಂಟು", "ನಲವತ್ತೊಂಬತ್ತು",
    "ಐವತ್ತು", "ಐವತ್ತೊಂದು", "ಐವತ್ತೆರಡು", "ಐವತ್ತಮೂರು", "ಐವತ್ತನಾಲ್ಕು",
    "ಐವತ್ತೈದು", "ಐವತ್ತಾರು", "ಐವತ್ತೇಳು", "ಐವತ್ತೆಂಟು", "ಐವತ್ತೊಂಬತ್ತು",
    "ಅರವತ್ತು", "ಅರವತ್ತೊಂದು", "ಅರವತ್ತೆರಡು", "ಅರವತ್ತಮೂರು", "ಅರವತ್ತನಾಲ್ಕು",
    "ಅರವತ್ತೈದು", "ಅರವತ್ತಾರು", "ಅರವತ್ತೇಳು", "ಅರವತ್ತೆಂಟು", "ಅರವತ್ತೊಂಬತ್ತು",
    "ಎಪ್ಪತ್ತು", "ಎಪ್ಪತ್ತೊಂದು", "ಎಪ್ಪತ್ತೆರಡು", "ಎಪ್ಪತ್ತಮೂರು", "ಎಪ್ಪತ್ತನಾಲ್ಕು",
    "ಎಪ್ಪತ್ತೈದು", "ಎಪ್ಪತ್ತಾರು", "ಎಪ್ಪತ್ತೇಳು", "ಎಪ್ಪತ್ತೆಂಟು", "ಎಪ್ಪತ್ತೊಂಬತ್ತು",
    "ಎಂಬತ್ತು", "ಎಂಬತ್ತೊಂದು", "ಎಂಬತ್ತೆರಡು", "ಎಂಬತ್ತಮೂರು", "ಎಂಬತ್ತನಾಲ್ಕು",
    "ಎಂಬತ್ತೈದು", "ಎಂಬತ್ತಾರು", "ಎಂಬತ್ತೇಳು", "ಎಂಬತ್ತೆಂಟು", "ಎಂಬತ್ತೊಂಬತ್ತು",
    "ತೊಂಭತ್ತು", "ತೊಂಭತ್ತೊಂದು", "ತೊಂಭತ್ತೆರಡು", "ತೊಂಭತ್ತಮೂರು", "ತೊಂಭತ್ತನಾಲ್ಕು",
    "ತೊಂಭತ್ತೈದು", "ತೊಂಭತ್ತಾರು", "ತೊಂಭತ್ತೇಳು", "ತೊಂಭತ್ತೆಂಟು", "ತೊಂಭತ್ತೊಂಬತ್ತು",
]

DIGIT_MAP = {
    "0": "ಸೊನ್ನೆ", "1": "ಒಂದು", "2": "ಎರಡು", "3": "ಮೂರು",
    "4": "ನಾಲ್ಕು", "5": "ಐದು", "6": "ಆರು", "7": "ಏಳು",
    "8": "ಎಂಟು", "9": "ಒಂಬತ್ತು",
}

ORDINALS = [
    "ಮೊದಲನೆಯ", "ಎರಡನೆಯ", "ಮೂರನೆಯ", "ನಾಲ್ಕನೆಯ", "ಐದನೆಯ",
    "ಆರನೆಯ", "ಏಳನೆಯ", "ಎಂಟನೆಯ", "ಒಂಬತ್ತನೆಯ", "ಹತ್ತನೆಯ",
]

HEADING_TRANSITIONS = {
    "documents required": "ಈಗ ಯಾವ ಯಾವ ದಾಖಲೆಗಳು ಬೇಕಾಗುತ್ತವೆ ಎಂದು ನೋಡೋಣ.",
    "documents": "ಈಗ ಯಾವ ಯಾವ ದಾಖಲೆಗಳು ಬೇಕಾಗುತ್ತವೆ ಎಂದು ನೋಡೋಣ.",
    "eligibility": "ಅರ್ಹತಾ ಮಾನದಂಡಗಳು ಈ ಕೆಳಗಿನಂತಿವೆ.",
    "eligibility criteria": "ಅರ್ಹತಾ ಮಾನದಂಡಗಳು ಈ ಕೆಳಗಿನಂತಿವೆ.",
    "fees": "ಅನ್ವಯಿಸುವ ಶುಲ್ಕಗಳು ಈ ಕೆಳಗಿನಂತಿವೆ.",
    "fee": "ಅನ್ವಯಿಸುವ ಶುಲ್ಕ ಈ ಕೆಳಗಿನಂತಿದೆ.",
    "charges": "ಅನ್ವಯಿಸುವ ಶುಲ್ಕಗಳು ಈ ಕೆಳಗಿನಂತಿವೆ.",
    "interest rate": "ಬಡ್ಡಿ ದರ ಮಾಹಿತಿ ಈ ಕೆಳಗಿನಂತಿದೆ.",
    "interest rates": "ಬಡ್ಡಿ ದರಗಳ ಮಾಹಿತಿ ಈ ಕೆಳಗಿನಂತಿದೆ.",
    "terms and conditions": "ದಯವಿಟ್ಟು ಈ ಕೆಳಗಿನ ನಿಯಮಗಳನ್ನು ಗಮನಿಸಿ.",
    "important notes": "ಕೆಲವು ಪ್ರಮುಖ ಟಿಪ್ಪಣಿಗಳು ಈ ಕೆಳಗಿನಂತಿವೆ.",
    "important": "ಕೆಲವು ಪ್ರಮುಖ ಮಾಹಿತಿ ಈ ಕೆಳಗಿನಂತಿದೆ.",
    "steps": "ದಯವಿಟ್ಟು ಈ ಹಂತಗಳನ್ನು ಅನುಸರಿಸಿ.",
    "procedure": "ಕಾರ್ಯವಿಧಾನ ಈ ಕೆಳಗಿನಂತಿದೆ.",
    "process": "ಪ್ರಕ್ರಿಯೆ ಈ ಕೆಳಗಿನಂತಿದೆ.",
    "requirements": "ಅವಶ್ಯಕತೆಗಳು ಈ ಕೆಳಗಿನಂತಿವೆ.",
    "faq": "ಪದೇ ಪದೇ ಕೇಳಲಾಗುವ ಪ್ರಶ್ನೆಗಳು ಈ ಕೆಳಗಿನಂತಿವೆ.",
    "faqs": "ಪದೇ ಪದೇ ಕೇಳಲಾಗುವ ಪ್ರಶ್ನೆಗಳು ಈ ಕೆಳಗಿನಂತಿವೆ.",
    "definition": "ವ್ಯಾಖ್ಯಾನ ಈ ಕೆಳಗಿನಂತಿದೆ.",
    "overview": "ಸಂಕ್ಷಿಪ್ತ ಮಾಹಿತಿ ಈ ಕೆಳಗಿನಂತಿದೆ.",
    "key features": "ಪ್ರಮುಖ ಲಕ್ಷಣಗಳು ಈ ಕೆಳಗಿನಂತಿವೆ.",
    "benefits": "ಪ್ರಯೋಜನಗಳು ಈ ಕೆಳಗಿನಂತಿವೆ.",
    "how to apply": "ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ ಈ ಕೆಳಗಿನಂತಿದೆ.",
    "application process": "ಅರ್ಜಿ ಪ್ರಕ್ರಿಯೆ ಈ ಕೆಳಗಿನಂತಿದೆ.",
    "contact information": "ಸಂಪರ್ಕ ಮಾಹಿತಿ ಈ ಕೆಳಗಿನಂತಿದೆ.",
    "support": "ಸಹಾಯ ಈ ಕೆಳಗಿನಂತೆ ಲಭ್ಯವಿದೆ.",
    "what you need": "ನಿಮಗೆ ಈ ವಿಷಯಗಳು ಬೇಕಾಗುತ್ತವೆ.",
    "summary": "ಸಾರಾಂಶ ಈ ಕೆಳಗಿನಂತಿದೆ.",
    "conclusion": "ತೀರ್ಮಾನ ಈ ಕೆಳಗಿನಂತಿದೆ.",
    "kyc is mandatory": "ಈಗ ನೋಡೋಣ, ಕೆವೈಸಿ ಯಾವಾಗ ಕಡ್ಡಾಯ.",
    "kyc": "ಈಗ ನೋಡೋಣ, ಕೆವೈಸಿ ಯಾವಾಗ ಕಡ್ಡಾಯ.",
}

ENDING_TEMPLATES = {
    "greeting": "ಇಂದು ನಾನು ನಿಮ್ಮ ಯಾವ ಬ್ಯಾಂಕಿಂಗ್ ಅವಶ್ಯಕತೆಯಲ್ಲಿ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ?",
    "definition": "ಈ ವಿವರಣೆ ನಿಮಗೆ ಅರ್ಥವಾಗಿದೆ ಎಂದು ಭಾವಿಸುತ್ತೇನೆ. ಬೇರೆ ಯಾವುದೇ ಪ್ರಶ್ನೆಗಳಿವೆಯೇ?",
    "procedure": "ದಯವಿಟ್ಟು ಈ ಹಂತಗಳನ್ನು ಎಚ್ಚರಿಕೆಯಿಂದ ಅನುಸರಿಸಿ. ಯಾವುದೇ ಸಂದೇಹವಿದ್ದರೆ ಕೇಳಬಹುದು.",
    "requirements": "ದಯವಿಟ್ಟು ಈ ದಾಖಲೆಗಳನ್ನು ಸಿದ್ಧವಾಗಿ ಇಟ್ಟುಕೊಳ್ಳಿ. ಯಾವುದಾದರೂ ವಿಷಯದ ಬಗ್ಗೆ ಹೆಚ್ಚಿನ ಮಾಹಿತಿ ಬೇಕೇ?",
    "eligibility": "ನೀವು ಈ ಮಾನದಂಡಗಳನ್ನು ಪರಿಶೀಲಿಸಬಹುದು. ಅರ್ಜಿ ಸಲ್ಲಿಸುವಲ್ಲಿ ಸಹಾಯ ಬೇಕೇ?",
    "comparison": "ಈ ಹೋಲಿಕೆ ನಿಮ್ಮ ನಿರ್ಧಾರ ತೆಗೆದುಕೊಳ್ಳಲು ಸಹಾಯ ಮಾಡಿದೆ ಎಂದು ಭಾವಿಸುತ್ತೇನೆ.",
    "warning": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸುರಕ್ಷತೆಗಾಗಿ ಇದನ್ನು ನೆನಪಿನಲ್ಲಿಡಿ. ಇನ್ನೇನಾದರೂ ಸಹಾಯ ಬೇಕೇ?",
    "troubleshooting": "ಈ ಹಂತಗಳನ್ನು ಪ್ರಯತ್ನಿಸಿ, ಸಮಸ್ಯೆ ಮುಂದುವರಿದರೆ ತಿಳಿಸಿ.",
    "faq": "ಇದು ನಿಮ್ಮ ಪ್ರಶ್ನೆಗೆ ಉತ್ತರಿಸಿದೆ ಎಂದು ಭಾವಿಸುತ್ತೇನೆ. ಹೆಚ್ಚಿನ ಮಾಹಿತಿ ಬೇಕಾದರೆ ಕೇಳಿ.",
    "banking_info": "ಈ ಮಾಹಿತಿಯು ಪ್ರಸ್ತುತ ಬ್ಯಾಂಕ್ ಮಾರ್ಗದರ್ಶನಗಳ ಆಧಾರದಲ್ಲಿದೆ. ಹೆಚ್ಚು ತಿಳಿದುಕೊಳ್ಳಲು ಬಯಸುವಿರಾ?",
    "closing": "ನಮ್ಮೊಂದಿಗೆ ಬ್ಯಾಂಕಿಂಗ್ ಮಾಡಿದ್ದಕ್ಕಾಗಿ ಧನ್ಯವಾದಗಳು. ನಾನು ಇನ್ನೇನಾದರೂ ಸಹಾಯ ಮಾಡಬಲ್ಲೆನೇ?",
    "general": "ಈ ವಿಷಯದಲ್ಲಿ ನಾನು ಸಹಾಯ ಮಾಡಬಲ್ಲ ಇನ್ನಾವುದೇ ಪ್ರಶ್ನೆಗಳಿವೆಯೇ?",
}

ABBREVIATIONS = {
    "ಕೆವೈಸಿ": "ನೋ ಯುವರ್ ಕಸ್ಟಮರ್ ಅಂದರೆ ಕೆವೈಸಿ",
    "ಎಟಿಎಂ": "ಆಟೋಮೇಟೆಡ್ ಟೆಲ್ಲರ್ ಮೆಷಿನ್ ಅಂದರೆ ಎಟಿಎಂ",
    "ಆರ್ಬಿಐ": "ಭಾರತೀಯ ರಿಸರ್ವ್ ಬ್ಯಾಂಕ್",
    "ಪ್ಯಾನ್": "ಪರ್ಮನೆಂಟ್ ಅಕೌಂಟ್ ನಂಬರ್ ಅಂದರೆ ಪ್ಯಾನ್",
    "ಯುಪಿಐ": "ಯೂನಿಫೈಡ್ ಪೇಮೆಂಟ್ಸ್ ಇಂಟರ್ಫೇಸ್ ಅಂದರೆ ಯುಪಿಐ",
    "ಐಎಫ್ಎಸ್ಸಿ": "ಇಂಡಿಯನ್ ಫೈನಾನ್ಷಿಯಲ್ ಸಿಸ್ಟಮ್ ಕೋಡ್ ಅಂದರೆ ಐಎಫ್ಎಸ್ಸಿ",
    "ಎನ್ಇಎಫ್ಟಿ": "ನ್ಯಾಷನಲ್ ಎಲೆಕ್ಟ್ರಾನಿಕ್ ಫಂಡ್ಸ್ ಟ್ರಾನ್ಸ್ಫರ್ ಅಂದರೆ ಎನ್ಇಎಫ್ಟಿ",
    "ಆರ್ಟಿಜಿಎಸ್": "ರಿಯಲ್ ಟೈಮ್ ಗ್ರಾಸ್ ಸೆಟಲ್ಮೆಂಟ್ ಅಂದರೆ ಆರ್ಟಿಜಿಎಸ್",
    "ಇಎಂಐ": "ಈಕ್ವೇಟೆಡ್ ಮಂಥ್ಲಿ ಇನ್ಸ್ಟಾಲ್ಮೆಂಟ್ ಅಂದರೆ ಇಎಂಐ",
    "ಒಟಿಪಿ": "ವನ್ ಟೈಮ್ ಪಾಸ್ವರ್ಡ್ ಅಂದರೆ ಒಟಿಪಿ",
    "ಎಫ್ಡಿ": "ಫಿಕ್ಸ್ಡ್ ಡಿಪಾಜಿಟ್ ಅಂದರೆ ಎಫ್ಡಿ",
    "ಆರ್ಡಿ": "ರಿಕರಿಂಗ್ ಡಿಪಾಜಿಟ್ ಅಂದರೆ ಆರ್ಡಿ",
    "ಜಿಎಸ್ಟಿ": "ಗೂಡ್ಸ್ ಅಂಡ್ ಸರ್ವಿಸಸ್ ಟ್ಯಾಕ್ಸ್ ಅಂದರೆ ಜಿಎಸ್ಟಿ",
    "ಟಿಡಿಎಸ್": "ಟ್ಯಾಕ್ಸ್ ಡಿಡಕ್ಟೆಡ್ ಅಟ್ ಸೋರ್ಸ್ ಅಂದರೆ ಟಿಡಿಎಸ್",
}

PROTECTED_TERMS = [
    "ಭಾರತೀಯ ರಿಸರ್ವ್ ಬ್ಯಾಂಕ್", "ಆರ್ಬಿಐ",
    "ಯೂನಿಯನ್ ಬ್ಯಾಂಕ್ ಆಫ್ ಇಂಡಿಯಾ", "ಭಾರತೀಯ ಸ್ಟೇಟ್ ಬ್ಯಾಂಕ್",
    "ಆದಾಯ ತೆರಿಗೆ ಕಾಯ್ದೆ", "ಕಂಪನಿಗಳ ಕಾಯ್ದೆ", "ಬ್ಯಾಂಕಿಂಗ್ ನಿಯಂತ್ರಣ ಕಾಯ್ದೆ",
    "ಆಧಾರ್", "ಪ್ಯಾನ್", "ಜಿಎಸ್ಟಿ", "ಟಿಡಿಎಸ್",
]


class KannadaModule(LanguageModule):
    lang_code = "kn"
    display_name = "Kannada"

    def render_cardinal(self, value: int) -> str:
        return _int_to_words_kn(value)

    def render_ordinal(self, position: int) -> str:
        if 1 <= position <= len(ORDINALS):
            return ORDINALS[position - 1]
        return f"{position}ನೆಯ"

    def render_currency(self, amount: Decimal) -> str:
        whole = int(amount)
        fraction = int(round((amount - whole) * 100))
        whole_words = _int_to_words_kn(whole)
        if fraction > 0:
            return f"{whole_words} ರೂಪಾಯಿ ಮತ್ತು {fraction} ಪೈಸೆ"
        return f"{whole_words} ರೂಪಾಯಿ"

    def render_percent(self, value: str) -> str:
        if "." in value:
            parts = value.split(".")
            whole = _int_to_words_kn(int(parts[0]))
            return f"{whole} ಪಾಯಿಂಟ್ {self.digitize(parts[1])} ಶೇಕಡಾ"
        return f"{_int_to_words_kn(int(value))} ಶೇಕಡಾ"

    def render_decimal(self, whole: int, fraction_digits: str) -> str:
        return f"{_int_to_words_kn(whole)} ಪಾಯಿಂಟ್ {self.digitize(fraction_digits)}"

    def digitize(self, digit_char: str) -> str:
        return DIGIT_MAP.get(digit_char, digit_char)

    def heading_transitions(self) -> dict[str, str]:
        return dict(HEADING_TRANSITIONS)

    def generic_heading(self, heading: str) -> str:
        return f"ಈಗ {heading} ಬಗ್ಗೆ ಮಾತನಾಡೋಣ."

    def format_spoken_list(
        self, items: list[str], intro: str | None = None
    ) -> list[str]:
        if not items:
            return []
        result = []
        if intro:
            result.append(f"{intro.rstrip(':')} ಈ ಕೆಳಗಿನಂತಿವೆ.")
        for i, item in enumerate(items):
            item = item.rstrip(".,;:")
            ordinal = self.render_ordinal(i + 1)
            result.append(f"{ordinal}, {item}.")
        return result

    def rewrite_rules(self) -> list[tuple[int, str, str, str]]:
        return KANNADA_REWRITE_RULES

    def ending_templates(self) -> dict[str, str]:
        return dict(ENDING_TEMPLATES)

    def abbreviation_map(self) -> dict[str, str]:
        return dict(ABBREVIATIONS)

    def protected_terms(self) -> list[str]:
        return list(PROTECTED_TERMS)

    def sentence_ending(self) -> str:
        return "."


KANNADA_REWRITE_RULES: list[tuple[int, str, str, str]] = [
    (10, r"ಒಂದು ಪ್ರಕ್ರಿಯೆ ಇದರ ಮೂಲಕ", "ಇದು ಒಂದು ಪ್ರಕ್ರಿಯೆ", "document→conversational process"),
    (10, r"ಮೂಲಕ ಒದಗಿಸಲಾದ", "ಒದಗಿಸಿದ", "formal→simple"),
    (10, r"ಪಡೆಯುವುದು ಅವಶ್ಯಕ", "ಪಡೆಯಬೇಕು", "formal→simple"),
    (10, r"ಮಾಡುವುದು ಅವಶ್ಯಕ", "ಮಾಡಬೇಕು", "formal→simple"),
    (10, r"ಅಗತ್ಯವಿರುತ್ತದೆ", "ಅಗತ್ಯ", "formal→simple"),
    (10, r"ಈ ಕೆಳಗಿನಂತೆ", "ಹೀಗೆ", "formal→simple"),
    (10, r"ನಿಯಂತ್ರಿತ ಸಂಸ್ಥೆ", "ಬ್ಯಾಂಕ್", "technical→customer-friendly"),
    (10, r"ಅನುಸರಣೆ", "ಪಾಲಿಸುವುದು", "formal→simple"),
    (10, r"ಖಚಿತಪಡಿಸಿಕೊಳ್ಳುವುದು", "ಖಚಿತಪಡಿಸಿ", "formal→simple"),
    (10, r"ಸಂಬಂಧಿಸಿದಂತೆ", "ಬಗ್ಗೆ", "formal→simple"),
    (10, r"ಅಧಿಕಾರ ಹೊಂದಿದ", "ಅಧಿಕೃತ", "formal→simple"),
]


def _int_to_words_kn(n: int) -> str:
    if n == 0:
        return "ಸೊನ್ನೆ"

    def _under_100(num: int) -> str:
        if num < 20:
            return UNDER_20[num]
        return TENS_KN[num - 20]

    parts = []
    if n >= 10_000_000:
        crore = n // 10_000_000
        parts.append(f"{_under_100(crore)} ಕೋಟಿ")
        n %= 10_000_000
    if n >= 100_000:
        lakh = n // 100_000
        parts.append(f"{_under_100(lakh)} ಲಕ್ಷ")
        n %= 100_000
    if n >= 1_000:
        thousand = n // 1_000
        parts.append(f"{_under_100(thousand)} ಸಾವಿರ")
        n %= 1_000
    if n >= 100:
        parts.append(f"{_under_100(n // 100)} ನೂರು")
        n %= 100
    if n > 0:
        parts.append(_under_100(n))
    return " ".join(parts)
