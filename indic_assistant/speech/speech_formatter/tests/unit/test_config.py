import unittest
from indic_assistant.speech.speech_formatter.config import FormatterConfig


class TestFormatterConfig(unittest.TestCase):
    def test_expand_abbreviations_defaults_to_false(self):
        cfg = FormatterConfig()
        self.assertFalse(cfg.expand_abbreviations)

    def test_other_defaults_preserved(self):
        cfg = FormatterConfig()
        self.assertTrue(cfg.conversational_rewrite)
        self.assertTrue(cfg.add_friendly_ending)
        self.assertTrue(cfg.protect_identifiers)


if __name__ == "__main__":
    unittest.main()
