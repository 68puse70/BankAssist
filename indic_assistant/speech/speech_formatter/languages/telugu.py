from decimal import Decimal
from indic_assistant.speech.speech_formatter.languages import LanguageModule

UNDER_20 = [
    "సున్నా", "ఒకటి", "రెండు", "మూడు", "నాలుగు", "ఐదు", "ఆరు",
    "ఏడు", "ఎనిమిది", "తొమ్మిది", "పది", "పదకొండు", "పన్నెండు",
    "పదమూడు", "పద్నాలుగు", "పదిహేను", "పదహారు", "పదిహేడు",
    "పద్దెనిమిది", "పందొమ్మిది",
]

TENS_TE = [
    "ఇరవై", "ఇరవై ఒకటి", "ఇరవై రెండు", "ఇరవై మూడు", "ఇరవై నాలుగు",
    "ఇరవై ఐదు", "ఇరవై ఆరు", "ఇరవై ఏడు", "ఇరవై ఎనిమిది", "ఇరవై తొమ్మిది",
    "ముప్పై", "ముప్పై ఒకటి", "ముప్పై రెండు", "ముప్పై మూడు", "ముప్పై నాలుగు",
    "ముప్పై ఐదు", "ముప్పై ఆరు", "ముప్పై ఏడు", "ముప్పై ఎనిమిది", "ముప్పై తొమ్మిది",
    "నలభై", "నలభై ఒకటి", "నలభై రెండు", "నలభై మూడు", "నలభై నాలుగు",
    "నలభై ఐదు", "నలభై ఆరు", "నలభై ఏడు", "నలభై ఎనిమిది", "నలభై తొమ్మిది",
    "యాభై", "యాభై ఒకటి", "యాభై రెండు", "యాభై మూడు", "యాభై నాలుగు",
    "యాభై ఐదు", "యాభై ఆరు", "యాభై ఏడు", "యాభై ఎనిమిది", "యాభై తొమ్మిది",
    "అరవై", "అరవై ఒకటి", "అరవై రెండు", "అరవై మూడు", "అరవై నాలుగు",
    "అరవై ఐదు", "అరవై ఆరు", "అరవై ఏడు", "అరవై ఎనిమిది", "అరవై తొమ్మిది",
    "డెబ్బై", "డెబ్బై ఒకటి", "డెబ్బై రెండు", "డెబ్బై మూడు", "డెబ్బై నాలుగు",
    "డెబ్బై ఐదు", "డెబ్బై ఆరు", "డెబ్బై ఏడు", "డెబ్బై ఎనిమిది", "డెబ్బై తొమ్మిది",
    "ఎనభై", "ఎనభై ఒకటి", "ఎనభై రెండు", "ఎనభై మూడు", "ఎనభై నాలుగు",
    "ఎనభై ఐదు", "ఎనభై ఆరు", "ఎనభై ఏడు", "ఎనభై ఎనిమిది", "ఎనభై తొమ్మిది",
    "తొంభై", "తొంభై ఒకటి", "తొంభై రెండు", "తొంభై మూడు", "తొంభై నాలుగు",
    "తొంభై ఐదు", "తొంభై ఆరు", "తొంభై ఏడు", "తొంభై ఎనిమిది", "తొంభై తొమ్మిది",
]

DIGIT_MAP = {
    "0": "సున్నా", "1": "ఒకటి", "2": "రెండు", "3": "మూడు",
    "4": "నాలుగు", "5": "ఐదు", "6": "ఆరు", "7": "ఏడు",
    "8": "ఎనిమిది", "9": "తొమ్మిది",
}

ORDINALS = [
    "మొదటి", "రెండవ", "మూడవ", "నాల్గవ", "ఐదవ",
    "ఆరవ", "ఏడవ", "ఎనిమిదవ", "తొమ్మిదవ", "పదవ",
]

