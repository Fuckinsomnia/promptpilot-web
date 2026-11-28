import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

try:
    from promptpilot.web.app import create_app
except ImportError:
    create_app = None


@unittest.skipIf(create_app is None, "Web extras are not installed")
class PromptPilotWebTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="promptpilot-web-test-")
        self.env = patch.dict(os.environ, {"PROMPTPILOT_HOME": self.directory.name})
        self.env.start()
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.client = self.app.test_client()

    def tearDown(self):
        self.env.stop()
        self.directory.cleanup()

    def test_health_and_static_index(self):
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["status"], "ok")

        with self.client.get("/") as index:
            self.assertEqual(index.status_code, 200)
            self.assertIn(b"PromptPilot", index.data)
            self.assertIn(b'name="viewport"', index.data)
            self.assertIn(b'name="promptpilot-api"', index.data)
            self.assertIn(b'href="./static/styles.css"', index.data)
            self.assertIn(b'src="./static/app.js"', index.data)

    def test_cors_allows_the_configured_pages_origin(self):
        with patch.dict(os.environ, {"PROMPTPILOT_ALLOWED_ORIGINS": "https://example.github.io"}):
            app = create_app()
            client = app.test_client()
            response = client.get("/api/types", headers={"Origin": "https://example.github.io"})
            self.assertEqual(response.headers.get("Access-Control-Allow-Origin"), "https://example.github.io")
            preflight = client.options("/api/improve", headers={
                "Origin": "https://example.github.io",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            })
            self.assertEqual(preflight.status_code, 200)
            self.assertEqual(preflight.headers.get("Access-Control-Allow-Origin"), "https://example.github.io")

    def test_types_include_math_and_science(self):
        response = self.client.get("/api/types")
        self.assertEqual(response.status_code, 200)
        types = response.get_json()["types"]
        ids = {item["id"] for item in types}
        self.assertIn("math", ids)
        self.assertIn("science", ids)
        self.assertEqual(len(ids), 9)

    def test_improve_endpoint_returns_structured_prompt(self):
        response = self.client.post("/api/improve", json={
            "type": "math",
            "idea": "Solve x^2 - 5x + 6 = 0",
            "options": {"level": "high school", "topic": "quadratics"},
        })
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        payload = response.get_json()
        self.assertEqual(payload["type"], "math")
        self.assertIn("## Verification", payload["prompt"])
        self.assertEqual(payload["score"]["after"], 100)
        self.assertIsNone(payload["historyId"])

    def test_improve_endpoint_saves_and_lists_history(self):
        response = self.client.post("/api/improve", json={
            "type": "science",
            "idea": "Explain why the sky is blue",
            "options": {"field": "physics", "details": {"audience": "high school students"}},
            "save": True,
        })
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        payload = response.get_json()
        self.assertTrue(payload["historyId"])

        history = self.client.get("/api/history")
        self.assertEqual(history.status_code, 200)
        records = history.get_json()["items"]
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["id"], payload["historyId"])
        self.assertEqual(records[0]["original"], "Explain why the sky is blue")
        self.assertTrue(Path(self.directory.name, "history.jsonl").exists())

    def test_improve_endpoint_validates_input(self):
        missing = self.client.post("/api/improve", json={"type": "general", "idea": ""})
        self.assertEqual(missing.status_code, 400)
        self.assertIn("Describe what you want", missing.get_json()["error"])

        unknown = self.client.post("/api/improve", json={"type": "unknown", "idea": "Do something"})
        self.assertEqual(unknown.status_code, 400)
        self.assertIn("Unknown prompt type", unknown.get_json()["error"])

        bad_detail = self.client.post("/api/improve", json={
            "type": "video",
            "idea": "A short launch film",
            "options": {"details": ["camera"]},
        })
        self.assertEqual(bad_detail.status_code, 400)
        self.assertIn("--detail key=value", bad_detail.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
