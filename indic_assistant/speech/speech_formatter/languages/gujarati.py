from decimal import Decimal
from indic_assistant.speech.speech_formatter.languages import LanguageModule

UNDER_20 = [
    "શૂન્ય", "એક", "બે", "ત્રણ", "ચાર", "પાંચ", "છ", "સાત", "આઠ", "નવ",
    "દસ", "અગિયાર", "બાર", "તેર", "ચૌદ", "પંદર", "સોળ", "સત્તર",
    "અઢાર", "ઓગણીસ",
]

TENS_GU = [
    "વીસ", "એકવીસ", "બાવીસ", "તેવીસ", "ચોવીસ", "પચ્ચીસ", "છવ્વીસ",
    "સત્તાવીસ", "અઠ્ઠાવીસ", "ઓગણત્રીસ",
    "ત્રીસ", "એકત્રીસ", "બત્રીસ", "તેત્રીસ", "ચોત્રીસ", "પાંત્રીસ", "છત્રીસ",
    "સાડત્રીસ", "આડત્રીસ", "ઓગણચાલીસ",
    "ચાલીસ", "એકતાલીસ", "બેતાલીસ", "તેતાલીસ", "ચુમાલીસ", "પિસ્તાલીસ",
    "છેતાલીસ", "સુડતાલીસ", "આડતાલીસ", "ઓગણપચાસ",
    "પચાસ", "એકાવન", "બાવન", "ત્રેપન", "ચોપન", "પંચાવન",
    "છપ્પન", "સત્તાવન", "અઠ્ઠાવન", "ઓગણસાઠ",
    "સાઠ", "એકસઠ", "બાસઠ", "ત્રેસઠ", "ચોસઠ", "પાંસઠ",
    "છાસઠ", "સડસઠ", "અડસઠ", "ઓગણોસિત્તેર",
    "સિત્તેર", "એકોતેર", "બોતેર", "તેતેર", "ચોમેતેર", "પંચોતેર",
    "છોતેર", "સિત્તેતેર", "અઠ્ઠોતેર", "ઓગણાસી",
    "એંસી", "એક્યાસી", "બ્યાસી", "ત્યાસી", "ચોર્યાસી", "પંચ્યાસી",
    "છ્યાસી", "સિત્તાસી", "અઠ્ઠાસી", "નેવ્યાસી",
    "નેવું", "એકાણું", "બાણું", "ત્રાણું", "ચોરાણું", "પંચાણું",
    "છાણું", "સત્તાણું", "અઠ્ઠાણું", "નવ્વાણું",
]

DIGIT_MAP = {
    "0": "શૂન્ય", "1": "એક", "2": "બે", "3": "ત્રણ",
    "4": "ચાર", "5": "પાંચ", "6": "છ", "7": "સાત",
    "8": "આઠ", "9": "નવ",
}

ORDINALS = [
    "પહેલું", "બીજું", "ત્રીજું", "ચોથું", "પાંચમું",
    "છઠ્ઠું", "સાતમું", "આઠમું", "નવમું", "દસમું",
]

HEADING_TRANSITIONS = {
    "documents required": "હવે જાણીએ કે કયા દસ્તાવેજોની જરૂર પડશે.",
    "documents": "હવે જાણીએ કે કયા દસ્તાવેજોની જરૂર પડશે.",
    "eligibility": "લાયકાતના માપદંડ નીચે મુજબ છે.",
    "eligibility criteria": "લાયકાતના માપદંડ નીચે મુજબ છે.",
    "fees": "લાગુ ફી નીચે મુજબ છે.",
    "fee": "લાગુ ફી નીચે મુજબ છે.",
    "charges": "લાગુ શુલ્ક નીચે મુજબ છે.",
    "interest rate": "વ્યાજ દરની માહિતી નીચે મુજબ છે.",
    "interest rates": "વ્યાજ દરોની માહિતી નીચે મુજબ છે.",
    "terms and conditions": "કૃપા કરીને નીચેની શરતો ધ્યાનમાં લો.",
    "important notes": "કેટલીક મહત્વપૂર્ણ બાબતો નીચે મુજબ છે.",
    "important": "કેટલીક મહત્વપૂર્ણ માહિતી નીચે મુજબ છે.",
    "steps": "કૃપા કરીને આ પગલાં અનુસરો.",
    "procedure": "પ્રક્રિયા નીચે મુજબ છે.",
    "process": "પ્રક્રિયા નીચે મુજબ છે.",
    "requirements": "જરૂરિયાતો નીચે મુજબ છે.",
    "faq": "વારંવાર પૂછાતા પ્રશ્નો નીચે મુજબ છે.",
    "faqs": "વારંવાર પૂછાતા પ્રશ્નો નીચે મુજબ છે.",
    "definition": "વ્યાખ્યા નીચે મુજબ છે.",
    "overview": "સંક્ષિપ્ત માહિતી નીચે મુજબ છે.",
    "key features": "મુખ્ય લક્ષણો નીચે મુજબ છે.",
    "benefits": "લાભો નીચે મુજબ છે.",
    "how to apply": "અરજી કરવાની રીત નીચે મુજબ છે.",
    "application process": "અરજી પ્રક્રિયા નીચે મુજબ છે.",
    "contact information": "સંપર્ક માહિતી નીચે મુજબ છે.",
    "support": "સહાય નીચે મુજબ ઉપલબ્ધ છે.",
    "what you need": "તમારે આ વસ્તુઓની જરૂર પડશે.",
    "summary": "સારાંશ નીચે મુજબ છે.",
    "conclusion": "નિષ્કર્ષ નીચે મુજબ છે.",
    "kyc is mandatory": "હવે જોઈએ કે કેવાયસી ક્યારે ફરજિયાત છે.",
    "kyc": "હવે જોઈએ કે કેવાયસી ક્યારે ફરજિયાત છે.",
}

