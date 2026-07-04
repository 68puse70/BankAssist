import unittest
from indic_assistant.speech.speech_formatter.registry import LanguageRegistry
from indic_assistant.speech.speech_formatter.languages.english import EnglishModule
from indic_assistant.speech.speech_formatter.languages.hindi import HindiModule
from indic_assistant.speech.speech_formatter.languages.marathi import MarathiModule


LanguageRegistry.register(EnglishModule(), HindiModule(), MarathiModule())


class TestEnglishEnding(unittest.TestCase):
    def setUp(self):
        self.lang = LanguageRegistry.get("en")

    def test_general_ending_contains_questions_on_this(self):
        ending = self.lang.ending_templates()["general"]
        self.assertIn("any more questions on this", ending)


class TestHindiEnding(unittest.TestCase):
    def setUp(self):
        self.lang = LanguageRegistry.get("hi")

    def test_general_ending_contains_andha_prashn(self):
        ending = self.lang.ending_templates()["general"]
        self.assertIn("कोई और प्रश्न", ending)
        self.assertIn("इस बारे में", ending)


class TestMarathiEnding(unittest.TestCase):
    def setUp(self):
        self.lang = LanguageRegistry.get("mr")

    def test_general_ending_contains_prashn(self):
        ending = self.lang.ending_templates()["general"]
        self.assertIn("प्रश्न आहेत", ending)
        self.assertIn("या विषयावर", ending)


if __name__ == "__main__":
    unittest.main()
