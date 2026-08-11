import unittest
from unittest.mock import MagicMock, patch

from indic_assistant.tts.engine import TTSEngine


class TestTTSFix(unittest.TestCase):

    @patch.object(TTSEngine, '__init__', lambda self: None)
    def test_hindi_citation_and_footer_cleaning(self):
        engine = TTSEngine()
        sample_hindi_text = (
            "एनईएफटी स्थानांतरण शुरू कर सकते हैं। [स्रोत1]\n"
            "डेबिट को अधिकृत करें [स्रोत 2]\n"
            "📄 पर आधारित: अक्सर पूछे जाने वाले प्रश्न | राष्ट्रीय इलेक्ट्रॉनिक फंड ट्रांसफर प्रणाली (स्रोत1)।"
        )
        cleaned = engine.clean_text_for_tts(sample_hindi_text)

        self.assertNotIn("[स्रोत1]", cleaned)
        self.assertNotIn("[स्रोत 2]", cleaned)
        self.assertNotIn("📄", cleaned)
        self.assertNotIn("पर आधारित", cleaned)
        self.assertIn("एनईएफटी स्थानांतरण शुरू कर सकते हैं", cleaned)

    @patch.object(TTSEngine, '__init__', lambda self: None)
    def test_devanagari_sentence_chunking(self):
        engine = TTSEngine()
        sample = (
            "पहला वाक्य यहाँ है। "
            "दूसरा वाक्य भी यहाँ है। "
            "तीसरा वाक्य बहुत महत्वपूर्ण है। "
            "चौथा वाक्य प्रक्रिया को पूरा करता है।"
        )
        chunks = engine.chunk_text(sample, chunk_size=25)
        # Should split on Devanagari purna viram । into at least 4 chunks
        self.assertGreaterEqual(len(chunks), 4)
        self.assertIn("पहला वाक्य यहाँ है", chunks[0])

    @patch.object(TTSEngine, '__init__', lambda self: None)
    def test_no_hardcoded_three_chunk_truncation(self):
        engine = TTSEngine()
        engine.clean_text_for_tts = MagicMock(return_value="Sentence 1. Sentence 2. Sentence 3. Sentence 4. Sentence 5.")
        engine.chunk_text = MagicMock(return_value=["S1", "S2", "S3", "S4", "S5"])
        engine.description_tokenizer = MagicMock()
        engine.tokenizer = MagicMock()
        engine.model = MagicMock()
        engine.device = "cpu"

        mock_callback = MagicMock()

        # Generate without max_chunks limit
        engine.generate_streaming("test text", "speaker desc", mock_callback)

        # Mock model generate should be called 5 times (all chunks), not capped at 3
        self.assertEqual(engine.model.generate.call_count, 5)


if __name__ == "__main__":
    unittest.main()