HEADING_TRANSITIONS = {
    "documents required": "ఇప్పుడు ఏ ఏ డాక్యుమెంట్లు అవసరమో తెలుసుకుందాం.",
    "documents": "ఇప్పుడు ఏ ఏ డాక్యుమెంట్లు అవసరమో తెలుసుకుందాం.",
    "eligibility": "అర్హత ప్రమాణాలు క్రింది విధంగా ఉన్నాయి.",
    "eligibility criteria": "అర్హత ప్రమాణాలు క్రింది విధంగా ఉన్నాయి.",
    "fees": "వర్తించే ఫీజులు క్రింది విధంగా ఉన్నాయి.",
    "fee": "వర్తించే ఫీజు క్రింది విధంగా ఉంది.",
    "charges": "వర్తించే ఛార్జీలు క్రింది విధంగా ఉన్నాయి.",
    "interest rate": "వడ్డీ రేటు సమాచారం క్రింది విధంగా ఉంది.",
    "interest rates": "వడ్డీ రేట్ల సమాచారం క్రింది విధంగా ఉంది.",
    "terms and conditions": "దయచేసి క్రింది నిబంధనలను గమనించండి.",
    "important notes": "కొన్ని ముఖ్యమైన విషయాలు క్రింది విధంగా ఉన్నాయి.",
    "important": "కొన్ని ముఖ్యమైన సమాచారం క్రింది విధంగా ఉంది.",
    "steps": "దయచేసి ఈ దశలను అనుసరించండి.",
    "procedure": "ప్రక్రియ క్రింది విధంగా ఉంది.",
    "process": "ప్రక్రియ క్రింది విధంగా ఉంది.",
    "requirements": "అవసరాలు క్రింది విధంగా ఉన్నాయి.",
    "faq": "తరచుగా అడిగే ప్రశ్నలు క్రింది విధంగా ఉన్నాయి.",
    "faqs": "తరచుగా అడిగే ప్రశ్నలు క్రింది విధంగా ఉన్నాయి.",
    "definition": "నిర్వచనం క్రింది విధంగా ఉంది.",
    "overview": "సంక్షిప్త సమాచారం క్రింది విధంగా ఉంది.",
    "key features": "ప్రధాన లక్షణాలు క్రింది విధంగా ఉన్నాయి.",
    "benefits": "ప్రయోజనాలు క్రింది విధంగా ఉన్నాయి.",
    "how to apply": "దరఖాస్తు చేసే విధానం క్రింది విధంగా ఉంది.",
    "application process": "దరఖాస్తు ప్రక్రియ క్రింది విధంగా ఉంది.",
    "contact information": "సంప్రదింపు సమాచారం క్రింది విధంగా ఉంది.",
    "support": "సహాయం క్రింది విధంగా అందుబాటులో ఉంది.",
    "what you need": "మీకు ఈ విషయాలు అవసరం అవుతాయి.",
    "summary": "సారాంశం క్రింది విధంగా ఉంది.",
    "conclusion": "ముగింపు క్రింది విధంగా ఉంది.",
    "kyc is mandatory": "ఇప్పుడు చూద్దాం, కేవైసీ ఎప్పుడు తప్పనిసరి.",
    "kyc": "ఇప్పుడు చూద్దాం, కేవైసీ ఎప్పుడు తప్పనిసరి.",
}

