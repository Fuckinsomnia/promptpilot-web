import unittest

from promptpilot.engine import TYPE_ORDER, improve_prompt, normalize_options


class PromptEngineTests(unittest.TestCase):
    def test_every_preset_produces_a_complete_structured_prompt(self):
        for prompt_type in TYPE_ORDER:
            with self.subTest(prompt_type=prompt_type):
                result = improve_prompt("Create something useful for my target audience", {"type": prompt_type})
                self.assertEqual(result.type, prompt_type)
                self.assertTrue(result.prompt.startswith("You are "))
                for heading in ("# Goal", "# Constraints", "# Deliverable", "# Quality check"):
                    self.assertIn(heading, result.prompt)
                self.assertGreaterEqual(result.score["after"], result.score["before"])
                self.assertGreaterEqual(len(result.improvements), 3)
                self.assertNotIn("undefined", result.prompt.lower())
                self.assertNotIn("null", result.prompt.lower())

    def test_video_options_and_custom_details_are_included(self):
        result = improve_prompt("A launch film for a new headphone", {
            "type": "video",
            "duration": "45 seconds",
            "aspect": "9:16",
            "audience": "young commuters",
            "avoid": "fictional specifications",
            "details": ["camera=slow tracking shots", "lighting=soft window light"],
        })
        self.assertIn("Duration: 45 seconds", result.prompt)
        self.assertIn("Aspect ratio: 9:16", result.prompt)
        self.assertIn("Target viewers: young commuters", result.prompt)
        self.assertIn("Camera direction: slow tracking shots", result.prompt)
        self.assertIn("Lighting direction: soft window light", result.prompt)
        self.assertIn("Avoid: fictional specifications", result.prompt)

    def test_general_prompts_support_a_custom_expert_role(self):
        result = improve_prompt("Review this authentication flow", {
            "type": "general",
            "role": "a senior application security engineer",
        })
        self.assertIn("You are a senior application security engineer", result.prompt)

    def test_mathematics_mode_includes_solution_and_verification_guidance(self):
        result = improve_prompt("Solve x^2 - 5x + 6 = 0", {
            "type": "math",
            "level": "high school",
            "topic": "quadratic equations",
            "notation": "standard algebraic notation",
            "precision": "exact roots and decimal approximations",
        })
        self.assertEqual(result.label, "Mathematics")
        self.assertIn("Education level: high school", result.prompt)
        self.assertIn("Topic: quadratic equations", result.prompt)
        self.assertIn("## Solution method", result.prompt)
        self.assertIn("## Verification", result.prompt)
        self.assertIn("Precision: exact roots and decimal approximations", result.prompt)

    def test_science_mode_includes_evidence_method_and_uncertainty(self):
        result = improve_prompt("Explain why the sky is blue", {
            "type": "science",
            "field": "physics",
            "audience": "high school students",
            "method": "conceptual explanation with evidence",
        })
        self.assertEqual(result.label, "Science")
        self.assertIn("Field: physics", result.prompt)
        self.assertIn("Audience: high school students", result.prompt)
        self.assertIn("## Evidence and methodology", result.prompt)
        self.assertIn("## Scientific reasoning", result.prompt)
        self.assertIn("uncertainty", result.prompt.lower())

    def test_invalid_types_and_malformed_details_fail_clearly(self):
        with self.assertRaisesRegex(ValueError, "Unknown prompt type"):
            improve_prompt("A useful idea", {"type": "unknown"})
        with self.assertRaisesRegex(ValueError, "Describe what you want"):
            improve_prompt("", {"type": "general"})
        with self.assertRaisesRegex(ValueError, "--detail key=value"):
            normalize_options({"details": ["camera"]})

    def test_language_and_output_options_are_applied(self):
        result = improve_prompt("Draft a product announcement", {
            "type": "writing",
            "language": "Indonesian",
            "output": "A 300-word email in Markdown",
        })
        self.assertIn("Write the final response in Indonesian.", result.prompt)
        self.assertIn("# Deliverable\nA 300-word email in Markdown", result.prompt)


if __name__ == "__main__":
    unittest.main()
