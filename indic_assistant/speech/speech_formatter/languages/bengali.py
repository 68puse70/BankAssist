from decimal import Decimal
from indic_assistant.speech.speech_formatter.languages import LanguageModule

UNDER_20 = [
    "শূন্য", "এক", "দুই", "তিন", "চার", "পাঁচ", "ছয়", "সাত", "আট", "নয়",
    "দশ", "এগারো", "বারো", "তেরো", "চৌদ্দ", "পনেরো", "ষোল", "সতেরো",
    "আঠারো", "উনিশ",
]

TENS_BN = [
    "বিশ", "একুশ", "বাইশ", "তেইশ", "চব্বিশ", "পঁচিশ", "ছাব্বিশ",
    "সাতাশ", "আটাশ", "উনত্রিশ",
    "ত্রিশ", "একত্রিশ", "বত্রিশ", "তেত্রিশ", "চৌত্রিশ", "পঁয়ত্রিশ", "ছত্রিশ",
    "সাইত্রিশ", "আটত্রিশ", "উনচল্লিশ",
    "চল্লিশ", "একচল্লিশ", "বিয়াল্লিশ", "তেতাল্লিশ", "চুয়াল্লিশ", "পঁয়তাল্লিশ",
    "ছেচল্লিশ", "সাতচল্লিশ", "আটচল্লিশ", "উনপঞ্চাশ",
    "পঞ্চাশ", "একান্ন", "বাহান্ন", "তেপ্পান্ন", "চুয়ান্ন", "পঞ্চান্ন",
    "ছাপ্পান্ন", "সাতান্ন", "আটান্ন", "উনষাট",
    "ষাট", "একষট্টি", "বাষট্টি", "তেষট্টি", "চৌষট্টি", "পঁয়ষট্টি",
    "ছেষট্টি", "সাতষট্টি", "আটষট্টি", "উনসত্তর",
    "সত্তর", "একাত্তর", "বাহাত্তর", "তিয়াত্তর", "চুয়াত্তর", "পঁচাত্তর",
    "ছিয়াত্তর", "সাতাত্তর", "আটাত্তর", "উনআশি",
    "আশি", "একাশি", "বিরাশি", "তিরাশি", "চুরাশি", "পঁচাশি",
    "ছিয়াশি", "সাতাশি", "আটাশি", "উননব্বই",
    "নব্বই", "একানব্বই", "বিরানব্বই", "তিরানব্বই", "চুরানব্বই", "পঁচানব্বই",
    "ছিয়ানব্বই", "সাতানব্বই", "আটানব্বই", "নিরানব্বই",
]

DIGIT_MAP = {
    "0": "শূন্য", "1": "এক", "2": "দুই", "3": "তিন",
    "4": "চার", "5": "পাঁচ", "6": "ছয়", "7": "সাত",
    "8": "আট", "9": "নয়",
}

ORDINALS = [
    "প্রথম", "দ্বিতীয়", "তৃতীয়", "চতুর্থ", "পঞ্চম",
    "ষষ্ঠ", "সপ্তম", "অষ্টম", "নবম", "দশম",
]

HEADING_TRANSITIONS = {
    "documents required": "এখন জেনে নেওয়া যাক কী কী নথি প্রয়োজন হবে।",
    "documents": "এখন জেনে নেওয়া যাক কী কী নথি প্রয়োজন হবে।",
    "eligibility": "যোগ্যতার মানদণ্ড নিম্নরূপ।",
    "eligibility criteria": "যোগ্যতার মানদণ্ড নিম্নরূপ।",
    "fees": "প্রযোজ্য ফি নিম্নরূপ।",
    "fee": "প্রযোজ্য ফি নিম্নরূপ।",
    "charges": "প্রযোজ্য চার্জ নিম্নরূপ।",
    "interest rate": "সুদের হারের তথ্য নিম্নরূপ।",
    "interest rates": "সুদের হারের তথ্য নিম্নরূপ।",
    "terms and conditions": "অনুগ্রহ করে নিম্নলিখিত শর্তাবলী লক্ষ্য করুন।",
    "important notes": "কিছু গুরুত্বপূর্ণ বিষয় নিম্নরূপ।",
    "important": "কিছু গুরুত্বপূর্ণ তথ্য নিম্নরূপ।",
    "steps": "অনুগ্রহ করে এই ধাপগুলি অনুসরণ করুন।",
    "procedure": "পদ্ধতি নিম্নরূপ।",
    "process": "পদ্ধতি নিম্নরূপ।",
    "requirements": "প্রয়োজনীয়তাগুলি নিম্নরূপ।",
    "faq": "প্রায়শই জিজ্ঞাসিত প্রশ্নগুলি নিম্নরূপ।",
    "faqs": "প্রায়শই জিজ্ঞাসিত প্রশ্নগুলি নিম্নরূপ।",
    "definition": "সংজ্ঞা নিম্নরূপ।",
    "overview": "সংক্ষিপ্ত বিবরণ নিম্নরূপ।",
    "key features": "মুখ্য বৈশিষ্ট্যগুলি নিম্নরূপ।",
    "benefits": "সুবিধাগুলি নিম্নরূপ।",
    "how to apply": "আবেদন করার পদ্ধতি নিম্নরূপ।",
    "application process": "আবেদন প্রক্রিয়া নিম্নরূপ।",
    "contact information": "যোগাযোগের তথ্য নিম্নরূপ।",
    "support": "সহায়তা নিম্নরূপ উপলব্ধ।",
    "what you need": "আপনার এই জিনিসগুলির প্রয়োজন হবে।",
    "summary": "সারসংক্ষেপ নিম্নরূপ।",
    "conclusion": "উপসংহার নিম্নরূপ।",
    "kyc is mandatory": "এখন দেখা যাক কখন কেওয়াইসি বাধ্যতামূলক।",
    "kyc": "এখন দেখা যাক কখন কেওয়াইসি বাধ্যতামূলক।",
}

