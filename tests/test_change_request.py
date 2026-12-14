import unittest

from core.change_request import build_change_prompt, build_change_request


class ChangeRequestTests(unittest.TestCase):
    def test_build_change_request_extracts_geometry_change(self):
        request = build_change_request(
            "오른쪽 상단 브라켓 구멍을 X축 방향으로 15mm 이동하고 허용오차는 0.5mm로 해줘"
        )

        self.assertEqual(request["operation"], "move")
        self.assertEqual(request["target_region"], "right_top")
        self.assertEqual(request["reference_frame"], "x")
        self.assertEqual(request["delta"]["x_mm"], 15.0)
        self.assertEqual(request["tolerance_mm"], 0.5)
        self.assertGreater(request["confidence"], 0.0)

    def test_build_change_prompt_contains_required_sections(self):
        prompt = build_change_prompt(
            {
                "operation": "move",
                "target_region": "right_top",
                "reference_frame": "x",
                "delta": {"x_mm": 15.0},
                "tolerance_mm": 0.5,
                "target_part": "Bracket_A",
            }
        )

        self.assertIn("target_part", prompt)
        self.assertIn("right_top", prompt)
        self.assertIn("허용오차", prompt)
        self.assertIn("X축", prompt)

    def test_build_change_plan_returns_ranked_candidates(self):
        from core.change_plan import build_change_plan

        summary = {
            "file_name": "demo.step",
            "parts": [
                {"name": "Bracket_A", "type": "bracket", "location": {"x_mm": 10.0, "y_mm": 20.0, "z_mm": 0.0}},
                {"name": "Plate_Main", "type": "plate", "location": {"x_mm": 0.0, "y_mm": 0.0, "z_mm": 0.0}},
                {"name": "Hole_01", "type": "hole", "location": {"x_mm": 40.0, "y_mm": 25.0, "z_mm": 0.0}},
            ]
        }

        plan = build_change_plan(summary, "오른쪽 상단 브라켓 구멍을 X축 방향으로 15mm 이동해줘")

        self.assertIn("candidates", plan)
        self.assertGreater(len(plan["candidates"]), 0)
        self.assertEqual(plan["best_candidate"]["part_name"], "Bracket_A")
        self.assertGreater(plan["confidence"], 0.0)

    def test_build_change_plan_rank_prefers_part_in_requested_region_by_coordinates(self):
        from core.change_plan import build_change_plan

        summary = {
            "file_name": "demo.step",
            "parts": [
                {"name": "Bracket_A", "type": "bracket", "location": {"x_mm": 10.0, "y_mm": 20.0, "z_mm": 0.0}},
                {"name": "Support_R", "type": "support", "location": {"x_mm": 120.0, "y_mm": 80.0, "z_mm": 0.0}},
                {"name": "Plate_Main", "type": "plate", "location": {"x_mm": 0.0, "y_mm": 0.0, "z_mm": 0.0}},
            ]
        }

        plan = build_change_plan(summary, "오른쪽 상단 지지대를 X축으로 15mm 이동해줘")
        best = plan["best_candidate"]["part_name"]

        self.assertEqual(best, "Support_R")
        self.assertGreater(plan["best_candidate"]["score"], 0.7)

    def test_build_change_plan_prompt_includes_recommendation_fields(self):
        from core.change_plan import build_change_plan, build_change_plan_prompt

        summary = {
            "file_name": "demo.step",
            "parts": [
                {"name": "Bracket_A", "type": "bracket", "location": {"x_mm": 10.0, "y_mm": 20.0, "z_mm": 0.0}},
                {"name": "Hole_01", "type": "hole", "location": {"x_mm": 40.0, "y_mm": 25.0, "z_mm": 0.0}},
            ]
        }

        plan = build_change_plan(summary, "오른쪽 상단 브라켓 구멍을 X축 방향으로 15mm 이동해줘")
        prompt = build_change_plan_prompt(summary, plan)

        self.assertIn("추천 대상", prompt)
        self.assertIn("Bracket_A", prompt)
        self.assertIn("허용오차", prompt)
        self.assertIn("X축", prompt)

    def test_build_change_plan_prefers_explicit_support_target_in_real_assembly(self):
        from core.change_plan import build_change_plan

        summary = {
            "file_name": "assembly.step",
            "parts": [
                {"name": "Bracket_A", "type": "bracket", "location": {"x_mm": 30.0, "y_mm": 20.0, "z_mm": 0.0}},
                {"name": "Support_R", "type": "support", "location": {"x_mm": 120.0, "y_mm": 80.0, "z_mm": 0.0}},
                {"name": "Plate_Main", "type": "plate", "location": {"x_mm": 0.0, "y_mm": 0.0, "z_mm": 0.0}},
                {"name": "Hole_01", "type": "hole", "location": {"x_mm": 60.0, "y_mm": 40.0, "z_mm": 0.0}},
            ],
        }

        plan = build_change_plan(summary, "오른쪽 상단 지지대를 X축으로 15mm 이동해줘")
        best = plan["best_candidate"]["part_name"]

        self.assertEqual(best, "Support_R")
        self.assertGreater(plan["best_candidate"]["score"], 0.7)

    def test_build_freecad_edit_plan_creates_machine_ready_payload(self):
        from core.change_execution import build_freecad_edit_plan

        summary = {
            "file_name": "demo.step",
            "parts": [
                {"name": "Bracket_A", "type": "bracket", "location": {"x_mm": 10.0, "y_mm": 20.0, "z_mm": 0.0}},
                {"name": "Plate_Main", "type": "plate", "location": {"x_mm": 0.0, "y_mm": 0.0, "z_mm": 0.0}},
            ]
        }

        edit_plan = build_freecad_edit_plan(
            summary,
            "오른쪽 상단 브라켓 구멍을 X축 방향으로 15mm 이동해줘",
            target_part_name="Bracket_A",
        )

        self.assertEqual(edit_plan["target_part"], "Bracket_A")
        self.assertEqual(edit_plan["operation"], "move")
        self.assertEqual(edit_plan["translation"]["x_mm"], 15.0)
        self.assertEqual(edit_plan["tolerance_mm"], 0.5)
        self.assertIn("freecad", edit_plan)


if __name__ == "__main__":
    unittest.main()
