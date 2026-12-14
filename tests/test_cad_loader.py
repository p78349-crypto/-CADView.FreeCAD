import tempfile
import unittest
from pathlib import Path

from core.cad_loader import summarize_cad_file


class CadLoaderTests(unittest.TestCase):
    def test_summarize_json_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "sample.json"
            file_path.write_text(
                '{"file_name":"sample.json","objects":[{"name":"PartA","type":"Box","volume_mm3":1200.0},{"name":"PartB","type":"Cylinder","volume_mm3":500.0}]}',
                encoding="utf-8",
            )

            result = summarize_cad_file(file_path)
            self.assertEqual(result["file_name"], "sample.json")
            self.assertEqual(result["object_count"], 2)
            self.assertEqual(result["parts"][0]["name"], "PartA")

    def test_summarize_text_cad_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "sample.step"
            file_path.write_text("BOX; CYLINDER; EXTRUDE; CUT;", encoding="utf-8")

            result = summarize_cad_file(file_path)
            self.assertEqual(result["file_name"], "sample.step")
            self.assertIn("format", result)
            self.assertGreater(result["object_count"], 0)

    def test_summarize_step_file_extracts_cartesian_locations(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "sample.step"
            file_path.write_text(
                """ISO-10303-21;
                #10 = CARTESIAN_POINT('', (120.0, 80.0, 0.0));
                #11 = PRODUCT('Bracket_A', 'Bracket A', $, $);
                #12 = CARTESIAN_POINT('', (40.0, 20.0, 0.0));
                #13 = PRODUCT('Plate_Main', 'Main Plate', $, $);
                END-ISO-10303-21;""",
                encoding="utf-8",
            )

            result = summarize_cad_file(file_path)
            part_map = {part["name"]: part for part in result["parts"]}
            self.assertEqual(part_map["Bracket_A"]["location"]["x_mm"], 120.0)
            self.assertEqual(part_map["Bracket_A"]["location"]["y_mm"], 80.0)
            self.assertEqual(part_map["Plate_Main"]["location"]["x_mm"], 40.0)

    def test_summarize_step_file_accepts_double_quoted_product_names(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "double_quote.step"
            file_path.write_text(
                """ISO-10303-21;
                #1 = PRODUCT("Support_R", "Right support", $, $);
                #2 = PRODUCT("Bracket_A", "Bracket A", $, $);
                END-ISO-10303-21;""",
                encoding="utf-8",
            )

            result = summarize_cad_file(file_path)
            names = {part["name"] for part in result["parts"]}
            self.assertIn("Support_R", names)
            self.assertIn("Bracket_A", names)


if __name__ == "__main__":
    unittest.main()