ENDING_TEMPLATES = {
    "greeting": "ఈ రోజు నేను మీ ఏ బ్యాంకింగ్ అవసరంలో సహాయం చేయగలను?",
    "definition": "ఈ వివరణతో మీకు అర్థమైందని ఆశిస్తున్నాను. మరేమైనా ప్రశ్నలు ఉన్నాయా?",
    "procedure": "దయచేసి ఈ దశలను జాగ్రత్తగా అనుసరించండి. ఏదైనా సందేహం ఉంటే అడగవచ్చు.",
    "requirements": "దయచేసి ఈ డాక్యుమెంట్లను సిద్ధంగా ఉంచుకోండి. ఏదైనా విషయం గురించి మరింత సమాచారం కావాలా?",
    "eligibility": "మీరు ఈ ప్రమాణాలను తనిఖీ చేయవచ్చు. దరఖాస్తులో సహాయం కావాలా?",
    "comparison": "ఈ పోలిక మీ నిర్ణయం తీసుకోవడానికి సహాయపడిందని ఆశిస్తున్నాను.",
    "warning": "దయచేసి మీ భద్రత కోసం దీన్ని గుర్తుంచుకోండి. ఇంకేమైనా సహాయం కావాలా?",
    "troubleshooting": "ఈ దశలను ప్రయత్నించండి, సమస్య కొనసాగితే తెలియజేయండి.",
    "faq": "ఇది మీ ప్రశ్నకు సమాధానమిచ్చిందని ఆశిస్తున్నాను. మరింత సమాచారం కావాలంటే అడగండి.",
    "banking_info": "ఈ సమాచారం ప్రస్తుత బ్యాంకు మార్గదర్శకాల ఆధారంగా ఉంది. మరింత తెలుసుకోవాలనుకుంటున్నారా?",
    "closing": "మాతో బ్యాంకింగ్ చేసినందుకు ధన్యవాదాలు. నేను ఇంకేమైనా సహాయం చేయగలనా?",
    "general": "ఈ విషయంలో నేను సహాయం చేయగల మరేమైనా ప్రశ్నలు ఉన్నాయా?",
}

ABBREVIATIONS = {
    "కేవైసీ": "నో యువర్ కస్టమర్ అంటే కేవైసీ",
    "ఏటీఎం": "ఆటోమేటెడ్ టెల్లర్ మెషిన్ అంటే ఏటీఎం",
    "ఆర్బీఐ": "భారతీయ రిజర్వ్ బ్యాంక్",
    "పాన్": "పర్మనెంట్ అకౌంట్ నంబర్ అంటే పాన్",
    "యూపీఐ": "యూనిఫైడ్ పేమెంట్స్ ఇంటర్ఫేస్ అంటే యూపీఐ",
    "ఐఎఫ్ఎస్సీ": "ఇండియన్ ఫైనాన్షియల్ సిస్టమ్ కోడ్ అంటే ఐఎఫ్ఎస్సీ",
    "ఎన్ఈఎఫ్టీ": "నేషనల్ ఎలక్ట్రానిక్ ఫండ్స్ ట్రాన్స్ఫర్ అంటే ఎన్ఈఎఫ్టీ",
    "ఆర్టీజీఎస్": "రియల్ టైమ్ గ్రాస్ సెటిల్మెంట్ అంటే ఆర్టీజీఎస్",
    "ఈఎమ్ఐ": "ఈక్వేటెడ్ మంత్లీ ఇన్స్టాల్మెంట్ అంటే ఈఎమ్ఐ",
    "ఓటీపీ": "వన్ టైమ్ పాస్వర్డ్ అంటే ఓటీపీ",
    "ఎఫ్డీ": "ఫిక్స్డ్ డిపాజిట్ అంటే ఎఫ్డీ",
    "ఆర్డీ": "రికర్రింగ్ డిపాజిట్ అంటే ఆర్డీ",
    "జీఎస్టీ": "గూడ్స్ అండ్ సర్వీసెస్ ట్యాక్స్ అంటే జీఎస్టీ",
    "టీడీఎస్": "ట్యాక్స్ డిడక్టెడ్ ఎట్ సోర్స్ అంటే టీడీఎస్",
}

PROTECTED_TERMS = [
    "భారతీయ రిజర్వ్ బ్యాంక్", "ఆర్బీఐ",
    "యూనియన్ బ్యాంక్ ఆఫ్ ఇండియా", "భారతీయ స్టేట్ బ్యాంక్",
    "ఆదాయపు పన్ను చట్టం", "కంపెనీల చట్టం", "బ్యాంకింగ్ రెగ్యులేషన్ చట్టం",
    "ఆధార్", "పాన్", "జీఎస్టీ", "టీడీఎస్",
]


