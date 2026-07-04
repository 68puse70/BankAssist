import unittest
from indic_assistant.speech.speech_formatter.config import FormatterConfig
from indic_assistant.speech.speech_formatter.formatter import format_for_tts


class TestFormatterFriendlyEndingEnglish(unittest.TestCase):
    def test_appends_general_ending_to_neutral_text(self):
        text = "Here is some information."
        result = format_for_tts(text, language="en")
        self.assertIn("any more questions on this", result)

    def test_does_not_duplicate_ending(self):
        text = "Here is some information."
        result = format_for_tts(text, language="en")
        self.assertEqual(result.count("any more questions on this"), 1)


class TestFormatterFriendlyEndingHindi(unittest.TestCase):
    def test_appends_hindi_general_ending(self):
        text = "यहाँ कुछ जानकारी दी गई है।"
        result = format_for_tts(text, language="hi")
        self.assertIn("कोई और प्रश्न", result)


class TestFormatterFriendlyEndingMarathi(unittest.TestCase):
    def test_appends_marathi_general_ending(self):
        text = "येथे काही माहिती दिली आहे."
        result = format_for_tts(text, language="mr")
        self.assertIn("प्रश्न आहेत", result)


class TestFormatterAbbreviationExpansion(unittest.TestCase):
    def test_abbreviations_not_expanded_by_default(self):
        text = "KYC is mandatory for all accounts."
        result = format_for_tts(text, language="en")
        self.assertNotIn("Know Your Customer", result)
        self.assertIn("KYC", result)

    def test_abbreviations_expanded_when_configured(self):
        cfg = FormatterConfig(expand_abbreviations=True)
        text = "KYC is mandatory for all accounts."
        result = format_for_tts(text, language="en", config=cfg)
        self.assertIn("Know Your Customer", result)


if __name__ == "__main__":
    unittest.main()
