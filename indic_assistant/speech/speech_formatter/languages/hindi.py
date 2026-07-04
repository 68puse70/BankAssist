from decimal import Decimal
from indic_assistant.speech.speech_formatter.languages import LanguageModule

UNDER_20 = [
    "शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ",
    "दस", "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह", "सोलह", "सत्रह",
    "अठारह", "उन्नीस",
]

TENS_HI = [
    "बीस", "इक्कीस", "बाईस", "तेईस", "चौबीस", "पच्चीस", "छब्बीस",
    "सत्ताईस", "अट्ठाईस", "उनतीस",
    "तीस", "इकतीस", "बत्तीस", "तैंतीस", "चौंतीस", "पैंतीस", "छत्तीस",
    "सैंतीस", "अड़तीस", "उनतालीस",
    "चालीस", "इकतालीस", "बयालीस", "तैंतालीस", "चौवालीस", "पैंतालीस",
    "छियालीस", "सैंतालीस", "अड़तालीस", "उनचास",
    "पचास", "इक्यावन", "बावन", "तिरेपन", "चौवन", "पचपन", "छप्पन",
    "सत्तावन", "अट्ठावन", "उनसठ",
    "साठ", "इकसठ", "बासठ", "तिरेसठ", "चौंसठ", "पैंसठ", "छियासठ",
    "सड़सठ", "अड़सठ", "उनहत्तर",
    "सत्तर", "इकहत्तर", "बहत्तर", "तिहत्तर", "चौहत्तर", "पचहत्तर",
    "छिहत्तर", "सतहत्तर", "अठहत्तर", "उनासी",
    "अस्सी", "इक्यासी", "बयासी", "तिरासी", "चौरासी", "पचासी",
    "छियासी", "सत्तासी", "अट्ठासी", "नवासी",
    "नब्बे", "इक्यानवे", "बानवे", "तिरानवे", "चौरानवे", "पंचानवे",
    "छियानवे", "सत्तानवे", "अट्ठानवे", "निन्यानवे",
]

DIGIT_MAP = {
    "0": "शून्य", "1": "एक", "2": "दो", "3": "तीन",
    "4": "चार", "5": "पाँच", "6": "छह", "7": "सात",
    "8": "आठ", "9": "नौ",
}

ORDINALS = [
    "पहला", "दूसरा", "तीसरा", "चौथा", "पाँचवाँ",
    "छठा", "सातवाँ", "आठवाँ", "नौवाँ", "दसवाँ",
]

HEADING_TRANSITIONS = {
    "documents required": "अब जानते हैं कि किन दस्तावेज़ों की आवश्यकता होगी।",
    "documents": "अब जानते हैं कि किन दस्तावेज़ों की आवश्यकता होगी।",
    "eligibility": "पात्रता के मानदंड इस प्रकार हैं।",
    "eligibility criteria": "पात्रता के मानदंड इस प्रकार हैं।",
    "fees": "लागू शुल्क इस प्रकार हैं।",
    "fee": "लागू शुल्क इस प्रकार हैं।",
    "charges": "लागू शुल्क इस प्रकार हैं।",
    "interest rate": "ब्याज दर की जानकारी इस प्रकार है।",
    "interest rates": "ब्याज दरों की जानकारी इस प्रकार है।",
    "terms and conditions": "कृपया निम्नलिखित नियम और शर्तों पर ध्यान दें।",
    "important notes": "कुछ महत्वपूर्ण बातें इस प्रकार हैं।",
    "important": "कुछ महत्वपूर्ण जानकारी इस प्रकार है।",
    "steps": "कृपया इन चरणों का पालन करें।",
    "procedure": "प्रक्रिया इस प्रकार है।",
    "process": "प्रक्रिया इस प्रकार है।",
    "requirements": "आवश्यकताएँ इस प्रकार हैं।",
    "faq": "अक्सर पूछे जाने वाले प्रश्न इस प्रकार हैं।",
    "faqs": "अक्सर पूछे जाने वाले प्रश्न इस प्रकार हैं।",
    "definition": "परिभाषा इस प्रकार है।",
    "overview": "संक्षिप्त जानकारी इस प्रकार है।",
    "key features": "मुख्य विशेषताएँ इस प्रकार हैं।",
    "benefits": "लाभ इस प्रकार हैं।",
    "how to apply": "आवेदन करने का तरीका इस प्रकार है।",
    "application process": "आवेदन प्रक्रिया इस प्रकार है।",
    "contact information": "संपर्क जानकारी इस प्रकार है।",
    "support": "सहायता इस प्रकार उपलब्ध है।",
    "what you need": "आपको इन चीज़ों की आवश्यकता होगी।",
    "summary": "सारांश इस प्रकार है।",
    "conclusion": "निष्कर्ष यह है।",
    "kyc is mandatory": "अब देखते हैं कि केवाईसी कब अनिवार्य होता है।",
    "kyc": "अब देखते हैं कि केवाईसी कब अनिवार्य होता है।",
}

