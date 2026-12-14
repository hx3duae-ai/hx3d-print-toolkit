import csv
import io
import json
import unittest

from hx3d_print_toolkit import (
    DimensionMeasurement, SpoolSufficiencyReport,
    export_report_json, export_rows_csv,
)


class ExampleReport:
    def to_dict(self):
        return {"name": "HX 3D", "values": [1, 2]}


class TestReportExport(unittest.TestCase):
    def test_exports_json_from_report_object(self):
        result = json.loads(export_report_json(ExampleReport()))
        self.assertEqual(result["name"], "HX 3D")

    def test_exports_plain_dataclass_report(self):
        report = SpoolSufficiencyReport(
            available_grams=120,
            required_grams=100,
            purge_grams=5,
            reserve_percent=10,
            reserve_grams=10.5,
            total_required_grams=115.5,
            surplus_grams=4.5,
            sufficient=True,
        )
        result = json.loads(export_report_json(report))
        self.assertTrue(result["sufficient"])
        self.assertEqual(result["total_required_grams"], 115.5)

    def test_exports_nested_dataclass_values(self):
        result = json.loads(export_report_json({
            "dimensions": (DimensionMeasurement("width", 20, 20.1, .2, .2),),
        }))
        self.assertEqual(result["dimensions"][0]["name"], "width")
        self.assertEqual(result["dimensions"][0]["measured_mm"], 20.1)

    def test_exports_dataclass_as_csv_json_cell(self):
        result = export_rows_csv([{
            "material": "PLA",
            "inspection": DimensionMeasurement("width", 20, 20.1, .2, .2),
        }])
        row = next(csv.DictReader(io.StringIO(result)))
        inspection = json.loads(row["inspection"])
        self.assertEqual(inspection["name"], "width")
        self.assertEqual(row["material"], "PLA")

    def test_exports_json_without_indentation(self):
        self.assertEqual(export_report_json({"a": 1}, indent=None), '{"a": 1}')

    def test_rejects_non_dataclass_objects_without_serializer(self):
        with self.assertRaises(ValueError):
            export_report_json(object())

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
