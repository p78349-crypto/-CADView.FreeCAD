import tempfile
import unittest
import json
from pathlib import Path
from unittest.mock import patch

from core.cad_loader import summarize_cad_file
from core.change_execution import build_freecad_edit_plan
from core.change_request import build_change_request
from core.freecad_edit import ensure_edit_payload


class FreecadEditTests(unittest.TestCase):
    def test_ensure_edit_payload_normalizes_schema(self):
        payload = {
            "freecad": True,
            "target_part": "Bracket_A",
            "operation": "move",
            "reference_frame": "x",
            "translation": {"x_mm": 15.0, "y_mm": 0.0, "z_mm": 0.0},
            "tolerance_mm": 0.5,
            "confidence": 0.9,
        }

        normalized = ensure_edit_payload(payload)

        self.assertEqual(normalized["target_part"], "Bracket_A")
        self.assertEqual(normalized["translation"]["x_mm"], 15.0)
        self.assertEqual(normalized["tolerance_mm"], 0.5)
        self.assertEqual(normalized["confidence"], 0.9)

    def test_build_freecad_edit_plan_returns_machine_ready_payload(self):
        summary = {
            "file_name": "demo.step",
            "parts": [
                {"name": "Bracket_A", "type": "bracket", "location": {"x_mm": 10.0, "y_mm": 20.0, "z_mm": 0.0}},
                {"name": "Plate_Main", "type": "plate", "location": {"x_mm": 0.0, "y_mm": 0.0, "z_mm": 0.0}},
            ],
        }

        plan = build_freecad_edit_plan(
            summary,
            "오른쪽 상단 브라켓 구멍을 X축 방향으로 15mm 이동해줘",
            target_part_name="Bracket_A",
        )
        normalized = ensure_edit_payload(plan)

        self.assertTrue(normalized["freecad"])
        self.assertEqual(normalized["target_part"], "Bracket_A")
        self.assertEqual(normalized["translation"]["x_mm"], 15.0)

    def test_build_freecad_edit_plan_preserves_source_path(self):
        plan = build_freecad_edit_plan(
            {"file_name": "demo.step", "parts": []},
            "브라켓을 X축으로 15mm 이동해줘",
            source_path="C:/models/demo.step",
        )

        self.assertEqual(plan["source_path"], "C:/models/demo.step")

    def test_build_edit_model_params_preserves_edit_plan(self):
        plan = {
            "freecad": True,
            "target_part": "Bracket_A",
            "operation": "move",
            "reference_frame": "x",
            "translation": {"x_mm": 15.0, "y_mm": 0.0, "z_mm": 0.0},
            "tolerance_mm": 0.5,
            "target_region": "right_top",
            "confidence": 0.9,
            "selected_part": {
                "name": "Bracket_A",
                "type": "bracket",
                "score": 0.91,
            },
            "source_path": "C:/models/demo.step",
        }

        params = __import__("core.freecad_edit", fromlist=["build_edit_model_params"]).build_edit_model_params(plan)

        self.assertEqual(params["target_part"], "Bracket_A")
        self.assertEqual(params["edit_plan"]["translation"]["x_mm"], 15.0)
        self.assertEqual(params["edit_plan"]["selected_part"]["name"], "Bracket_A")
        self.assertEqual(params["reference_frame"], "x")
        self.assertNotIn("x_mm", params)
        self.assertEqual(params["source_path"], "C:/models/demo.step")

    def test_summarize_cad_file_extracts_real_part_names_from_step_text(self):
        with tempfile.NamedTemporaryFile("w", suffix=".step", delete=False, encoding="utf-8") as handle:
            handle.write(
                """ISO-10303-21;
                #1 = PRODUCT('Bracket_A', 'Bracket A', $, $);
                #2 = PRODUCT('Plate_Main', 'Main Plate', $, $);
                #3 = ADVANCED_FACE('',(#5),#10,.T.);
                END-ISO-10303-21;"""
            )
            temp_path = Path(handle.name)

        try:
            summary = summarize_cad_file(temp_path)
            names = {part["name"] for part in summary["parts"]}
            self.assertIn("Bracket_A", names)
            self.assertIn("Plate_Main", names)
            self.assertGreater(summary["object_count"], 1)
        finally:
            if temp_path.exists():
                temp_path.unlink()

    def test_build_change_request_extracts_delta_from_korean_axis_phrase(self):
        request = build_change_request("오른쪽 상단 브라켓을 X축으로 18mm 이동해줘")

        self.assertEqual(request["reference_frame"], "x")
        self.assertEqual(request["delta"]["x_mm"], 18.0)
        self.assertEqual(request["operation"], "move")

    def test_invalid_llm_port_environment_value_uses_default(self):
        from core import config

        with patch.dict("os.environ", {"CADVIEW_LLM_PORT": "invalid"}, clear=True):
            with patch.object(config, "_probe_llm_port", return_value=False):
                self.assertEqual(config._detect_llm_port(), 8038)

    def test_build_edit_model_writes_change_history(self):
        from core.freecad_bridge import build_edit_model

        plan = {
            "source_path": "C:/models/original.FCStd",
            "target_part": "Fixture",
            "operation": "move",
            "reference_frame": "x",
            "translation": {"x_mm": 15.0, "y_mm": 0.0, "z_mm": 0.0},
            "tolerance_mm": 0.5,
            "target_region": "right",
        }
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "edited.FCStd"
            with patch("core.freecad_bridge.build_model", return_value=output_path):
                result = build_edit_model(plan)

            history_path = output_path.with_suffix(".change.json")
            self.assertEqual(result, output_path)
            self.assertTrue(history_path.exists())
            with history_path.open(encoding="utf-8") as handle:
                history = json.load(handle)
            self.assertEqual(history["source_path"], plan["source_path"])
            self.assertEqual(history["target_part"], "Fixture")
            self.assertEqual(history["translation"]["x_mm"], 15.0)
            self.assertEqual(history["reverse"]["translation"]["x_mm"], -15.0)
            self.assertIn("timestamp", history)
            self.assertTrue(history["timestamp"].endswith("Z") or "+" in history["timestamp"])

    def test_build_rollback_model_uses_reverse_history(self):
        from core.freecad_bridge import build_rollback_model

        with tempfile.TemporaryDirectory() as directory:
            history_path = Path(directory) / "edited.change.json"
            history = {
                "source_path": "C:/models/original.FCStd",
                "output_path": str(Path(directory) / "edited.FCStd"),
                "target_part": "Fixture",
                "operation": "move",
                "reference_frame": "x",
                "translation": {"x_mm": 15.0, "y_mm": 0.0, "z_mm": 0.0},
                "reverse": {
                    "operation": "move",
                    "reference_frame": "x",
                    "translation": {"x_mm": -15.0, "y_mm": 0.0, "z_mm": 0.0},
                    "target_part": "Fixture",
                    "target_region": "right",
                },
            }
            history_path.write_text(json.dumps(history), encoding="utf-8")
            with patch("core.freecad_bridge.build_model", return_value=Path(directory) / "rollback.FCStd") as mock_build_model:
                result = build_rollback_model(history_path)

            self.assertEqual(result.name, "rollback.FCStd")
            params = mock_build_model.call_args[0][0]
            self.assertEqual(params["source_path"], history["output_path"])
            self.assertEqual(params["edit_plan"]["translation"]["x_mm"], -15.0)

    def test_list_change_history_returns_latest_first(self):
        from core.freecad_bridge import list_change_history

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            older = root / "older.change.json"
            newer = root / "newer.change.json"

            older.write_text(
                json.dumps({"output_path": str(root / "older.FCStd"), "target_part": "A", "operation": "move"}),
                encoding="utf-8",
            )
            newer.write_text(
                json.dumps({"output_path": str(root / "newer.FCStd"), "target_part": "B", "operation": "move"}),
                encoding="utf-8",
            )

            older.touch()
            newer.touch()
            history = list_change_history(root)

            self.assertEqual(history[0]["target_part"], "B")
            self.assertEqual(history[1]["target_part"], "A")
            self.assertTrue(str(newer) in {item["history_path"] for item in history})

    def test_summarize_history_item_reports_target_and_translation(self):
        from core.freecad_bridge import summarize_history_item

        summary = summarize_history_item({
            "target_part": "Bracket_A",
            "operation": "move",
            "translation": {"x_mm": 15.0, "y_mm": 0.0, "z_mm": 0.0},
            "timestamp": "2026-09-12T10:00:00+00:00",
        })

        self.assertIn("Bracket_A", summary)
        self.assertIn("move", summary)
        self.assertIn("x=15.00mm", summary)

    def test_describe_history_detail_reports_selection_fields(self):
        from core.freecad_bridge import describe_history_detail

        detail = describe_history_detail({
            "target_part": "Bracket_A",
            "operation": "move",
            "reference_frame": "x",
            "translation": {"x_mm": 15.0, "y_mm": 0.0, "z_mm": 0.0},
            "timestamp": "2026-09-12T10:00:00+00:00",
        })

        self.assertIn("Bracket_A", detail)
        self.assertIn("move", detail)
        self.assertIn("x=15.00mm", detail)
        self.assertIn("기준 축", detail)

    def test_compare_history_entries_and_delete_file(self):
        from core.freecad_bridge import compare_history_entries, delete_history_file, get_history_compare_pair

        previous = {
            "target_part": "Bracket_A",
            "operation": "move",
            "translation": {"x_mm": 5.0, "y_mm": 0.0, "z_mm": 0.0},
        }
        current = {
            "target_part": "Bracket_A",
            "operation": "move",
            "translation": {"x_mm": 15.0, "y_mm": 0.0, "z_mm": 0.0},
        }

        compare = compare_history_entries(current, previous)
        self.assertIn("x=15.00mm", compare)
        self.assertIn("x=5.00mm", compare)

        history_items = [
            {"history_path": "latest.json", "target_part": "A"},
            {"history_path": "previous.json", "target_part": "A"},
            {"history_path": "older.json", "target_part": "A"},
        ]
        selected, reference = get_history_compare_pair(history_items, "previous.json")
        self.assertEqual(selected["history_path"], "previous.json")
        self.assertEqual(reference["history_path"], "older.json")

        with tempfile.TemporaryDirectory() as directory:
            history_path = Path(directory) / "temp.change.json"
            history_path.write_text("{}", encoding="utf-8")
            self.assertTrue(delete_history_file(history_path))
            self.assertFalse(history_path.exists())


if __name__ == "__main__":
    unittest.main()