class TeluguModule(LanguageModule):
    lang_code = "te"
    display_name = "Telugu"

    def render_cardinal(self, value: int) -> str:
        return _int_to_words_te(value)

    def render_ordinal(self, position: int) -> str:
        if 1 <= position <= len(ORDINALS):
            return ORDINALS[position - 1]
        return f"{position}వ"

    def render_currency(self, amount: Decimal) -> str:
        whole = int(amount)
        fraction = int(round((amount - whole) * 100))
        whole_words = _int_to_words_te(whole)
        if fraction > 0:
            return f"{whole_words} రూపాయలు మరియు {fraction} పైసలు"
        return f"{whole_words} రూపాయలు"

    def render_percent(self, value: str) -> str:
        if "." in value:
            parts = value.split(".")
            whole = _int_to_words_te(int(parts[0]))
            return f"{whole} పాయింట్ {self.digitize(parts[1])} శాతం"
        return f"{_int_to_words_te(int(value))} శాతం"

    def render_decimal(self, whole: int, fraction_digits: str) -> str:
        return f"{_int_to_words_te(whole)} పాయింట్ {self.digitize(fraction_digits)}"

    def digitize(self, digit_char: str) -> str:
        return DIGIT_MAP.get(digit_char, digit_char)

    def heading_transitions(self) -> dict[str, str]:
        return dict(HEADING_TRANSITIONS)

    def generic_heading(self, heading: str) -> str:
        return f"ఇప్పుడు {heading} గురించి మాట్లాడదాం."

    def format_spoken_list(
        self, items: list[str], intro: str | None = None
    ) -> list[str]:
        if not items:
            return []
        result = []
        if intro:
            result.append(f"{intro.rstrip(':')} క్రింది విధంగా ఉన్నాయి.")
        for i, item in enumerate(items):
            item = item.rstrip(".,;:")
            ordinal = self.render_ordinal(i + 1)
            result.append(f"{ordinal}, {item}.")
        return result

    def rewrite_rules(self) -> list[tuple[int, str, str, str]]:
        return TELUGU_REWRITE_RULES

    def ending_templates(self) -> dict[str, str]:
        return dict(ENDING_TEMPLATES)

    def abbreviation_map(self) -> dict[str, str]:
        return dict(ABBREVIATIONS)

    def protected_terms(self) -> list[str]:
        return list(PROTECTED_TERMS)

    def sentence_ending(self) -> str:
        return "."


TELUGU_REWRITE_RULES: list[tuple[int, str, str, str]] = [
    (10, r"ఒక ప్రక్రియ దీని ద్వారా", "ఇది ఒక ప్రక్రియ", "document→conversational process"),
    (10, r"ద్వారా అందించబడిన", "అందించిన", "formal→simple"),
    (10, r"పొందడం అవసరం", "పొందాలి", "formal→simple"),
    (10, r"చేయడం అవసరం", "చేయాలి", "formal→simple"),
    (10, r"అవసరమవుతుంది", "అవసరం", "formal→simple"),
    (10, r"క్రింది విధంగా", "ఈ విధంగా", "formal→simple"),
    (10, r"నియంత్రిత సంస్థ", "బ్యాంక్", "technical→customer-friendly"),
    (10, r"అనుసరణ", "పాటించడం", "formal→simple"),
    (10, r"ఖచ్చితంగా చేయడం", "ఖచ్చితంగా", "formal→simple"),
    (10, r"సందర్భంలో", "గురించి", "formal→simple"),
    (10, r"అధికారం పొందిన", "అధికార", "formal→simple"),
]


def _int_to_words_te(n: int) -> str:
    if n == 0:
        return "సున్నా"

    def _under_100(num: int) -> str:
        if num < 20:
            return UNDER_20[num]
        return TENS_TE[num - 20]

    parts = []
    if n >= 10_000_000:
        crore = n // 10_000_000
        parts.append(f"{_under_100(crore)} కోటి")
        n %= 10_000_000
    if n >= 100_000:
        lakh = n // 100_000
        parts.append(f"{_under_100(lakh)} లక్ష")
        n %= 100_000
    if n >= 1_000:
        thousand = n // 1_000
        parts.append(f"{_under_100(thousand)} వేలు")
        n %= 1_000
    if n >= 100:
        parts.append(f"{_under_100(n // 100)} వందల")
        n %= 100
    if n > 0:
        parts.append(_under_100(n))
    return " ".join(parts)
