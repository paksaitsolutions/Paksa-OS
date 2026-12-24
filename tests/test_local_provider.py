"""Tests for optional local Ollama provider helpers."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "overlay/usr/lib/paksa-ai"))
from local_provider import build_ollama_payload, parse_local_models, recommend_local_model

class LocalProviderTests(unittest.TestCase):
    def test_model_catalog_is_validated_and_deduplicated(self):
        self.assertEqual(parse_local_models({"models":[{"name":"qwen2.5:7b"},{"name":"llama3.2:3b"},{"name":"qwen2.5:7b"}]}), ["qwen2.5:7b","llama3.2:3b"])
        with self.assertRaises(ValueError):
            parse_local_models({"models":"bad"})
    def test_model_recommendation_uses_memory_tiers(self):
        self.assertIn("3b", recommend_local_model(4))
        self.assertIn("7b", recommend_local_model(12))
        self.assertIn("14b", recommend_local_model(24))
        self.assertIn("32b", recommend_local_model(64))
    def test_payload_keeps_instructions_and_only_text_context(self):
        payload = build_ollama_payload("qwen2.5:7b", [
            {"role":"user","content":[{"type":"input_text","text":"Explain this table"},{"type":"input_image","image_url":"data:image/png;base64,secret"}]},
            {"role":"assistant","content":"Ready"},
        ], "Safety instructions")
        self.assertEqual(payload["messages"][0], {"role":"system","content":"Safety instructions"})
        self.assertIn("Explain this table", payload["messages"][1]["content"])
        self.assertIn("Image attachment omitted", payload["messages"][1]["content"])
        self.assertNotIn("secret", payload["messages"][1]["content"])
        self.assertTrue(payload["stream"])
    def test_payload_rejects_invalid_models_and_oversized_history(self):
        with self.assertRaises(ValueError):
            build_ollama_payload("", [], "instructions")
        with self.assertRaises(ValueError):
            build_ollama_payload("model", [{"role":"user","content":"x"*500001}], "i")

if __name__ == "__main__":
    unittest.main()
