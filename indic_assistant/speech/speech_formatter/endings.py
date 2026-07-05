import re


RESPONSE_PATTERNS: list[tuple[str, list[re.Pattern]]] = [
    ("greeting", [
        re.compile(r'^(hi|hello|नमस्ते|नमस्कार|வணக்கம்|నమస్కారం|ನಮಸ್ಕಾರ|നമസ്കാരം)', re.IGNORECASE),
    ]),
    ("definition", [
        re.compile(r'\b(refers to|का अर्थ|म्हणजे|म्हणून ओळखले|என்று பொருள்|అంటే|ಎಂದರ್ಥ|എന്നാണ് അർത്ഥം)\b', re.IGNORECASE),
        re.compile(r'\b(is defined as|कहा जाता है|असे म्हणतात|is a type of|is a kind of|என வரையறுக்கப்படுகிறது|అని నిర్వచించబడింది|ಎಂದು ವ್ಯಾಖ್ಯಾನಿಸಲಾಗಿದೆ|എന്ന് നിർവ്വചിക്കപ്പെട്ടിരിക്കുന്നു)\b', re.IGNORECASE),
    ]),
    ("procedure", [
        re.compile(r'\b(steps|follow|procedure|process|how to|कैसे|प्रक्रिया|पायऱ्या|படிகள்|దశలు|ಹಂತಗಳು|ഘട്ടങ്ങൾ)\b', re.IGNORECASE),
        re.compile(r'\b(follow these|do this|इन चरणों|अनुसरण|இந்த படிகளை|ఈ దశలను|ಈ ಹಂತಗಳನ್ನು|ഈ ഘട്ടങ്ങൾ)\b', re.IGNORECASE),
    ]),
    ("requirements", [
        re.compile(r'\b(required|need|must|necessary|आवश्यक|चाहिए|गरज|தேவை|అవసరం|ಅಗತ್ಯ|ആവശ്യം)\b', re.IGNORECASE),
        re.compile(r'\b(documents|need to submit|जमा करना|कागदपत्र|ஆவணங்கள்|పత్రాలు|ದಾಖಲೆಗಳು|രേഖകൾ)\b', re.IGNORECASE),
    ]),
    ("eligibility", [
        re.compile(r'\b(eligibility|eligible|qualify|पात्रता|पात्र|தகுதி|అర్హత|ಅರ್ಹತೆ|യോഗ്യത)\b', re.IGNORECASE),
        re.compile(r'\b(criteria|conditions for|निकष|अटी|அளவுகோல்கள்|ప్రమాణాలు|ಮಾನದಂಡಗಳು|മാനദണ്ഡങ്ങൾ)\b', re.IGNORECASE),
    ]),
    ("comparison", [
        re.compile(r'\b(compared|versus|vs|better than|worse|बनाम|तुलना|ஒப்பிடும்போது|పోల్చినప్పుడు|ಹೋಲಿಸಿದರೆ|താരതമ്യപ്പെടുത്തുമ്പോൾ)\b', re.IGNORECASE),
        re.compile(r'\b(difference|option|alternative|विकल्प|फरक|வேறுபாடு|తేడా|ವ್ಯತ್ಯಾಸ|വ്യത്യാസം)\b', re.IGNORECASE),
    ]),
    ("warning", [
        re.compile(r'\b(warning|caution|careful|note|सावधान|खबरदार|எச்சரிக்கை|హెచ్చరిక|ಎಚ್ಚರಿಕೆ|മുന്നറിയിപ്പ്)\b', re.IGNORECASE),
        re.compile(r'\b(avoid|never|should not|न करें|टाळा|தவிர்க்க|నివారించు|ತಪ್ಪಿಸಿ|ഒഴിവാക്കുക)\b', re.IGNORECASE),
    ]),
    ("troubleshooting", [
        re.compile(r'\b(error|issue|problem|not working|troubleshoot|समस्या|त्रुटी|பிழை|లోపం|ದೋಷം|പിശക്)\b', re.IGNORECASE),
        re.compile(r'\b(fix|solve|resolve|हल|निराकरण|சரிசெய்|పరిష్కరించు|ಸರಿಪಡಿಸಿ|പരിഹരിക്കുക)\b', re.IGNORECASE),
    ]),
    ("faq", [
        re.compile(r'\b(faq|frequently asked|often asked|पूछे जाने|அடிக்கடி கேட்கப்படும்|తరచుగా అడిగే|ಪದೇ ಪದೇ ಕೇಳಲಾಗುವ|പതിവായി ചോദിക്കുന്ന)\b', re.IGNORECASE),
        re.compile(r'\b(question|answer|प्रश्न|उत्तर|கேள்வி|ప్రశ్న|ಪ್ರಶ್ನೆ|ചോദ്യം)\b', re.IGNORECASE),
    ]),
    ("banking_info", [
        re.compile(r'\b(interest rate|loan|account|deposit|ब्याज दर|कर्ज|खाता|வட்டி விகிதம்|వడ్డీ రేటు|ಬಡ್ಡಿ ದರ|പലിശ നിരക്ക്)\b', re.IGNORECASE),
        re.compile(r'\b(balance|transaction|transfer|शेष|लेन-देन|இருப்பு|బ్యాలెన్స్|ಬ್ಯಾಲೆನ್ಸ್|ബാലൻസ്)\b', re.IGNORECASE),
    ]),
    ("closing", [
        re.compile(r'\b(thank you|thanks|धन्यवाद|आभार|நன்றி|ధన్యవాదాలు|ಧನ್ಯವಾದಗಳು|നന്ദി)\b', re.IGNORECASE),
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