ENDING_TEMPLATES = {
    "greeting": "आज मैं आपकी किस बैंकिंग आवश्यकता में सहायता कर सकता हूँ?",
    "definition": "मुझे आशा है कि इस स्पष्टीकरण से आपको समझ में आया होगा। क्या कोई अन्य प्रश्न है?",
    "procedure": "कृपया इन चरणों का ध्यानपूर्वक पालन करें। यदि कोई संदेह हो तो पूछ सकते हैं।",
    "requirements": "कृपया ये दस्तावेज़ तैयार रखें। क्या किसी वस्तु के बारे में और जानकारी चाहिए?",
    "eligibility": "आप इन मानदंडों की जाँच कर सकते हैं। क्या आवेदन में सहायता चाहिए?",
    "comparison": "मुझे आशा है कि इस तुलना से आपको निर्णय लेने में मदद मिली होगी।",
    "warning": "कृपया अपनी सुरक्षा के लिए इसे ध्यान में रखें। क्या अन्य सहायता चाहिए?",
    "troubleshooting": "इन चरणों को आज़माएँ और यदि समस्या बनी रहे तो बताएँ।",
    "faq": "मुझे आशा है कि इससे आपका प्रश्न हल हो गया होगा। और जानकारी चाहिए तो पूछ सकते हैं।",
    "banking_info": "यह जानकारी वर्तमान बैंक दिशानिर्देशों पर आधारित है। क्या और जानना चाहेंगे?",
    "closing": "हमारे साथ बैंकिंग करने के लिए धन्यवाद। क्या मैं किसी और चीज़ में सहायता कर सकता हूँ?",
    "general": "क्या इस बारे में कोई और प्रश्न है जिसमें मैं सहायता कर सकता हूँ?",
}

ABBREVIATIONS = {
    "केवाईसी": "नो योर कस्टमर यानी केवाईसी",
    "एटीएम": "ऑटोमेटेड टेलर मशीन यानी एटीएम",
    "आरबीआई": "भारतीय रिज़र्व बैंक",
    "पैन": "परमानेंट अकाउंट नंबर यानी पैन",
    "यूपीआई": "यूनिफाइड पेमेंट्स इंटरफ़ेस यानी यूपीआई",
    "आईएफएससी": "इंडियन फाइनेंशियल सिस्टम कोड यानी आईएफएससी कोड",
    "एनईएफटी": "नेशनल इलेक्ट्रॉनिक फंड्स ट्रांसफर यानी एनईएफटी",
    "आरटीजीएस": "रियल टाइम ग्रॉस सेटलमेंट यानी आरटीजीएस",
    "ईएमआई": "इक्वेटेड मंथली इंस्टॉलमेंट यानी ईएमआई",
    "ओटीपी": "वन टाइम पासवर्ड यानी ओटीपी",
    "एफडी": "फिक्स्ड डिपॉज़िट यानी एफडी",
    "आरडी": "रिकरिंग डिपॉज़िट यानी आरडी",
    "जीएसटी": "गुड्स एंड सर्विसेज़ टैक्स यानी जीएसटी",
    "टीडीएस": "टैक्स डिडक्टेड एट सोर्स यानी टीडीएस",
}

PROTECTED_TERMS = [
    "भारतीय रिज़र्व बैंक", "आरबीआई",
    "यूनियन बैंक ऑफ इंडिया", "भारतीय स्टेट बैंक",
    "आयकर अधिनियम", "कंपनी अधिनियम", "बैंकिंग विनियमन अधिनियम",
    "आधार", "पैन", "जीएसटी", "टीडीएस",
]


