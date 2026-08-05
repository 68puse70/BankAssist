import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import unittest
from unittest.mock import MagicMock, patch
from app.llm.remote_llm import RemoteLLM


class TestRemoteLLMKeyRotation(unittest.TestCase):

    def test_collects_multiple_api_keys(self):
        with patch.dict("os.environ", {
            "LLM_REMOTE_API_KEY": "key1_alpha",
            "LLM_REMOTE_API_KEY_2": "key2_beta"
        }):
            client = RemoteLLM()
            self.assertIn("key1_alpha", client.api_keys)
            self.assertIn("key2_beta", client.api_keys)
            self.assertGreaterEqual(len(client.api_keys), 2)

    def test_key_rotation_on_429(self):
        with patch.dict("os.environ", {
            "LLM_REMOTE_API_KEY": "key1_alpha",
            "LLM_REMOTE_API_KEY_2": "key2_beta"
        }):
            client = RemoteLLM()
            client.api_keys = ["key1_alpha", "key2_beta"]
            client.current_key_index = 0

            # Mock responses: 1st call gives 429, 2nd call gives 200 OK
            resp_429 = MagicMock()
            resp_429.status_code = 429
            resp_429.headers = {}

            resp_200 = MagicMock()
            resp_200.status_code = 200
            resp_200.json.return_value = {
                "choices": [{"message": {"content": "Rotated successfully!"}}]
            }

            with patch("requests.post", side_effect=[resp_429, resp_200]) as mock_post:
                res = client.generate_text("Test prompt")
                self.assertEqual(res, "Rotated successfully!")
                self.assertEqual(mock_post.call_count, 2)
                # Verify second call used key2_beta
                second_call_headers = mock_post.call_args_list[1][1]["headers"]
                self.assertEqual(second_call_headers["Authorization"], "Bearer key2_beta")


if __name__ == "__main__":
    unittest.main()
