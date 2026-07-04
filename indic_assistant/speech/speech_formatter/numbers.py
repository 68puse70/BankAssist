import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum, auto


class NumberType(Enum):
    CURRENCY = auto()
    PERCENT = auto()
    DECIMAL = auto()
    CARDINAL = auto()
    ORDINAL = auto()
    DIGITIZE = auto()
    DATE = auto()
    TIME = auto()


@dataclass
class NumberToken:
    type: NumberType
    raw: str
    parsed_value: int | Decimal | str
    context: str | None = None
    span: tuple[int, int] | None = None


CURRENCY_RE = re.compile(r'(?:[₹]|Rs\.?\s*)\s*(\d{1,9}(?:,\d{3})*(?:\.\d{1,2})?)')
PERCENT_RE = re.compile(r'(?<!\w)(\d{1,3}(?:\.\d+)?)%(?!\w)')
DECIMAL_RE = re.compile(r'(?<!\w)(\d{1,3})\.(\d+)(?![\w%])')
SHORT_NUMBER_RE = re.compile(r'(?<!\w)(\d{1,3})(?![\d.])(?!\w)')
LONG_NUMBER_RE = re.compile(r'(?<!\w)(\d{4,})(?!\w)')

DIGITIZE_MARKER_RE = re.compile(r'__DIGITIZE__(\d+)__ENDDIGIT__')

MONTHS_EN = {
    1: "January", 2: "February", 3: "March", 4: "April",
    5: "May", 6: "June", 7: "July", 8: "August",
    9: "September", 10: "October", 11: "November", 12: "December",
}


def _overlaps(start: int, end: int, occupied: set[tuple[int, int]]) -> bool:
    return any(s < end and start < e for s, e in occupied)


def classify_number(raw: str, context: str | None = None) -> NumberToken:
    if context and any(kw in (context or "").lower() for kw in ["otp", "pin", "password"]):
        return NumberToken(
            type=NumberType.DIGITIZE,
            raw=raw,
            parsed_value=raw,
            context=context,
        )
    try:
        val = Decimal(raw.replace(",", ""))
        if val % 1 == 0 and len(raw.replace(",", "")) <= 3:
            return NumberToken(
                type=NumberType.CARDINAL,
                raw=raw,
                parsed_value=int(val),
                context=context,
            )
        return NumberToken(
            type=NumberType.DECIMAL,
            raw=raw,
            parsed_value=val,
            context=context,
        )
    except InvalidOperation:
        return NumberToken(
            type=NumberType.DIGITIZE,
            raw=raw,
            parsed_value=raw,
            context=context,
        )


def detect_all(text: str) -> list[NumberToken]:
    tokens: list[NumberToken] = []
    occupied: set[tuple[int, int]] = set()

    for m in DIGITIZE_MARKER_RE.finditer(text):
        tok = NumberToken(
            type=NumberType.DIGITIZE,
            raw=m.group(0),
            parsed_value=m.group(1),
            span=(m.start(), m.end()),
        )
        tokens.append(tok)
        occupied.add((m.start(), m.end()))

    for m in CURRENCY_RE.finditer(text):
        tok = NumberToken(
            type=NumberType.CURRENCY,
            raw=m.group(0),
            parsed_value=Decimal(m.group(1).replace(",", "")),
            span=(m.start(), m.end()),
        )
        tokens.append(tok)
        occupied.add((m.start(), m.end()))

    for m in PERCENT_RE.finditer(text):
        if _overlaps(m.start(), m.end(), occupied):
            continue
        tok = NumberToken(
            type=NumberType.PERCENT,
            raw=m.group(0),
            parsed_value=m.group(1),
            span=(m.start(), m.end()),
        )
        tokens.append(tok)
        occupied.add((m.start(), m.end()))

    for m in DECIMAL_RE.finditer(text):
        if _overlaps(m.start(), m.end(), occupied):
            continue
        tok = NumberToken(
            type=NumberType.DECIMAL,
            raw=m.group(0),
            parsed_value=(int(m.group(1)), m.group(2)),
            span=(m.start(), m.end()),
        )
        tokens.append(tok)
        occupied.add((m.start(), m.end()))

    for m in SHORT_NUMBER_RE.finditer(text):
        if _overlaps(m.start(), m.end(), occupied):
            continue
        raw = m.group(1)
        try:
            tokens.append(NumberToken(
                type=NumberType.CARDINAL,
                raw=raw,
                parsed_value=int(raw),
                span=(m.start(), m.end()),
            ))
        except ValueError:
            pass

    for m in LONG_NUMBER_RE.finditer(text):
        if _overlaps(m.start(), m.end(), occupied):
            continue
        raw = m.group(1)
        tokens.append(NumberToken(
            type=NumberType.DIGITIZE,
            raw=raw,
            parsed_value=raw,
            span=(m.start(), m.end()),
        ))

    return _deduplicate(tokens)


def _deduplicate(tokens: list[NumberToken]) -> list[NumberToken]:
    occupied: set[tuple[int, int]] = set()
    seen_raw: set[str] = set()
    result: list[NumberToken] = []
    order = {NumberType.DIGITIZE: 0, NumberType.CURRENCY: 1,
             NumberType.PERCENT: 2, NumberType.DECIMAL: 3,
             NumberType.CARDINAL: 4}
    for t in tokens:
        if t.raw in seen_raw:
            continue
        seen_raw.add(t.raw)
        if t.span and _overlaps(t.span[0], t.span[1], occupied):
            continue
        if t.span:
            occupied.add(t.span)
        result.append(t)
    return result


def apply_rendering(text: str, lang_module) -> str:
    tokens = detect_all(text)

    for token in sorted(tokens, key=lambda t: t.span[0] if t.span else 0, reverse=True):
        rendered = _render_token(token, lang_module)
        if token.span:
            start, end = token.span
            text = text[:start] + rendered + text[end:]
        else:
            text = text.replace(token.raw, rendered, 1)

    return text


def _render_token(token: NumberToken, lang_module) -> str:
    if token.type == NumberType.DIGITIZE:
        return " ".join(lang_module.digitize(d) for d in str(token.parsed_value))

    elif token.type == NumberType.CURRENCY:
        return lang_module.render_currency(token.parsed_value)

    elif token.type == NumberType.PERCENT:
        return lang_module.render_percent(str(token.parsed_value))

    elif token.type == NumberType.DECIMAL:
        whole, frac = token.parsed_value
        return lang_module.render_decimal(whole, frac)

    elif token.type == NumberType.CARDINAL:
        return lang_module.render_cardinal(token.parsed_value)

    elif token.type == NumberType.ORDINAL:
        return lang_module.render_ordinal(token.parsed_value)

    return str(token.raw)
