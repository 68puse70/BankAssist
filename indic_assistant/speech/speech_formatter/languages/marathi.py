from decimal import Decimal
from indic_assistant.speech.speech_formatter.languages import LanguageModule

UNDER_20 = [
    "शून्य", "एक", "दोन", "तीन", "चार", "पाच", "सहा", "सात", "आठ", "नऊ",
    "दहा", "अकरा", "बारा", "तेरा", "चौदा", "पंधरा", "सोळा", "सतरा",
    "अठरा", "एकोणीस",
]

TENS_MR = [
    "वीस", "एकवीस", "बावीस", "तेवीस", "चोवीस", "पंचवीस", "सव्वीस",
    "सत्तावीस", "अठ्ठावीस", "एकोणतीस",
    "तीस", "एकतीस", "बत्तीस", "तेहेतीस", "चौतीस", "पस्तीस", "छत्तीस",
    "सदतीस", "अडतीस", "एकोणचाळीस",
    "चाळीस", "एक्केचाळीस", "बेचाळीस", "त्रेचाळीस", "चव्वेचाळीस", "पंचेचाळीस",
    "सेचाळीस", "सत्तेचाळीस", "अडुणपन्नास", "एकोणपन्नास",
    "पन्नास", "एक्कावन्न", "बावन्न", "त्रेपन्न", "चोपन्न", "पंचावन्न",
    "छप्पन्न", "सत्तावन्न", "अठ्ठावन्न", "एकोणसाठ",
    "साठ", "एकसष्ठ", "बासष्ठ", "त्रेसष्ठ", "चौसष्ठ", "पासष्ठ",
    "सहासष्ठ", "सदुसष्ठ", "अडुसष्ठ", "एकोणसत्तर",
    "सत्तर", "एक्काहत्तर", "बाहत्तर", "त्र्याहत्तर", "चौर्याहत्तर", "पंच्याहत्तर",
    "शहात्तर", "सत्त्याहत्तर", "अठ्ठ्याहत्तर", "एकोणऐंशी",
    "ऐंशी", "एक्क्याऐंशी", "ब्याऐंशी", "त्र्याऐंशी", "चौऱ्याऐंशी", "पंच्याऐंशी",
    "शहाऐंशी", "सत्त्याऐंशी", "अठ्ठ्याऐंशी", "एकोणनव्वद",
    "नव्वद", "एक्क्याण्णव", "ब्याण्णव", "त्र्याण्णव", "चौऱ्याण्णव", "पंच्याण्णव",
    "शहाण्णव", "सत्त्याण्णव", "अठ्ठ्याण्णव", "नव्व्याण्णव",
]

DIGIT_MAP = {
    "0": "शून्य", "1": "एक", "2": "दोन", "3": "तीन",
    "4": "चार", "5": "पाच", "6": "सहा", "7": "सात",
    "8": "आठ", "9": "नऊ",
}

ORDINALS = [
    "पहिला", "दुसरा", "तिसरा", "चौथा", "पाचवा",
    "सहावा", "सातवा", "आठवा", "नववा", "दहावा",
]

HEADING_TRANSITIONS = {
    "documents required": "आता पाहू या कोणत्या कागदपत्रांची गरज आहे.",
    "documents": "आता पाहू या कोणत्या कागदपत्रांची गरज आहे.",
    "eligibility": "पात्रतेचे निकष खालीलप्रमाणे आहेत.",
    "eligibility criteria": "पात्रतेचे निकष खालीलप्रमाणे आहेत.",
    "fees": "लागू शुल्क खालीलप्रमाणे आहेत.",
    "fee": "लागू शुल्क खालीलप्रमाणे आहे.",
    "charges": "लागू शुल्क खालीलप्रमाणे आहेत.",
    "interest rate": "व्याज दराची माहिती खालीलप्रमाणे आहे.",
    "interest rates": "व्याज दरांची माहिती खालीलप्रमाणे आहे.",
    "terms and conditions": "कृपया खालील अटी व शर्ती लक्षात घ्या.",
    "important notes": "काही महत्त्वाच्या सूचना खालीलप्रमाणे आहेत.",
    "important": "काही महत्त्वाची माहिती खालीलप्रमाणे आहे.",
    "steps": "कृपया या पायऱ्यांचे अनुसरण करा.",
    "procedure": "प्रक्रिया खालीलप्रमाणे आहे.",
    "process": "प्रक्रिया खालीलप्रमाणे आहे.",
    "requirements": "आवश्यकता खालीलप्रमाणे आहेत.",
    "faq": "वारंवार विचारले जाणारे प्रश्न खालीलप्रमाणे आहेत.",
    "faqs": "वारंवार विचारले जाणारे प्रश्न खालीलप्रमाणे आहेत.",
    "definition": "व्याख्या खालीलप्रमाणे आहे.",
    "overview": "संक्षिप्त माहिती खालीलप्रमाणे आहे.",
    "key features": "मुख्य वैशिष्ट्ये खालीलप्रमाणे आहेत.",
    "benefits": "फायदे खालीलप्रमाणे आहेत.",
    "how to apply": "अर्ज करण्याची पद्धत खालीलप्रमाणे आहे.",
    "application process": "अर्ज प्रक्रिया खालीलप्रमाणे आहे.",
    "contact information": "संपर्क माहिती खालीलप्रमाणे आहे.",
    "support": "मदत खालीलप्रमाणे उपलब्ध आहे.",
    "what you need": "तुम्हाला या गोष्टींची गरज भासेल.",
    "summary": "सारांश खालीलप्रमाणे आहे.",
    "kyc is mandatory": "आता पाहू या केवायसी कधी अनिवार्य आहे.",
    "kyc": "आता पाहू या केवायसी कधी अनिवार्य आहे.",
}