ENDING_TEMPLATES = {
    "greeting": "আজ আমি আপনার কোন ব্যাংকিং প্রয়োজনীয়তায় সাহায্য করতে পারি?",
    "definition": "আমি আশা করি এই ব্যাখ্যা থেকে আপনি বুঝতে পেরেছেন। আর কোনো প্রশ্ন আছে কি?",
    "procedure": "অনুগ্রহ করে এই ধাপগুলি মনোযোগ সহকারে অনুসরণ করুন। কোনো সন্দেহ থাকলে জিজ্ঞাসা করতে পারেন।",
    "requirements": "অনুগ্রহ করে এই নথিগুলি প্রস্তুত রাখুন। কোনো বিষয়ে আরও তথ্য চান?",
    "eligibility": "আপনি এই মানদণ্ডগুলি পরীক্ষা করতে পারেন। আবেদনে কি সাহায্য প্রয়োজন?",
    "comparison": "আমি আশা করি এই তুলনা থেকে আপনার সিদ্ধান্ত নিতে সাহায্য হয়েছে।",
    "warning": "অনুগ্রহ করে আপনার নিরাপত্তার জন্য এটি মনে রাখুন। আর কী কী সাহায্য চান?",
    "troubleshooting": "এই ধাপগুলি চেষ্টা করুন এবং সমস্যা থাকলে জানান।",
    "faq": "আমি আশা করি এটি আপনার প্রশ্নের সমাধান করেছে। আরও তথ্য চাইলে জিজ্ঞাসা করতে পারেন।",
    "banking_info": "এই তথ্য বর্তমান ব্যাংকের নির্দেশিকার উপর ভিত্তি করে। আরও জানতে চান?",
    "closing": "আমাদের সাথে ব্যাংকিং করার জন্য ধন্যবাদ। আমি আর কী কী সাহায্য করতে পারি?",
    "general": "এই বিষয়ে আর কোনো প্রশ্ন আছে যা আমি সাহায্য করতে পারি?",
}

ABBREVIATIONS = {
    "কেওয়াইসি": "নো ইওর কাস্টমার অর্থাৎ কেওয়াইসি",
    "এটিএম": "অটোমেটেড টেলার মেশিন অর্থাৎ এটিএম",
    "আরবিআই": "ভারতীয় রিজার্ভ ব্যাংক",
    "প্যান": "পারমানেন্ট অ্যাকাউন্ট নম্বর অর্থাৎ প্যান",
    "ইউপিআই": "ইউনিফায়েড পেমেন্টস ইন্টারফেস অর্থাৎ ইউপিআই",
    "আইএফএসসি": "ইন্ডিয়ান ফাইন্যান্সিয়াল সিস্টেম কোড অর্থাৎ আইএফএসসি",
    "এনইএফটি": "ন্যাশনাল ইলেকট্রনিক ফান্ডস ট্রান্সফার অর্থাৎ এনইএফটি",
    "আরটিজিএস": "রিয়েল টাইম গ্রস সেটলমেন্ট অর্থাৎ আরটিজিএস",
    "ইএমআই": "ইকুয়েটেড মান্থলি ইনস্টলমেন্ট অর্থাৎ ইএমআই",
    "ওটিপি": "ওয়ান টাইম পাসওয়ার্ড অর্থাৎ ওটিপি",
    "এফডি": "ফিক্সড ডিপোজিট অর্থাৎ এফডি",
    "আরডি": "রিকারিং ডিপোজিট অর্থাৎ আরডি",
    "জিএসটি": "গুডস অ্যান্ড সার্ভিসেস ট্যাক্স অর্থাৎ জিএসটি",
    "টিডিএস": "ট্যাক্স ডিডাক্টেড অ্যাট সোর্স অর্থাৎ টিডিএস",
}

PROTECTED_TERMS = [
    "ভারতীয় রিজার্ভ ব্যাংক", "আরবিআই",
    "ইউনিয়ন ব্যাংক অফ ইন্ডিয়া", "ভারতীয় স্টেট ব্যাংক",
    "আয়কর আইন", "কোম্পানি আইন", "ব্যাংকিং নিয়ন্ত্রণ আইন",
    "আধার", "প্যান", "জিএসটি", "টিডিএস",
]


