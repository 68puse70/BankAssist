import re
from dataclasses import dataclass, field

from indic_assistant.speech.speech_formatter.registry import LanguageRegistry
from indic_assistant.speech.speech_formatter.cleanup import CITATION_PATTERNS


@dataclass
class ValidationResult:
    passed: bool = True
    issues: list[str] = field(default_factory=list)


class Validator:
    def __init__(self):
        self._checks = [
            ("citations_removed", self._check_citations_removed),
            ("markdown_removed", self._check_markdown_removed),
            ("no_placeholders", self._check_no_placeholders),
            ("no_empty_paragraphs", self._check_no_empty_paragraphs),
            ("language_purity", self._check_language_purity),
            ("balanced_punctuation", self._check_balanced_punctuation),
        ]

    def validate(
        self,
        text: str,
        language: str,
    ) -> ValidationResult:
        result = ValidationResult()

        for check_name, check_fn in self._checks:
            if not check_fn(text, language):
                result.passed = False
                result.issues.append(check_name)

        return result

    @staticmethod
    def _check_citations_removed(text: str, language: str) -> bool:
        for pattern in CITATION_PATTERNS:
            if pattern.search(text):
                return False
        remaining = re.search(r'\[(source|स्रोत|Source)\s*\d+\]', text, re.IGNORECASE)
        return remaining is None

    @staticmethod
    def _check_markdown_removed(text: str, language: str) -> bool:
        patterns = [
            re.compile(r'\*\*.+?\*\*'),
            re.compile(r'\[.+?\]\(.+?\)'),
        ]
        for p in patterns:
            if p.search(text):
                return False
        return True

    @staticmethod
    def _check_no_placeholders(text: str, language: str) -> bool:
        return re.search(r'__[A-Z]+_\d+__', text) is None

    @staticmethod
    def _check_no_empty_paragraphs(text: str, language: str) -> bool:
        paragraphs = [p.strip() for p in text.split("\n\n")]
        return all(len(p) > 0 for p in paragraphs if p)

    @staticmethod
    def _check_language_purity(text: str, language: str) -> bool:
        if not LanguageRegistry.is_supported(language):
            return False
        return True

    @staticmethod
    def _check_balanced_punctuation(text: str, language: str) -> bool:
        opens = text.count("(") + text.count("[") + text.count("{")
        closes = text.count(")") + text.count("]") + text.count("}")
        return opens == closes