ENDING_TEMPLATES = {
    "greeting": "आज मी तुमच्या कोणत्या बँकिंग गरजेत मदत करू शकतो?",
    "definition": "मला आशा आहे की या स्पष्टीकरणाने तुम्हाला समजले असेल. काही प्रश्न आहेत का?",
    "procedure": "कृपया या पायऱ्या काळजीपूर्वक अनुसरा. काही शंका असल्यास विचारा.",
    "requirements": "कृपया ही कागदपत्रे तयार ठेवा. कोणत्याही आयटमबद्दल अधिक माहिती हवी आहे का?",
    "eligibility": "तुम्ही या निकषांची तपासणी करू शकता. अर्जात मदत हवी आहे का?",
    "comparison": "मला आशा आहे की या तुलनेने तुम्हाला निर्णय घेण्यास मदत झाली असेल.",
    "warning": "कृपया तुमच्या सुरक्षिततेसाठी हे लक्षात ठेवा. आणखी काही मदत हवी आहे का?",
    "troubleshooting": "या पायऱ्या वापरून पहा आणि समस्या कायम राहिल्यास कळवा.",
    "faq": "मला आशा आहे की यामुळे तुमचा प्रश्न सुटला असेल. अधिक माहिती हवी असल्यास विचारा.",
    "banking_info": "ही माहिती सध्याच्या बँक मार्गदर्शक तत्त्वांवर आधारित आहे. अधिक जाणून घेऊ इच्छिता?",
    "closing": "आमच्यासोबत बँकिंग केल्याबद्दल धन्यवाद. मी आणखी कशात मदत करू शकतो?",
    "general": "या विषयावर आणखी काही प्रश्न आहेत का ज्यामध्ये मी मदत करू शकतो?",
}

ABBREVIATIONS = {
    "केवायसी": "नो योर कस्टमर म्हणजे केवायसी",
    "एटीएम": "ऑटोमेटेड टेलर मशीन म्हणजे एटीएम",
    "आरबीआय": "भारतीय रिझर्व्ह बँक",
    "पॅन": "परमानंट अकाउंट नंबर म्हणजे पॅन",
    "यूपीआय": "युनिफाइड पेमेंट्स इंटरफेस म्हणजे यूपीआय",
    "आयएफएससी": "इंडियन फायनान्शियल सिस्टम कोड म्हणजे आयएफएससी",
    "एनईएफटी": "नेशनल इलेक्ट्रॉनिक फंड्स ट्रान्सफर म्हणजे एनईएफटी",
    "आरटीजीएस": "रिअल टाइम ग्रॉस सेटलमेंट म्हणजे आरटीजीएस",
    "ईएमआय": "इक्वेटेड मंथली इंस्टॉलमेंट म्हणजे ईएमआय",
    "ओटीपी": "वन टाइम पासवर्ड म्हणजे ओटीपी",
    "एफडी": "फिक्स्ड डिपॉझिट म्हणजे एफडी",
    "आरडी": "रिकरिंग डिपॉझिट म्हणजे आरडी",
}

PROTECTED_TERMS = [
    "भारतीय रिझर्व्ह बँक", "आरबीआय",
    "युनियन बँक ऑफ इंडिया", "भारतीय स्टेट बँक",
    "उत्पन्न कर कायदा", "कंपनी कायदा", "बँकिंग नियमन कायदा",
    "आधार", "पॅन", "जीएसटी", "टीडीएस",
]


