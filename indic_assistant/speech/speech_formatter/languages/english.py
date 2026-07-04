from decimal import Decimal
from indic_assistant.speech.speech_formatter.languages import LanguageModule

UNDER_20 = [
    "zero", "one", "two", "three", "four", "five", "six", "seven",
    "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
    "fifteen", "sixteen", "seventeen", "eighteen", "nineteen",
]

TENS = [
    "", "", "twenty", "thirty", "forty", "fifty", "sixty",
    "seventy", "eighty", "ninety",
]

DIGIT_MAP = {
    "0": "zero", "1": "one", "2": "two", "3": "three",
    "4": "four", "5": "five", "6": "six", "7": "seven",
    "8": "eight", "9": "nine",
}

ORDINALS = [
    "First", "Second", "Third", "Fourth", "Fifth",
    "Sixth", "Seventh", "Eighth", "Ninth", "Tenth",
]

HEADING_TRANSITIONS = {
    "documents required": "Here are the documents you will need.",
    "documents": "Here are the documents you will need.",
    "eligibility": "Here are the eligibility criteria.",
    "eligibility criteria": "Here are the eligibility criteria.",
    "fees": "Here are the applicable fees and charges.",
    "fee": "Here are the applicable fees and charges.",
    "charges": "Here are the applicable charges.",
    "interest rate": "Here is the interest rate information.",
    "interest rates": "Here are the interest rate details.",
    "terms and conditions": "Please note the following terms and conditions.",
    "important notes": "Here are some important notes.",
    "important": "Here is some important information.",
    "steps": "Please follow these steps.",
    "procedure": "Here is the procedure.",
    "process": "Here is the process.",
    "requirements": "Here are the requirements.",
    "faq": "Here are frequently asked questions.",
    "faqs": "Here are frequently asked questions.",
    "definition": "Here is the definition.",
    "overview": "Here is an overview.",
    "key features": "Here are the key features.",
    "benefits": "Here are the benefits.",
    "how to apply": "Here is how you can apply.",
    "application process": "Here is the application process.",
    "contact information": "Here is the contact information.",
    "support": "Here is how we can help you.",
    "what you need": "Here is what you will need.",
    "summary": "Here is a summary.",
    "conclusion": "In conclusion.",
}

ENDING_TEMPLATES = {
    "greeting": "How can I assist you with your banking needs today?",
    "definition": "I hope that clarifies the concept. Do you have any other questions?",
    "procedure": "Please follow these steps carefully. Let me know if you need any clarification.",
    "requirements": "Please make sure you have these ready. Would you like more details on any item?",
    "eligibility": "You can check if you meet these criteria. Would you like help with the application?",
    "comparison": "I hope this comparison helps you decide. Would you like more details on any option?",
    "warning": "Please keep this in mind for your security. Is there anything else I can help with?",
    "troubleshooting": "Try these steps and let me know if the issue persists.",
    "faq": "I hope this answers your question. Feel free to ask if you need more information.",
    "banking_info": "This information is based on current bank guidelines. Would you like to know more?",
    "closing": "Thank you for banking with us. Is there anything else I can help you with?",
    "general": "Can I help you with any more questions on this?",
}

ABBREVIATIONS = {
    "KYC": "Know Your Customer, or KYC",
    "PAN": "Permanent Account Number, or PAN",
    "ATM": "Automated Teller Machine, or ATM",
    "UPI": "Unified Payments Interface, or UPI",
    "IFSC": "Indian Financial System Code, or IFSC",
    "CIF": "Customer Information File, or CIF",
    "NEFT": "National Electronic Funds Transfer, or NEFT",
    "RTGS": "Real Time Gross Settlement, or RTGS",
    "IMPS": "Immediate Payment Service, or IMPS",
    "FD": "Fixed Deposit, or FD",
    "RD": "Recurring Deposit, or RD",
    "EMI": "Equated Monthly Instalment, or EMI",
    "OTP": "One Time Password, or OTP",
    "CVV": "Card Verification Value, or CVV",
    "RBI": "Reserve Bank of India, or RBI",
    "SEBI": "Securities and Exchange Board of India, or SEBI",
    "GST": "Goods and Services Tax, or GST",
    "TDS": "Tax Deducted at Source, or TDS",
    "ITR": "Income Tax Return",
    "AADHAAR": "Aadhaar",
}

PROTECTED_TERMS = [
    "Reserve Bank of India", "RBI", "Union Bank of India",
    "State Bank of India", "SBI", "HDFC Bank", "ICICI Bank",
    "Axis Bank", "Kotak Mahindra Bank", "Yes Bank",
    "Income Tax Act", "Companies Act", "Banking Regulation Act",
    "Aadhaar", "PAN", "GST", "TDS", "ITR",
]


