from abc import ABC, abstractmethod
from decimal import Decimal
from typing import ClassVar


class LanguageModule(ABC):
    lang_code: ClassVar[str]
    display_name: ClassVar[str]

    @abstractmethod
    def render_cardinal(self, value: int) -> str:
        ...

    @abstractmethod
    def render_ordinal(self, position: int) -> str:
        ...

    @abstractmethod
    def render_currency(self, amount: Decimal) -> str:
        ...

    @abstractmethod
    def render_percent(self, value: str) -> str:
        ...

    @abstractmethod
    def render_decimal(self, whole: int, fraction_digits: str) -> str:
        ...

    @abstractmethod
    def digitize(self, digit_char: str) -> str:
        ...

    @abstractmethod
    def heading_transitions(self) -> dict[str, str]:
        ...

    @abstractmethod
    def generic_heading(self, heading: str) -> str:
        ...

    @abstractmethod
    def format_spoken_list(
        self, items: list[str], intro: str | None = None
    ) -> list[str]:
        ...

    @abstractmethod
    def rewrite_rules(self) -> list[tuple[int, str, str, str]]:
        ...

    @abstractmethod
    def ending_templates(self) -> dict[str, str]:
        ...

    @abstractmethod
    def abbreviation_map(self) -> dict[str, str]:
        ...

    @abstractmethod
    def protected_terms(self) -> list[str]:
        ...

    @abstractmethod
    def sentence_ending(self) -> str:
        ...