class MarathiModule(LanguageModule):
    lang_code = "mr"
    display_name = "Marathi"

    def render_cardinal(self, value: int) -> str:
        return _int_to_words_mr(value)

    def render_ordinal(self, position: int) -> str:
        if 1 <= position <= len(ORDINALS):
            return ORDINALS[position - 1]
        return f"{position}वा"

    def render_currency(self, amount: Decimal) -> str:
        whole = int(amount)
        fraction = int(round((amount - whole) * 100))
        whole_words = _int_to_words_mr(whole)
        if fraction > 0:
            return f"{whole_words} रुपये आणि {fraction} पैसे"
        return f"{whole_words} रुपये"

    def render_percent(self, value: str) -> str:
        if "." in value:
            parts = value.split(".")
            whole = _int_to_words_mr(int(parts[0]))
            return f"{whole} दशांश {self.digitize(parts[1])} टक्के"
        return f"{_int_to_words_mr(int(value))} टक्के"

    def render_decimal(self, whole: int, fraction_digits: str) -> str:
        return f"{_int_to_words_mr(whole)} दशांश {self.digitize(fraction_digits)}"

    def digitize(self, digit_char: str) -> str:
        return DIGIT_MAP.get(digit_char, digit_char)

    def heading_transitions(self) -> dict[str, str]:
        return dict(HEADING_TRANSITIONS)

    def generic_heading(self, heading: str) -> str:
        return f"आता बोलू या {heading} बद्दल."

    def format_spoken_list(
        self, items: list[str], intro: str | None = None
    ) -> list[str]:
        if not items:
            return []
        result = []
        if intro:
            result.append(f"{intro.rstrip(':')} खालीलप्रमाणे आहेत.")
        for i, item in enumerate(items):
            item = item.rstrip(".,;:")
            ordinal = self.render_ordinal(i + 1)
            result.append(f"{ordinal}, {item}.")
        return result

    def rewrite_rules(self) -> list[tuple[int, str, str, str]]:
        return MARATHI_REWRITE_RULES

    def ending_templates(self) -> dict[str, str]:
        return dict(ENDING_TEMPLATES)

    def abbreviation_map(self) -> dict[str, str]:
        return dict(ABBREVIATIONS)

    def protected_terms(self) -> list[str]:
        return list(PROTECTED_TERMS)

    def sentence_ending(self) -> str:
        return "."


MARATHI_REWRITE_RULES: list[tuple[int, str, str, str]] = [
    (10, r"अशी प्रक्रिया आहे ज्यामध्ये", "ही प्रक्रिया आहे ज्यामध्ये", "document→conversational process"),
    (10, r"द्वारे प्रदान", "दिलेली", "formal→simple"),
    (10, r"प्राप्त करणे आवश्यक आहे", "घेणे गरजेचे आहे", "formal→simple"),
    (10, r"करणे आवश्यक आहे", "करणे गरजेचे आहे", "formal→simple"),
    (10, r"आवश्यकता आहे", "गरज आहे", "formal→simple"),
    (10, r"खालीलप्रमाणे", "अशा प्रकारे", "formal→simple"),
    (10, r"विनियमित संस्था", "बँक", "technical→customer-friendly"),
    (10, r"अनुपालन", "पालन", "formal→simple"),
    (10, r"सुनिश्चित करणे", "खात्री करणे", "formal→simple"),
    (10, r"याबाबत", "या संदर्भात", "formal→simple"),
    (10, r"प्राधिकृत", "अधिकृत", "formal→simple"),
    (10, r"मर्यादेत", "मर्यादेतच", "formal→simple"),
]


def _int_to_words_mr(n: int) -> str:
    if n == 0:
        return "शून्य"

    def _under_100(num: int) -> str:
        if num < 20:
            return UNDER_20[num]
        return TENS_MR[num - 20]

    parts = []
    if n >= 10_000_000:
        crore = n // 10_000_000
        parts.append(f"{_under_100(crore)} कोटी")
        n %= 10_000_000
    if n >= 100_000:
        lakh = n // 100_000
        parts.append(f"{_under_100(lakh)} लाख")
        n %= 100_000
    if n >= 1_000:
        thousand = n // 1_000
        parts.append(f"{_under_100(thousand)} हजार")
        n %= 1_000
    if n >= 100:
        parts.append(f"{_under_100(n // 100)} शेकडे")
        n %= 100
    if n > 0:
        parts.append(_under_100(n))
    return " ".join(parts)