class EnglishModule(LanguageModule):
    lang_code = "en"
    display_name = "English"

    def render_cardinal(self, value: int) -> str:
        return _int_to_words(value)

    def render_ordinal(self, position: int) -> str:
        if 1 <= position <= len(ORDINALS):
            return ORDINALS[position - 1]
        return f"{position}th"

    def render_currency(self, amount: Decimal) -> str:
        whole = int(amount)
        fraction = int(round((amount - whole) * 100))
        whole_words = _int_to_words(whole)
        if fraction > 0:
            return f"{whole_words} rupees and {fraction} paise"
        return f"{whole_words} rupees"

    def render_percent(self, value: str) -> str:
        if "." in value:
            parts = value.split(".")
            whole = _int_to_words(int(parts[0]))
            return f"{whole} point {self.digitize(parts[1])} percent"
        return f"{_int_to_words(int(value))} percent"

    def render_decimal(self, whole: int, fraction_digits: str) -> str:
        return f"{_int_to_words(whole)} point {self.digitize(fraction_digits)}"

    def digitize(self, digit_char: str) -> str:
        return DIGIT_MAP.get(digit_char, digit_char)

    def heading_transitions(self) -> dict[str, str]:
        return dict(HEADING_TRANSITIONS)

    def generic_heading(self, heading: str) -> str:
        return f"Now, regarding {heading}."

    def format_spoken_list(
        self, items: list[str], intro: str | None = None
    ) -> list[str]:
        if not items:
            return []
        result = []
        if intro:
            result.append(f"{intro.rstrip(':')} are as follows.")
        for i, item in enumerate(items):
            item = item.rstrip(".,;:")
            ordinal = self.render_ordinal(i + 1)
            result.append(f"{ordinal}, {item}.")
        return result

    def rewrite_rules(self) -> list[tuple[int, str, str, str]]:
        return ENGLISH_REWRITE_RULES

    def ending_templates(self) -> dict[str, str]:
        return dict(ENDING_TEMPLATES)

    def abbreviation_map(self) -> dict[str, str]:
        return dict(ABBREVIATIONS)

    def protected_terms(self) -> list[str]:
        return list(PROTECTED_TERMS)

    def sentence_ending(self) -> str:
        return "."


ENGLISH_REWRITE_RULES: list[tuple[int, str, str, str]] = [
    (10, r"\bis a process through which\b", "helps", "passive→active process"),
    (10, r"\bis a procedure that\b", "is how you", "formal→simple procedure"),
    (10, r"\bshall be required to\b", "must", "legalese→simple must"),
    (10, r"\bpursuant to\b", "as per", "legal→simple"),
    (10, r"\bin accordance with\b", "as per", "formal→simple"),
    (10, r"\bwith respect to\b", "for", "formal→simple"),
    (10, r"\bin the event that\b", "if", "formal→simple"),
    (10, r"\bin order to\b", "to", "formal→simple"),
    (10, r"\bit is recommended that\b", "we recommend that you", "passive→active"),
    (10, r"\bit is mandatory that\b", "you must", "passive→active"),
    (10, r"\bit is necessary to\b", "you need to", "passive→active"),
    (10, r"\bit is important to note that\b", "please note that", "verbose→simple"),
    (10, r"\bplease be advised that\b", "", "remove filler"),
    (10, r"\bplease note that\b", "please note", "trim"),
    (10, r"\bthe following\b", "these", "formal→simple"),
    (10, r"\bthe aforementioned\b", "these", "formal→simple"),
    (10, r"\bthe below[- ]mentioned\b", "these", "formal→simple"),
    (10, r"\baforesaid\b", "said", "legal→simple"),
    (10, r"\bhereinafter\b", "below", "legal→simple"),
    (10, r"\bnotwithstanding\b", "even if", "legal→simple"),
    (10, r"\bprovided that\b", "if", "legal→simple"),
    (10, r"\bsubject to\b", "based on", "legal→simple"),
]


def _int_to_words(n: int) -> str:
    if n == 0:
        return "zero"

    def _below_1000(num: int) -> str:
        if num == 0:
            return ""
        words = []
        if num >= 100:
            words.append(f"{UNDER_20[num // 100]} hundred")
            num %= 100
        if num >= 20:
            words.append(TENS[num // 10])
            num %= 10
        if num > 0:
            words.append(UNDER_20[num])
        return " ".join(words)

    parts = []
    if n >= 10_000_000:
        crore = n // 10_000_000
        parts.append(f"{_int_to_words(crore)} crore")
        n %= 10_000_000
    if n >= 100_000:
        lakh = n // 100_000
        parts.append(f"{_below_1000(lakh)} lakh")
        n %= 100_000
    if n >= 1_000:
        thousand = n // 1_000
        parts.append(f"{_below_1000(thousand)} thousand")
        n %= 1_000
    if n >= 100:
        parts.append(f"{_below_1000(n // 100)} hundred")
        n %= 100
    if n > 0:
        parts.append(_below_1000(n))
    return " ".join(parts).strip()
