import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def run_cli(args, options=None):
    return subprocess.run(
        [sys.executable, "-m", "promptpilot", *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        **(options or {}),
    )


class PromptPilotCliTests(unittest.TestCase):
    def test_cli_shows_help_and_version(self):
        help_result = run_cli(["--help"])
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        self.assertIn("promptpilot video", help_result.stdout)
        self.assertIn("Works offline", help_result.stdout)
        self.assertIn("promptpilot serve", help_result.stdout)

        version_result = run_cli(["--version"])
        self.assertEqual(version_result.returncode, 0, version_result.stderr)
        self.assertEqual(version_result.stdout.strip(), "1.0.0")

    def test_cli_creates_a_video_prompt_from_positional_arguments(self):
        result = run_cli(["video", "A", "launch", "film", "for", "a", "headphone", "--duration", "20", "--aspect", "9:16"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PROMPTPILOT · Video", result.stdout)
        self.assertIn("A launch film for a headphone", result.stdout)
        self.assertIn("Duration: 20", result.stdout)
        self.assertIn("Structure score:", result.stdout)

    def test_cli_emits_valid_json_with_prompt_and_scores(self):
        result = run_cli(["web", "Build a photographer portfolio", "--json"])
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["type"], "web")
        self.assertEqual(payload["label"], "Website")
        self.assertIn("Pages and screens:", payload["prompt"])
        self.assertIsInstance(payload["score"]["before"], int)
        self.assertIsInstance(payload["score"]["after"], int)

    def test_cli_supports_math_and_science_modes(self):
        math_result = run_cli(["math", "Solve x^2 - 5x + 6 = 0", "--level", "high school", "--topic", "quadratics", "--json"])
        self.assertEqual(math_result.returncode, 0, math_result.stderr)
        math_payload = json.loads(math_result.stdout)
        self.assertEqual(math_payload["type"], "math")
        self.assertIn("Education level: high school", math_payload["prompt"])
        self.assertIn("## Verification", math_payload["prompt"])

        science_result = run_cli(["science", "Explain why the sky is blue", "--field", "physics", "--audience", "teenagers", "--json"])
        self.assertEqual(science_result.returncode, 0, science_result.stderr)
        science_payload = json.loads(science_result.stdout)
        self.assertEqual(science_payload["type"], "science")
        self.assertIn("Field: physics", science_payload["prompt"])
        self.assertIn("## Evidence and methodology", science_payload["prompt"])

    def test_serve_command_validates_port_before_starting(self):
        result = run_cli(["serve", "--port", "0"])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Port must be between 1 and 65535", result.stderr)

    def test_cli_rejects_unknown_prompt_types(self):
        result = run_cli(["Do something", "--type", "unknown"])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid choice", result.stderr)

    def test_cli_reads_an_idea_from_a_file_and_exports_the_enhanced_prompt(self):
        with tempfile.TemporaryDirectory(prefix="promptpilot-test-") as directory:
            input_path = Path(directory) / "idea.txt"
            output_path = Path(directory) / "nested" / "prompt.txt"
            input_path.write_text("Plan a practical onboarding guide for new remote hires", encoding="utf-8")
            result = run_cli(["improve", "--type", "general", "--input", str(input_path), "--out", str(output_path), "--quiet"])
            self.assertEqual(result.returncode, 0, result.stderr)
            exported = output_path.read_text(encoding="utf-8").strip()
            self.assertEqual(result.stdout.strip(), exported)
            self.assertIn("Plan a practical onboarding guide", exported)
            self.assertIn("Prompt written to:", result.stderr)

    def test_cli_saves_prompts_and_lists_them_from_isolated_history(self):
        with tempfile.TemporaryDirectory(prefix="promptpilot-test-") as directory:
            env = {**os.environ, "PROMPTPILOT_HOME": directory}
            saved = run_cli(["app", "Build a habit tracker", "--save", "--json"], {"env": env})
            self.assertEqual(saved.returncode, 0, saved.stderr)
            payload = json.loads(saved.stdout)
            self.assertTrue(payload["historyId"])

            history = run_cli(["history", "--json"], {"env": env})
            self.assertEqual(history.returncode, 0, history.stderr)
            records = json.loads(history.stdout)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["id"], payload["historyId"])
            self.assertEqual(records[0]["original"], "Build a habit tracker")

    def test_history_reads_prompts_saved_by_the_javascript_version(self):
        with tempfile.TemporaryDirectory(prefix="promptpilot-test-") as directory:
            record = {
                "id": "legacy-123",
                "savedAt": "2026-11-28T09:00:00Z",
                "type": "general",
                "original": "Legacy prompt",
                "prompt": "Legacy improved prompt",
            }
            Path(directory, "history.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")
            env = {**os.environ, "PROMPTPILOT_HOME": directory}
            history = run_cli(["history", "--json"], {"env": env})
            self.assertEqual(history.returncode, 0, history.stderr)
            records = json.loads(history.stdout)
            self.assertEqual(records[0]["id"], "legacy-123")
            self.assertEqual(records[0]["prompt"], "Legacy improved prompt")

    def test_interactive_wizard_works_with_piped_answers(self):
        answers = "\n".join((
            "2",
            "Build a portfolio for a photographer",
            "creative directors",
            "Home, Work, About, Contact",
            "Next.js and Tailwind CSS",
            "minimal editorial",
            "",
            "n",
            "n",
            "",
        ))
        result = run_cli(["--interactive", "--quiet"], {"input": answers})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PromptPilot interactive builder", result.stdout)
        self.assertIn("Build a portfolio for a photographer", result.stdout)
        self.assertIn("Target users: creative directors", result.stdout)
        self.assertIn("Stack: Next.js and Tailwind CSS", result.stdout)

    def test_cli_supports_option_aliases(self):
        result = run_cli(["image", "A floating bookstore", "--format", "square poster", "--negative", "text, logos", "--json"])
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertIn("# Deliverable\nsquare poster", payload["prompt"])
        self.assertIn("Avoid: text, logos", payload["prompt"])

    def test_cli_rejects_positional_idea_combined_with_input_file(self):
        with tempfile.TemporaryDirectory(prefix="promptpilot-test-") as directory:
            input_path = Path(directory) / "idea.txt"
            input_path.write_text("File idea", encoding="utf-8")
            result = run_cli(["Positional idea", "--input", str(input_path)])
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("either a positional idea or --input", result.stderr)


if __name__ == "__main__":
    unittest.main()
