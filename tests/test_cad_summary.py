import unittest

from core.cad_summary import build_summary_from_objects, build_summary_prompt


class CadSummaryTests(unittest.TestCase):
    def test_build_summary_from_objects(self):
        data = {
            "file_name": "sample.step",
            "objects": [
                {"name": "Part1", "type": "Part::Box", "volume_mm3": 12000.0},
                {"name": "Part2", "type": "Part::Cylinder", "volume_mm3": 5000.0},
            ],
        }

        summary = build_summary_from_objects(data)

        self.assertEqual(summary["file_name"], "sample.step")
        self.assertEqual(summary["object_count"], 2)
        self.assertEqual(summary["parts"][0]["name"], "Part1")
        self.assertEqual(summary["parts"][1]["type"], "Part::Cylinder")

    def test_build_summary_prompt_contains_required_sections(self):
        prompt = build_summary_prompt(
            {"file_name": "test.FCStd", "object_count": 3},
            "이 도면의 핵심을 설명해줘",
        )

        self.assertIn("test.FCStd", prompt)
        self.assertIn("핵심", prompt)
        self.assertIn("요약", prompt)


if __name__ == "__main__":
    unittest.main()
