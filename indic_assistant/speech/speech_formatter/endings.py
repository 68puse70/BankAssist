import re


RESPONSE_PATTERNS: list[tuple[str, list[re.Pattern]]] = [
    ("greeting", [
        re.compile(r'^(hi|hello|नमस्ते|नमस्कार)', re.IGNORECASE),
    ]),
    ("definition", [
        re.compile(r'\b(refers to|का अर्थ|म्हणजे|म्हणून ओळखले)\b', re.IGNORECASE),
        re.compile(r'\b(is defined as|कहा जाता है|असे म्हणतात|is a type of|is a kind of)\b', re.IGNORECASE),
    ]),
    ("procedure", [
        re.compile(r'\b(steps|follow|procedure|process|how to|कैसे|प्रक्रिया|पायऱ्या)\b', re.IGNORECASE),
        re.compile(r'\b(follow these|do this|इन चरणों|अनुसरण)\b', re.IGNORECASE),
    ]),
    ("requirements", [
        re.compile(r'\b(required|need|must|necessary|आवश्यक|चाहिए|गरज)\b', re.IGNORECASE),
        re.compile(r'\b(documents|need to submit|जमा करना|कागदपत्र)\b', re.IGNORECASE),
    ]),
    ("eligibility", [
        re.compile(r'\b(eligibility|eligible|qualify|पात्रता|पात्र)\b', re.IGNORECASE),
        re.compile(r'\b(criteria|conditions for|निकष|अटी)\b', re.IGNORECASE),
    ]),
    ("comparison", [
        re.compile(r'\b(compared|versus|vs|better than|worse|बनाम|तुलना)\b', re.IGNORECASE),
        re.compile(r'\b(difference|option|alternative|विकल्प|फरक)\b', re.IGNORECASE),
    ]),
    ("warning", [
        re.compile(r'\b(warning|caution|careful|note|सावधान|खबरदार)\b', re.IGNORECASE),
        re.compile(r'\b(avoid|never|should not|न करें|टाळा)\b', re.IGNORECASE),
    ]),
    ("troubleshooting", [
        re.compile(r'\b(error|issue|problem|not working|troubleshoot|समस्या|त्रुटी)\b', re.IGNORECASE),
        re.compile(r'\b(fix|solve|resolve|हल|निराकरण)\b', re.IGNORECASE),
    ]),
    ("faq", [
        re.compile(r'\b(faq|frequently asked|often asked|पूछे जाने)\b', re.IGNORECASE),
        re.compile(r'\b(question|answer|प्रश्न|उत्तर)\b', re.IGNORECASE),
    ]),
    ("banking_info", [
        re.compile(r'\b(interest rate|loan|account|deposit|ब्याज दर|कर्ज|खाता)\b', re.IGNORECASE),
        re.compile(r'\b(balance|transaction|transfer|शेष|लेन-देन)\b', re.IGNORECASE),
    ]),
    ("closing", [
        re.compile(r'\b(thank you|thanks|धन्यवाद|आभार)\b', re.IGNORECASE),
    ]),
]


def detect_response_type(text: str) -> str:
    if not text or not text.strip():
        return "general"

    for resp_type, patterns in RESPONSE_PATTERNS:
        for pattern in patterns:
            if pattern.search(text):
                return resp_type

    return "general"


def has_ending(text: str, lang_module) -> bool:
    endings = list(lang_module.ending_templates().values())
    for ending in endings:
        if ending in text:
            return True
    return False


def add_friendly_ending(text: str, lang_module) -> str:
    if not text or not text.strip():
        return text

    if has_ending(text, lang_module):
        return text

    response_type = detect_response_type(text)
    templates = lang_module.ending_templates()
    ending = templates.get(response_type, templates.get("general", ""))

    if ending:
        ending_char = lang_module.sentence_ending()
        text = text.rstrip(ending_char).rstrip()
        text = f"{text}{ending_char}\n\n{ending}"

    return text
