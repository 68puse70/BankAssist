import re

HEADING_PATTERN = re.compile(r'^(#{1,3}|[A-Z][^.]*?:)\s*(.*)')
HEADING_COLONLESS = re.compile(r'^([A-Z][A-Za-z\s]{2,50})$')
LIST_MARKER = re.compile(r'^\s*([•·\-–—*\d]+[.)]?)\s+(.*)')


def format_headings(text: str, lang_module) -> str:
    lines = text.split("\n")
    result: list[str] = []
    transitions = lang_module.heading_transitions()

    for line in lines:
        stripped = line.strip()
        if not stripped:
            result.append(line)
            continue

        match = HEADING_PATTERN.match(stripped)
        if match:
            heading_text = (match.group(2) or match.group(1)).strip().rstrip(":").lower()
            replacement = transitions.get(heading_text)
            if replacement:
                result.append(replacement)
            else:
                heading_clean = (match.group(2) or match.group(1)).strip().rstrip(":")
                result.append(lang_module.generic_heading(heading_clean))
            continue

        if stripped.endswith(":") and len(stripped) < 60:
            header_text = stripped.rstrip(":").strip().lower()
            replacement = transitions.get(header_text)
            if replacement:
                result.append(replacement)
            else:
                result.append(lang_module.generic_heading(stripped.rstrip(":").strip()))
            continue

        if (len(stripped) < 60
            and not stripped.endswith((".", "!", "?", ";"))
            and stripped[0].isupper()):
            heading_text = stripped.lower()
            if heading_text in transitions:
                result.append(transitions[heading_text])
                continue

        result.append(line)

    return "\n".join(result)


def convert_lists(text: str, lang_module) -> str:
    lines = text.split("\n")
    if len(lines) < 2:
        return text

    result: list[str] = []
    in_list = False
    list_items: list[str] = []
    list_intro = ""

    for line in lines:
        stripped = line.strip()
        match = LIST_MARKER.match(stripped)

        if match:
            if not in_list:
                in_list = True
                if result:
                    last_line = result[-1].strip()
                    if last_line and not last_line.endswith((":", ".")):
                        list_intro = result.pop()
            list_items.append(match.group(2).strip())
        else:
            if in_list and list_items:
                result.extend(lang_module.format_spoken_list(list_items, list_intro or None))
                list_items = []
                in_list = False
                list_intro = ""
            result.append(line)

    if in_list and list_items:
        result.extend(lang_module.format_spoken_list(list_items, list_intro or None))

    return "\n".join(result)


def split_long_sentences(text: str, max_words: int = 15) -> str:
    if not text:
        return text

    break_words = {
        "and", "or", "but", "however", "therefore",
        "furthermore", "additionally", "moreover",
        "और", "या", "लेकिन", "हालांकि", "इसलिए",
        "तथा", "अथवा", "परंतु", "अतः",
        "आणि", "किंवा", "परंतु", "म्हणून",
        "এবং", "অথবা", "কিন্তু", "তবে", "সুতরাং",
        "અને", "અથવા", "પરંતુ", "જોકે", "તેથી",
        "ਅਤੇ", "ਜਾਂ", "ਪਰ", "ਹਾਲਾਂਕਿ", "ਇਸ ਲਈ",
        "மற்றும்", "அல்லது", "ஆனால்", "எனினும்", "எனவே",
        "మరియు", "లేదా", "కానీ", "అయినా", "కాబట్టి",
        "ಮತ್ತು", "ಅಥವಾ", "ಆದರೆ", "ಆದಾಗ್ಯೂ", "ಆದ್ದರಿಂದ",
        "കൂടാതെ", "അല്ലെങ്കിൽ", "എങ്കിലും", "എന്നിരുന്നാലും", "അതിനാൽ",
    }

    lines = text.split("\n")
    result = []

    for line in lines:
        if not line.strip():
            result.append(line)
            continue

        words = line.split()
        if len(words) <= max_words:
            result.append(line)
            continue

        chunks = []
        current: list[str] = []
        count = 0

        for word in words:
            current.append(word)
            count += 1
            if count >= max_words and word.rstrip(".,;:") in break_words:
                chunks.append(" ".join(current).rstrip(","))
                current = []
                count = 0

        if current:
            chunks.append(" ".join(current))

        result.append(" ".join(chunks))

    return "\n".join(result)


def improve_punctuation(text: str, lang_module) -> str:
    lines = text.split("\n")
    cleaned = []
    for line in lines:
        line = line.strip()
        if not line:
            cleaned.append("")
            continue
        ending = lang_module.sentence_ending()
        if not line[-1] in {".", "!", "?", ":", ";", "।"}:
            if len(line) > 3:
                line += ending
        cleaned.append(line)
    return "\n".join(cleaned)


def format_structure(text: str, lang_module, max_words: int = 15) -> str:
    text = format_headings(text, lang_module)
    text = convert_lists(text, lang_module)
    text = split_long_sentences(text, max_words)
    text = improve_punctuation(text, lang_module)
    return text
