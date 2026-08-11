import unittest
from unittest.mock import MagicMock, patch

from app.llm.remote_llm import RemoteLLM
from app.prompts.system_prompt import get_system_prompt, SYSTEM_PROMPT_NEMOTRON, SYSTEM_PROMPT_GEMMA
from app.prompts.evidence_extraction_prompt import get_answer_generation_system, get_evidence_extraction_system


class TestRemoteLLMFallbackAndPrompts(unittest.TestCase):

    def test_model_family_detection(self):
        client = RemoteLLM()
        client.active_model = "nvidia/nemotron-3-super-120b-a12b:free"
        self.assertEqual(client.active_model_family, "nemotron")

        client.active_model = "google/gemma-2-9b-it:free"
        self.assertEqual(client.active_model_family, "gemma")

        client.active_model = "meta-llama/llama-3.3-70b-instruct:free"
        self.assertEqual(client.active_model_family, "llama")

    def test_prompt_adapters_by_model_family(self):
        sys_nemotron = get_system_prompt("nemotron")
        self.assertIn("NEMOTRON", sys_nemotron)

        sys_gemma = get_system_prompt("gemma")
        self.assertIn("MANDATORY BANKING SYSTEM RULES", sys_gemma)

        ans_sys_gemma = get_answer_generation_system("gemma")
        self.assertIn("CRITICAL CONVERSATIONAL SYNTHESIS", ans_sys_gemma)

    def test_automatic_model_failover_on_upstream_error(self):
        client = RemoteLLM()
        client.candidate_models = [
            "nvidia/nemotron-3-super-120b-a12b:free",
            "google/gemma-2-9b-it:free",
        ]
        client.active_model = "nvidia/nemotron-3-super-120b-a12b:free"

        # 1st response: 200 OK but error json from Nvidia upstream
        resp_nemotron_err = MagicMock()
        resp_nemotron_err.status_code = 200
        resp_nemotron_err.json.return_value = {
            "error": {"message": "Upstream error from Nvidia: Internal server error"}
        }

        # 2nd response: 200 OK valid choices from Gemma fallback
        resp_gemma_ok = MagicMock()
        resp_gemma_ok.status_code = 200
        resp_gemma_ok.json.return_value = {
            "choices": [{"message": {"content": "Gemma fallback answer."}}]
        }

        with patch("requests.post", side_effect=[resp_nemotron_err, resp_gemma_ok]) as mock_post:
            result = client.generate_text("What are the savings account interest rates?")
            self.assertEqual(result, "Gemma fallback answer.")
            self.assertEqual(client.active_model, "google/gemma-2-9b-it:free")
            self.assertEqual(mock_post.call_count, 2)


if __name__ == "__main__":
    unittest.main()
