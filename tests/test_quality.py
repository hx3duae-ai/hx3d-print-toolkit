import unittest

from hx3d_print_toolkit import analyze_gcode_quality


class TestGCodeQuality(unittest.TestCase):
    def test_cleanish_file_has_no_warnings(self):
        result = analyze_gcode_quality(
            ";LAYER:0\nG1 Z0.2\nM83\nG1 E2\n;TIME:60\n"
        )
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.warning_count, 0)
        self.assertEqual(result.analysis.layer_count, 1)

    def test_detects_missing_extrusion_and_z(self):
        result = analyze_gcode_quality("G1 X10 Y10\n")
        codes = {item.code for item in result.findings}
        self.assertIn("NO_EXTRUSION", codes)
        self.assertIn("NO_POSITIVE_Z", codes)
        self.assertEqual(result.status, "warning")

    def test_detects_high_retraction_ratio(self):
        result = analyze_gcode_quality(
            "M83\nG1 E-10\nG1 E1\nG1 Z0.2\n",
            max_retraction_to_extrusion_ratio=0.5,
        )
        self.assertIn("HIGH_RETRACTION_RATIO", {x.code for x in result.findings})

    def test_reports_missing_time_as_information(self):
        result = analyze_gcode_quality("M83\nG1 Z0.2\nG1 E2\n")
        self.assertIn("NO_SLICER_TIME", {x.code for x in result.findings})
        self.assertEqual(result.warning_count, 0)

    def test_threshold_validation(self):
        for value in (-0.1, 1.1, float("nan"), True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    analyze_gcode_quality(
                        "M83\nG1 E1\n",
                        max_travel_move_ratio=value,
                    )

    def test_rejects_unrepresentable_threshold(self):
        with self.assertRaises(ValueError):
            analyze_gcode_quality("", max_travel_move_ratio=10**400)

    def test_json_friendly_report(self):
        result = analyze_gcode_quality("M83\nG1 Z0.2\nG1 E2\n").to_dict()
        self.assertIn("findings", result)
        self.assertIn("analysis", result)


if __name__ == "__main__":
    unittest.main()