class HindiModule(LanguageModule):
    lang_code = "hi"
    display_name = "Hindi"

    def render_cardinal(self, value: int) -> str:
        return _int_to_words_hi(value)

    def render_ordinal(self, position: int) -> str:
        if 1 <= position <= len(ORDINALS):
            return ORDINALS[position - 1]
        return f"{position}वाँ"

    def render_currency(self, amount: Decimal) -> str:
        whole = int(amount)
        fraction = int(round((amount - whole) * 100))
        whole_words = _int_to_words_hi(whole)
        if fraction > 0:
            return f"{whole_words} रुपये और {fraction} पैसे"
        return f"{whole_words} रुपये"

    def render_percent(self, value: str) -> str:
        if "." in value:
            parts = value.split(".")
            whole = _int_to_words_hi(int(parts[0]))
            return f"{whole} दशमलव {self.digitize(parts[1])} प्रतिशत"
        return f"{_int_to_words_hi(int(value))} प्रतिशत"

    def render_decimal(self, whole: int, fraction_digits: str) -> str:
        return f"{_int_to_words_hi(whole)} दशमलव {self.digitize(fraction_digits)}"

    def digitize(self, digit_char: str) -> str:
        return DIGIT_MAP.get(digit_char, digit_char)

    def heading_transitions(self) -> dict[str, str]:
        return dict(HEADING_TRANSITIONS)

    def generic_heading(self, heading: str) -> str:
        return f"अब बात करते हैं {heading} के बारे में।"

    def format_spoken_list(
        self, items: list[str], intro: str | None = None
    ) -> list[str]:
        if not items:
            return []
        result = []
        if intro:
            result.append(f"{intro.rstrip(':')} निम्नलिखित हैं।")
        for i, item in enumerate(items):
            item = item.rstrip(".,;:")
            ordinal = self.render_ordinal(i + 1)
            result.append(f"{ordinal}, {item}।")
        return result

    def rewrite_rules(self) -> list[tuple[int, str, str, str]]:
        return HINDI_REWRITE_RULES

    def ending_templates(self) -> dict[str, str]:
        return dict(ENDING_TEMPLATES)

    def abbreviation_map(self) -> dict[str, str]:
        return dict(ABBREVIATIONS)

    def protected_terms(self) -> list[str]:
        return list(PROTECTED_TERMS)

    def sentence_ending(self) -> str:
        return "।"


HINDI_REWRITE_RULES: list[tuple[int, str, str, str]] = [
    (10, r"एक ऐसी प्रक्रिया है जिसके माध्यम से", "वह प्रक्रिया है जिससे", "document→conversational process"),
    (10, r"के अनुसार", "के मुताबिक", "formal→simple"),
    (10, r"के द्वारा", "से", "formal→simple"),
    (10, r"द्वारा प्रदत्त", "दी गई", "formal→simple"),
    (10, r"प्राप्त करना आवश्यक है", "लेना ज़रूरी है", "formal→simple"),
    (10, r"करना आवश्यक है", "करना ज़रूरी है", "formal→simple"),
    (10, r"आवश्यकता होती है", "ज़रूरत होती है", "formal→simple"),
    (10, r"निम्नलिखित प्रकार से", "इस प्रकार", "formal→simple"),
    (10, r"निम्नांकित", "निम्नलिखित", "formal→simple"),
    (10, r"उपर्युक्त", "ऊपर बताए गए", "formal→simple"),
    (10, r"तथापि", "फिर भी", "formal→simple"),
    (10, r"तदनुसार", "उसी के अनुसार", "formal→simple"),
    (10, r"इस संदर्भ में", "इस बारे में", "formal→simple"),
    (10, r"विनियमित संस्था", "बैंक", "technical→customer-friendly"),
    (10, r"विनियामक", "बैंक के नियमों के", "technical→customer-friendly"),
    (10, r"अनुपालन", "पालन", "formal→simple"),
    (10, r"सुनिश्चित करना", "पक्का करना", "formal→simple"),
    (10, r"की बाबत", "के बारे में", "formal→simple"),
    (10, r"हस्ताक्षरकर्ता", "हस्ताक्षर करने वाला", "formal→simple"),
    (10, r"प्राधिकृत", "अधिकृत", "formal→simple"),
    (10, r"सीमा के भीतर", "सीमा में", "formal→simple"),
]


def _int_to_words_hi(n: int) -> str:
    if n == 0:
        return "शून्य"

    def _under_100(num: int) -> str:
        if num < 20:
            return UNDER_20[num]
        return TENS_HI[num - 20]

    parts = []
    if n >= 10_000_000:
        crore = n // 10_000_000
        parts.append(f"{_under_100(crore)} करोड़")
        n %= 10_000_000
    if n >= 100_000:
        lakh = n // 100_000
        parts.append(f"{_under_100(lakh)} लाख")
        n %= 100_000
    if n >= 1_000:
        thousand = n // 1_000
        parts.append(f"{_under_100(thousand)} हज़ार")
        n %= 1_000
    if n >= 100:
        parts.append(f"{_under_100(n // 100)} सौ")
        n %= 100
    if n > 0:
        parts.append(_under_100(n))
    return " ".join(parts)
