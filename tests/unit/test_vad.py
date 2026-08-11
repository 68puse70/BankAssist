import unittest
import numpy as np
from unittest.mock import MagicMock, patch

from indic_assistant.speech.vad import VADManager, VADConfig, VADState


class TestVADManagerInit(unittest.TestCase):

    @patch("indic_assistant.speech.vad.torch.hub.load")
    def test_vad_manager_init_with_direct_kwargs(self, mock_torch_load):
        mock_model = MagicMock()
        mock_torch_load.return_value = (mock_model, None)

        vad = VADManager(threshold=0.45, min_silence_ms=600, min_speech_ms=300)
        self.assertEqual(vad.config.threshold, 0.45)
        self.assertEqual(vad.config.min_silence_ms, 600)
        self.assertEqual(vad.config.min_speech_ms, 300)

    @patch("indic_assistant.speech.vad.torch.hub.load")
    def test_vad_manager_init_with_config_object(self, mock_torch_load):
        mock_model = MagicMock()
        mock_torch_load.return_value = (mock_model, None)

        cfg = VADConfig(threshold=0.25, min_silence_ms=500)
        vad = VADManager(config=cfg)
        self.assertEqual(vad.config.threshold, 0.25)
        self.assertEqual(vad.config.min_silence_ms, 500)

    @patch("indic_assistant.speech.vad.torch.hub.load")
    def test_vad_manager_override_config_with_kwarg(self, mock_torch_load):
        mock_model = MagicMock()
        mock_torch_load.return_value = (mock_model, None)

        cfg = VADConfig(threshold=0.25, min_silence_ms=500)
        vad = VADManager(config=cfg, threshold=0.60)
        self.assertEqual(vad.config.threshold, 0.60)
        self.assertEqual(vad.config.min_silence_ms, 500)

    @patch("indic_assistant.speech.vad.torch.hub.load")
    def test_process_chunk_and_speaking_property(self, mock_torch_load):
        mock_model = MagicMock()
        mock_model.return_value.item.return_value = 0.05
        mock_torch_load.return_value = (mock_model, None)

        vad = VADManager(threshold=0.3)
        self.assertFalse(vad.is_speaking)
        self.assertFalse(vad.is_in_speech)

        # Pass 1024 samples (2 frames of 512)
        chunk_bytes = np.zeros(1024, dtype=np.int16).tobytes()
        res = vad.process_chunk(chunk_bytes)
        self.assertIsNone(res)

        # Test reset
        vad.reset()
        self.assertEqual(len(vad._chunk_remainder), 0)


if __name__ == "__main__":
    unittest.main()
