import re

MARKDOWN_PATTERNS = [
    (re.compile(r'\*\*(.+?)\*\*'), r'\1'),
    (re.compile(r'__(.+?)__'), r'\1'),
    (re.compile(r'(?<!\*)\*(?!\*)(.+?)\*(?!\*)'), r'\1'),
    (re.compile(r'(?<!_)_(?!_)(.+?)_(?!_)'), r'\1'),
    (re.compile(r'~~(.+?)~~'), r'\1'),
    (re.compile(r'`(.+?)`'), r'\1'),
    (re.compile(r'```[\s\S]*?```'), ''),
    (re.compile(r'\[([^\]]+)\]\([^)]+\)'), r'\1'),
]

CITATION_PATTERNS = [
    re.compile(r'\[?\s*(?:स्रोत|source|Source|Source|REF|Ref)\s*[#:.]?\s*\d+\s*\]?'),
    re.compile(r'\[\d+\]'),
    re.compile(r'\(\d+\)'),
    re.compile(r'📄\s*Based\s*on\s*:?\s*\[?.*?\]?'),
    re.compile(r'Based\s*on\s*:?\s*\[?.*?\]?'),
    re.compile(r'\[.*?(?:source|Source|स्रोत|ref|Ref).*?\]', re.IGNORECASE),
    re.compile(r'\[\s*\]'),
]


def remove_citations(text: str) -> str:
    for pattern in CITATION_PATTERNS:
        text = pattern.sub('', text)
    return text


def strip_markdown(text: str) -> str:
    for pattern, replacement in MARKDOWN_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def strip_html(text: str) -> str:
    return re.sub(r'<[^>]+>', '', text)


def strip_emojis(text: str) -> str:
    return re.sub(
        r'[\U0001F300-\U0001F9FF\u2600-\u26FF\u2700-\u27BF\U0001FA00-\U0001FA6F\U0001FA70-\U0001FAFF]',
        '',
        text,
    )


URL_PLACEHOLDER = {
    "en": "the bank's website",
    "hi": "बैंक की वेबसाइट",
    "mr": "बँकेची वेबसाइट",
    "bn": "ব্যাংকের ওয়েবসাইট",
    "gu": "બેંકની વેબસાઇટ",
    "pa": "ਬੈਂਕ ਦੀ ਵੈੱਬਸਾਈਟ",
    "ta": "வங்கியின் இணையதளம்",
    "te": "బ్యాంక్ వెబ్సైట్",
    "kn": "ಬ್ಯಾಂಕಿನ ವೆಬ್ಸೈಟ್",
    "ml": "ബാങ്കിന്റെ വെബ്സൈറ്റ്",
}


def replace_urls(text: str, lang_code: str = "en") -> str:
    placeholder = URL_PLACEHOLDER.get(lang_code, URL_PLACEHOLDER["en"])
    text = re.sub(r'https?://\S+', f' {placeholder} ', text)
    text = re.sub(r'www\.\S+', f' {placeholder} ', text)
    return text


def strip_urls(text: str) -> str:
    text = re.sub(r'https?://\S+', '', text)
    text = re.sub(r'www\.\S+', '', text)
    return text


def strip_emails(text: str) -> str:
    return re.sub(r'\S+@\S+\.\S+', '', text)


def normalize_whitespace(text: str) -> str:
    lines = text.split('\n')
    lines = [re.sub(r'\s+', ' ', l).strip() for l in lines]
    text = '\n'.join(lines)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def expand_abbreviations(text: str, lang_module) -> str:
    abbreviations = lang_module.abbreviation_map()
    if not abbreviations:
        return text

    sorted_abbrevs = sorted(abbreviations.items(), key=lambda x: -len(x[0]))
    for abbrev, expansion in sorted_abbrevs:
        pattern = re.compile(r'(?<!\w)' + re.escape(abbrev) + r'(?!\w)')
        text = pattern.sub(expansion, text)
    return text


def clean(text: str) -> str:
    text = remove_citations(text)
    text = strip_markdown(text)
    text = strip_html(text)
    text = strip_emojis(text)
    return text
