import json
import unittest

from hx3d_print_toolkit import export_report_json, export_rows_csv


class ExampleReport:
    def to_dict(self):
        return {"name": "HX 3D", "values": [1, 2]}


class TestReportExport(unittest.TestCase):
    def test_exports_json_from_report_object(self):
        result = json.loads(export_report_json(ExampleReport()))
        self.assertEqual(result["name"], "HX 3D")

    def test_exports_json_without_indentation(self):
        self.assertEqual(export_report_json({"a": 1}, indent=None), '{"a": 1}')

    def test_rejects_non_finite_json(self):
        with self.assertRaises(ValueError):
            export_report_json({"bad": float("nan")})

    def test_exports_csv_and_nested_json_cells(self):
        result = export_rows_csv([
            {"name": "PLA", "grams": 20, "detail": {"color": "pink"}},
            {"name": "PETG", "grams": 30},
        ])
        self.assertIn("name,grams,detail", result)
        self.assertIn('"{""color"": ""pink""}"', result)

    def test_supports_explicit_column_order(self):
        result = export_rows_csv(
            [{"a": 1, "b": 2}], fieldnames=["b", "a"]
        )
        self.assertTrue(result.startswith("b,a"))

    def test_empty_rows_return_empty_text(self):
        self.assertEqual(export_rows_csv([]), "")

    def test_rejects_invalid_rows(self):
        with self.assertRaises(ValueError):
            export_rows_csv(["not a mapping"])

    def test_rejects_bad_fieldnames(self):
        with self.assertRaises(ValueError):
            export_rows_csv([{"a": 1}], fieldnames=["a", "a"])


if __name__ == "__main__":
    unittest.main()