ENDING_TEMPLATES = {
    "greeting": "આજે હું તમારી કઈ બેંકિંગ જરૂરિયાતમાં મદદ કરી શકું?",
    "definition": "હું આશા રાખું છું કે આ સમજૂતીથી તમને સમજાયું હશે. કોઈ અન્ય પ્રશ્ન છે?",
    "procedure": "કૃપા કરીને આ પગલાં ધ્યાનપૂર્વક અનુસરો. કોઈ શંકા હોય તો પૂછી શકો છો.",
    "requirements": "કૃપા કરીને આ દસ્તાવેજો તૈયાર રાખો. કોઈ વસ્તુ વિશે વધુ માહિતી જોઈએ છે?",
    "eligibility": "તમે આ માપદંડોની ચકાસણી કરી શકો છો. અરજીમાં મદદ જોઈએ છે?",
    "comparison": "હું આશા રાખું છું કે આ સરખામણીથી તમને નિર્ણય લેવામાં મદદ મળી હશે.",
    "warning": "કૃપા કરીને તમારી સુરક્ષા માટે આ ધ્યાનમાં રાખો. બીજી કોઈ મદદ જોઈએ છે?",
    "troubleshooting": "આ પગલાં અજમાવો અને સમસ્યા રહે તો જણાવો.",
    "faq": "હું આશા રાખું છું કે આનાથી તમારો પ્રશ્ન ઉકેલાયો હશે. વધુ માહિતી જોઈતી હોય તો પૂછો.",
    "banking_info": "આ માહિતી વર્તમાન બેંક માર્ગદર્શિકા પર આધારિત છે. વધુ જાણવા માંગો છો?",
    "closing": "અમારી સાથે બેંકિંગ કરવા બદલ આભાર. હું બીજી કોઈ વસ્તુમાં મદદ કરી શકું?",
    "general": "આ વિષય પર કોઈ અન્ય પ્રશ્ન છે જેમાં હું મદદ કરી શકું?",
}

ABBREVIATIONS = {
    "કેવાયસી": "નો યોર કસ્ટમર એટલે કેવાયસી",
    "એટીએમ": "ઓટોમેટેડ ટેલર મશીન એટલે એટીએમ",
    "આરબીઆઈ": "ભારતીય રિઝર્વ બેંક",
    "પાન": "પરમેનન્ટ અકાઉન્ટ નંબર એટલે પાન",
    "યુપીઆઈ": "યુનિફાઇડ પેમેન્ટ્સ ઇન્ટરફેસ એટલે યુપીઆઈ",
    "આઈએફએસસી": "ઇન્ડિયન ફાઇનાન્શિયલ સિસ્ટમ કોડ એટલે આઈએફએસસી",
    "એનઈએફટી": "નેશનલ ઇલેક્ટ્રોનિક ફંડ્સ ટ્રાન્સફર એટલે એનઈએફટી",
    "આરટીજીએસ": "રિયલ ટાઇમ ગ્રોસ સેટલમેન્ટ એટલે આરટીજીએસ",
    "ઇએમઆઈ": "ઇક્વેટેડ મંથલી ઇન્સ્ટોલમેન્ટ એટલે ઇએમઆઈ",
    "ઓટીપી": "વન ટાઇમ પાસવર્ડ એટલે ઓટીપી",
    "એફડી": "ફિક્સ્ડ ડિપોઝિટ એટલે એફડી",
    "આરડી": "રિકરિંગ ડિપોઝિટ એટલે આરડી",
    "જીએસટી": "ગુડ્સ એન્ડ સર્વિસિસ ટેક્સ એટલે જીએસટી",
    "ટીડીએસ": "ટેક્સ ડિડક્ટેડ એટ સોર્સ એટલે ટીડીએસ",
}