class BengaliModule(LanguageModule):
    lang_code = "bn"
    display_name = "Bengali"

    def render_cardinal(self, value: int) -> str:
        return _int_to_words_bn(value)

    def render_ordinal(self, position: int) -> str:
        if 1 <= position <= len(ORDINALS):
            return ORDINALS[position - 1]
        return f"{position}তম"

    def render_currency(self, amount: Decimal) -> str:
        whole = int(amount)
        fraction = int(round((amount - whole) * 100))
        whole_words = _int_to_words_bn(whole)
        if fraction > 0:
            return f"{whole_words} টাকা এবং {fraction} পয়সা"
        return f"{whole_words} টাকা"

    def render_percent(self, value: str) -> str:
        if "." in value:
            parts = value.split(".")
            whole = _int_to_words_bn(int(parts[0]))
            return f"{whole} দশমিক {self.digitize(parts[1])} শতাংশ"
        return f"{_int_to_words_bn(int(value))} শতাংশ"

    def render_decimal(self, whole: int, fraction_digits: str) -> str:
        return f"{_int_to_words_bn(whole)} দশমিক {self.digitize(fraction_digits)}"

    def digitize(self, digit_char: str) -> str:
        return DIGIT_MAP.get(digit_char, digit_char)

    def heading_transitions(self) -> dict[str, str]:
        return dict(HEADING_TRANSITIONS)

    def generic_heading(self, heading: str) -> str:
        return f"এখন কথা বলি {heading} সম্পর্কে।"

    def format_spoken_list(
        self, items: list[str], intro: str | None = None
    ) -> list[str]:
        if not items:
            return []
        result = []
        if intro:
            result.append(f"{intro.rstrip(':')} নিম্নরূপ।")
        for i, item in enumerate(items):
            item = item.rstrip(".,;:")
            ordinal = self.render_ordinal(i + 1)
            result.append(f"{ordinal}, {item}।")
        return result

    def rewrite_rules(self) -> list[tuple[int, str, str, str]]:
        return BENGALI_REWRITE_RULES

    def ending_templates(self) -> dict[str, str]:
        return dict(ENDING_TEMPLATES)

    def abbreviation_map(self) -> dict[str, str]:
        return dict(ABBREVIATIONS)

    def protected_terms(self) -> list[str]:
        return list(PROTECTED_TERMS)

    def sentence_ending(self) -> str:
        return "।"


BENGALI_REWRITE_RULES: list[tuple[int, str, str, str]] = [
    (10, r"এমন একটি প্রক্রিয়া যার মাধ্যমে", "সেটি একটি প্রক্রিয়া যা", "document→conversational process"),
    (10, r"অনুযায়ী", "মত", "formal→simple"),
    (10, r"দ্বারা প্রদত্ত", "দেওয়া", "formal→simple"),
    (10, r"প্রাপ্ত করা প্রয়োজন", "নেওয়া প্রয়োজন", "formal→simple"),
    (10, r"করা প্রয়োজন", "করতে হবে", "formal→simple"),
    (10, r"আবশ্যক", "প্রয়োজন", "formal→simple"),
    (10, r"নিম্নলিখিত", "নিচের", "formal→simple"),
    (10, r"উপরে বর্ণিত", "উপরে বলা", "formal→simple"),
    (10, r"তথাপি", "তবুও", "formal→simple"),
    (10, r"এই প্রসঙ্গে", "এই বিষয়ে", "formal→simple"),
    (10, r"নিয়ন্ত্রিত প্রতিষ্ঠান", "ব্যাংক", "technical→customer-friendly"),
    (10, r"অনুপালন", "পালন", "formal→simple"),
    (10, r"নিশ্চিত করা", "পাকা করা", "formal→simple"),
    (10, r"সম্পর্কে", "বিষয়ে", "formal→simple"),
    (10, r"অধিকৃত", "অধিকারপ্রাপ্ত", "formal→simple"),
]


def _int_to_words_bn(n: int) -> str:
    if n == 0:
        return "শূন্য"

    def _under_100(num: int) -> str:
        if num < 20:
            return UNDER_20[num]
        return TENS_BN[num - 20]

    parts = []
    if n >= 10_000_000:
        crore = n // 10_000_000
        parts.append(f"{_under_100(crore)} কোটি")
        n %= 10_000_000
    if n >= 100_000:
        lakh = n // 100_000
        parts.append(f"{_under_100(lakh)} লাখ")
        n %= 100_000
    if n >= 1_000:
        thousand = n // 1_000
        parts.append(f"{_under_100(thousand)} হাজার")
        n %= 1_000
    if n >= 100:
        parts.append(f"{_under_100(n // 100)} শত")
        n %= 100
    if n > 0:
        parts.append(_under_100(n))
    return " ".join(parts)
