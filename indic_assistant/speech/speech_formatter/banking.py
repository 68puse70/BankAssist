import re
from dataclasses import dataclass, field
from typing import ClassVar

ProtectionMap = dict[str, str]


@dataclass
class ProtectionRegistry:
    id_counter: int = 0
    id_map: ProtectionMap = field(default_factory=dict)
    dnr_map: ProtectionMap = field(default_factory=dict)

    def next_id(self) -> int:
        self.id_counter += 1
        return self.id_counter

    def add_identifier(self, placeholder: str, original: str) -> None:
        self.id_map[placeholder] = original

    def add_dnr(self, placeholder: str, original: str) -> None:
        self.dnr_map[placeholder] = original

    def clear(self) -> None:
        self.id_counter = 0
        self.id_map.clear()
        self.dnr_map.clear()


IDENTIFIER_PATTERNS: ClassVar[list[re.Pattern]] = [
    re.compile(r'\bOTP\b.*?(\d{4,8})\b', re.IGNORECASE | re.DOTALL),
    re.compile(
        r'\b(?:मोबाइल|मोबाइल\s*नंबर|Mobile|Phone|mobile|phone|'
        r'மொபைல்|మొబైల్|ಮೊಬೈಲ್|മൊബൈൽ)\b.*?'
        r'(\d{10})\b',
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r'\b(?:अकाउंट|account|Account|खाता|खाते|'
        r'கணக்கு|ఖాతా|ಖಾತೆ|അക്കൗണ്ട്)'
        r'\s*(?:नंबर|number|no)?\b.*?'
        r'(\d{9,18})\b',
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r'\b(?:IFSC|ifsc)\s*(?:कोड|code|Code)?\b.*?([A-Za-z]{4}\d{7})\b',
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r'\b(?:UPI|upi)\s*(?:ID|id)?\b.*?(\S+@\S+)\b',
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r'\b(?:कार्ड|card|Card|डेबिट|debit|Debit|क्रेडिट|credit|Credit|'
        r'அட்டை|కార్డు|ಕಾರ್ಡ್|കാർഡ്)'
        r'\s*(?:नंबर|number|no)?\b.*?(\d{16})\b',
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r'\b(?:रिफरेंस|reference|Reference|रेफरेंस|'
        r'குறிப்பு|రిఫరెన్స్|ಉಲ್ಲೇಖ|റഫറൻസ്)'
        r'\s*(?:नंबर|number|no)?\b.*?([A-Za-z0-9]{8,20})\b',
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r'\b(?:सीआईएफ|customer\s*id|CIF|कस्टमर|'
        r'வாடிக்கையாளர்|వినియోగదారు|ಗ್ರಾಹಕ|ഉപഭോക്താവ്)'
        r'\s*(?:नंबर|number|no)?\b.*?(\d{8,12})\b',
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(r'\b[A-Z]{4}0[A-Z0-9]{6}\b'),
]

PAN_RE = re.compile(r'\b[A-Z]{5}[0-9]{4}[A-Z]\b')
AADHAAR_RE = re.compile(r'\b\d{4}\s?\d{4}\s?\d{4}\b')
LONG_DIGITS_RE = re.compile(r'(?<!\w)(\d{10,})(?!\w)')


def protect_identifiers(
    text: str, registry: ProtectionRegistry | None = None
) -> tuple[str, ProtectionRegistry]:
    reg = registry or ProtectionRegistry()

    for pattern in IDENTIFIER_PATTERNS:
        _protect_matches(text, pattern, reg, "id")

    text = _protect_matches(text, PAN_RE, reg, "id")
    text = _protect_matches(text, AADHAAR_RE, reg, "id")
    text = _protect_matches(text, LONG_DIGITS_RE, reg, "id")

    return text, reg


def protect_do_not_rewrite(
    text: str,
    lang_module,
    registry: ProtectionRegistry | None = None,
) -> tuple[str, ProtectionRegistry]:
    reg = registry or ProtectionRegistry()

    for term in lang_module.protected_terms():
        if term in text:
            placeholder = f"__DNR_{reg.next_id()}__"
            text = text.replace(term, placeholder, 1)
            reg.add_dnr(placeholder, term)

    return text, reg


def restore_identifiers(text: str, registry: ProtectionRegistry, lang_module) -> str:
    for placeholder, original in registry.id_map.items():
        if isinstance(original, str) and original.isdigit():
            digits = " ".join(lang_module.digitize(d) for d in original)
            text = text.replace(placeholder, digits)
        else:
            text = text.replace(placeholder, str(original))
    return text


def restore_do_not_rewrite(text: str, registry: ProtectionRegistry) -> str:
    for placeholder, original in registry.dnr_map.items():
        text = text.replace(placeholder, str(original))
    return text


def restore_all(
    text: str, registry: ProtectionRegistry, lang_module
) -> str:
    text = restore_do_not_rewrite(text, registry)
    text = restore_identifiers(text, registry, lang_module)
    return text


def _protect_matches(
    text: str,
    pattern: re.Pattern,
    registry: ProtectionRegistry,
    prefix: str,
) -> str:
    def _replacer(m: re.Match) -> str:
        full = m.group(0)
        placeholder = f"__{prefix.upper()}_{registry.next_id()}__"
        registry.add_identifier(placeholder, full)
        return placeholder

    return pattern.sub(_replacer, text)