PROTECTED_TERMS = [
    "ભારતીય રિઝર્વ બેંક", "આરબીઆઈ",
    "યુનિયન બેંક ઓફ ઇન્ડિયા", "ભારતીય સ્ટેટ બેંક",
    "આવકવેરો અધિનિયમ", "કંપની અધિનિયમ", "બેંકિંગ નિયમન અધિનિયમ",
    "આધાર", "પાન", "જીએસટી", "ટીડીએસ",
]


class GujaratiModule(LanguageModule):
    lang_code = "gu"
    display_name = "Gujarati"

    def render_cardinal(self, value: int) -> str:
        return _int_to_words_gu(value)

    def render_ordinal(self, position: int) -> str:
        if 1 <= position <= len(ORDINALS):
            return ORDINALS[position - 1]
        return f"{position}મું"

    def render_currency(self, amount: Decimal) -> str:
        whole = int(amount)
        fraction = int(round((amount - whole) * 100))
        whole_words = _int_to_words_gu(whole)
        if fraction > 0:
            return f"{whole_words} રૂપિયા અને {fraction} પૈસા"
        return f"{whole_words} રૂપિયા"

    def render_percent(self, value: str) -> str:
        if "." in value:
            parts = value.split(".")
            whole = _int_to_words_gu(int(parts[0]))
            return f"{whole} દશાંશ {self.digitize(parts[1])} ટકા"
        return f"{_int_to_words_gu(int(value))} ટકા"

    def render_decimal(self, whole: int, fraction_digits: str) -> str:
        return f"{_int_to_words_gu(whole)} દશાંશ {self.digitize(fraction_digits)}"

    def digitize(self, digit_char: str) -> str:
        return DIGIT_MAP.get(digit_char, digit_char)

    def heading_transitions(self) -> dict[str, str]:
        return dict(HEADING_TRANSITIONS)

    def generic_heading(self, heading: str) -> str:
        return f"હવે વાત કરીએ {heading} વિશે."

    def format_spoken_list(
        self, items: list[str], intro: str | None = None
    ) -> list[str]:
        if not items:
            return []
        result = []
        if intro:
            result.append(f"{intro.rstrip(':')} નીચે મુજબ છે.")
        for i, item in enumerate(items):
            item = item.rstrip(".,;:")
            ordinal = self.render_ordinal(i + 1)
            result.append(f"{ordinal}, {item}.")
        return result

    def rewrite_rules(self) -> list[tuple[int, str, str, str]]:
        return GUJARATI_REWRITE_RULES

    def ending_templates(self) -> dict[str, str]:
        return dict(ENDING_TEMPLATES)

    def abbreviation_map(self) -> dict[str, str]:
        return dict(ABBREVIATIONS)

    def protected_terms(self) -> list[str]:
        return list(PROTECTED_TERMS)

    def sentence_ending(self) -> str:
        return "."


GUJARATI_REWRITE_RULES: list[tuple[int, str, str, str]] = [
    (10, r"એક એવી પ્રક્રિયા છે જેના દ્વારા", "તે પ્રક્રિયા છે જે", "document→conversational process"),
    (10, r"પ્રમાણે", "મુજબ", "formal→simple"),
    (10, r"દ્વારા પ્રદાન", "આપવામાં આવેલ", "formal→simple"),
    (10, r"પ્રાપ્ત કરવું જરૂરી છે", "લેવું જરૂરી છે", "formal→simple"),
    (10, r"કરવું જરૂરી છે", "કરવું જરૂરી છે", "formal→simple"),
    (10, r"આવશ્યકતા છે", "જરૂર છે", "formal→simple"),
    (10, r"નીચે મુજબ", "આ પ્રમાણે", "formal→simple"),
    (10, r"નિયમિત સંસ્થા", "બેંક", "technical→customer-friendly"),
    (10, r"અનુપાલન", "પાલન", "formal→simple"),
    (10, r"સુનિશ્ચિત કરવું", "ખાતરી કરવી", "formal→simple"),
    (10, r"સંદર્ભમાં", "વિશે", "formal→simple"),
    (10, r"મંજૂર", "અધિકૃત", "formal→simple"),
]


def _int_to_words_gu(n: int) -> str:
    if n == 0:
        return "શૂન્ય"

    def _under_100(num: int) -> str:
        if num < 20:
            return UNDER_20[num]
        return TENS_GU[num - 20]

    parts = []
    if n >= 10_000_000:
        crore = n // 10_000_000
        parts.append(f"{_under_100(crore)} કરોડ")
        n %= 10_000_000
    if n >= 100_000:
        lakh = n // 100_000
        parts.append(f"{_under_100(lakh)} લાખ")
        n %= 100_000
    if n >= 1_000:
        thousand = n // 1_000
        parts.append(f"{_under_100(thousand)} હજાર")
        n %= 1_000
    if n >= 100:
        parts.append(f"{_under_100(n // 100)} સો")
        n %= 100
    if n > 0:
        parts.append(_under_100(n))
    return " ".join(parts)
